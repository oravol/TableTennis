"""Masa tenisi top makinesi - parametrik mekanik parcalar.

Koordinatlar (montajli, pan=0, tilt=0):
  X sag, Y ileri (atis yonu), Z yukari. Birim mm.
  Atis kafasi yerel cercevesi: orijin = tilt ekseni = top sikisma noktasi.

Tum olculer asagidaki sabitlerden turetilir; degistirip build.py'yi yeniden
calistirmak yeterlidir.
"""
import math

import numpy as np

from sdf import (F, box, circle2, cyl, d2, difference, extrude, gear2,
                 halfspace, helical, hexagon2, rect2, revolve, rot, slot2,
                 u2, union, worm, SDF)

# ------------------------------------------------------------------ sabitler
BALL_D = 40.0
NIP_GAP = 36.0            # tekerlekler arasi bosluk (top 4 mm sikisir)
WHEEL_D = 56.0            # lastik dahil tekerlek capi
WHEEL_W = 14.0
WHEEL_Z = (WHEEL_D + NIP_GAP) / 2   # tekerlek eksen yuksekligi (kafa cercevesi) = 46
HUB_D = 46.0
ADAPTER_HOLE = 5.2        # A2212 pervane adaptoru disli mili (M5) - olcup dogrula

# A2212 (XXD) - olcup dogrula
BLDC_D = 28.0
BLDC_MOUNT_X = 39.0       # motor arka yuzu (kafa cercevesi, +x)
BLDC_HOLES = [(8.0, 0.0), (-8.0, 0.0), (0.0, 9.5), (0.0, -9.5)]  # 16 mm / 19 mm
SLOT = 3.0                # tekerlek boslugu ayari icin +/- mm

# kafa yan plakalari
RP_X = (39.0, 45.0)       # sag (motor) plakasi
LP_X = (-30.0, -24.0)     # sol plaka
PLATE_Y = (-48.0, 36.0)
PLATE_Z = 62.0
BEAMS = [(-38.0, 52.0), (-38.0, -52.0)]

# tilt ekseni / catal
PIVOT_Z = 185.0
HEAD_X = -5.0             # kafa orijininin dunya X konumu
RA_X = (43.0, 53.0)       # sag kol
LA_X = (-53.0, -43.0)     # sol kol

# dişliler
PAN_M, PAN_Z1, PAN_Z2 = 1.5, 15, 75          # 5:1
PAN_CD = PAN_M * (PAN_Z1 + PAN_Z2) / 2       # 67.5
TILT_M, TILT_ZW = 1.5, 40                    # 40:1 sonsuz vida
WORM_RP = 7.5
TILT_CD = TILT_M * TILT_ZW / 2 + WORM_RP     # 37.5
LEAD_DEG = math.degrees(math.atan(TILT_M / (2 * WORM_RP)))
WW_X = (62.0, 72.0)                          # sonsuz vida carki (dunya X)
WORM_X = (WW_X[0] + WW_X[1]) / 2
WORM_AXIS_Z = PIVOT_Z - TILT_CD
TILT_MOTOR_FACE_Y = -34.0

# govde
BASE = 170.0
BASE_TOP = 60.0
BASE_T = 6.0
TT_Z0 = 61.0
TT_GEAR_T = 10.0
TT_HUB_TOP = 91.0

# baglanti elemanlari
M3, M3_TAP, M3_HEAD = 3.4, 2.8, 6.5
M8, M8_NUT_AF = 8.4, 13.2
B608_D, B608_W = 22.15, 7.0
NEMA_HOLE, NEMA_PITCH, NEMA_BOSS = 3.4, 31.0, 23.0
PVC_OD = 50.0

I3 = np.eye(3, dtype=F)


def Rx(deg):
    return rot("x", deg)


def cols(a, b, c):
    return np.array([a, b, c], F).T


# kafa cercevesindeki tekerlek / boru gibi elemanlar icin yonelimler
R_X_AXIS = cols((0, 1, 0), (0, 0, 1), (1, 0, 0))   # yerel z -> +x


# ------------------------------------------------------------------ yardimci
def counterbored_hole(c2, z_from, z_to, face_z, axis, d=M3, head=M3_HEAD, depth=3.0, inward=1):
    """Eksenel delik + bir yuzde havsa. inward=+1: havsa face_z'den artan yone."""
    hole = extrude(circle2(d / 2, c2), z_from - 1, z_to + 1, axis)
    if inward > 0:
        cb = extrude(circle2(head / 2, c2), face_z - 0.01, face_z + depth, axis)
    else:
        cb = extrude(circle2(head / 2, c2), face_z - depth, face_z + 0.01, axis)
    return hole | cb


