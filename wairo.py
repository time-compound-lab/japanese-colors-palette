"""この本の色の計算を全部ここでする。

1. マンセル値 → sRGB：マンセル・リノテーション（RIT が公開している real.dat）を補間 → 光源 C の xyY
   → ブラッドフォード変換で D65 → sRGB。sRGB の外に出た色は、明るさと色相を保って鮮やかさだけを下げる。
2. sRGB → CMYK：Japan Color 2011 Coated の ICC プロファイル（相対的な色域変換・黒点の補正あり）。
3. 色覚の見え方：Machado・Oliveira・Fernandes（2009）の行列（強さ 1.0）を、線形の RGB に掛ける。
4. 色の差：CIEDE2000。明るさの比：WCAG 2.x のコントラスト比。
"""
import math
import os
import re
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL = next((p for p in (HERE / "munsell_real.dat", HERE.parent / "research/data/munsell_real.dat") if p.exists()), None)

HUES = ["R", "YR", "Y", "GY", "G", "BG", "B", "PB", "P", "RP"]


def hue_number(h):
    """'2.5YR' → 0〜100 の数（10RP＝0）"""
    m = re.fullmatch(r"([\d.]+)([A-Z]+)", h)
    return (HUES.index(m.group(2)) * 10 + float(m.group(1))) % 100


@lru_cache(None)
def _table():
    t = {}
    for line in REAL.read_text().splitlines()[1:]:
        p = line.split()
        if len(p) != 6:
            continue
        t[(hue_number(p[0]), float(p[1]), float(p[2]))] = (float(p[3]), float(p[4]))
    return t


XN_C, YN_C = 0.31006, 0.31616


def value_to_Y(v):
    """マンセルの明度 → 反射率（0〜1、酸化マグネシウム基準を完全拡散面に直したもの）"""
    y = 1.1914 * v - 0.22533 * v**2 + 0.23352 * v**3 - 0.020484 * v**4 + 0.00081939 * v**5
    return y / 100


def _node(h, v, c):
    t = _table()
    if c == 0:
        return XN_C, YN_C
    while (h, v, c) not in t:          # 表の外は、いちばん外の実測点から同じ向きへ延ばす
        inner = c - 2
        if inner <= 0:
            return XN_C, YN_C
        while (h, v, inner) not in t:
            inner -= 2
            if inner <= 0:
                return XN_C, YN_C
        x, y = t[(h, v, inner)]
        k = c / inner
        return XN_C + (x - XN_C) * k, YN_C + (y - YN_C) * k
    return t[(h, v, c)]


def _at_cv(h, v, c):
    """h は 2.5 きざみ、v は表にある明度。鮮やかさだけ補間"""
    c0 = 2 * math.floor(c / 2)
    f = (c - c0) / 2
    a, b = _node(h, v, c0), _node(h, v, c0 + 2)
    return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f


def _at_v(hn, v, c):
    h0 = 2.5 * math.floor(hn / 2.5) % 100
    f = (hn - 2.5 * math.floor(hn / 2.5)) / 2.5
    a = _at_cv(h0, v, c)
    if f == 0:
        return a
    b = _at_cv((h0 + 2.5) % 100, v, c)
    # 角度と半径で補間（色相の環に沿って動かす）
    def pol(p):
        return math.hypot(p[0] - XN_C, p[1] - YN_C), math.atan2(p[1] - YN_C, p[0] - XN_C)
    ra, ta = pol(a)
    rb, tb = pol(b)
    d = (tb - ta + math.pi) % (2 * math.pi) - math.pi
    r, t = ra + (rb - ra) * f, ta + d * f
    return XN_C + r * math.cos(t), YN_C + r * math.sin(t)


def parse_munsell(s):
    s = s.replace(" ", "")
    if s.startswith("N"):
        return None, float(s[1:]), 0.0
    m = re.fullmatch(r"([\d.]+[A-Z]+)([\d.]+)/([\d.]+)", s)
    return hue_number(m.group(1)), float(m.group(2)), float(m.group(3))


