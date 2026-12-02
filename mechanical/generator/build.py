"""Tum parcalari uretir: baski STL'leri, montaj STL'i, cakisma kontrolu, onizleme.

Kullanim:  python build.py [--preview-only] [--only isim1,isim2]
Gereken paketler: numpy, scipy, scikit-image, matplotlib
"""
import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parts as P  # noqa: E402
from sdf import F, mesh, transform, write_3mf, write_stl  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STL_DIR = os.path.join(ROOT, "stl")
CACHE = os.environ.get("MECH_CACHE", os.path.join(ROOT, ".cache"))


def _mesh_one(args):
    name, h = args
    part = {p["name"]: p for p in P.build_parts()}[name]
    t = time.time()
    v, f = mesh(part["fn"](), part["bounds"], h)
    np.savez_compressed(os.path.join(CACHE, "%s_%s.npz" % (name, h)), v=v, f=f)
    return name, len(f), time.time() - t


def get_mesh(part, h=None):
    h = h or part["h"]
    d = np.load(os.path.join(CACHE, "%s_%s.npz" % (part["name"], h)))
    return d["v"], d["f"]


def build_meshes(parts, preview_h=None, procs=2):
    jobs = []
    for p in parts:
        h = preview_h if preview_h else p["h"]
        if preview_h and not p["printed"]:
            h = max(h, p["h"])
        if not os.path.exists(os.path.join(CACHE, "%s_%s.npz" % (p["name"], h))):
            jobs.append((p["name"], h))
    with Pool(procs) as pool:
        for name, nf, dt in pool.imap_unordered(_mesh_one, jobs):
            print("  %-22s %8d ucgen  %5.1f sn" % (name, nf, dt), flush=True)


def instances(parts, tilt):
    out = [(p, p["pose"]) for p in parts]
    out += P.extra_instances(parts)
    return [(p, pose(tilt)) for p, pose in out]


def world_sdf(part, R, t):
    s = part["fn"]()
    return lambda pts: s((pts - t) @ R)


IGNORE = {frozenset(x) for x in [
    ("worm_screw", "worm_wheel_40T"), ("pan_pinion", "turntable"),
    ("wheel_hub", "tyre_TPU"), ("NEMA17_pan", "pan_pinion"), ("NEMA17_tilt", "worm_screw"),
    ("A2212_top", "wheel_hub"), ("A2212_bottom", "wheel_hub"),
    ("PVC_50_pipe", "ball_guide_left"), ("PVC_50_pipe", "ball_guide_right"),
    ("PVC_50_pipe", "hopper"), ("ball_guide_left", "ball_guide_right"),
]}


def interference(parts, tilts=(-10.0, 0.0, 25.0), tol=0.35, sample=25000):
    report = []
    rng = np.random.default_rng(0)
    for tilt in tilts:
        inst = instances(parts, tilt)
        world_v = []
        for p, (R, t) in inst:
            v, _ = get_mesh(p)
            if len(v) > sample:
                v = v[rng.choice(len(v), sample, replace=False)]
            world_v.append(transform(v, R, t))
        sdfs = [world_sdf(p, R, t) for p, (R, t) in inst]
        for i, (pa, _) in enumerate(inst):
            for j, (pb, _) in enumerate(inst):
                if i == j or frozenset((pa["name"], pb["name"])) in IGNORE:
                    continue
                if pa["name"] == pb["name"]:
                    continue
                va = world_v[i]
                # kaba eleme: sinir kutulari
                vb = world_v[j]
                lo = np.maximum(va.min(0), vb.min(0)) - 1
                hi = np.minimum(va.max(0), vb.max(0)) + 1
                if np.any(lo > hi):
                    continue
                m = np.all((va >= lo) & (va <= hi), axis=1)
                if not m.any():
                    continue
                d = sdfs[j](va[m].astype(F))
                pen = float(-d.min()) if d.size else 0.0
                if pen > tol:
                    report.append(dict(tilt=tilt, a=pa["name"], b=pb["name"], depth_mm=round(pen, 2),
                                       points=int((d < -tol).sum())))
    # ayni cifti tek raporla
    seen, uniq = set(), []
    for r in report:
        k = (r["tilt"], frozenset((r["a"], r["b"])))
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    return uniq


def ball_clearance(parts):
    """Topun kilavuzdan cikisa kadar izledigi yolda, temas etmemesi gereken
    kafa parcalarina olan en kucuk bosluk."""
    skip = {"ball_guide_left", "ball_guide_right", "tyre_TPU", "wheel_hub", "PVC_50_pipe", "hopper"}
    res = {}
    for p in parts:
        if p["name"] in skip:
            continue
        R, t = p["pose"](0.0)
        f = world_sdf(p, R, t)
        ys = np.arange(-40, 80, 1.0, dtype=F)
        c_head = np.column_stack([np.zeros_like(ys), ys, np.zeros_like(ys)])
        c = transform(c_head, P.Rx(0), np.array([P.HEAD_X, 0, P.PIVOT_Z], F))
        d = f(c.astype(F)) - P.BALL_D / 2
        res[p["name"]] = round(float(d.min()), 1)
    return res


def write_print_stls(parts):
    os.makedirs(STL_DIR, exist_ok=True)
    index = []
    n = 0
    for p in parts:
        if not p["printed"]:
            continue
        n += 1
        v, f = get_mesh(p)
        v = transform(v, p["print_R"])
        v = v - np.array([(v[:, 0].min() + v[:, 0].max()) / 2,
                          (v[:, 1].min() + v[:, 1].max()) / 2, v[:, 2].min()], F)
        fn = "%02d_%s.stl" % (n, p["name"])
        write_stl(os.path.join(STL_DIR, fn), v, f)
        ext = v.max(0) - v.min(0)
        index.append(dict(file=fn, qty=p["qty"], material=p["material"],
                          size_mm=[round(float(x), 1) for x in ext], note=p["note"]))
    with open(os.path.join(STL_DIR, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=2, ensure_ascii=False)
    return index


def write_assembly(parts, tilt=0.0, h=1.0):
    """Renkli montaj (3MF). Onizleme cozunurlugunde (h) uretilir."""
    build_meshes(parts, preview_h=h)
    objs = []
    for k, (p, (R, t)) in enumerate(instances(parts, tilt)):
        v, f = get_mesh(p, max(h, p["h"]) if not p["printed"] else h)
        objs.append(("%s_%d" % (p["name"], k), transform(v, R, t), f, p["color"]))
    write_3mf(os.path.join(ROOT, "assembly_tilt%+d.3mf" % int(tilt)), objs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-check", action="store_true")
    args = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    parts = P.build_parts()
    print("Parcalar uretiliyor...")
    build_meshes(parts)
    idx = write_print_stls(parts)
    for e in idx:
        print("  %-34s x%d  %s" % (e["file"], e["qty"], e["size_mm"]))
    for tilt in (0.0, 25.0):
        write_assembly(parts, tilt)
    if not args.skip_check:
        print("Cakisma kontrolu (tilt -10 / 0 / +25)...")
        rep = interference(parts)
        print(json.dumps(rep, indent=1, ensure_ascii=False) if rep else "  cakisma yok")
        print("Top yolu boslugu (mm):", ball_clearance(parts))


if __name__ == "__main__":
    main()
