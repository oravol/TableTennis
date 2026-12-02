"""Kucuk bir SDF (signed distance field) CSG kutuphanesi.

Parcalar isaretli mesafe fonksiyonlari olarak tanimlanir (icerisi negatif),
birlesim/fark/kesisim min/max ile yapilir, marching cubes ile STL'e cevrilir.
Yalnizca numpy, scipy ve scikit-image gerektirir.
"""
import math

import numpy as np
from skimage.draw import polygon as _fill_polygon
from scipy import ndimage
from skimage import measure

F = np.float32


# --------------------------------------------------------------------------
# 3B SDF sinifi
# --------------------------------------------------------------------------
class SDF(object):
    def __init__(self, f):
        self.f = f

    def __call__(self, p):
        return self.f(p)

    def __or__(self, o):
        return SDF(lambda p: np.minimum(self(p), o(p)))

    def __sub__(self, o):
        return SDF(lambda p: np.maximum(self(p), -o(p)))

    def __and__(self, o):
        return SDF(lambda p: np.maximum(self(p), o(p)))

    def translate(self, v):
        v = np.asarray(v, F)
        return SDF(lambda p: self(p - v))

    def rotate(self, R):
        """R: yerel->dunya donusu. Noktalari ters dondurup degerlendirir."""
        R = np.asarray(R, F)
        return SDF(lambda p: self(p @ R))


def union(*shapes):
    def f(p):
        d = shapes[0](p)
        for s in shapes[1:]:
            d = np.minimum(d, s(p))
        return d
    return SDF(f)


def difference(base, *cuts):
    return SDF(lambda p: np.maximum(base(p), -union(*cuts)(p)))


def rot(axis, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], F)
    if axis == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], F)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], F)


# --------------------------------------------------------------------------
# 2B sekiller: (x, y) -> mesafe
# --------------------------------------------------------------------------
def _box2(x, y, hx, hy):
    qx, qy = np.abs(x) - hx, np.abs(y) - hy
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)


def circle2(r, c=(0, 0)):
    return lambda x, y: np.hypot(x - c[0], y - c[1]) - r


def rect2(w, h, c=(0, 0), r=0.0):
    def f(x, y):
        return _box2(x - c[0], y - c[1], w / 2 - r, h / 2 - r) - r
    return f


def slot2(a, b, r):
    """a-b dogru parcasi etrafinda r yaricapli kapsul."""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy or 1e-9

    def f(x, y):
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / L2, 0, 1)
        return np.hypot(x - ax - t * dx, y - ay - t * dy) - r
    return f


def u2(*fs):
    def f(x, y):
        d = fs[0](x, y)
        for g in fs[1:]:
            d = np.minimum(d, g(x, y))
        return d
    return f


def d2(a, *cuts):
    cut = u2(*cuts)
    return lambda x, y: np.maximum(a(x, y), -cut(x, y))


def hexagon2(af, c=(0, 0)):
    """Anahtar agzi (across flats) af olan altigen."""
    h = af / 2.0

    def f(x, y):
        x = np.abs(x - c[0])
        y = np.abs(y - c[1])
        k = math.sqrt(3) / 2
        return np.maximum(y - h, x * k + y * 0.5 - h)
    return f


class Image2D(object):
    """Polygon -> rasterize -> isaretli mesafe goruntusu (gercek mesafe)."""

    def __init__(self, polys, res=0.04, pad=3.0):
        pts = np.vstack(polys)
        self.x0, self.y0 = pts.min(0) - pad
        x1, y1 = pts.max(0) + pad
        self.res = res
        nx = int((x1 - self.x0) / res) + 1
        ny = int((y1 - self.y0) / res) + 1
        inside = np.zeros((nx, ny), bool)
        for poly in polys:  # cift-tek kurali: ic polygonlar delik olur
            m = np.zeros((nx, ny), bool)
            rr, cc = _fill_polygon((poly[:, 0] - self.x0) / res,
                                   (poly[:, 1] - self.y0) / res, (nx, ny))
            m[rr, cc] = True
            inside ^= m
        dout = ndimage.distance_transform_edt(~inside) * res
        din = ndimage.distance_transform_edt(inside) * res
        self.img = (dout - din).astype(F)

    def __call__(self, x, y):
        ix = (x - self.x0) / self.res
        iy = (y - self.y0) / self.res
        return ndimage.map_coordinates(self.img, [ix, iy], order=1,
                                       mode="constant", cval=5.0)