def slot_x(c, r, dz, x0, x1):
    """x ekseni boyunca, z yonunde uzatilmis delik (y,z duzleminde kapsul)."""
    y, z = c
    return extrude(slot2((y, z - dz), (y, z + dz), r), x0, x1, "x")


def slot_y(c, r, dz, y0, y1):
    x, z = c
    # extrude ekseni y icin 2B koordinatlar (z, x)
    return extrude(slot2((z - dz, x), (z + dz, x), r), y0, y1, "y")


# ================================================================== GOVDE
def base_plate():
    plate = extrude(rect2(BASE, BASE, r=12), BASE_TOP - BASE_T, BASE_TOP)
    legs = union(*[extrude(rect2(18, 18, (sx * 74, sy * 74), r=4), 0, BASE_TOP - BASE_T + 0.5)
                   for sx in (-1, 1) for sy in (-1, 1)])
    # Raspberry Pi 4 askilari (alt yuz)
    pi_pts = [(sx * 29, y) for sx in (-1, 1) for y in (15.0, 64.0)]
    standoffs = union(*[cyl(3.2, BASE_TOP - BASE_T - 8, BASE_TOP - BASE_T + 0.5, p) for p in pi_pts])
    body = plate | legs | standoffs
    pm = (0.0, -PAN_CD)
    cuts = [
        cyl(M8 / 2, 0, 100),                                       # pan pivot civatasi
        cyl(NEMA_BOSS / 2, 0, 100, pm),                            # pan motor flansi
        cyl(10, 0, 100, (60, 50)),                                 # kablo gecisi
    ]
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (pm[0] + sx * NEMA_PITCH / 2, pm[1] + sy * NEMA_PITCH / 2)
            cuts.append(cyl(M3 / 2, 0, 100, c))
            cuts.append(cyl(M3_HEAD / 2, BASE_TOP - 3.5, 100, c))  # havsa (disli altinda)
    for p in pi_pts:
        cuts.append(cyl(1.25, BASE_TOP - BASE_T - 9, BASE_TOP - 1, p))
    # ayaklarda masa/plakaya baglanti delikleri
    for sx in (-1, 1):
        for sy in (-1, 1):
            cuts.append(cyl(2.25, -1, 100, (sx * 74, sy * 74)))
    return difference(body, *cuts)


def pan_pinion():
    g = extrude(gear2(PAN_M, PAN_Z1), 0, 10)
    collar = cyl(8, 9.9, 16)
    shaft = extrude(d2(circle2(2.6), rect2(10, 10, (2.0 + 5, 0))), -1, 17)   # D mil 5 mm
    screw = cyl(M3_TAP / 2, 0, 20, (0, 13), "x")
    return difference(g | collar, shaft, screw & halfspace((-1, 0, 0), 0) )


def turntable():
    g = extrude(gear2(PAN_M, PAN_Z2), 0, TT_GEAR_T)
    hub = cyl(16, TT_GEAR_T - 0.1, TT_HUB_TOP - TT_Z0)
    cuts = [cyl(B608_D / 2, -1, B608_W),                                    # alt rulman
            cyl(B608_D / 2, TT_HUB_TOP - TT_Z0 - B608_W, 100),             # ust rulman
            cyl(6.5, -1, 100)]                                              # ara bosluk
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (sx * 35.5, sy * 10.0)
            cuts.append(cyl(M3 / 2, -1, 100, c))
            cuts.append(extrude(hexagon2(5.7, c), -1, 2.6))                 # M3 somun yuvasi
    # hafifletme pencereleri (kollarin arasinda)
    for sy in (-1, 1):
        cuts.append(extrude(rect2(40, 14, (0, sy * 32), r=5), -1, 100))
    return difference(g | hub, *cuts)


def bearing_spacer(length):
    return difference(cyl(5.6, 0, length), cyl(M8 / 2, -1, length + 1))


# ================================================================== CATAL
def _arm_profile():
    """Kol plakasinin (y, z) profili (dunya)."""
    return u2(rect2(36, 50, (0, 96)),
              slot2((0, 110), (0, PIVOT_Z), 16),
              rect2(20, 52, (-24, 146), r=3))


