"""Graficos 2D del video 04 (choque a 0.1 s) en paleta D: g01-g18 y la superposicion c01.
Pillow + ffmpeg, sin GPU. Duraciones: render/escenas/fichas/video04_choque.json (solo lectura).
Descripcion de cada grafico: videos/04_choque_auto/graficos_2d.md.

Uso:
  python graficos_2d_video04.py                  -> todos (g01..g18 y c01) en videos/04_choque_auto/graficos/
  python graficos_2d_video04.py g05 g12 c01      -> solo esos
  python graficos_2d_video04.py --png g05 2.5 X  -> un cuadro suelto en X.png
  python graficos_2d_video04.py --hoja SALIDA    -> hoja_2d.jpg (cuadro al 70 % de cada grafico)
"""
import json
import math
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

RAIZ = Path(__file__).resolve().parents[2]
VIDEO = RAIZ / "videos" / "04_choque_auto"
FICHA = RAIZ / "render" / "escenas" / "fichas" / "video04_choque.json"
FT = str(RAIZ / "identidad" / "fuentes" / "Merriweather.ttf")
FS = str(RAIZ / "identidad" / "fuentes" / "Roboto.ttf")
W, H, FPS, S = 1920, 1080, 24, 2
FONDO = (11, 14, 19)
CENTRO = (15, 22, 36)
HIELO, NAR = (159, 216, 255), (255, 122, 26)
BLANCO, GRIS = (242, 242, 242), (107, 115, 128)
GRIS_OSC = (44, 50, 60)

TOMAS = {"g01": ("g01_parpadeo", "t03"), "g02": ("g02_cuatro_pisos", "t11"), "g03": ("g03_fuerza_tiempo", "t14"),
         "g04": ("g04_huevo", "t15"), "g05": ("g05_cuarenta_autos", "t18b"), "g06": ("g06_umbral_bici", "t23b"),
         "g07": ("g07_parpadeo_x7", "t26"), "g08": ("g08_medio_parpadeo", "t36"), "g09": ("g09_carrera", "t38b"),
         "g10": ("g10_antebrazo_brazo", "t45"), "g11": ("g11_mercedes_1959", "t50"), "g12": ("g12_cinco_pisos", "t52b"),
         "g13": ("g13_62cm_brazo", "t55b"), "g14": ("g14_7cm_palma", "t56b"), "g15": ("g15_pecho_doble", "t59"),
         "g16": ("g16_notas_iihs", "t60"), "g17": ("g17_ocho_de_diez", "t65"), "g18": ("g18_riesgo_mitad", "t66")}
DUR = {}  # se llena desde la ficha (duracion de cada grafico)


@lru_cache(maxsize=None)
def fu(r, t, p):
    f = ImageFont.truetype(r, int(t))
    f.set_variation_by_name(p)
    return f


def tramo(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def sal(x):
    return 1 - (1 - x) ** 3


def suave(x):
    return x * x * (3 - 2 * x)


def ent(t, a, d=0.3):
    """Entrada en 0.3 s."""
    return sal(tramo(t, a, a + d))


def lerp(a, b, k):
    return a + (b - a) * k


def mez(c, k, base=FONDO):
    k = max(0.0, min(1.0, k))
    return tuple(int(f + (a - f) * k) for f, a in zip(base, c))


def esc(c, k):
    k = max(0.0, min(1.0, k))
    return tuple(int(v * k) for v in c)


@lru_cache(maxsize=1)
def fondo_base():
    g = Image.radial_gradient("L").resize((W, H), Image.BICUBIC)  # 0 centro, 255 borde
    return Image.composite(Image.new("RGB", (W, H), FONDO), Image.new("RGB", (W, H), CENTRO), g).resize(
        (W * S, H * S), Image.BICUBIC)


class Lienzo:
    """Dibuja a 2x y con una capa de resplandor a 1x; todo en coordenadas de 1920x1080."""

    def __init__(self):
        self.img = fondo_base().copy()
        self.d = ImageDraw.Draw(self.img)
        self.gl = Image.new("RGB", (W, H), (0, 0, 0))
        self.g = ImageDraw.Draw(self.gl)

    def linea(self, pts, col, w=6, glow=0.0, k=1.0):
        if k <= 0 or len(pts) < 2:
            return
        if k < 1:
            tot = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
            lim, acc, out = tot * k, 0.0, [pts[0]]
            for a, b in zip(pts, pts[1:]):
                L = math.dist(a, b)
                if acc + L >= lim:
                    u = (lim - acc) / L if L else 0
                    out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
                    break
                out.append(b)
                acc += L
            pts = out
        q = [(x * S, y * S) for x, y in pts]
        self.d.line(q, fill=col, width=int(w * S), joint="curve")
        r = w * S / 2
        for x, y in (q[0], q[-1]):
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=col)
        if glow:
            self.g.line(pts, fill=esc(col, glow * 0.35), width=int(w * 2.2), joint="curve")

    def punteada(self, a, b, col, w=3, paso=18):
        L = math.dist(a, b)
        n = int(L // paso)
        for i in range(0, n, 2):
            p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
            q = (a[0] + (b[0] - a[0]) * (i + 1) / n, a[1] + (b[1] - a[1]) * (i + 1) / n)
            self.linea([p, q], col, w)

    def elipse(self, cx, cy, rx, ry, fill=None, out=None, w=4, glow=0.0):
        self.d.ellipse(((cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S), fill=fill, outline=out,
                       width=int(w * S))
        if glow and (out or fill):
            self.g.ellipse((cx - rx * 1.4, cy - ry * 1.4, cx + rx * 1.4, cy + ry * 1.4), fill=esc(out or fill, glow * 0.3))

    def caja(self, x0, y0, x1, y1, fill=None, out=None, w=4, r=0, glow=0.0):
        if x1 <= x0 or y1 <= y0:
            return
        self.d.rounded_rectangle((x0 * S, y0 * S, x1 * S, y1 * S), radius=min(r, (x1 - x0) / 2, (y1 - y0) / 2) * S,
                                 fill=fill, outline=out, width=int(w * S))
        if glow:
            self.g.rounded_rectangle((x0, y0, x1, y1), radius=min(r, (x1 - x0) / 2, (y1 - y0) / 2),
                                     fill=None,
                                     outline=esc(out or fill, glow * 0.3), width=int(w * 1.5))

    def poli(self, pts, fill=None, out=None, w=4, glow=0.0):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=fill)
        if out:
            self.linea(list(pts) + [pts[0]], out, w, glow)

    def texto(self, xy, s, r, tam, peso, col, ancla="lm", glow=0.0):
        self.d.text((xy[0] * S, xy[1] * S), s, font=fu(r, tam * S, peso), fill=col, anchor=ancla)
        if glow:
            self.g.text(xy, s, font=fu(r, tam, peso), fill=esc(col, glow * 0.6), anchor=ancla)

    def ancho(self, s, r, tam, peso):
        return self.d.textlength(s, font=fu(r, tam * S, peso)) / S

    def salida(self, t=0.0, dur=1.0):
        base = self.img.resize((W, H), Image.LANCZOS)
        a = self.gl.filter(ImageFilter.GaussianBlur(22))
        b = self.gl.filter(ImageFilter.GaussianBlur(7))
        im = ImageChops.add(ImageChops.add(base, a), Image.eval(b, lambda v: int(v * 0.4)))
        # deriva lenta de camara: siempre hay algo en movimiento
        z = 1.0 + 0.022 * min(1.0, t / dur)
        cw, ch = W / z, H / z
        x0, y0 = (W - cw) / 2, (H - ch) / 2
        return im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))


# ---------------------------------------------------------------- piezas comunes
def rot(p, c, ang):
    a = math.radians(ang)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a))


def persona(c, cx, cy, h, col, w=6, ang=0.0, brazos=0.0, glow=0.0, k=1.0):
    """Figura de lineas. (cx, cy) = centro del cuerpo; brazos 0 = abajo, 1 = arriba."""
    P = lambda x, y: rot((cx + x * h, cy + y * h), (cx, cy), ang)
    ha = 0.15 + 0.12 * brazos
    hv = 0.02 - 0.34 * brazos
    c.linea([P(0, -0.27), P(0, 0.06)], col, w, glow, k)
    c.linea([P(-ha, hv), P(0, -0.22), P(ha, hv)], col, w, glow, k)
    c.linea([P(-0.11, 0.5), P(0, 0.06), P(0.11, 0.5)], col, w, glow, k)
    hx, hy = P(0, -0.38)
    if k > 0.5:
        c.elipse(hx, hy, 0.1 * h, 0.1 * h, out=col, w=w, glow=glow)