# --------------------------------------------------------------------------
# 3B ilkel sekiller
# --------------------------------------------------------------------------
def _slab(z, z0, z1):
    return np.abs(z - (z0 + z1) / 2) - (z1 - z0) / 2


def extrude(f2, z0, z1, axis="z"):
    """2B sekli z0..z1 arasinda cikarir. axis: cikarma ekseni."""
    idx = {"z": (0, 1, 2), "x": (1, 2, 0), "y": (2, 0, 1)}[axis]

    def f(p):
        a, b, c = p[:, idx[0]], p[:, idx[1]], p[:, idx[2]]
        dxy = f2(a, b)
        dz = _slab(c, z0, z1)
        return np.hypot(np.maximum(dxy, 0), np.maximum(dz, 0)) + np.minimum(np.maximum(dxy, dz), 0)
    return SDF(f)


def box(size, center=(0, 0, 0)):
    s = np.asarray(size, F) / 2
    c = np.asarray(center, F)

    def f(p):
        q = np.abs(p - c) - s
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)
    return SDF(f)


def cyl(r, z0, z1, c=(0, 0), axis="z"):
    return extrude(circle2(r, c), z0, z1, axis)


def revolve(f2):
    """f2(r, z) profilini z ekseni etrafinda dondurur."""
    return SDF(lambda p: f2(np.hypot(p[:, 0], p[:, 1]), p[:, 2]))


def halfspace(normal, offset=0.0):
    n = np.asarray(normal, F)
    n = n / np.linalg.norm(n)
    return SDF(lambda p: p @ n - offset)


# --------------------------------------------------------------------------
# Disliler
# --------------------------------------------------------------------------
def involute_gear_polygon(m, z, pa=20.0, backlash=0.15, clearance=0.25, n=12):
    pa = math.radians(pa)
    r = m * z / 2.0
    rb = r * math.cos(pa)
    ra = r + m
    rf = r - (1.0 + clearance) * m
    inv = lambda a: math.tan(a) - a
    half = (math.pi * m / 2.0 - backlash) / (2.0 * r)  # pitch dairesinde yari dis acisi
    r_start = max(rb, rf)
    radii = np.linspace(r_start, ra, n)
    flank = [half + inv(pa) - inv(math.acos(min(1.0, rb / rr))) for rr in radii]
    pts = []
    for k in range(z):
        c = 2 * math.pi * k / z
        tooth = []
        if rf < rb:
            tooth.append((rf, c - flank[0]))
        for rr, fa in zip(radii, flank):
            tooth.append((rr, c - fa))
        for rr, fa in reversed(list(zip(radii, flank))):
            tooth.append((rr, c + fa))
        if rf < rb:
            tooth.append((rf, c + flank[0]))
        # dis dibi yayi
        nxt = 2 * math.pi * (k + 1) / z
        a0 = c + flank[0]
        a1 = nxt - flank[0]
        for t in np.linspace(a0, a1, 5)[1:-1]:
            tooth.append((rf, t))
        pts.extend(tooth)
    return np.array([(rr * math.cos(a), rr * math.sin(a)) for rr, a in pts])