def munsell_to_xyY(s, chroma=None):
    hn, v, c = parse_munsell(s)
    if chroma is not None:
        c = chroma
    Y = value_to_Y(v)
    if hn is None or c == 0:
        return XN_C, YN_C, Y
    v0 = max(1.0, min(9.0, math.floor(v)))
    v1 = min(9.0, v0 + 1)
    a = _at_v(hn, v0, c)
    b = _at_v(hn, v1, c)
    f = 0 if v1 == v0 else max(0.0, min(1.0, (v - v0) / (v1 - v0)))
    return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, Y


def _mat(m, v):
    return [sum(r[i] * v[i] for i in range(3)) for r in m]


BRAD = ((0.8951, 0.2664, -0.1614), (-0.7502, 1.7135, 0.0367), (0.0389, -0.0685, 1.0296))
BRAD_I = ((0.9869929, -0.1470543, 0.1599627), (0.4323053, 0.5183603, 0.0492912), (-0.0085287, 0.0400428, 0.9684867))
WC, WD = (0.98074, 1.0, 1.18232), (0.95047, 1.0, 1.08883)
XYZ2RGB = ((3.2404542, -1.5371385, -0.4985314), (-0.9692660, 1.8760108, 0.0415560), (0.0556434, -0.2040259, 1.0572252))
RGB2XYZ = ((0.4124564, 0.3575761, 0.1804375), (0.2126729, 0.7151522, 0.0721750), (0.0193339, 0.1191920, 0.9503041))


def _linear_of(s, chroma=None):
    x, y, Y = munsell_to_xyY(s, chroma)
    X, Z = x / y * Y, (1 - x - y) / y * Y
    cs, cd, c = _mat(BRAD, WC), _mat(BRAD, WD), _mat(BRAD, (X, Y, Z))
    return _mat(XYZ2RGB, _mat(BRAD_I, [c[i] * cd[i] / cs[i] for i in range(3)]))


def _enc(u):
    u = min(1.0, max(0.0, u))
    return 12.92 * u if u <= 0.0031308 else 1.055 * u ** (1 / 2.4) - 0.055


def _dec(u):
    return u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4


def to_hex(lin):
    return "#" + "".join(f"{round(_enc(u) * 255):02X}" for u in lin)


def linear(hex_):
    return [_dec(int(hex_[i:i + 2], 16) / 255) for i in (1, 3, 5)]


def munsell_to_hex(s):
    """→（HEX, 鮮やかさを下げたか, 載せた鮮やかさ）"""
    _, _, c = parse_munsell(s)
    ok = lambda lin: all(-0.002 <= u <= 1.002 for u in lin)
    lin = _linear_of(s)
    if ok(lin):
        return to_hex(lin), False, c
    lo, hi = 0.0, c
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ok(_linear_of(s, mid)) else (lo, mid)
    return to_hex(_linear_of(s, lo)), True, lo


VISIONS = {
    "一般": None,
    "1型": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "2型": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "3型": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}


def see(hex_, vision):
    m = VISIONS[vision]
    return hex_ if m is None else to_hex(_mat(m, linear(hex_)))


def gray(hex_):
    y = lum(hex_)
    return to_hex((y, y, y))


def lum(hex_):
    r, g, b = linear(hex_)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    p, q = sorted((lum(a), lum(b)), reverse=True)
    return (p + 0.05) / (q + 0.05)


def lab(hex_):
    X = _mat(RGB2XYZ, linear(hex_))
    f = [(t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116) for t in (X[i] / WD[i] for i in range(3))]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def de2000(h1, h2):
    return de2000_lab(lab(h1), lab(h2))