def sedan(c, x, ybase, ancho, col, w=5, sy=1.0, gir=0.0, fill=None, k=1.0, glow=0.0):
    """Sedan de lado (frente a la derecha). x = centro, ybase = parte baja de las ruedas."""
    s = ancho / 100.0
    X = lambda u: x + (u - 50) * s
    Y = lambda v: ybase - (31 - v) * s * sy
    cuerpo = [(2, 26), (2, 19), (14, 15), (30, 3), (62, 3), (80, 15), (97, 18), (98, 26), (88, 26)]
    arco = lambda cx0: [(cx0 + 9 * math.cos(math.radians(a)), 26 + 9 * math.sin(math.radians(a))) for a in
                        range(180, 361, 20)]
    pts = cuerpo[:-1] + [(88, 26)] + arco(77)[::-1] + [(32, 26)] + arco(22)[::-1] + [(2, 26)]
    pts = [(X(u), Y(v)) for u, v in pts]
    if fill:
        c.poli(pts, fill=fill)
    c.linea(pts + [pts[0]], col, w, glow, k)
    c.linea([(X(31), Y(5)), (X(34), Y(14)), (X(60), Y(14)), (X(60), Y(5))], col, max(2, w - 1), 0, k)
    for cx0 in (22, 77):
        rr = 6.2 * s
        c.elipse(X(cx0), Y(27), rr, rr * sy, out=col, w=max(3, w - 1))
        if gir:
            for j in range(3):
                a = gir + j * 120
                c.linea([(X(cx0), Y(27)), (X(cx0) + rr * 0.9 * math.cos(math.radians(a)),
                                           Y(27) + rr * 0.9 * sy * math.sin(math.radians(a)))], col, 3)
    return pts


def edificio(c, t, n, metros, vel, mph, t0=0.0):
    """g02 y g12: edificio de n pisos de 3 m, cota, figura naranja que cae del borde del techo."""
    gy, fh = 985, 720 / n
    bx0, bx1 = 420, 880
    top = gy - n * fh
    # pisos, uno tras otro desde abajo
    for i in range(n):
        k = ent(t, 0.05 + i * 0.1)
        y1 = gy - i * fh
        c.caja(bx0, y1 - fh * k, bx1, y1, fill=mez((24, 30, 42), k), out=mez(BLANCO, k), w=6)
        if k > 0.8:
            for j in range(3):
                wx = bx0 + 60 + j * 150
                c.caja(wx, y1 - fh + 28, wx + 90, y1 - 28, out=mez(GRIS, 0.8), w=4)
    c.linea([(300, gy), (1040, gy)], mez(GRIS, ent(t, 0.05)), 6)
    # cota
    kc = ent(t, 0.5)
    if kc > 0:
        c.linea([(340, gy), (340, top)], mez(GRIS, kc), 5, k=kc)
        for yy in (gy, top):
            c.linea([(316, yy), (364, yy)], mez(GRIS, kc), 5)
        c.texto((300, (gy + top) / 2), f"{metros} m", FT, 86, "SemiBold", mez(BLANCO, kc), "rm")
    # figura: espera en el borde, cae con aceleracion
    tf0, tf1 = 1.15, 1.95
    u = tramo(t, tf0, tf1)
    kp = ent(t, 0.9)
    fx0, fy0 = bx1 - 40, top - 80
    fyy = gy - 80
    if t < tf0:
        persona(c, fx0, fy0, 160, mez(NAR, kp), 8, 0, 0.2, 0.6, 1.0)
    elif t < tf1:
        x = fx0 + 130 * suave(min(1, u * 1.4))
        y = fy0 + (fyy - fy0) * u * u
        persona(c, x, y, 160, NAR, 8, 90 * u, 1.0, 0.6)
    else:
        v = tramo(t, tf1, tf1 + 0.2)
        x = fx0 + 130
        persona(c, x + 30, fyy + 50 * v, 160, NAR, 8, 90 - 4 * v, 0.4, 0.6)
        r = 40 + 140 * sal(tramo(t, tf1, tf1 + 0.5))
        ka = 1 - tramo(t, tf1, tf1 + 0.55)
        if ka > 0:
            c.elipse(x + 30, gy, r * 1.6, r * 0.35, out=mez(NAR, ka), w=6, glow=0.5 * ka)
    # texto
    kv = ent(t, 1.1)
    if kv > 0:
        c.texto((1060, 420 + (1 - kv) * 16), vel, FT, 112, "SemiBold", mez(BLANCO, kv), "lm")
        c.texto((1060, 535 + (1 - kv) * 16), mph, FS, 76, "Medium", mez(GRIS, kv), "lm")
    ke = ent(t, 1.9)
    if ke > 0:
        c.texto((1060, 690 + (1 - ke) * 16), "=", FT, 100, "SemiBold", mez(GRIS, ke), "lm")
        c.texto((1060, 810 + (1 - ke) * 16), f"a {metros} m fall", FT, 112, "SemiBold", mez(BLANCO, ke), "lm")


# ================================================================ g01 parpadeo (t03, 1.80 s)
def g01(t):
    c = Lienzo()
    u = tramo(t, 0.35, 0.95)  # el parpadeo dura ~0.6 s
    o = 1 - math.sin(math.pi * u) if 0 < u < 1 else 1.0
    ko = ent(t, 0.0)
    cx, cy, hw = 960, 290, 390
    col = mez(BLANCO, ko)
    ss = [i / 40 * 2 - 1 for i in range(41)]
    sup = [(cx + s * hw, cy - 175 * o * (1 - s * s)) for s in ss]
    inf = [(cx + s * hw, cy + 110 * o * (1 - s * s)) for s in ss]
    ir = min(84.0, 100 * o)
    if ir > 4:
        c.elipse(cx, cy - 8 * o, 84, ir, out=mez(HIELO, ko), w=6, glow=0.0)
        c.elipse(cx, cy - 8 * o, 32, min(32.0, ir * 0.4), fill=mez(HIELO, ko), w=1)
    c.linea(sup, col, 9, 0.5)
    c.linea(inf, col, 9, 0.5)
    for i, s in enumerate((-0.75, -0.4, 0.0, 0.4, 0.75)):  # pestanas
        x = cx + s * hw
        y = cy - 175 * o * (1 - s * s)
        c.linea([(x, y), (x + s * 40, y - 52 - 14 * (1 - abs(s)))], col, 6)
    kt = ent(t, 0.12)
    c.texto((cx, 640 + (1 - kt) * 16), "0.1 s", FT, 230, "SemiBold", mez(BLANCO, kt), "mm", glow=0.2)
    kb = ent(t, 0.25)
    c.texto((cx, 800 + (1 - kb) * 14), "≈ 1 blink", FS, 90, "Medium", mez(GRIS, kb * 1.4), "mm")
    # barra azul hielo que se llena al ritmo del parpado
    kbar = ent(t, 0.15)
    bx0, bx1, by = 330, 1590, 925
    c.caja(bx0, by - 22, bx1, by + 22, out=mez(GRIS, kbar), w=4, r=22)
    f = tramo(t, 0.35, 0.95)
    if f > 0:
        c.caja(bx0, by - 22, bx0 + (bx1 - bx0) * f + 1, by + 22, fill=HIELO, r=22, glow=0.5)
    c.texto((bx0, by + 62), "0", FS, 48, "Medium", mez(GRIS, kbar), "lm")
    c.texto((bx1, by + 62), "100 ms", FS, 48, "Medium", mez(GRIS, kbar), "rm")
    return c.salida(t, DUR["g01"])


# ================================================================ g02 / g12 pisos
def g02(t):
    c = Lienzo()
    edificio(c, t, 4, 12, "56 km/h", "35 mph")
    return c.salida(t, DUR["g02"])


def g12(t):
    c = Lienzo()
    edificio(c, t, 5, 16, "64 km/h", "40 mph")
    return c.salida(t, DUR["g12"])


# ================================================================ g03 fuerza-tiempo (t14, 3.64 s)
AX0, AX1, AY0, AY1 = 260, 1760, 200, 860


def _bump(x0, w, h, u):
    return [(x0 + w * i / 80, AY1 - h * math.sin(math.pi * i / 80)) for i in range(int(80 * u) + 1)]