def gear2(m, z, pa=20.0, backlash=0.15, clearance=0.25, n=14):
    """Evolvent duz disli 2B SDF'i. Dis simetrisi kullanilarak tek dis
    profiline olan mesafe hesaplanir (hizli ve kesin)."""
    pa_r = math.radians(pa)
    r = m * z / 2.0
    rb = r * math.cos(pa_r)
    ra = r + m
    rf = r - (1.0 + clearance) * m
    inv = lambda a: math.tan(a) - a
    half = (math.pi * m / 2.0 - backlash) / (2.0 * r)
    radii = np.linspace(max(rb, rf), ra, n)
    flank = np.array([half + inv(pa_r) - inv(math.acos(min(1.0, rb / rr))) for rr in radii])
    flank = np.maximum(flank, 0.0)
    pitch = 2 * math.pi / z
    pts = []
    for t in np.linspace(-pitch / 2, -flank[0], 4):
        pts.append((rf, t))
    if rf < radii[0]:
        pts.append((rf, -flank[0]))
    for rr, fa in zip(radii, flank):
        pts.append((rr, -fa))
    for t in np.linspace(-flank[-1], flank[-1], 3)[1:-1]:
        pts.append((ra, t))
    for rr, fa in reversed(list(zip(radii, flank))):
        pts.append((rr, fa))
    if rf < radii[0]:
        pts.append((rf, flank[0]))
    for t in np.linspace(flank[0], pitch / 2, 4):
        pts.append((rf, t))
    P = np.array([(rr * math.cos(a), rr * math.sin(a)) for rr, a in pts], F)
    A, B = P[:-1], P[1:]
    D = B - A
    L2 = np.maximum((D ** 2).sum(1), 1e-12)
    r_tab = np.concatenate([[0.0], radii]).astype(F)
    f_tab = np.concatenate([[flank[0]], flank]).astype(F)

    def f(x, y):
        out = np.empty(x.shape, F)
        step = 400_000
        for i in range(0, x.size, step):
            xx, yy = x[i:i + step], y[i:i + step]
            rr = np.hypot(xx, yy)
            a = np.arctan2(yy, xx)
            a = (a + pitch / 2) % pitch - pitch / 2
            lx, ly = rr * np.cos(a), rr * np.sin(a)
            qx = lx[:, None] - A[None, :, 0]
            qy = ly[:, None] - A[None, :, 1]
            t = np.clip((qx * D[None, :, 0] + qy * D[None, :, 1]) / L2[None], 0, 1)
            dist = np.sqrt(((qx - t * D[None, :, 0]) ** 2 + (qy - t * D[None, :, 1]) ** 2).min(1))
            fl = np.interp(rr, r_tab, f_tab)
            inside = (rr <= rf) | ((rr <= ra) & (np.abs(a) <= fl))
            out[i:i + step] = np.where(inside, -dist, dist)
        return out
    return f


