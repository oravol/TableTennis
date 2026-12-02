"""Montaj onizleme goruntuleri (matplotlib)."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.colors import to_rgb

from sdf import transform

LIGHT = np.array([0.4, -0.6, 0.8])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def _decimate(v, f, max_tri):
    if len(f) <= max_tri:
        return f
    idx = np.random.default_rng(0).choice(len(f), max_tri, replace=False)
    return f[idx]


def render(instances, get_mesh, path, views=((22, -60), (12, 20)), titles=None,
           max_tri=40000, size=(14, 7), limits=None, hide=()):
    fig = plt.figure(figsize=size, dpi=110)
    for k, (elev, azim) in enumerate(views):
        ax = fig.add_subplot(1, len(views), k + 1, projection="3d")
        allv = []
        for part, (R, t) in instances:
            if part["name"] in hide:
                continue
            v, f = get_mesh(part)
            v = transform(v, R, t)
            f = _decimate(v, f, max_tri)
            tri = v[f]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            shade = 0.35 + 0.65 * np.clip(n @ LIGHT, 0, 1)
            col = np.clip(np.array(to_rgb(part["color"]))[None] * shade[:, None], 0, 1)
            pc = Poly3DCollection(tri, facecolors=col, edgecolors="none", linewidths=0)
            ax.add_collection3d(pc)
            allv.append(v)
        V = np.vstack(allv)
        if limits is None:
            lo, hi = V.min(0), V.max(0)
        else:
            lo, hi = np.array(limits[0]), np.array(limits[1])
        c = (lo + hi) / 2
        r = (hi - lo).max() / 2
        ax.set_xlim(c[0] - r, c[0] + r)
        ax.set_ylim(c[1] - r, c[1] + r)
        ax.set_zlim(c[2] - r, c[2] + r)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elev, azim=azim)
        ax.set_xlabel("X")
        ax.set_ylabel("Y (atis)")
        ax.set_zlabel("Z")
        if titles:
            ax.set_title(titles[k])
    plt.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _view_matrix(elev, azim):
    e, a = np.radians(elev), np.radians(azim)
    # kamera yonu: dunyadan kameraya
    fwd = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
    up = np.array([0, 0, 1.0])
    right = np.cross(up, fwd)
    right /= np.linalg.norm(right)
    up2 = np.cross(fwd, right)
    return np.vstack([right, up2, fwd])


def raster(instances, get_mesh, path, views=((20, -55),), titles=None, px=900,
           density=4.0, limits=None, hide=(), labels=None):
    """Nokta-serpme z-buffer render. Delik/kesit gorunumu icin yeterli kalite."""
    rng = np.random.default_rng(1)
    clouds = []
    for part, (R, t) in instances:
        if part["name"] in hide:
            continue
        v, f = get_mesh(part)
        v = transform(v, R, t)
        tri = v[f]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        area = np.linalg.norm(n, axis=1) / 2
        n /= np.maximum(2 * area[:, None], 1e-9)
        k = rng.poisson(area * density) + 1
        ti = np.repeat(np.arange(len(f)), k)
        r1 = np.sqrt(rng.random(len(ti)))
        r2 = rng.random(len(ti))
        p = (tri[ti, 0] * (1 - r1)[:, None] + tri[ti, 1] * (r1 * (1 - r2))[:, None]
             + tri[ti, 2] * (r1 * r2)[:, None])
        clouds.append((p, n[ti], np.array(to_rgb(part["color"]))))
    fig = plt.figure(figsize=(6.5 * len(views), 6.5), dpi=110)
    for vi, (elev, azim) in enumerate(views):
        M = _view_matrix(elev, azim)
        allp = np.vstack([c[0] for c in clouds])
        q = allp @ M.T
        lo, hi = q[:, :2].min(0), q[:, :2].max(0)
        span = (hi - lo).max() * 1.04
        c0 = (lo + hi) / 2 - span / 2
        img = np.ones((px, px, 3))
        zbuf = np.full(px * px, -np.inf)
        light = M.T @ np.array([-0.35, 0.45, 0.82])
        for p, n, col in clouds:
            qq = p @ M.T
            ix = ((qq[:, 0] - c0[0]) / span * (px - 1)).astype(int)
            iy = ((qq[:, 1] - c0[1]) / span * (px - 1)).astype(int)
            ok = (ix >= 0) & (ix < px) & (iy >= 0) & (iy < px)
            ix, iy, depth = ix[ok], iy[ok], qq[ok, 2]
            nn = n[ok]
            facing = np.sign(nn @ M[2])
            nn = nn * np.where(facing == 0, 1, facing)[:, None]
            shade = 0.3 + 0.7 * np.clip(nn @ light, 0, 1)
            colr = np.clip(col[None] * (0.35 + 0.75 * shade[:, None]), 0, 1)
            pix = (px - 1 - iy) * px + ix
            order = np.lexsort((-depth, pix))
            pix, depth, colr = pix[order], depth[order], colr[order]
            first = np.r_[True, pix[1:] != pix[:-1]]
            pix, depth, colr = pix[first], depth[first], colr[first]
            win = depth > zbuf[pix]
            zbuf[pix[win]] = depth[win]
            img.reshape(-1, 3)[pix[win]] = colr[win]
        ax = fig.add_subplot(1, len(views), vi + 1)
        ax.imshow(img)
        ax.axis("off")
        if titles:
            ax.set_title(titles[vi], fontsize=13)
    plt.tight_layout()
    fig.savefig(path)
    plt.close(fig)