def arm(side):
    s = 1 if side == "right" else -1
    xa = RA_X if s > 0 else LA_X
    outer = xa[1] if s > 0 else xa[0]
    inner = xa[0] if s > 0 else xa[1]
    plate = extrude(_arm_profile(), xa[0], xa[1], "x")
    foot_x = (28.0, 43.0) if s > 0 else (-43.0, -28.0)
    foot = box((15, 36, 6), (s * 35.5, 0, 74))
    gus = (box((10, 8, 18), (s * 38, 0, 86))
           & SDF(lambda p, s=s: (p[:, 2] - 77) - 1.8 * (s * p[:, 0] - 33)))
    body = plate | foot | gus
    seat_from = outer - s * B608_W
    cuts = [
        extrude(circle2(B608_D / 2, (0, PIVOT_Z)), min(seat_from, outer) - (0.01 if s > 0 else 1),
                max(seat_from, outer) + (1 if s > 0 else 0.01), "x"),
        extrude(circle2(8.0, (0, PIVOT_Z)), min(inner, outer) - 1, max(inner, outer) + 1, "x"),
    ]
    for sy in (-1, 1):
        c = (s * 35.5, sy * 10.0)
        cuts.append(cyl(M3 / 2, 60, 90, c))
        cuts.append(cyl(M3_HEAD / 2, 74, 90, c))
    if s > 0:   # tilt motor braketi baglanti delikleri (M3 vida dislisi)
        for z in (128.0, 164.0):
            cuts.append(extrude(circle2(M3_TAP / 2, (-26, z)), outer - 9, outer + 1, "x"))
    return difference(body, *cuts)