def helical(f2, z0, z1, helix_deg, r_pitch):
    """2B dis profilini z boyunca saga-dogru helis olarak bukerek cikarir."""
    k = math.tan(math.radians(helix_deg)) / r_pitch

    def f(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        a = -k * z
        c, s = np.cos(a), np.sin(a)
        dxy = f2(c * x - s * y, s * x + c * y)
        dz = _slab(z, z0, z1)
        return np.hypot(np.maximum(dxy, 0), np.maximum(dz, 0)) + np.minimum(np.maximum(dxy, dz), 0)
    return SDF(f)


def worm(m, r_pitch, z0, z1, pa=20.0, backlash=0.15):
    """Tek agizli, saga helisli sonsuz vida (ekseni z)."""
    p_ax = math.pi * m
    ra = r_pitch + m
    rf = r_pitch - 1.25 * m
    tpa = math.tan(math.radians(pa))
    cpa = math.cos(math.radians(pa))

    def f(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        r = np.hypot(x, y)
        th = np.arctan2(y, x)
        u = z - p_ax * th / (2 * math.pi)
        u = (u + p_ax / 2) % p_ax - p_ax / 2
        half = p_ax / 4 - backlash / 2 - (r - r_pitch) * tpa
        d_thread = (np.abs(u) - half) * cpa
        d = np.maximum(r - ra, np.minimum(r - rf, d_thread))
        return np.maximum(d, _slab(z, z0, z1))
    return SDF(f)


# --------------------------------------------------------------------------
# Meshleme ve STL
# --------------------------------------------------------------------------
def mesh(sdf, bounds, h, chunk=3_000_000):
    (x0, y0, z0), (x1, y1, z1) = bounds
    pad = 2 * h
    x0, y0, z0 = x0 - pad, y0 - pad, z0 - pad
    x1, y1, z1 = x1 + pad, y1 + pad, z1 + pad
    xs = np.arange(x0, x1 + h, h, dtype=F)
    ys = np.arange(y0, y1 + h, h, dtype=F)
    zs = np.arange(z0, z1 + h, h, dtype=F)
    vol = np.empty((len(xs), len(ys), len(zs)), F)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    X, Y = X.ravel(), Y.ravel()
    per = max(1, chunk // X.size)
    for k in range(0, len(zs), per):
        zz = zs[k:k + per]
        pts = np.empty((X.size * len(zz), 3), F)
        pts[:, 0] = np.tile(X, len(zz))
        pts[:, 1] = np.tile(Y, len(zz))
        pts[:, 2] = np.repeat(zz, X.size)
        vol[:, :, k:k + len(zz)] = sdf(pts).reshape(len(zz), len(xs), len(ys)).transpose(1, 2, 0)
    # sinirlarda kapali yuzey garantisi
    vol[0, :, :] = vol[-1, :, :] = vol[:, 0, :] = vol[:, -1, :] = vol[:, :, 0] = vol[:, :, -1] = h
    v, faces, _, _ = measure.marching_cubes(vol, level=0.0, spacing=(h, h, h))
    v = (v + np.array([x0, y0, z0], F)).astype(F)
    v = project(sdf, v, h)
    tri = v[faces]
    vol_sign = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum()
    if vol_sign < 0:
        faces = faces[:, ::-1]
    return v.astype(F), faces


def project(sdf, v, h, iters=3, chunk=1_000_000):
    """Koseleri SDF gradyani boyunca gercek yuzeye yansitir. Kaba izgarada
    bile duz ve egri yuzeylerin olcusel dogrulugunu korur."""
    e = F(h * 0.05)
    out = v.copy()
    for i in range(0, len(v), chunk):
        p = out[i:i + chunk]
        for _ in range(iters):
            d = sdf(p)
            g = np.empty_like(p)
            for k in range(3):
                dp = np.zeros(3, F)
                dp[k] = e
                g[:, k] = (sdf(p + dp) - sdf(p - dp)) / (2 * e)
            gn = np.linalg.norm(g, axis=1)
            ok = gn > 1e-3
            step = np.clip(d, -0.6 * h, 0.6 * h)
            p[ok] -= (step[ok] / gn[ok] ** 2)[:, None] * g[ok]
        out[i:i + chunk] = p
    return out


def transform(verts, R=None, t=None):
    v = verts
    if R is not None:
        v = v @ np.asarray(R, F).T
    if t is not None:
        v = v + np.asarray(t, F)
    return v


def write_stl(path, verts, faces):
    tri = verts[faces]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.where(ln == 0, 1, ln)
    dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    data = np.zeros(len(faces), dt)
    data["n"] = n
    data["v"] = tri
    with open(path, "wb") as fh:
        fh.write(b"table_tennis_project".ljust(80, b" "))
        fh.write(np.uint32(len(faces)).tobytes())
        fh.write(data.tobytes())


def write_3mf(path, objects):
    """objects: [(isim, verts, faces, '#rrggbb')] -> renkli, sikistirilmis 3MF."""
    import zipfile
    mats = "".join('<base name="%s" displaycolor="%sFF"/>' % (n, c.upper()) for n, _, _, c in objects)
    objs, items = [], []
    for i, (n, v, f, c) in enumerate(objects):
        vs = "".join('<vertex x="%.3f" y="%.3f" z="%.3f"/>' % tuple(x) for x in v.tolist())
        ts = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(t) for t in f.tolist())
        objs.append('<object id="%d" name="%s" type="model" pid="1" pindex="%d"><mesh><vertices>%s'
                    '</vertices><triangles>%s</triangles></mesh></object>' % (i + 2, n, i, vs, ts))
        items.append('<item objectid="%d"/>' % (i + 2))
    model = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>'
             '<basematerials id="1">%s</basematerials>%s</resources><build>%s</build></model>'
             % (mats, "".join(objs), "".join(items)))
    ct = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/'
          'package/2006/content-types"><Default Extension="rels" ContentType="application/'
          'vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" '
          'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/'
            'package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
