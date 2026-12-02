"""Top hizi ve falso -> iki tekerlek (ust/alt BLDC) hizina donusum.

Iki tekerlekli makinede falso, tekerlekler arasindaki hiz farkiyla olusur:
  * ust tekerlek daha hizli  -> topspin (ileri falso)
  * alt tekerlek daha hizli  -> backspin (kesme / geri falso)
  * esit hiz                 -> duz (falsosuz) top
Ortalama tekerlek hizi topun cikis hizini belirler.
"""


def clamp(value, low, high):
    if value < low:
        return low
    if value > high:
        return high
    return value


def wheel_speeds(speed, spin, max_spin_ratio=0.6):
    """Top hizi ve falsodan tekerlek gazlarini hesaplar.

    speed: 0..100   (topun cikis hizi, yuzde)
    spin:  -100..100 (negatif = backspin, pozitif = topspin, 0 = duz)
    max_spin_ratio: spin=100 iken tekerleklerin ortalamadan en fazla ne kadar
                    ayrilacagi (0.6 -> %60).

    Donus: (ust_gaz, alt_gaz), her biri 0.0..1.0
    """
    base = clamp(speed, 0, 100) / 100.0
    k = clamp(spin, -100, 100) / 100.0 * max_spin_ratio
    top = clamp(base * (1.0 + k), 0.0, 1.0)
    bottom = clamp(base * (1.0 - k), 0.0, 1.0)
    return top, bottom