def tilt_bracket():
    x0 = RA_X[1]
    y_face = TILT_MOTOR_FACE_Y
    flange = box((5, 16, 52), (x0 + 2.5, -26, 146))
    plate = box((36, 6, 45), (x0 + 18, y_face + 3, 146.5))
    shelf = box((36, 16, 6), (x0 + 18, -26, 127))
    body = flange | plate | shelf
    mc = (WORM_X, WORM_AXIS_Z)
    cuts = [slot_y(mc, NEMA_BOSS / 2, 1.5, y_face - 1, y_face + 7)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            cuts.append(slot_y((mc[0] + sx * NEMA_PITCH / 2, mc[1] + sz * NEMA_PITCH / 2),
                               NEMA_HOLE / 2, 1.5, y_face - 1, y_face + 7))
    for z in (128.0, 164.0):
        cuts.append(extrude(circle2(M3 / 2, (-26, z)), x0 - 1, x0 + 6, "x"))
    return difference(body, *cuts)


def worm_wheel():
    """Model cercevesi: eksen z, dis yuzu z=0 (dis taraf), gobek +z (kola dogru)."""
    teeth = helical(gear2(TILT_M, TILT_ZW), 0, WW_X[1] - WW_X[0], LEAD_DEG, TILT_M * TILT_ZW / 2)
    hub = cyl(8, 9.9, 18) | cyl(5.8, 17.9, 19)
    cuts = [cyl(M8 / 2, -1, 30),
            extrude(hexagon2(M8_NUT_AF), -1, 6.5)]
    # hafifletme delikleri
    for k in range(6):
        a = 2 * math.pi * k / 6
        cuts.append(cyl(5.5, -1, 30, (18 * math.cos(a), 18 * math.sin(a))))
    return difference(teeth | hub, *cuts)


def worm_screw():
    """Model cercevesi: eksen z. z 0..13 gobek (motor tarafi), 13..39 vida."""
    w = worm(TILT_M, WORM_RP, 13, 39)
    hub = cyl(7, 0, 13.1)
    shaft = extrude(d2(circle2(2.6), rect2(10, 10, (2.0 + 5, 0))), -1, 18)
    screw = extrude(circle2(M3_TAP / 2, (0, 6.5)), 0, 10, "x")
    return difference(w | hub, shaft, screw)


# ================================================================== ATIS KAFASI
def _plate_outline():
    return rect2(PLATE_Y[1] - PLATE_Y[0], 2 * PLATE_Z, ((PLATE_Y[0] + PLATE_Y[1]) / 2, 0), r=12)


def head_plate_right():
    x0, x1 = RP_X
    plate = extrude(_plate_outline(), x0, x1, "x")
    boss = extrude(circle2(12), 32.0, x0 + 0.1, "x")
    cuts = [extrude(circle2(M8 / 2), 20, 60, "x"),
            extrude(hexagon2(M8_NUT_AF), 31, 37.5, "x")]           # civata basi yuvasi
    for sz in (-1, 1):
        mz = sz * WHEEL_Z
        cuts.append(slot_x((0, mz), 6.0, SLOT, x0 - 1, x1 + 1))     # mil arkasi bosluk
        for hy, hz in BLDC_HOLES:
            cuts.append(slot_x((hy, mz + hz), M3 / 2, SLOT, x0 - 1, x1 + 1))
            cuts.append(slot_x((hy, mz + hz), M3_HEAD / 2, SLOT, x1 - 3, x1 + 1))
    for y, z in BEAMS + [(-41.0, 1.5)]:
        cuts.append(extrude(circle2(M3 / 2, (y, z)), x0 - 1, x1 + 1, "x"))
        cuts.append(extrude(circle2(M3_HEAD / 2, (y, z)), x1 - 3, x1 + 1, "x"))
    return difference(plate | boss, *cuts)


def head_plate_left():
    x0, x1 = LP_X
    plate = extrude(_plate_outline(), x0, x1, "x")
    boss = extrude(circle2(12), -37.0, x0 + 0.1, "x")
    cuts = [extrude(circle2(M8 / 2), -60, 0, "x"),
            extrude(hexagon2(M8_NUT_AF), -38, -30.5, "x"),
            extrude(circle2(3.0, (-29.0, 1.5)), x0 - 1, x1 + 1, "x")]   # IR verici/alici
    for y, z in BEAMS + [(-42.0, 13.5), (-42.0, -10.5)]:
        cuts.append(extrude(circle2(M3 / 2, (y, z)), x0 - 1, x1 + 1, "x"))
        cuts.append(extrude(circle2(M3_HEAD / 2, (y, z)), x0 - 1, x0 + 3, "x"))
    return difference(plate | boss, *cuts)


def head_beam():
    L = RP_X[0] - LP_X[1]
    b = box((L, 12, 12), (L / 2, 0, 0))
    return difference(b, extrude(circle2(M3_TAP / 2), -1, 12, "x"),
                      extrude(circle2(M3_TAP / 2), L - 12, L + 1, "x"))


def wheel_hub():
    core = cyl(HUB_D / 2, 0, WHEEL_W)
    fl = cyl(HUB_D / 2 + 1.5, 0, 1.5) | cyl(HUB_D / 2 + 1.5, WHEEL_W - 1.5, WHEEL_W)
    cuts = [cyl(ADAPTER_HOLE / 2, -1, 20),
            cyl(7.0, WHEEL_W - 3, WHEEL_W + 1)]          # adaptor flansi icin yuva (motor tarafi)
    for k in range(5):
        a = 2 * math.pi * k / 5
        cuts.append(cyl(5.0, 3.0, WHEEL_W - 3.0, (14 * math.cos(a), 14 * math.sin(a))))
    return difference(core | fl, *cuts)


def tyre():
    w = WHEEL_W - 3.0
    return difference(cyl(WHEEL_D / 2, 0, w), cyl(HUB_D / 2 - 0.3, -1, w + 1))


# --------- top kilavuzu (yercekimi besleme) ---------------------------------
G_FRONT_Y = -22.0
G_Z = 1.5                      # top merkezi yuksekligi (kilavuz tabani ile nip ayni hizada)
G_R_IN, G_R_OUT = 21.5, 24.0
G_BEND_R = 50.0
G_ANGLE = 55.0                 # besleme borusunun kafaya gore acisi
G_STRAIGHT_Y = -50.0
S_R_IN, S_R_OUT, S_LEN = PVC_OD / 2 + 0.4, PVC_OD / 2 + 3.5, 30.0


def _guide_path():
    C = np.array([G_STRAIGHT_Y, G_Z + G_BEND_R], F)
    a1 = math.radians(-90 - G_ANGLE)
    E = C + G_BEND_R * np.array([math.cos(a1), math.sin(a1)], F)
    d = np.array([-math.cos(math.radians(G_ANGLE)), math.sin(math.radians(G_ANGLE))], F)
    return C, E, d


def _dist_path(y, z, s_max_seg2, include_line=True, seg2_from=0.0):
    C, E, d = _guide_path()
    out = np.full(y.shape, 1e6, F)
    if include_line:
        t = np.clip(y, G_STRAIGHT_Y, G_FRONT_Y + 10)
        out = np.minimum(out, np.hypot(y - t, z - G_Z))
        # yay
        vy, vz = y - C[0], z - C[1]
        ang = np.degrees(np.arctan2(vz, vy))
        on_arc = (ang <= -90) & (ang >= -90 - G_ANGLE)
        darc = np.abs(np.hypot(vy, vz) - G_BEND_R)
        out = np.where(on_arc, np.minimum(out, darc), out)
    py, pz = y - E[0], z - E[1]
    t = np.clip(py * d[0] + pz * d[1], seg2_from, s_max_seg2)
    out = np.minimum(out, np.hypot(py - t * d[0], pz - t * d[1]))
    return out


def ball_guide():
    C, E, d = _guide_path()

    def rho(p, **kw):
        return np.hypot(p[:, 0], _dist_path(p[:, 1], p[:, 2], **kw))

    outer_main = SDF(lambda p: rho(p, s_max_seg2=10.0) - G_R_OUT)
    outer_sock = SDF(lambda p: rho(p, s_max_seg2=10 + S_LEN, include_line=False, seg2_from=10.0) - S_R_OUT)
    bore = SDF(lambda p: rho(p, s_max_seg2=200.0) - G_R_IN)
    sock = SDF(lambda p: rho(p, s_max_seg2=200.0, include_line=False, seg2_from=10.0) - S_R_IN)
    end_cut = SDF(lambda p: -((p[:, 1] - E[0]) * d[0] + (p[:, 2] - E[1]) * d[1] - (10 + S_LEN)))
    front_cut = halfspace((0, -1, 0), -G_FRONT_Y)

    bosses = union(*[extrude(circle2(4.0, (-42.0, G_Z + sz)), LP_X[1], -18.5, "x") for sz in (12, -12)])
    ear = box((RP_X[0] - 19.0, 10, 12), ((RP_X[0] + 19.0) / 2, -41.0, G_Z))
    body = outer_main | outer_sock | bosses | ear
    cuts = [bore, sock, front_cut,
            box((60, 20, 40), (0, -36.0, G_Z + 13 + 20)),                       # ust pencere
            extrude(circle2(2.6, (-29.0, G_Z)), -40, 40, "x")]                   # IR bariyer
    for sz in (12, -12):
        cuts.append(extrude(circle2(M3_TAP / 2, (-42.0, G_Z + sz)), LP_X[1] - 1, LP_X[1] + 7, "x"))
    cuts.append(extrude(circle2(M3_TAP / 2, (-41.0, G_Z)), RP_X[0] - 12, RP_X[0] + 1, "x"))
    g = difference(body, *cuts)
    return SDF(lambda p: np.maximum(g(p), -end_cut(p)))


def ball_guide_half(side):
    g = ball_guide()
    hs = halfspace((1, 0, 0), 0) if side == "left" else halfspace((-1, 0, 0), 0)
    return g & hs


def hopper():
    prof = u2(rect2(S_R_OUT - S_R_IN, S_LEN, ((S_R_IN + S_R_OUT) / 2, S_LEN / 2)),
              rect2(S_R_OUT - 22.5, 3, ((22.5 + S_R_OUT) / 2, S_LEN + 1.5)),
              slot2((24.0, S_LEN + 2.0), (72.0, 100.0), 1.4),
              slot2((72.0, 100.0), (76.0, 100.0), 1.4))
    return revolve(prof)


# ================================================================== on izleme parcalari (basilmaz)
def nema17(length=40):
    return box((42, 42, length), (0, 0, -length / 2)) | cyl(11, 0, 2) | cyl(2.5, 0, 24)


def a2212():
    return cyl(BLDC_D / 2, 0, 27) | cyl(1.6, -3, 45)


def pvc_pipe(L):
    return difference(cyl(PVC_OD / 2, 0, L), cyl(PVC_OD / 2 - 2, -1, L + 1))


def rpi_board():
    return box((85, 56, 1.6), (0, 0, 0)) | box((20, 50, 14), (30, 0, -8))


# ================================================================== yerlesim
def head_pose(R_local, t_local, tilt):
    Rt = Rx(tilt)
    return Rt @ np.asarray(R_local, F), Rt @ np.asarray(t_local, F) + np.array([HEAD_X, 0, PIVOT_Z], F)


def fixed(R=I3, t=(0, 0, 0)):
    R = np.asarray(R, F)
    t = np.asarray(t, F)
    return lambda tilt: (R, t)


def on_head(R=I3, t=(0, 0, 0)):
    return lambda tilt: head_pose(R, t, tilt)


R_WW = cols((0, 1, 0), (0, 0, -1), (-1, 0, 0))     # yerel z -> -x
R_WORM = cols((1, 0, 0), (0, 0, -1), (0, 1, 0))    # yerel z -> +y
PIPE_LEN = 100.0
_C, _E, _d = _guide_path()
_dir = np.array([0, _d[0], _d[1]], F)
R_PIPE = cols((1, 0, 0), (0, _d[1], -_d[0]), (0, _d[0], _d[1]))
_E3 = np.array([0, _E[0], _E[1]], F)

# Ry(+90): +x -> -z  |  Ry(-90): +x -> +z  |  Rx(180): ters cevir
PR_DOWN = rot("y", 90)
PR_UP = rot("y", -90)
FLIP = rot("x", 180)


def P(name, fn, bounds, h, pose, qty=1, printed=True, print_R=I3, color="#9fb7d9",
      material="PETG", note=""):
    return dict(name=name, fn=fn, bounds=bounds, h=h, pose=pose, qty=qty, printed=printed,
                print_R=np.asarray(print_R, F), color=color, material=material, note=note)


def build_parts():
    parts = [
        # ---------------- govde modulu
        P("base_plate", base_plate, ((-86, -86, 0), (86, 86, 60.5)), 0.8, fixed(), print_R=FLIP,
          color="#7f8c9a", note="Ust yuz tablaya gelecek sekilde ters basilir"),
        P("pan_pinion", pan_pinion, ((-14, -14, -1), (14, 14, 16.5)), 0.25,
          fixed(t=(0, -PAN_CD, TT_Z0)), color="#e0a458", material="PETG/PLA+"),
        P("turntable", turntable, ((-59, -59, -0.5), (59, 59, 30.5)), 0.4,
          fixed(t=(0, 0, TT_Z0)), color="#e0a458", material="PETG/PLA+"),
        P("bearing_spacer_16", lambda: bearing_spacer(16.0), ((-6, -6, 0), (6, 6, 16)), 0.25,
          fixed(t=(0, 0, TT_Z0 + B608_W)), color="#cccccc", note="Pan rulmanlari ic bilezik araligi"),
        # ---------------- catal (yoke) modulu
        P("arm_right", lambda: arm("right"), ((27, -36, 70), (54, 20, 202)), 0.5, fixed(),
          print_R=PR_DOWN, color="#6fae8f"),
        P("arm_left", lambda: arm("left"), ((-54, -36, 70), (-27, 20, 202)), 0.5, fixed(),
          print_R=PR_UP, color="#6fae8f"),
        P("tilt_motor_bracket", tilt_bracket, ((52, -35, 119), (90, -17, 173)), 0.4, fixed(),
          print_R=PR_UP, color="#6fae8f"),
        P("worm_wheel_40T", worm_wheel, ((-33, -33, -0.5), (33, 33, 19.5)), 0.3,
          lambda tilt: (Rx(tilt) @ R_WW, np.array([WW_X[1], 0, PIVOT_Z], F)), color="#e0a458",
          material="PETG/PLA+"),
        P("worm_screw", worm_screw, ((-10, -10, -0.5), (10, 10, 39.5)), 0.25,
          fixed(R_WORM, (WORM_X, -27.0, WORM_AXIS_Z)), color="#e0a458", material="PETG/PLA+"),
        P("axle_spacer_6", lambda: bearing_spacer(6.0), ((-6, -6, 0), (6, 6, 6)), 0.25,
          on_head(R_X_AXIS, (RP_X[1], 0, 0)), color="#cccccc"),
        P("axle_spacer_4", lambda: bearing_spacer(4.0), ((-6, -6, 0), (6, 6, 4)), 0.25,
          on_head(R_X_AXIS, (LA_X[1] - 3.0 - HEAD_X, 0, 0)), color="#cccccc"),
        # ---------------- atis kafasi modulu
        P("head_plate_right", head_plate_right, ((31, -49, -63), (46, 37, 63)), 0.5, on_head(),
          print_R=PR_DOWN, color="#d98f8f", note="BLDC delikleri dikey kanalli: tekerlek boslugu +/-3 mm"),
        P("head_plate_left", head_plate_left, ((-38, -49, -63), (-23, 37, 63)), 0.5, on_head(),
          print_R=PR_DOWN, color="#d98f8f"),
        P("head_beam", head_beam, ((-0.5, -6.5, -6.5), (63.5, 6.5, 6.5)), 0.4,
          on_head(I3, (LP_X[1], BEAMS[0][0], BEAMS[0][1])), qty=2, print_R=I3, color="#d98f8f"),
        P("wheel_hub", wheel_hub, ((-25, -25, -0.5), (25, 25, 14.5)), 0.4,
          on_head(R_X_AXIS, (-WHEEL_W / 2, 0, WHEEL_Z)), qty=2, color="#444444",
          note="%100 doluluk, dengeli bas; yuksek devirde doner"),
        P("tyre_TPU", tyre, ((-29, -29, -0.5), (29, 29, 11.5)), 0.4,
          on_head(R_X_AXIS, (-(WHEEL_W - 3) / 2, 0, WHEEL_Z)), qty=2, color="#222222",
          material="TPU 95A"),
        P("ball_guide_left", lambda: ball_guide_half("left"), ((-30, -140, -25), (0.5, -21, 76)), 0.5,
          on_head(), print_R=PR_DOWN, color="#c9b6e4", note="Iki yarim yapistirilir (CA/epoksi)"),
        P("ball_guide_right", lambda: ball_guide_half("right"), ((-0.5, -140, -25), (40, -21, 76)), 0.5,
          on_head(), print_R=PR_UP, color="#c9b6e4"),
        P("hopper", hopper, ((-78, -78, -0.5), (78, 78, 102)), 0.8,
          on_head(R_PIPE, _E3 + _dir * (10 + PIPE_LEN - S_LEN)), color="#c9b6e4", material="PLA/PETG"),
        # ---------------- satin alinan parcalar (yalnizca gorsel)
        P("NEMA17_pan", lambda: nema17(40), ((-22, -22, -41), (22, 22, 25)), 1.0,
          fixed(I3, (0, -PAN_CD, BASE_TOP - BASE_T)), printed=False, color="#3a3a3a"),
        P("NEMA17_tilt", lambda: nema17(40), ((-22, -22, -41), (22, 22, 25)), 1.0,
          fixed(cols((1, 0, 0), (0, 0, -1), (0, 1, 0)), (WORM_X, TILT_MOTOR_FACE_Y, WORM_AXIS_Z)),
          printed=False, color="#3a3a3a"),
        P("A2212_top", a2212, ((-15, -15, -4), (15, 15, 46)), 0.8,
          on_head(cols((0, 1, 0), (0, 0, -1), (-1, 0, 0)), (BLDC_MOUNT_X, 0, WHEEL_Z)),
          printed=False, color="#b03a2e"),
        P("A2212_bottom", a2212, ((-15, -15, -4), (15, 15, 46)), 0.8,
          on_head(cols((0, 1, 0), (0, 0, -1), (-1, 0, 0)), (BLDC_MOUNT_X, 0, -WHEEL_Z)),
          printed=False, color="#b03a2e"),
        P("PVC_50_pipe", lambda: pvc_pipe(PIPE_LEN), ((-26, -26, 0), (26, 26, PIPE_LEN)), 1.0,
          on_head(R_PIPE, _E3 + _dir * 10.0), printed=False, color="#dddddd"),
        P("RaspberryPi4", rpi_board, ((-43, -29, -16), (43, 29, 1)), 1.0,
          fixed(I3, (0, 39.5, BASE_TOP - BASE_T - 8 - 0.8)), printed=False, color="#2e8b57"),
    ]
    return parts


def extra_instances(parts):
    """Ayni parcanin ikinci kopyalari icin montaj pozlari."""
    by = {p["name"]: p for p in parts}
    out = []
    out.append(("head_beam", on_head(I3, (LP_X[1], BEAMS[1][0], BEAMS[1][1]))))
    out.append(("wheel_hub", on_head(R_X_AXIS, (-WHEEL_W / 2, 0, -WHEEL_Z))))
    out.append(("tyre_TPU", on_head(R_X_AXIS, (-(WHEEL_W - 3) / 2, 0, -WHEEL_Z))))
    return [(by[n], pose) for n, pose in out]