def g03(t):
    c = Lienzo()
    ke = ent(t, 0.0)
    c.linea([(AX0, AY0), (AX0, AY1), (AX1, AY1)], mez(GRIS, ke), 6)
    c.texto((AX0 + 22, AY0 - 30), "FORCE", FS, 56, "Medium", mez((150, 158, 170), ke), "lm")
    c.texto((AX1, AY1 + 56), "TIME", FS, 56, "Medium", mez((150, 158, 170), ke), "rm")
    x0 = AX0 + 40
    # naranja: corta y alta
    uo = tramo(t, 0.3, 1.2)
    po = _bump(x0, 420, 560, sal(uo))
    if len(po) > 2:
        c.poli(po + [(po[-1][0], AY1), (po[0][0], AY1)], fill=mez(NAR, 0.14))
    kl = ent(t, 1.0)
    if kl > 0:
        c.texto((x0 + 290, AY1 - 560 - 50 + (1 - kl) * 12), "short stop", FT, 60, "SemiBold", mez(NAR, kl), "lm")
    # azul: doble de ancho, mitad de alto, mismo area
    ub = tramo(t, 1.4, 2.5)
    pb = _bump(x0, 840, 280, sal(ub))
    if len(pb) > 2:
        c.poli(pb + [(pb[-1][0], AY1), (pb[0][0], AY1)], fill=mez(HIELO, 0.14))
        c.linea(pb, HIELO, 11, 0.7)
    if len(po) > 2:
        c.linea(po, NAR, 11, 0.7)
    # cotas
    kx = ent(t, 2.3)
    if kx > 0:
        y = AY1 + 40
        c.linea([(x0, y), (x0 + 840, y)], mez(HIELO, kx), 5, k=kx)
        for xx in (x0, x0 + 840):
            c.linea([(xx, y - 16), (xx, y + 16)], mez(HIELO, kx), 5)
        c.texto((x0 + 420, y + 56), "×2", FT, 86, "SemiBold", mez(BLANCO, kx), "mm")
    kh = ent(t, 2.5)
    if kh > 0:
        xv = x0 + 940
        c.punteada((x0 + 210 + 20, AY1 - 560), (xv, AY1 - 560), mez(GRIS, kh), 3)
        c.linea([(xv, AY1), (xv, AY1 - 560)], mez(GRIS, kh), 4, k=kh)
        c.linea([(xv - 14, AY1 - 280), (xv + 14, AY1 - 280)], mez(HIELO, kh), 6)
        c.texto((xv + 40, AY1 - 140), "½", FT, 130, "SemiBold", mez(BLANCO, kh), "lm", glow=0.2)
    kt = ent(t, 2.6)
    if kt > 0:
        c.texto((1330, 330 + (1 - kt) * 14), "2× longer stop", FT, 80, "SemiBold", mez(HIELO, kt), "lm")
        c.texto((1330, 430 + (1 - kt) * 14), "→ ½ force", FT, 80, "SemiBold", mez(BLANCO, kt), "lm")
    # punto que recorre la curva azul
    if t > 2.5:
        u = ((t - 2.5) * 0.7) % 1.0
        c.elipse(x0 + 840 * u, AY1 - 280 * math.sin(math.pi * u), 14, 14, fill=BLANCO, glow=0.8)
    return c.salida(t, DUR["g03"])


# ================================================================ g04 huevo (t15, 5.71 s)
BTOP = 560


def _huevo(rx=48, ry=64):
    return rx, ry