def de2000_lab(p, q):
    (L1, a1, b1), (L2, a2, b2) = p, q
    C = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    G = 0.5 * (1 - math.sqrt(C**7 / (C**7 + 25**7)))
    a1, a2 = a1 * (1 + G), a2 * (1 + G)
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2)
    h = lambda a, b: math.degrees(math.atan2(b, a)) % 360 if (a or b) else 0
    H1, H2 = h(a1, b1), h(a2, b2)
    dL, dC = L2 - L1, C2 - C1
    dh = 0 if C1 * C2 == 0 else (H2 - H1 + 180) % 360 - 180
    dH = 2 * math.sqrt(C1 * C2) * math.sin(math.radians(dh / 2))
    Lm, Cm = (L1 + L2) / 2, (C1 + C2) / 2
    if C1 * C2 == 0:
        Hm = H1 + H2
    elif abs(H1 - H2) <= 180:
        Hm = (H1 + H2) / 2
    else:
        Hm = (H1 + H2 + 360) / 2 if H1 + H2 < 360 else (H1 + H2 - 360) / 2
    r = math.radians
    T = 1 - 0.17 * math.cos(r(Hm - 30)) + 0.24 * math.cos(r(2 * Hm)) + 0.32 * math.cos(r(3 * Hm + 6)) - 0.20 * math.cos(r(4 * Hm - 63))
    SL = 1 + 0.015 * (Lm - 50) ** 2 / math.sqrt(20 + (Lm - 50) ** 2)
    SC, SH = 1 + 0.045 * Cm, 1 + 0.015 * Cm * T
    RT = -2 * math.sqrt(Cm**7 / (Cm**7 + 25**7)) * math.sin(r(60 * math.exp(-(((Hm - 275) / 25) ** 2))))
    return math.sqrt((dL / SL) ** 2 + (dC / SC) ** 2 + (dH / SH) ** 2 + RT * (dC / SC) * (dH / SH))


def worst_de(a, b):
    """1型・2型・3型と一般のうち、いちばん見分けにくい見え方での色の差 →（差, 見え方）"""
    return min((de2000(see(a, v), see(b, v)), v) for v in VISIONS)


def worst_contrast(a, b):
    return min((contrast(see(a, v), see(b, v)), v) for v in VISIONS)


def floor1(x):
    """比を小数第一位まで書く。線（4.5・3）をまたいで繰り上がらないように、切り捨てる"""
    return f"{math.floor(x * 10 + 1e-9) / 10:.1f}"


def munsell_to_lab50(s):
    """マンセル値 → 光源 D50 の L*a*b*（印刷と Photoshop の Lab）。画面の範囲に収めないので、鮮やかさを下げない"""
    x, y, Y = munsell_to_xyY(s)
    w = (0.96422, 1.0, 0.82521)
    cs, cd, c = _mat(BRAD, WC), _mat(BRAD, w), _mat(BRAD, (x / y * Y, Y, (1 - x - y) / y * Y))
    v = _mat(BRAD_I, [c[i] * cd[i] / cs[i] for i in range(3)])
    f = [(t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116) for t in (v[i] / w[i] for i in range(3))]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def _icc():
    return os.environ.get("WAIRO_ICC", str(HERE.parent / "research/data/JapanColor2011Coated.icc"))


def cmyk_munsell(s):
    """マンセル値から、HEX を通さずに CMYK（%）へ。変換のしかたは cmyk() と同じ"""
    from PIL import Image, ImageCms
    L, a, b = munsell_to_lab50(s)
    t = ImageCms.buildTransform(ImageCms.createProfile("LAB"), _icc(), "LAB", "CMYK", renderingIntent=1, flags=0x2000)
    im = Image.new("LAB", (1, 1), (round(L * 2.55), round(a) + 128, round(b) + 128))
    return tuple(round(v / 255 * 100) for v in ImageCms.applyTransform(im, t).getpixel((0, 0)))


def print_gap(q, s):
    """CMYK（%）q で刷った色の見当と、マンセル値 s の色との差（CIEDE2000）"""
    from PIL import Image, ImageCms
    t = ImageCms.buildTransform(_icc(), ImageCms.createProfile("LAB"), "CMYK", "LAB", renderingIntent=1, flags=0x2000)
    L, a, b = ImageCms.applyTransform(Image.new("CMYK", (1, 1), tuple(round(v * 2.55) for v in q)), t).getpixel((0, 0))
    return de2000_lab((L / 2.55, a - 128, b - 128), munsell_to_lab50(s))


def cmyk(hex_, _cache={}):
    """Japan Color 2011 Coated での CMYK（%）。プロファイルは配れないので、場所を WAIRO_ICC で渡す"""
    if "t" not in _cache:
        from PIL import ImageCms
        _cache["t"] = ImageCms.buildTransform(ImageCms.createProfile("sRGB"), _icc(), "RGB", "CMYK",
                                              renderingIntent=1, flags=0x2000)
    from PIL import Image, ImageCms
    im = Image.new("RGB", (1, 1), tuple(int(hex_[i:i + 2], 16) for i in (1, 3, 5)))
    return tuple(round(v / 255 * 100) for v in ImageCms.applyTransform(im, _cache["t"]).getpixel((0, 0)))