def _contorno_huevo(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def _zigzag(cx, cy, rx):
    xs = [cx - rx + 2 * rx * i / 8 for i in range(9)]
    return [(x, cy + (11 if i % 2 else -11) * (0 if i in (0, 8) else 1)) for i, x in enumerate(xs)]


def _almohada(x0, x1, ytop, alto, dip):
    r = 60
    pts = []
    for a in range(180, 271, 15):
        pts.append((x0 + r + r * math.cos(math.radians(a)), ytop + r + r * math.sin(math.radians(a))))
    cx = (x0 + x1) / 2
    for i in range(1, 40):
        x = lerp(x0 + r, x1 - r, i / 40)
        g = math.exp(-((x - cx) / 105) ** 2)
        pts.append((x, ytop + dip * g))
    for a in range(270, 361, 15):
        pts.append((x1 - r + r * math.cos(math.radians(a)), ytop + r + r * math.sin(math.radians(a))))
    for a in range(0, 91, 15):
        pts.append((x1 - r + r * math.cos(math.radians(a)), ytop + alto - r + r * math.sin(math.radians(a))))
    for a in range(90, 181, 15):
        pts.append((x0 + r + r * math.cos(math.radians(a)), ytop + alto - r + r * math.sin(math.radians(a))))
    return pts


def g04(t):
    c = Lienzo()
    c.linea([(960, 90), (960, 790)], mez(GRIS_OSC, ent(t, 0) * 2), 4)
    ka = ent(t, 0.0)
    # bloque de concreto
    c.caja(280, BTOP, 720, BTOP + 120, fill=mez((34, 40, 50), ka), out=mez((150, 158, 170), ka), w=6)
    for x in (400, 520, 640):
        c.linea([(x, BTOP + 12), (x, BTOP + 108)], mez(GRIS_OSC, ka * 2.2), 3)
    c.texto((500, 745), "CONCRETE", FS, 58, "Medium", mez((150, 158, 170), ka), "mm")
    c.texto((1420, 745), "PILLOW", FS, 58, "Medium", mez((150, 158, 170), ka), "mm")
    tc = 1.4
    # huevo izquierdo
    cx, rx, ry = 500, 48, 64
    u = tramo(t, 0.5, tc)
    cy = lerp(170, BTOP - ry, u * u)
    if t < tc:
        c.elipse(cx, cy, rx, ry, out=mez(BLANCO, ka), w=7, glow=0.3)
    else:
        s = tramo(t, tc, tc + 0.2)
        sy = 1 - 0.14 * sal(s)
        cyy = BTOP - ry * sy
        zz = _zigzag(cx, cyy, rx)
        sepa = sal(tramo(t, tc + 0.05, tc + 0.5))
        arriba = _contorno_huevo(cx, cyy, rx, ry * sy, 180, 360) + zz[::-1]
        abajo = _contorno_huevo(cx, cyy, rx, ry * sy, 0, 180) + zz[::-1][::-1]
        arriba = [(x + 22 * sepa, y - 42 * sepa) for x, y in arriba]
        abajo = [(x - 4 * sepa, y) for x, y in abajo]
        c.linea(arriba + [arriba[0]], BLANCO, 7, 0.3)
        c.linea(abajo + [abajo[0]], BLANCO, 7, 0.3)
        for i, (dx, dy, an) in enumerate(((-70, -60, 20), (80, -40, -30), (-30, -85, 50))):
            f = sal(tramo(t, tc + 0.05, tc + 0.55))
            if f > 0:
                px, py = cx + dx * f * 1.5, cyy - 20 + dy * f * 1.5 + 40 * f * f
                c.linea([rot((px - 12, py + 8), (px, py), an), rot((px + 12, py + 6), (px, py), an),
                         rot((px, py - 12), (px, py), an), rot((px - 12, py + 8), (px, py), an)], BLANCO, 5)
    # huevo derecho y almohada
    d = sal(tramo(t, tc, tc + 0.95))
    dip = 62 * d + (-10 * math.sin(math.pi * tramo(t, tc + 0.95, tc + 1.5)) if t > tc + 0.95 else 0)
    c.poli([(x, y) for x, y in _almohada(1220, 1620, BTOP, 130, dip)], fill=mez(HIELO, 0.16 * ka),
           out=mez(HIELO, ka), w=6, glow=0.35)
    cx2 = 1420
    u = tramo(t, 0.5, tc)
    cy2 = lerp(170, BTOP - ry, u * u) if t < tc else BTOP - ry + 62 * 0.85 * d
    c.elipse(cx2, cy2, rx, ry, out=mez(BLANCO, ka), w=7, glow=0.3)
    # barras de stop
    kb = ent(t, 1.2)
    if kb > 0:
        c.texto((300, 818), "stop", FS, 50, "Medium", mez((150, 158, 170), kb), "lm")
        c.texto((1220, 818), "stop", FS, 50, "Medium", mez((150, 158, 170), kb), "lm")
        c.caja(300, 850, 300 + 400, 890, out=mez(GRIS_OSC, kb * 2), w=3, r=20)
        c.caja(1220, 850, 1220 + 400, 890, out=mez(GRIS_OSC, kb * 2), w=3, r=20)
    wo = 70 * sal(tramo(t, tc, tc + 0.25))
    wh = 400 * suave(tramo(t, tc, tc + 1.0))
    if wo > 4:
        c.caja(300, 850, 300 + wo, 890, fill=NAR, r=20, glow=0.7)
    if wh > 4:
        c.caja(1220, 850, 1220 + wh, 890, fill=HIELO, r=20, glow=0.6)
    kf = ent(t, 3.7)
    if kf > 0:
        c.texto((960, 980 + (1 - kf) * 16), "Same fall. Longer stop.", FT, 100, "SemiBold", mez(BLANCO, kf), "mm",
                glow=0.2)
    return c.salida(t, DUR["g04"])


# ================================================================ g05 cuarenta autos (t18b, 3.54 s)
CW, CGAP, CPITCH, CGY = 228, 18, 80, 990


def g05(t):
    c = Lienzo()
    n = 0
    comp = 1 - 0.12 * sal(tramo(t, 0.4, 2.8))
    for r in range(10):
        for i in range(4):
            t0 = 0.4 + r * 0.22 + i * 0.04
            u = tramo(t, t0, t0 + 0.3)
            if u <= 0:
                continue
            if u >= 0.5:
                n += 1
            x = 70 + CW / 2 + i * (CW + CGAP)
            yb = CGY - r * CPITCH * (comp if r == 0 else 1) + (1 - sal(u)) * -130
            if r == 0:
                yb = CGY + (1 - sal(u)) * -130
            sedan(c, x, yb, CW, mez(BLANCO, sal(u)), 5, sy=comp if r == 0 else 1.0, k=1.0)
    c.linea([(40, CGY + 6), (1080, CGY + 6)], mez(GRIS, ent(t, 0)), 5)
    # flechas naranja empujando hacia abajo
    ka = ent(t, 1.0, 0.4)
    if ka > 0:
        bob = 10 * math.sin(t * 7)
        top = CGY - 10 * CPITCH * 1.0
        for x in (300, 550, 800):
            y0 = top - 110 + bob
            c.linea([(x, y0), (x, y0 + 70)], mez(NAR, ka), 12, 0.8)
            c.linea([(x - 28, y0 + 44), (x, y0 + 76), (x + 28, y0 + 44)], mez(NAR, ka), 12, 0.8)
    kn = ent(t, 0.4)
    c.texto((1450, 420), f"×{max(n, 1)}", FT, 300, "SemiBold", mez(BLANCO, kn), "mm", glow=0.25)
    kt = ent(t, 2.6, 0.4)
    if kt > 0:
        c.texto((1450, 650 + (1 - kt) * 14), "peak ≈ 40 g", FT, 76, "SemiBold", mez(BLANCO, kt), "mm")
        c.texto((1450, 740 + (1 - kt) * 14), "37–46 g in 56 km/h", FS, 50, "Medium", mez((150, 158, 170), kt), "mm")
        c.texto((1450, 800 + (1 - kt) * 14), "barrier tests", FS, 50, "Medium", mez((150, 158, 170), kt), "mm")
    return c.salida(t, DUR["g05"])


# ================================================================ g06 umbral bici (t23b, 6.53 s)
BX0, BX1, BY = 140, 1580, 770
KMX = (BX1 - BX0) / 56.0


def bici(c, x, yb, col, giro, pedal, w=7, sc=1.15):
    X = lambda dx: x + dx * sc
    Y = lambda dy: yb + dy * sc
    r = 62 * sc
    ex, ax = X(85), X(-85)
    c.elipse(ax, Y(-62), r, r, out=col, w=w)
    c.elipse(ex, Y(-62), r, r, out=col, w=w)
    for cx0 in (ax, ex):
        for j in range(4):
            a = math.radians(giro + j * 45)
            c.linea([(cx0 - r * 0.9 * math.cos(a), Y(-62) - r * 0.9 * math.sin(a)),
                     (cx0 + r * 0.9 * math.cos(a), Y(-62) + r * 0.9 * math.sin(a))], col, 2)
    bb = (X(-15), Y(-62))
    asiento = (X(-38), Y(-158))
    dir_ = (X(58), Y(-146))
    c.linea([(ax, Y(-62)), bb, asiento, (ax, Y(-62))], col, w)
    c.linea([bb, dir_, (ex, Y(-62))], col, w)
    c.linea([asiento, dir_], col, w - 1)
    c.linea([dir_, (dir_[0] + 14 * sc, dir_[1] - 22 * sc), (dir_[0] + 38 * sc, dir_[1] - 22 * sc)], col, w - 1)
    cadera = (asiento[0] - 6 * sc, asiento[1] - 14 * sc)
    hombro = (cadera[0] + 52 * sc, cadera[1] - 76 * sc)
    c.linea([cadera, hombro], col, w + 1)
    c.linea([hombro, (dir_[0] + 30 * sc, dir_[1] - 22 * sc)], col, w - 1)
    c.elipse(hombro[0] + 16 * sc, hombro[1] - 32 * sc, 24 * sc, 24 * sc, out=col, w=w - 1)
    ang = math.radians(pedal)
    for sg, cc in ((1, col), (-1, mez(col, 0.55))):
        pie = (bb[0] + sg * 38 * sc * math.cos(ang), bb[1] + sg * 38 * sc * math.sin(ang))
        rod = ((cadera[0] + pie[0]) / 2 + 26 * sc, (cadera[1] + pie[1]) / 2 - 8 * sc)
        c.linea([cadera, rod, pie], cc, w)


def g06(t):
    c = Lienzo()
    kb = ent(t, 0.0)
    c.linea([(BX0, BY), (BX1, BY)], mez((120, 128, 142), kb), 8)
    for km in range(0, 60, 10):
        x = BX0 + km * KMX
        c.linea([(x, BY - 14), (x, BY + 22)], mez(GRIS, kb), 5)
        c.texto((x, BY + 64), str(km), FS, 52, "Medium", mez((170, 178, 190), kb), "mm")
    c.linea([(BX1, BY - 14), (BX1, BY + 22)], mez(GRIS, kb), 5)
    c.texto((BX1 + 8, BY + 64), "56 km/h", FS, 52, "Medium", mez((170, 178, 190), kb), "lm")
    mx = BX0 + 25 * KMX
    v = 56 * suave(tramo(t, 0.3, 3.2))
    xc = BX0 + v * KMX
    ac = 1 - 0.65 * ent(t, 3.5, 0.5)
    sedan(c, xc, BY - 8, 340, mez(BLANCO, ac), 7, gir=xc * 0.9)
    # marca naranja del umbral
    km_ = ent(t, 1.55)
    if km_ > 0:
        c.linea([(mx, 400), (mx, BY + 110)], mez(NAR, km_), 9, 0.9, k=km_)
        c.texto((mx, 150 + (1 - km_) * 14), "buckled: airbag", FS, 76, "SemiBold", mez(NAR, km_), "mm", glow=0.3)
        c.texto((mx, 240 + (1 - km_) * 14), "waits until here", FS, 76, "SemiBold", mez(NAR, km_), "mm", glow=0.3)
        c.texto((mx, 925 + (1 - km_) * 14), "25 km/h · 16 mph", FT, 78, "SemiBold", mez(BLANCO, km_), "mm")
    ks = ent(t, 2.0)
    if ks > 0:
        c.texto((mx, 325 + (1 - ks) * 12), "(solid wall)", FS, 56, "Medium", mez((150, 158, 170), ks), "mm")
    # ciclista
    ub = tramo(t, 3.6, 5.6)
    if ub > 0:
        xb = lerp(-250, mx - 40, sal(ub) * 0.6 + ub * 0.4)
        bici(c, xb, BY - 6, BLANCO, xb * 1.1, xb * 1.5)
    kf = ent(t, 5.45)
    if kf > 0:
        c.texto((mx + 190, 610 + (1 - kf) * 12), "fast bicycle", FT, 84, "SemiBold", mez(BLANCO, kf), "lm", glow=0.2)
    return c.salida(t, DUR["g06"])


# ================================================================ g07 parpadeo x7 (t26, 3.43 s)
SX0, UNI = 172, 225.0
SLOT = UNI


def g07(t):
    c = Lienzo()
    # arriba: barra naranja corta con contador 0..15
    ub = tramo(t, 0.2, 0.95)
    ms = int(round(15 * ub))
    kt = ent(t, 0.15)
    wo = UNI * sal(ub)
    if wo > 4:
        c.caja(SX0, 250, SX0 + wo, 340, fill=NAR, r=14, glow=0.7)
    c.texto((SX0 + UNI + 50, 295), f"decision · {ms} ms", FT, 86, "SemiBold", mez(BLANCO, kt), "lm")
    # abajo: barra azul hielo del parpadeo
    kl = ent(t, 1.0)
    if kl > 0:
        c.caja(SX0, 640, SX0 + 7 * UNI, 730, out=mez(HIELO, kl), w=6, r=14, glow=0.4 * kl)
        c.texto((SX0, 585 + (1 - kl) * 14), "your fastest blink · ~100 ms", FS, 70, "SemiBold", mez(HIELO, kl), "lm")
    # siete copias bajan una tras otra
    n = 0
    for i in range(7):
        t0 = 1.45 + i * 0.2
        u = tramo(t, t0, t0 + 0.3)
        if u <= 0:
            continue
        if u >= 1:
            n += 1
        y = lerp(295, 685, suave(u))
        x = lerp(SX0, SX0 + i * SLOT, suave(u))
        c.caja(x + 4, y - 40, x + UNI - 4, y + 40, fill=NAR, r=12, glow=0.6)
    kx = ent(t, 1.6)
    c.texto((1748, 295), f"×{max(n, 1) if t > 1.6 else 1}" if kx > 0 else "", FT, 190, "SemiBold", mez(BLANCO, kx), "rm",
            glow=0.25)
    kz = ent(t, 2.95)
    if kz > 0:
        c.texto((960, 890 + (1 - kz) * 14), "7 decisions fit inside one blink", FS, 66, "Medium", mez((200, 206, 214), kz),
                "mm")
    return c.salida(t, DUR["g07"])


# ================================================================ g08 medio parpadeo (t36, 2.41 s)
MX0, MX1, MYC = 200, 1720, 520
MPX = (MX1 - MX0) / 100.0


def g08(t):
    c = Lienzo()
    ms = 50 * sal(tramo(t, 0.2, 1.7))
    kn = ent(t, 0.0)
    c.texto((960, 235), f"{int(ms)} ms", FT, 210, "SemiBold", mez(BLANCO, kn), "mm", glow=0.2)
    kb = ent(t, 0.0)
    c.caja(MX0, MYC - 70, MX1, MYC + 70, out=mez(HIELO, kb), w=6, r=20)
    xw = MX0 + ms * MPX
    c.caja(MX0, MYC - 70, max(MX0 + 2, xw), MYC + 70, fill=mez(HIELO, 0.4), r=20, glow=0.3)
    if ms > 30:
        x30 = MX0 + 30 * MPX
        c.caja(x30, MYC - 70, xw, MYC + 70, fill=NAR, r=10, glow=0.8)
    for v, lab in ((0, "0"), (30, "30"), (50, "50"), (100, "100 ms")):
        x = MX0 + v * MPX
        c.linea([(x, MYC + 70), (x, MYC + 100)], mez(GRIS, kb), 5)
        c.texto((x, MYC + 150), lab, FS, 58, "Medium", mez((190, 198, 210), kb), "mm")
    kl = ent(t, 0.9)
    if kl > 0:
        x30, x50 = MX0 + 30 * MPX, MX0 + 50 * MPX
        c.texto(((x30 + x50) / 2 + 40, MYC - 150 + (1 - kl) * 12), "airbag full", FS, 66, "SemiBold", mez(NAR, kl), "mm",
                glow=0.3)
    kh = ent(t, 1.7)
    if kh > 0:
        c.texto((960, 860 + (1 - kh) * 16), "½ blink", FT, 150, "SemiBold", mez(BLANCO, kh), "mm", glow=0.25)
        c.texto((MX1, MYC - 150), "your blink", FS, 56, "Medium", mez(HIELO, kh), "rm")
    return c.salida(t, DUR["g08"])


# ================================================================ g09 carrera (t38b, 2.19 s)
RX0, RX1 = 200, 1700
RPX = (RX1 - RX0) / 50.0


def g09(t):
    c = Lienzo()
    ms = 50 * tramo(t, 0.2, 1.7)
    kn = ent(t, 0.0)
    c.texto((960, 160), f"{int(round(ms))} ms", FT, 160, "SemiBold", mez(BLANCO, kn), "mm", glow=0.2)
    kl = ent(t, 0.0)
    for y in (430, 660):
        c.linea([(RX0, y + 60), (RX1, y + 60)], mez(GRIS_OSC, kl * 2), 4)
    c.linea([(RX1, 330), (RX1, 770)], mez((190, 198, 210), kl), 6)
    c.texto((RX1, 305), "50 ms", FS, 56, "SemiBold", mez((190, 198, 210), kl), "mm")
    c.texto((RX0, 340), "airbag", FS, 62, "SemiBold", mez(NAR, kl), "lm", glow=0.2)
    c.texto((RX0, 570), "your head", FS, 62, "SemiBold", mez(HIELO, kl), "lm")
    # bolsa: se llena de 30 a 50 ms
    x30 = RX0 + 30 * RPX
    c.caja(x30, 395, RX1, 465, out=mez(GRIS, kl), w=4, r=12)
    xa = lerp(x30, RX1, tramo(ms, 30, 50))
    if xa > x30 + 3:
        c.caja(x30, 395, xa, 465, fill=NAR, r=12, glow=0.8)
    # cabeza hacia la meta
    xh = RX0 + 36 + (RX1 - RX0 - 36 - 36) * tramo(ms, 0, 50)
    c.linea([(RX0, 660), (xh - 36, 660)], mez(HIELO, 0.45), 6)
    c.elipse(xh, 660, 36, 36, fill=HIELO, glow=0.8)
    # destello al llegar juntos
    f = tramo(t, 1.7, 2.1)
    if f > 0:
        r = 30 + 120 * sal(f)
        c.elipse(RX1, 430, r, r, out=mez(NAR, 1 - f), w=6, glow=0.5 * (1 - f))
        c.elipse(RX1 - 36, 660, r, r, out=mez(HIELO, 1 - f), w=6, glow=0.5 * (1 - f))
    kj = ent(t, 1.7)
    if kj > 0:
        c.texto((960, 900 + (1 - kj) * 16), "just in time", FT, 130, "SemiBold", mez(BLANCO, kj), "mm", glow=0.25)
    return c.salida(t, DUR["g09"])


# ================================================================ g10 antebrazo y brazo (t45, 3.40 s)
RUX0, RPXC = 160, 20.0  # 20 px por cm


def brazo(c, x0, x1, yc, h0, h1, col, k, w=6, relleno=0.1):
    """Brazo de lado: codo/hombro a la izquierda, mano con cuatro dedos a la derecha."""
    mh = (x1 - x0) * 0.17          # largo de la mano
    wr = x1 - mh                     # muneca
    pe = x1 - mh * 0.42              # donde empiezan los dedos
    hh = h1 * 0.78                   # alto de la mano
    pts = [(x0, yc - h0 / 2), (wr, yc - h1 / 2), (wr + mh * 0.25, yc - hh / 2 - 6), (pe, yc - hh / 2)]
    fw = hh / 4
    largos = (0.86, 1.0, 0.94, 0.74)
    for j in range(4):
        yt, yb = yc - hh / 2 + j * fw, yc - hh / 2 + (j + 1) * fw
        tip = pe + (x1 - pe) * largos[j]
        r = fw / 2 - 2
        pts += [(tip - r, yt + 2)]
        pts += [(tip - r + r * math.sin(math.radians(a)), (yt + yb) / 2 - r * math.cos(math.radians(a))) for a in range(0, 181, 30)]
        pts += [(tip - r, yb - 2), (pe, yb)]
    pts += [(wr + mh * 0.25, yc + hh / 2 + 6), (wr, yc + h1 / 2), (x0, yc + h0 / 2),
            (x0 - h0 * 0.22, yc + h0 * 0.3), (x0 - h0 * 0.3, yc), (x0 - h0 * 0.22, yc - h0 * 0.3), (x0, yc - h0 / 2)]
    if k > 0.6:
        c.poli(pts, fill=mez(col, relleno * tramo(k, 0.6, 1)))
    c.linea(pts, col, w, 0.3, k=k)


def regla(c, ky, y, cmax, x0=RUX0, px=RPXC, paso=10):
    c.linea([(x0, y), (x0 + cmax * px, y)], mez((150, 158, 170), ky), 7)
    for cm in range(0, cmax + 1, 5):
        x = x0 + cm * px
        mayor = cm % paso == 0
        c.linea([(x, y), (x, y + (30 if mayor else 16))], mez(GRIS, ky), 5 if mayor else 3)
        if mayor:
            c.texto((x, y + 80), str(cm), FS, 52, "Medium", mez((190, 198, 210), ky), "mm")
    c.texto((x0 + cmax * px + 60, y + 80), "cm", FS, 52, "Medium", mez((150, 158, 170), ky), "lm")


def g10(t):
    c = Lienzo()
    ky = ent(t, 0.0)
    ry = 700
    regla(c, ky, ry, 80)
    # banda naranja 40-70
    kb = ent(t, 1.7)
    if kb > 0:
        x4, x7 = RUX0 + 40 * RPXC, RUX0 + 70 * RPXC
        c.caja(x4, 250, x4 + (x7 - x4) * kb, ry - 6, fill=mez(NAR, 0.26), out=mez(NAR, kb), w=5, glow=0.5)
        c.texto((x4, 215), "40", FT, 58, "SemiBold", mez(NAR, kb), "mm")
        c.texto((x7, 215), "70", FT, 58, "SemiBold", mez(NAR, kb), "mm")
    # antebrazo (40 cm) y brazo entero (70 cm)
    ka = tramo(t, 0.2, 0.9)
    brazo(c, RUX0, RUX0 + 40 * RPXC, 360, 120, 76, BLANCO, sal(ka))
    kc = ent(t, 0.45)
    c.texto((RUX0 + 300, 360), "forearm", FS, 64, "Medium", mez((200, 206, 214), ent(t, 0.9)), "lm")
    kk = tramo(t, 0.6, 1.4)
    brazo(c, RUX0, RUX0 + 70 * RPXC, 560, 170, 76, BLANCO, sal(kk))
    c.texto((RUX0 + 300, 560), "whole arm", FS, 64, "Medium", mez((200, 206, 214), ent(t, 1.4)), "lm")
    kt = ent(t, 2.0)
    if kt > 0:
        c.texto((960, 880 + (1 - kt) * 14), "front of your car", FS, 66, "Medium", mez((200, 206, 214), kt), "mm")
        c.texto((960, 980 + (1 - kt) * 14), "40–70 cm shorter", FT, 104, "SemiBold", mez(BLANCO, kt), "mm", glow=0.2)
    return c.salida(t, DUR["g10"])


# ================================================================ g11 Mercedes 1959 (t50, 4.33 s)
def sedan_aletas(c, x, yb, ancho, col, w=7, k=1.0, glow=0.0, naranja=0.0):
    s = ancho / 100.0
    X = lambda u: x + (u - 50) * s
    Y = lambda v: yb - (26 - v) * s
    cu = [(2, 22), (2, 15), (3, 8.5), (7, 11.5), (24, 13), (35, 2.5), (59, 2.5), (68, 11.5), (91, 12.5), (98, 16), (99, 22)]
    arco = lambda cx0: [(cx0 + 8 * math.cos(math.radians(a)), 22 + 8 * math.sin(math.radians(a))) for a in
                        range(180, 361, 20)]
    pts = cu + arco(77)[::-1] + arco(22)[::-1]
    pts = [(X(u), Y(v)) for u, v in pts]
    if naranja > 0:
        fr = [(70, 12), (92, 13), (98, 16), (99, 22), (85, 22), (70, 22)]
        c.poli([(X(u), Y(v)) for u, v in fr], fill=mez(NAR, 0.45 * naranja))
        for i in range(4):
            xx = 74 + i * 6
            c.linea([(X(xx), Y(14.5)), (X(xx + 2.2), Y(17.5)), (X(xx), Y(20.5))], mez(NAR, naranja), 5, 0.6)
    c.linea(pts + [pts[0]], col, w, glow, k)
    c.linea([(X(38), Y(4)), (X(41), Y(11)), (X(66), Y(11)), (X(60), Y(4))], col, w - 2, 0, k)
    c.linea([(X(40), Y(11)), (X(40), Y(22))], col, 3, 0, k)
    for cx0 in (22, 77):
        c.elipse(X(cx0), Y(23), 6.5 * s, 6.5 * s, out=col, w=w - 1)
        c.elipse(X(cx0), Y(23), 2.5 * s, 2.5 * s, out=col, w=3)


def g11(t):
    c = Lienzo()
    # linea de tiempo con el cursor que sube a 1959
    ky = ent(t, 0.0)
    ty, tx0, tx1 = 360, 160, 1760
    c.linea([(tx0, ty), (tx1, ty)], mez((150, 158, 170), ky), 6)
    for i, anio in enumerate(range(1950, 1971, 5)):
        x = tx0 + (tx1 - tx0) * i / 4
        c.linea([(x, ty - 14), (x, ty + 14)], mez(GRIS, ky), 5)
        c.texto((x, ty + 54), str(anio), FS, 48, "Medium", mez((170, 178, 190), ky), "mm")
    u = sal(tramo(t, 0.15, 1.2))
    yr = 1950 + 9 * u
    xc = tx0 + (tx1 - tx0) * (yr - 1950) / 20
    c.linea([(tx0, ty), (xc, ty)], BLANCO, 8, 0.6)
    c.elipse(xc, ty, 16, 16, fill=BLANCO, glow=0.9)
    c.texto((160, 185), str(int(round(yr))), FT, 250, "SemiBold", mez(BLANCO, ent(t, 0.0)), "lm", glow=0.2)
    # auto de aletas entra por la derecha
    ua = sal(tramo(t, 0.7, 1.6))
    x = lerp(2500, 960, ua)
    sedan_aletas(c, x, 830, 1250, mez(BLANCO, ent(t, 0.7, 0.4)), 7)
    kn = sal(tramo(t, 1.9, 2.5))
    if kn > 0:
        sedan_aletas(c, x, 830, 1250, mez(BLANCO, 1), 7, naranja=kn)
    kt = ent(t, 2.4)
    if kt > 0:
        c.texto((960, 905 + (1 - kt) * 14), "first car sold with a crumple zone (Mercedes-Benz)", FS, 54, "SemiBold",
                mez(BLANCO, kt), "mm")
    kp = ent(t, 3.1)
    if kp > 0:
        c.texto((960, 985 + (1 - kp) * 12), "idea patented by engineer Béla Barényi", FS, 46, "Medium",
                mez((170, 178, 190), kp), "mm")
    return c.salida(t, DUR["g11"])


# ================================================================ g13 / g14 (62 cm vs 7 cm)
PXC = 20.0
GX = 170


def g13(t):
    c = Lienzo()
    ku = ent(t, 0.0)
    ub = tramo(t, 0.25, 1.2)
    c.texto((GX, 175), "Bel Air · footwell pushed back", FS, 62, "SemiBold", mez(BLANCO, ent(t, 0.2)), "lm")
    wb = 62 * PXC * sal(ub)
    if wb > 4:
        c.caja(GX, 230, GX + wb, 320, fill=NAR, r=14, glow=0.8)
    cm = int(round(62 * sal(ub)))
    c.texto((GX + 62 * PXC + 50, 275), f"{cm} cm", FT, 130, "SemiBold", mez(BLANCO, ent(t, 0.3)), "lm", glow=0.2)
    ka = tramo(t, 1.0, 1.8)
    brazo(c, GX + 20, GX + 20 + 65 * PXC, 590, 170, 90, BLANCO, sal(ka))
    kt = ent(t, 1.8)
    if kt > 0:
        c.texto((GX + 65 * PXC / 2, 830 + (1 - kt) * 14), "almost your arm", FT, 110, "SemiBold", mez(BLANCO, kt), "mm",
                glow=0.2)
    return c.salida(t, DUR["g13"])


def palma(c, x0, y0, ancho, col, k, w=6):
    """Palma abierta de frente. (x0, y0) = esquina superior izquierda de la palma; ancho = ancho de la palma."""
    a = ancho
    dedos = ((0.0, 0.95), (0.255, 1.2), (0.51, 1.1), (0.765, 0.85))
    fw = a * 0.235
    pts = [(x0, y0 + a * 0.2)]
    for xo, lg in dedos:
        xl = x0 + a * xo
        yt = y0 - a * lg
        r = fw / 2
        pts += [(xl, yt + r)] + [(xl + r - r * math.cos(math.radians(an)), yt + r - r * math.sin(math.radians(an))) for an in range(0, 181, 30)]
        pts += [(xl + fw, y0 + a * 0.1)]
    pts += [(x0 + a, y0 + a * 0.6), (x0 + a * 0.82, y0 + a * 1.1), (x0 + a * 0.2, y0 + a * 1.1), (x0 + a * 0.02, y0 + a * 0.7)]
    pts += [(x0 - a * 0.28, y0 + a * 0.45), (x0 - a * 0.42, y0 + a * 0.15), (x0 - a * 0.32, y0 + a * 0.0),
            (x0 - a * 0.05, y0 + a * 0.35)]
    pts += [(x0, y0 + a * 0.2)]
    c.poli(pts, fill=mez(col, 0.10 * k))
    c.linea(pts, col, w, 0.3, k=k)


def g14(t):
    c = Lienzo()
    kg = 1 - ent(t, 0.0, 0.4)
    col = mix(NAR, GRIS, 1 - kg)
    c.texto((GX, 175), "Bel Air · footwell pushed back", FS, 62, "SemiBold", mix(BLANCO, GRIS, 1 - kg), "lm")
    c.caja(GX, 230, GX + 62 * PXC, 320, fill=col, r=14, glow=0.6 * kg)
    c.texto((GX + 62 * PXC + 50, 275), "62 cm", FT, 130, "SemiBold", mix(BLANCO, GRIS, 1 - kg), "lm")
    ub = tramo(t, 0.3, 0.85)
    wb = 7 * PXC * sal(ub)
    if wb > 4:
        c.caja(GX + 60, 470, GX + 60 + wb, 560, fill=HIELO, r=14, glow=0.8)
    c.texto((GX + 60 + 7 * PXC + 50, 515), "Malibu · 7 cm", FT, 100, "SemiBold", mez(BLANCO, ent(t, 0.4)), "lm", glow=0.2)
    kp = tramo(t, 0.6, 1.3)
    palma(c, GX + 60, 775, 7 * PXC, HIELO, sal(kp))
    kt = ent(t, 1.2)
    if kt > 0:
        c.texto((GX + 7 * PXC + 330, 890 + (1 - kt) * 14), "the width of your palm", FT, 100, "SemiBold", mez(BLANCO, kt), "lm",
                glow=0.2)
    return c.salida(t, DUR["g14"])


def mix(c1, c2, k):
    return mez(c2, k, base=c1)


# ================================================================ g15 pecho doble (t59, 3.77 s)
BYB = 870
GP = 6.6  # px por g


def g15(t):
    c = Lienzo()
    c.texto((960, 100), "chest acceleration (IIHS, 2009)", FS, 56, "Medium", mez((170, 178, 190), ent(t, 0.0)), "mm")
    c.linea([(300, BYB), (1300, BYB)], mez(GRIS, ent(t, 0.0)), 6)
    ub = sal(tramo(t, 0.3, 1.3))
    h1 = 85 * GP * ub
    c.caja(380, BYB - h1, 680, BYB, fill=NAR, r=10, glow=0.7)
    c.texto((530, BYB - h1 - 58), f"{int(round(85 * ub))} g", FT, 100, "SemiBold", mez(BLANCO, ent(t, 0.3)), "mm", glow=0.2)
    uc = sal(tramo(t, 1.1, 1.9))
    h2 = 41 * GP * uc
    c.caja(880, BYB - h2, 1180, BYB, fill=HIELO, r=10, glow=0.7)
    if uc > 0:
        c.texto((1030, BYB - h2 - 58), f"{int(round(41 * uc))} g", FT, 100, "SemiBold", mez(BLANCO, ent(t, 1.1)), "mm",
                glow=0.2)
    c.texto((530, BYB + 62), "1959 Bel Air", FS, 58, "SemiBold", mez((200, 206, 214), ent(t, 0.3)), "mm")
    c.texto((1030, BYB + 62), "2009 Malibu", FS, 58, "SemiBold", mez((200, 206, 214), ent(t, 1.1)), "mm")
    kb = ent(t, 2.0)
    if kb > 0:
        y0, y1 = BYB - 85 * GP, BYB - 41 * GP
        x = 1250
        c.linea([(1200, y0), (x, y0), (x, (y0 + y1) / 2 - 24), (x + 34, (y0 + y1) / 2), (x, (y0 + y1) / 2 + 24), (x, y1),
                 (1200, y1)], mez(BLANCO, kb), 6, 0.3)
        c.punteada((690, y0), (1200, y0), mez(GRIS, kb), 3)
        c.punteada((1190, y1), (1200, y1), mez(GRIS, kb), 3)
        c.texto((x + 90, (y0 + y1) / 2 + (1 - kb) * 14), "≈ 2×", FT, 190, "SemiBold", mez(BLANCO, kb), "lm", glow=0.3)
    return c.salida(t, DUR["g15"])


# ================================================================ g16 notas IIHS (t60, 3.42 s)
# Filas y notas tal como las publica el IIHS (classroom.iihs.org/?p=5678, verificado 2026-12-19)
FILAS = ("Overall", "Structure / safety cage", "Head / neck", "Chest", "Leg / foot, left",
         "Leg / foot, right", "Restraints / dummy kinematics")
NOTAS_MALIBU = ("G", "G", "G", "G", "M", "G", "G")


def g16(t):
    c = Lienzo()
    kc = ent(t, 0.0)
    c.caja(220, 70, 1700, 1000, fill=mez((20, 26, 38), kc), out=mez((120, 128, 142), kc), w=5, r=30)
    cx1, cx2 = 1190, 1500
    c.texto((cx1, 130), "1959", FT, 50, "SemiBold", mez(BLANCO, kc), "mm")
    c.texto((cx1, 186), "Bel Air", FS, 48, "Medium", mez((200, 206, 214), kc), "mm")
    c.texto((cx2, 130), "2009", FT, 50, "SemiBold", mez(BLANCO, kc), "mm")
    c.texto((cx2, 186), "Malibu", FS, 48, "Medium", mez((200, 206, 214), kc), "mm")
    c.linea([(250, 228), (1670, 228)], mez(GRIS, kc), 4)
    for i, f in enumerate(FILAS):
        y = 290 + i * 104
        k = ent(t, 0.15 + i * 0.04)
        c.texto((270, y), f, FS, 46, "Medium", mez(BLANCO, k), "lm")
        if i:
            c.linea([(250, y - 52), (1670, y - 52)], mez(GRIS_OSC, k * 2), 3)
        kp = ent(t, 0.6 + i * 0.22, 0.25)
        if kp > 0:
            c.texto((cx1, y + (1 - kp) * 12), "P", FT, 76, "Bold", mez(NAR, kp), "mm", glow=0.5)
        kg = ent(t, 2.3 + i * 0.05, 0.25)
        if kg > 0:
            c.texto((cx2, y + (1 - kg) * 12), NOTAS_MALIBU[i], FT, 76, "Bold",
                    mez(HIELO if NOTAS_MALIBU[i] == "G" else (200, 206, 214), kg), "mm", glow=0.4)
    kl = ent(t, 2.7)
    c.texto((960, 1045), "P = Poor    M = Marginal    G = Good    (IIHS, 2009)", FS, 38, "Medium", mez((150, 158, 170), kl), "mm")
    return c.salida(t, DUR["g16"])


# ================================================================ g17 ocho de diez (t65, 6.80 s)
HIELO_IDX = (3, 8)


def g17(t):
    c = Lienzo()
    kt = ent(t, 0.0)
    c.texto((960, 120 + (1 - kt) * 16), "Airbag-inflation deaths, mostly low-speed crashes", FS, 62, "SemiBold",
            mez(BLANCO, kt), "mm")
    n = 0
    for i in range(10):
        x = 215 + i * 165
        ke = ent(t, 0.2 + i * 0.07)
        if i in HIELO_IDX:
            col = mix(BLANCO, HIELO, ent(t, 1.3))
        else:
            orden = [j for j in range(10) if j not in HIELO_IDX].index(i)
            ko = ent(t, 1.8 + orden * 0.42, 0.3)
            col = mix(BLANCO, NAR, ko)
            if ko > 0.5:
                n += 1
        bob = 5 * math.sin(t * 5 + i)
        persona(c, x, 410 + bob, 380, mez(col, ke), 10, 0, 0.0 if col != NAR else 0.15, 0.6)
    kb = ent(t, 2.0)
    if kb > 0:
        c.texto((960, 690 + (1 - kb) * 14), "unbelted or improperly belted", FS, 70, "SemiBold", mez(NAR, kb), "mm",
                glow=0.3)
    kf = ent(t, 4.7)
    if kf > 0:
        c.texto((960, 860 + (1 - kf) * 18), "more than 8 in 10", FT, 170, "SemiBold", mez(BLANCO, kf), "mm", glow=0.25)
    ks = ent(t, 4.9)
    c.texto((1860, 1020), "NHTSA 1990–2008, via IIHS", FS, 44, "Medium", mez((150, 158, 170), ks), "rm")
    return c.salida(t, DUR["g17"])


# ================================================================ g18 riesgo a la mitad (t66, 4.06 s)
RB0, RB1 = 220, 1700
RPU = (RB1 - RB0) / 100.0


def g18(t):
    c = Lienzo()
    kt = ent(t, 0.0)
    c.texto((960, 140 + (1 - kt) * 14), "risk of dying in the front seat", FS, 70, "SemiBold", mez(BLANCO, kt), "mm")
    c.caja(RB0, 300, RB1, 450, out=mez(GRIS, kt), w=4, r=24)
    u1 = sal(tramo(t, 0.3, 1.1))
    u2 = suave(tramo(t, 1.9, 2.8))
    v = 100 * u1 if t < 1.9 else lerp(100, 55, u2)
    col = mix(NAR, HIELO, u2)
    if v > 3:
        c.caja(RB0, 300, RB0 + v * RPU, 450, fill=col, r=24, glow=0.8)
    if u2 > 0:  # el resto queda como sombra naranja punteada
        x55 = RB0 + 55 * RPU
        c.caja(x55, 300, RB1, 450, fill=mez(NAR, 0.14 * u2), r=24)
        c.punteada((x55, 300), (RB1, 300), mez(NAR, u2), 4)
        c.punteada((x55, 450), (RB1, 450), mez(NAR, u2), 4)
        c.punteada((RB1, 300), (RB1, 450), mez(NAR, u2), 4)
    # numero grande y etiqueta
    c.texto((RB0, 640), f"{int(round(v))}", FT, 250, "SemiBold", mez(BLANCO, ent(t, 0.2)), "lm", glow=0.2)
    etq = "no seat belt" if t < 1.9 + 0.45 else "with seat belt"
    c.texto((RB0, 810), etq, FS, 72, "SemiBold", mez(NAR if t < 2.35 else HIELO, ent(t, 0.4)), "lm")
    kc = ent(t, 2.8)
    if kc > 0:
        x55 = RB0 + 55 * RPU
        y = 520
        c.linea([(x55, y), (RB1, y)], mez(BLANCO, kc), 6, k=kc)
        for xx in (x55, RB1):
            c.linea([(xx, y - 18), (xx, y + 18)], mez(BLANCO, kc), 6)
        c.texto((RB1, 640 + (1 - kc) * 14), "−45 %", FT, 170, "SemiBold", mez(BLANCO, kc), "rm", glow=0.25)
        c.texto((RB1, 780 + (1 - kc) * 14), "almost half", FS, 80, "Medium", mez(HIELO, kc), "rm")
    ks = ent(t, 3.0)
    c.texto((1860, 1020), "NHTSA 2017, via IIHS", FS, 44, "Medium", mez((150, 158, 170), ks), "rm")
    return c.salida(t, DUR["g18"])


CLIPS = {k: globals()[k] for k in TOMAS}


# ================================================================ c01 superposicion (transparente)
def c01(t, dur=5.06, corte=2.39):
    """Contador de ms pequeño en la esquina superior derecha, fondo transparente (RGBA)."""
    ms = lerp(110, 40, t / corte) if t < corte else lerp(40, 0, (t - corte) / (dur - corte))
    ms = max(0, int(round(ms)))
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    sombra = Image.new("L", (W * S, H * S), 0)
    for capa, es_sombra in ((sombra, True), (img, False)):
        d = ImageDraw.Draw(capa)
        col = 255 if es_sombra else (242, 242, 242, 255)
        f = fu(FS, 78 * S, "Bold")
        fm = fu(FS, 44 * S, "Medium")
        xr, y = (W - 90) * S, 120 * S
        d.text((xr, y), "ms", font=fm, fill=col, anchor="rs")
        s = f"{ms:>3d}"
        cell = f.getlength("0")
        x = xr - fm.getlength("ms") - 18 * S
        for ch in reversed(s):
            if ch != " ":
                d.text((x, y), ch, font=f, fill=col, anchor="rs")
            x -= cell
        # simbolo de rebobinado ◀◀
        bx = x - 24 * S
        for j in range(2):
            x0 = bx - j * 52 * S
            d.polygon([(x0, y - 62 * S), (x0, y - 4 * S), (x0 - 46 * S, y - 33 * S)], fill=col)
    sh = sombra.filter(ImageFilter.GaussianBlur(10 * S)).point(lambda v: int(v * 0.7))
    cap = Image.new("RGBA", img.size, (0, 0, 0, 0))
    cap.putalpha(sh)
    cap.alpha_composite(img)
    return cap.resize((W, H), Image.LANCZOS)


# ================================================================ salida
def _cuadro(arg):
    clave, t = arg
    if not DUR:
        cargar_duraciones()
    if clave == "c01":
        return c01(t).tobytes()
    return CLIPS[clave](t).tobytes()


def hacer(clave, dur, salida, pool):
    n = int(round(dur * FPS))
    salida.parent.mkdir(parents=True, exist_ok=True)
    if clave == "c01":
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s",
               "1920x1080", "-r", str(FPS), "-i", "-", "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt",
               "yuva444p10le", "-an", str(salida)]
    else:
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
               "1920x1080", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-an",
               str(salida)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for b in pool.imap(_cuadro, [(clave, i / FPS) for i in range(n)], chunksize=4):
        ff.stdin.write(b)
    ff.stdin.close()
    ff.wait()
    print(f"{salida.name}: {dur}s ({n} cuadros)", flush=True)


def hoja(salida):
    """Hoja 4x5: el cuadro al 70 % de cada grafico (la superposicion c01 sobre fondo gris)."""
    imgs = []
    for clave in sorted(TOMAS):
        t = DUR[clave] * 0.7
        imgs.append((TOMAS[clave][0], CLIPS[clave](t)))
    cw, ch = 640, 360
    cols, filas = 3, 6
    hj = Image.new("RGB", (cw * cols + 10 * (cols + 1), (ch + 34) * filas + 10), (0, 0, 0))
    dd = ImageDraw.Draw(hj)
    for i, (nombre, im) in enumerate(imgs):
        x, y = 10 + (i % cols) * (cw + 10), 10 + (i // cols) * (ch + 34)
        hj.paste(im.resize((cw, ch), Image.LANCZOS), (x, y + 28))
        dd.text((x, y + 6), nombre, fill=(255, 255, 255))
    hj.save(salida, quality=90)


def cargar_duraciones():
    ficha = {x["id"]: x["dur"] for x in json.loads(FICHA.read_text(encoding="utf-8"))["tomas"]}
    for k, (_, toma) in TOMAS.items():
        DUR[k] = ficha[toma]
    return ficha


if __name__ == "__main__":
    args = sys.argv[1:]
    ficha = cargar_duraciones()
    if args and args[0] == "--hoja":
        hoja(args[1])
        sys.exit()
    if args and args[0] == "--png":
        if args[1] == "c01":
            bg = Image.new("RGBA", (W, H), (60, 66, 76, 255))
            bg.alpha_composite(c01(float(args[2])))
            bg.convert("RGB").save(args[3])
        else:
            CLIPS[args[1][:3]](float(args[2])).save(args[3])
        sys.exit()
    claves = [k for k in sorted(TOMAS) if not args or any(k.startswith(a[:3]) for a in args)]
    if not args or any(a.startswith("c01") for a in args):
        claves.append("c01")
    with Pool() as pool:
        for k in claves:
            if k == "c01":
                hacer(k, ficha["t08a"] + ficha["t08b"], VIDEO / "graficos" / "c01_contador_rebobinado.mov", pool)
            else:
                hacer(k, ficha[TOMAS[k][1]], VIDEO / "graficos" / f"{TOMAS[k][0]}.mp4", pool)
