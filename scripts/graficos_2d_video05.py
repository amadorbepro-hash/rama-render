"""Graficos 2D del video 05 (el elevador que cayo 75 pisos, 1945) en paleta D: g01-g11.
Pillow + ffmpeg, sin GPU. Reusa las piezas del video 04 (Lienzo, fuentes, curvas de entrada, figura de lineas).
Duraciones: render/escenas/fichas/video05_elevador.json (solo lectura). Que muestra cada uno: videos/05_elevador/graficos_2d.md.

Uso:
  python graficos_2d_video05.py                  -> todos en videos/05_elevador/graficos/
  python graficos_2d_video05.py g05 g09          -> solo esos
  python graficos_2d_video05.py --png g05 2.5 X  -> un cuadro suelto en X.png
  python graficos_2d_video05.py --hoja SALIDA    -> hoja con el cuadro al 70 % de cada grafico
"""
import json
import math
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from graficos_2d_video04 import (BLANCO, FONDO, FPS, FS, FT, GRIS, GRIS_OSC, H, HIELO, NAR, W, Lienzo, ent, esc, lerp,  # noqa: E402
                                 mez, persona, sal, suave, tramo)

RAIZ = Path(__file__).resolve().parents[2]
VIDEO = RAIZ / "videos" / "05_elevador"
FICHA = RAIZ / "render" / "escenas" / "fichas" / "video05_elevador.json"
TOMAS = {"g01": ("g01_eiffel", "t02"), "g02": ("g02_motor", "t13"), "g03": ("g03_mil_pies", "t16"),
         "g04": ("g04_seis_cables", "t20"), "g05": ("g05_salto", "t38"), "g06": ("g06_ciego", "t39"),
         "g07": ("g07_jeringa", "t41"), "g08": ("g08_cascara", "t47"), "g09": ("g09_huesos", "t49"),
         "g10": ("g10_vida", "t50"), "g11": ("g11_lista", "t52"), "g12": ("g12_fecha", "t07"),
         "g13": ("g13_catorce", "t15"), "g14": ("g14_cita", "t36a"), "g15": ("g15_empuje", "t43"),
         "g16": ("g16_gobernador", "t30b"), "g17": ("g17_aire", "t42")}
DUR = {}
SUELO = 930


# ---------------------------------------------------------------- piezas
def torre_pts(x, base, alto):
    """Silueta del Empire State (lado), centrada en x, de alto `alto` px (381 m con el mastil)."""
    s = alto / 381.0
    # (ancho m, altura m hasta donde llega): retranqueos simplificados
    escalones = [(129, 18), (84, 79), (78, 94), (70, 113), (58, 270), (47, 304), (38, 320), (26, 373 - 30)]
    pts = []
    izq, der = [], []
    z0 = 0
    for a, z in escalones:
        izq += [(x - a / 2 * s, base - z0 * s), (x - a / 2 * s, base - z * s)]
        der += [(x + a / 2 * s, base - z0 * s), (x + a / 2 * s, base - z * s)]
        z0 = z
    tope = [(x - 9 * s, base - z0 * s), (x - 5 * s, base - 362 * s), (x - 1.5 * s, base - 381 * s),
            (x + 1.5 * s, base - 381 * s), (x + 5 * s, base - 362 * s), (x + 9 * s, base - z0 * s)]
    pts = izq + tope + der[::-1]
    return pts


def torre(c, x, base, alto, col=BLANCO, w=4, k=1.0, glow=0.0):
    c.linea(torre_pts(x, base, alto), col, w, glow, k)


def eiffel(c, x, base, alto, col=BLANCO, w=4, k=1.0):
    s = alto / 300.0
    P = lambda u, v: (x + u * s, base - v * s)
    for sg in (-1, 1):
        c.linea([P(sg * 62, 0), P(sg * 38, 57), P(sg * 22, 116), P(sg * 9, 200), P(sg * 4, 276), P(0, 300)], col, w, 0, k)
    c.linea([P(-36, 57), P(36, 57)], col, w, 0, k)
    c.linea([P(-22, 116), P(22, 116)], col, w, 0, k)
    c.linea([P(-6, 276), P(6, 276)], col, w, 0, k)
    arco = [P(42 * math.cos(math.radians(a)), 18 * math.sin(math.radians(a)) + 12) for a in range(180, -1, -15)]
    c.linea(arco, col, w - 1, 0, k)


def cota_vertical(c, x, y0, y1, col, texto, k=1.0, lado=1):
    if k <= 0:
        return
    yk = lerp(y0, y1, k)
    c.linea([(x, y0), (x, yk)], col, 3)
    for y in (y0,):
        c.linea([(x - 14, y), (x + 14, y)], col, 3)
    if k >= 1:
        c.linea([(x - 14, y1), (x + 14, y1)], col, 3)
    if texto and k > 0.6:
        c.texto((x + lado * 26, (y0 + y1) / 2), texto, FS, 40, "Medium", mez(col, (k - 0.6) / 0.4),
                ancla="lm" if lado > 0 else "rm")


def cabina(c, cx, top, ancho, alto, col=BLANCO, w=5, fill=None, puerta=True):
    c.caja(cx - ancho / 2, top, cx + ancho / 2, top + alto, fill=fill, out=col, w=w, r=6)
    if puerta:
        c.linea([(cx, top + alto * 0.18), (cx, top + alto - 6)], col, max(2, w - 2))


def check(c, x, y, tam, col, k):
    c.linea([(x - tam * 0.5, y), (x - tam * 0.12, y + tam * 0.38), (x + tam * 0.6, y - tam * 0.45)], col, 7, 0.8, k)


def titulo(c, t, s, y=110, t0=0.0, col=BLANCO, tam=58):
    k = ent(t, t0)
    if k > 0:
        c.texto((W / 2, y - 18 * (1 - k)), s, FT, tam, "Bold", mez(col, k), ancla="mm")


# ---------------------------------------------------------------- g01 · 75 pisos ≈ Torre Eiffel
# v2 (2026-12-25, a pedido del usuario): el gráfico ya no arranca vacío tras la toma 3D del gancho.
# El primer cuadro es el último de t01 (graficos/g01_fondo_t01.png), que se desenfoca y oscurece en ~0.9 s
# mientras las siluetas se dibujan encima; la cabina naranja cae durante toda la frase y aterriza con un pulso.
# Misma duración que antes: la voz y el resto del video no se mueven. La v1 quedó en g01_eiffel_v1.mp4.
_G01_FONDO = {}


def _g01_fondo():
    if not _G01_FONDO:
        p = VIDEO / "graficos" / "g01_fondo_t01.png"
        im = Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS) if p.exists() else Image.new("RGB", (W, H))
        _G01_FONDO["nitida"] = im
        _G01_FONDO["borrosa"] = im.filter(ImageFilter.GaussianBlur(26))
    return _G01_FONDO["nitida"], _G01_FONDO["borrosa"]


def g01(t):
    c = Lienzo()
    dur = DUR["g01"]
    alto = 720
    s = alto / 381.0
    y75 = SUELO - 300 * s
    c.linea([(240, SUELO), (1680, SUELO)], GRIS, 3, 0, ent(t, 0.15, 0.4))
    torre(c, 720, SUELO, alto, BLANCO, 4, k=ent(t, 0.1, 0.55))
    eiffel(c, 1220, SUELO, 300 * s, BLANCO, 4, k=ent(t, 0.45, 0.55))
    if t > 0.25:
        c.texto((720, SUELO + 50), "75 floors", FT, 52, "Bold", mez(NAR, ent(t, 0.25)), ancla="mm")
    if t > 1.0:
        c.texto((1220, SUELO + 50), "Eiffel Tower", FS, 44, "Medium", mez(BLANCO, ent(t, 1.0)), ancla="mm")
    # la caída: la cabina aparece arriba y baja durante toda la frase (sin prisa), en naranja
    a = ent(t, 0.35, 0.3)
    k = suave(tramo(t, 0.6, 2.75))
    if a > 0:
        yk = lerp(y75, SUELO, k)
        if k > 0:
            c.linea([(720, y75), (720, yk)], mez(NAR, a), 8, 1.0)
        cabina(c, 720, yk - 34, 30, 34, mez(NAR, a), 4)
    # aterriza: un pulso naranja que se abre en la base
    p = tramo(t, 2.75, 3.35)
    if 0 < p < 1:
        r = 20 + 90 * sal(p)
        c.elipse(720, SUELO, r, r * 0.32, out=mez(NAR, 1 - p), w=4, glow=0.6 * (1 - p))
    c.punteada((640, y75), (1380, y75), mez(HIELO, ent(t, 1.55)), 3)
    if t > 1.55:
        c.texto((1400, y75), "≈ 300 m · 1,000 ft", FS, 44, "Medium", mez(HIELO, ent(t, 1.55)), ancla="lm")
    im = c.salida(t, dur)
    # fundido desde la toma 3D: nítida -> borrosa y de brillo 1.0 -> 0.16
    nit, bor = _g01_fondo()
    u = sal(tramo(t, 0.0, 0.9))
    fondo = Image.blend(nit, bor, min(1.0, u * 1.6))
    brillo = lerp(1.0, 0.16, u)
    fondo = Image.eval(fondo, lambda v, b=brillo: int(v * b))
    # al principio no se suma el azul de fondo del gráfico (evita un destello al cortar desde el 3D)
    base = Image.new("RGB", (W, H), tuple(int(v * (1 - u)) for v in FONDO))
    im = ImageChops.add(ImageChops.subtract(im, base), fondo)
    return im


# ---------------------------------------------------------------- g02 · el primer motor atraviesa el edificio
def g02(t):
    c = Lienzo()
    dur = DUR["g02"]
    c.linea([(80, SUELO), (1840, SUELO)], GRIS, 3)
    alto = 820
    s = alto / 381.0
    xt = 760
    torre(c, xt, SUELO, alto, BLANCO, 4)
    # edificio de enfrente (al sur, cruzando la calle 33)
    xb0, xb1, hb = 1300, 1700, 140 * s * 0.35
    c.caja(xb0, SUELO - hb, xb1, SUELO, out=GRIS, w=4)
    c.texto(((xb0 + xb1) / 2, SUELO + 46), "across the street", FS, 36, "Medium", GRIS, ancla="mm")
    y79 = SUELO - 79 * 3.75 * s
    c.texto((xt + 90, y79 - 60), "79th floor", FS, 36, "Medium", mez(BLANCO, ent(t, 0.3)), ancla="lm")
    # trayectoria: entra por la cara norte (izquierda), cruza y cae en el techo
    p0 = (200, y79 - 30)
    pe = (xt - 64 * s, y79)
    ps = (xt + 64 * s, y79 + 6)
    meta = (1500, SUELO - hb)
    ruta = [p0, pe, ps]
    for i in range(1, 21):
        u = i / 20
        ruta.append((lerp(ps[0], meta[0], u), lerp(ps[1], meta[1], u * u)))
    k = suave(tramo(t, 0.4, 3.2))
    c.linea(ruta, NAR, 6, 1.0, k)
    if 0 < k < 1:
        tot = sum(math.dist(a, b) for a, b in zip(ruta, ruta[1:]))
        lim, acc = tot * k, 0
        for a, b in zip(ruta, ruta[1:]):
            L = math.dist(a, b)
            if acc + L >= lim:
                u = (lim - acc) / L
                x, y = lerp(a[0], b[0], u), lerp(a[1], b[1], u)
                c.elipse(x, y, 16, 16, fill=NAR, glow=1.0)
                break
            acc += L
    if t > 3.2:
        c.elipse(meta[0], meta[1] - 14, 16, 14, fill=NAR, glow=1.0)
        c.texto((meta[0], meta[1] - 70), "engine 1", FS, 40, "Medium", mez(NAR, ent(t, 3.2)), ancla="mm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g03 · mil pies abajo
def g03(t):
    c = Lienzo()
    dur = DUR["g03"]
    c.linea([(300, SUELO), (1620, SUELO)], GRIS, 3)
    alto = 820
    s = alto / 381.0
    xt = 820
    torre(c, xt, SUELO, alto, BLANCO, 4)
    y80 = SUELO - 80 * 3.75 * s
    c.elipse(xt, y80, 12, 12, fill=NAR, glow=1.0)
    c.texto((xt - 60, y80), "80th floor", FS, 38, "Medium", BLANCO, ancla="rm")
    k = sal(tramo(t, 0.4, 2.2))
    cota_vertical(c, 1120, y80, SUELO, HIELO, None, k)
    if k > 0:
        pies = int(round(1000 * k / 10) * 10)
        c.texto((1160, (y80 + SUELO) / 2 - 30), f"{pies:,} ft", FT, 84, "Bold", HIELO, ancla="lm", glow=0.4)
        c.texto((1160, (y80 + SUELO) / 2 + 50), f"{int(305 * k)} m", FS, 48, "Medium", mez(HIELO, 0.8), ancla="lm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g04 · seis cables
def g04(t):
    c = Lienzo()
    dur = DUR["g04"]
    t_uno = 3.4          # "Lose one, and the rest still hold you easily."
    t_todos = 6.3        # "To drop, every one of them has to go at once."
    cx, top, an, al = 960, 560, 300, 330
    xs = [cx - 110 + i * 44 for i in range(6)]
    caida = suave(tramo(t, t_todos + 1.2, t_todos + 2.6)) * 260
    yc = top + caida
    c.linea([(560, 150), (1360, 150)], GRIS, 6)          # viga de arriba
    for i, x in enumerate(xs):
        cortado = (i == 2 and t > t_uno + 0.4) or (t > t_todos + 0.3 + i * 0.12)
        col = NAR if cortado else HIELO
        if cortado:
            gap = 230
            c.linea([(x, 150), (x, gap)], col, 5, 0.8)
            c.linea([(x, gap + 40 + caida * 0.2), (x, yc)], col, 5, 0.8)
        else:
            c.linea([(x, 150), (x, yc)], col, 5, 0.6 * ent(t, 0.3 + i * 0.12))
    cabina(c, cx, yc, an, al, BLANCO, 5)
    # cuanto aguanta: cabinas pequenas al lado
    k = ent(t, 0.9)
    if t < t_todos:
        c.texto((300, 360), "6 steel ropes", FT, 60, "Bold", mez(HIELO, ent(t, 0.2)), ancla="lm")
        c.texto((300, 440), "together: several", FS, 44, "Medium", mez(BLANCO, k), ancla="lm")
        c.texto((300, 496), "full cars like yours", FS, 44, "Medium", mez(BLANCO, k), ancla="lm")
        for j in range(4):
            kk = ent(t, 1.2 + j * 0.25)
            if kk > 0:
                cabina(c, 340 + j * 92, 560, 70, 80, mez(HIELO, kk), 3)
    if t_uno < t < t_todos:
        kk = ent(t, t_uno + 0.4)
        c.texto((1440, 400), "lose one:", FS, 46, "Medium", mez(NAR, kk), ancla="lm")
        c.texto((1440, 470), "still safe", FT, 60, "Bold", mez(HIELO, ent(t, t_uno + 0.9)), ancla="lm")
    if t > t_todos:
        kk = ent(t, t_todos + 0.2)
        c.texto((1440, 420), "all six", FT, 64, "Bold", mez(NAR, kk), ancla="lm")
        c.texto((1440, 492), "at once", FS, 48, "Medium", mez(BLANCO, kk), ancla="lm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g05 · saltar no sirve
def g05(t):
    c = Lienzo()
    dur = DUR["g05"]
    x0, x1, y = 240, 1680, 520
    vmax = 220
    px = lambda v: x0 + (x1 - x0) * v / vmax
    c.linea([(x0, y + 70), (x1, y + 70)], GRIS, 3)
    for v in range(0, vmax + 1, 50):
        c.linea([(px(v), y + 60), (px(v), y + 80)], GRIS, 3)
        c.texto((px(v), y + 112), f"{v}", FS, 34, "Medium", GRIS, ancla="mm")
    c.texto((x1, y + 160), "km/h", FS, 32, "Medium", GRIS, ancla="rm")
    k = sal(tramo(t, 0.2, 1.6))
    v = 205 * k
    c.caja(x0, y - 40, px(v), y + 40, fill=esc(NAR, 0.9), r=6, glow=0.8)
    c.texto((x0, y - 100), "your fall: over 200 km/h · 124 mph", FS, 46, "Medium", mez(NAR, ent(t, 0.3)), ancla="lm")
    # el salto: una rebanada de 13 km/h al final
    kj = sal(tramo(t, 2.2, 3.0))
    if kj > 0:
        a = px(205 - 13 * kj)
        c.caja(a, y - 40, px(205), y + 40, fill=esc(HIELO, 0.95), r=4)
        c.linea([(px(198.5), y + 50), (px(198.5), y + 230)], mez(HIELO, kj), 3)
        c.texto((px(198.5), y + 270), "your best jump: −13 km/h", FS, 42, "Medium", mez(HIELO, kj), ancla="rm")
    if t > 3.4:
        c.texto((W / 2, 230), "Almost nothing.", FT, 70, "Bold", mez(BLANCO, ent(t, 3.4)), ancla="mm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g06 · sin ventanas, a ciegas
def g06(t):
    c = Lienzo()
    dur = DUR["g06"]
    # cabina cerrada sin ventanas
    cabina(c, 480, 320, 330, 420, BLANCO, 5)
    for i, (xx, yy) in enumerate(((420, 470), (540, 560))):
        k = ent(t, 0.4 + 0.3 * i)
        if k > 0:
            c.texto((xx, yy), "?", FT, 90, "Bold", mez(GRIS, k), ancla="mm")
    c.texto((480, 820), "no windows", FS, 46, "Medium", mez(BLANCO, ent(t, 0.3)), ancla="mm")
    # linea de tiempo de los ultimos 2 s con la ventana de 0.1 s
    x0, x1, y = 960, 1720, 540
    c.linea([(x0, y), (x1, y)], GRIS, 4)
    c.texto((x0, y + 50), "−2 s", FS, 34, "Medium", GRIS, ancla="mm")
    c.texto((x1, y + 50), "impact", FS, 34, "Medium", GRIS, ancla="mm")
    ancho = (x1 - x0) * 0.05
    xv = x1 - ancho - 6
    c.caja(xv, y - 34, xv + ancho, y + 34, fill=esc(NAR, 0.9), r=4, glow=0.9 * ent(t, 1.0))
    c.texto((xv + ancho / 2, y - 80), "0.1 s", FT, 54, "Bold", mez(NAR, ent(t, 1.0)), ancla="mm")
    # el cursor que busca a ciegas
    u = 0.5 + 0.45 * math.sin(t * 2.6)
    xc = lerp(x0 + 20, x1 - 20, u)
    c.linea([(xc, y - 60), (xc, y + 60)], mez(HIELO, ent(t, 1.6)), 4)
    if t > 2.2:
        c.texto(((x0 + x1) / 2, y + 160), "guess it, blind", FS, 46, "Medium", mez(HIELO, ent(t, 2.2)), ancla="mm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g07 · hueco = jeringa
def g07(t):
    c = Lienzo()
    dur = DUR["g07"]
    t_j = dur - 5.0                          # empieza la frase de la jeringa (la toma cubre 2 frases)
    m = suave(tramo(t, t_j + 1.3, t_j + 2.6))            # 0 = hueco, 1 = jeringa
    cx = 960
    ancho = lerp(170, 220, m)
    top, fondo = lerp(150, 230, m), lerp(950, 820, m)
    # paredes del hueco / cilindro
    c.linea([(cx - ancho / 2 - 10, top), (cx - ancho / 2 - 10, fondo)], BLANCO, 5)
    c.linea([(cx + ancho / 2 + 10, top), (cx + ancho / 2 + 10, fondo)], BLANCO, 5)
    c.linea([(cx - ancho / 2 - 10, fondo), (cx + ancho / 2 + 10, fondo)], BLANCO, 5)
    if m > 0:   # pestanas y aguja de la jeringa
        k = m
        c.linea([(cx - ancho / 2 - 10, top), (cx - ancho / 2 - 70 * k, top)], mez(BLANCO, k), 5)
        c.linea([(cx + ancho / 2 + 10, top), (cx + ancho / 2 + 70 * k, top)], mez(BLANCO, k), 5)
        c.linea([(cx - 14, fondo), (cx - 14, fondo + 40 * k), (cx + 14, fondo + 40 * k), (cx + 14, fondo)], mez(BLANCO, k), 4)
        c.linea([(cx, fondo + 40 * k), (cx, fondo + 140 * k)], mez(BLANCO, k), 3)
    # cabina / embolo que baja
    bajada = suave(tramo(t, t_j + 2.4, dur)) * 180
    yc = lerp(330, 330, m) + bajada
    hc = lerp(150, 60, m)
    c.caja(cx - ancho / 2 + 2, yc, cx + ancho / 2 - 2, yc + hc, out=BLANCO, w=5, r=6)
    if m > 0:
        c.linea([(cx, yc), (cx, yc - 260 * m)], mez(BLANCO, m), 6)
        c.linea([(cx - 70 * m, yc - 260 * m), (cx + 70 * m, yc - 260 * m)], mez(BLANCO, m), 6)
    # aire atrapado (azul hielo) que se aprieta
    ya, yb = yc + hc + 6, fondo - 6
    dens = 0.25 + 0.75 * tramo(t, t_j + 2.4, dur)
    c.caja(cx - ancho / 2 + 4, ya, cx + ancho / 2 - 4, yb, fill=esc(HIELO, 0.18 + 0.32 * dens), r=4)
    for i in range(3):
        yy = lerp(ya + 40, yb - 30, (i + 0.5) / 3)
        c.linea([(cx, yy + 22), (cx, yy - 22), (cx - 12, yy - 8)], mez(HIELO, ent(t, 0.6)), 4)
        c.linea([(cx, yy - 22), (cx + 12, yy - 8)], mez(HIELO, ent(t, 0.6)), 4)
    if t < t_j + 0.4:
        k = ent(t, 0.5) * (1 - tramo(t, t_j, t_j + 0.4))
        c.linea([(cx + 330, ya + 120), (cx + ancho / 2 + 40, ya + 120)], mez(HIELO, k), 4)
        c.texto((cx + 350, ya + 120), "underneath the car", FT, 56, "Bold", mez(HIELO, k), ancla="lm")
    else:
        c.texto((cx - 360, 520), "trapped air", FS, 46, "Medium", mez(HIELO, ent(t, t_j + 0.4)), ancla="rm")
    if t > t_j + 2.6:
        c.texto((cx + 360, 520), "a plunger", FT, 60, "Bold", mez(BLANCO, ent(t, t_j + 2.6)), ancla="lm")
        c.texto((cx + 360, 590), "in a syringe", FS, 46, "Medium", mez(BLANCO, ent(t, t_j + 2.6)), ancla="lm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g08 · el piso como cascara de huevo
def g08(t):
    c = Lienzo()
    dur = DUR["g08"]
    y0, y1 = 640, 760
    c.caja(320, y0, 1600, y1, out=BLANCO, w=5, r=4)
    c.linea([(320, y0 - 300), (320, y0)], GRIS, 4)
    c.linea([(1600, y0 - 300), (1600, y0)], GRIS, 4)
    c.texto((960, y1 + 60), "bottom of the shaft", FS, 40, "Medium", GRIS, ancla="mm")
    # grietas que se abren desde el centro (naranja, una sola cosa)
    import random
    rnd = random.Random(4)
    k = sal(tramo(t, 0.3, 1.4))
    for i in range(9):
        a = rnd.uniform(-70, 250)
        pts = [(960, y0 + 4)]
        x, y = 960, y0 + 4
        largo = rnd.uniform(160, 420)
        for j in range(6):
            a += rnd.uniform(-35, 35)
            x += math.cos(math.radians(a)) * largo / 6
            y += abs(math.sin(math.radians(a))) * 20
            pts.append((max(330, min(1590, x)), min(y1 - 8, y)))
        c.linea(pts, NAR, 4, 0.7, k)
    # cascara de huevo arriba, rota igual
    ke = ent(t, 1.6)
    if ke > 0:
        cx, cy = 960, 380
        c.elipse(cx, cy, 90, 118, out=mez(BLANCO, ke), w=5)
        c.linea([(cx - 90, cy + 10), (cx - 50, cy - 18), (cx - 18, cy + 16), (cx + 22, cy - 20), (cx + 56, cy + 14),
                 (cx + 90, cy - 4)], mez(NAR, ke), 5, 0.6)
    if t > 2.2:
        c.texto((960, 170), "“crushed like an eggshell”", FT, 56, "Bold", mez(BLANCO, ent(t, 2.2)), ancla="mm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g09 · pelvis, espalda, cuello
def esqueleto(c, cx, cy, h, col, k=1.0):
    P = lambda u, v: (cx + u * h, cy + v * h)
    c.elipse(*P(0.02, -0.42), 0.075 * h, 0.085 * h, out=col, w=5)                            # craneo
    columna = [P(0.0, -0.33), P(-0.02, -0.2), P(0.01, -0.05), P(-0.015, 0.06)]
    c.linea(columna, col, 6, 0, k)
    for i in range(4):                                                                       # costillas
        y = -0.25 + i * 0.05
        c.linea([P(0, y), P(0.09, y + 0.02), P(0.1, y + 0.05)], col, 3, 0, k)
        c.linea([P(0, y), P(-0.08, y + 0.02), P(-0.09, y + 0.05)], col, 3, 0, k)
    c.linea([P(-0.09, 0.05), P(-0.1, 0.1), P(0, 0.13), P(0.1, 0.1), P(0.09, 0.05)], col, 5, 0, k)   # pelvis
    for sg in (-1, 1):
        c.linea([P(sg * 0.06, 0.12), P(sg * 0.07, 0.32), P(sg * 0.065, 0.52)], col, 5, 0, k)
        c.linea([P(sg * 0.07, -0.29), P(sg * 0.14, -0.12), P(sg * 0.16, 0.04)], col, 4, 0, k)


def g09(t):
    c = Lienzo()
    dur = DUR["g09"]
    cx, cy, h = 860, 560, 760
    esqueleto(c, cx, cy, h, mez(BLANCO, 0.85), k=ent(t, 0.0, 0.6))
    marcas = [("pelvis", (cx, cy + 0.1 * h), 0.6), ("back", (cx - 0.01 * h, cy - 0.05 * h), 1.4),
              ("neck", (cx, cy - 0.31 * h), 2.2)]
    for nombre, (x, y), t0 in marcas:
        k = ent(t, t0)
        if k <= 0:
            continue
        c.elipse(x, y, 26 * k, 26 * k, out=NAR, w=5, glow=1.0)
        c.linea([(x + 34, y), (x + 34 + 200 * k, y)], NAR, 3)
        c.texto((x + 250, y), nombre, FT, 54, "Bold", mez(NAR, k), ancla="lm")
    if t > 3.0:
        c.texto((W / 2, 140), "awake the entire way down", FS, 46, "Medium", mez(HIELO, ent(t, 3.0)), ancla="mm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g10 · su vida despues
def g10(t):
    c = Lienzo()
    dur = DUR["g10"]
    x0, x1, y = 220, 1700, 560
    k = suave(tramo(t, 0.3, dur - 2.2))
    c.linea([(x0, y), (x1, y)], GRIS_OSC, 6)
    c.linea([(x0, y), (lerp(x0, x1, k), y)], HIELO, 6, 0.6)
    c.texto((x0 - 30, y), "1945", FT, 56, "Bold", BLANCO, ancla="rm")
    hitos = [(0.08, "months in the hospital", 0.6, -1), (0.38, "home to Arkansas", 2.0, 1), (0.64, "three children", 3.4, -1)]
    for u, s, t0, lado in hitos:
        kk = ent(t, t0)
        if kk <= 0:
            continue
        x = lerp(x0, x1, u)
        c.elipse(x, y, 12, 12, fill=mez(HIELO, kk))
        c.linea([(x, y + lado * 18), (x, y + lado * 60)], mez(GRIS, kk), 3)
        c.texto((x, y + lado * 90), s, FS, 40, "Medium", mez(BLANCO, kk), ancla="mm")
        if s == "three children":
            for j in range(3):
                kj = ent(t, t0 + 0.2 + j * 0.25)
                if kj > 0:
                    persona(c, x - 60 + j * 60, y - 200, 90 - j * 6, mez(HIELO, kj), 5)
    kf = ent(t, dur - 2.6)
    if kf > 0:
        c.texto((x1 + 30, y), "1999", FT, 56, "Bold", mez(BLANCO, kf), ancla="lm")
        c.texto((W / 2, 200), "54 more years", FT, 84, "Bold", mez(NAR, kf), ancla="mm", glow=0.5)
    return c.salida(t, dur)


# ---------------------------------------------------------------- g11 · lo que haria falta
def g11(t):
    c = Lienzo()
    dur = DUR["g11"]
    titulo(c, t, "For your elevator to fall like hers:", y=170, tam=58)
    items = ["a bomber", "in thick fog", "all six ropes cut", "and the brake cable", "in a single morning"]
    t1 = 3.5
    for i, s in enumerate(items):
        t0 = t1 + i * 0.75
        k = ent(t, t0)
        y = 330 + i * 120
        c.caja(560, y - 36, 632, y + 36, out=mez(GRIS, max(k, 0.5)), w=4, r=8)
        if k > 0:
            check(c, 596, y, 60, NAR, sal(tramo(t, t0, t0 + 0.35)))
            c.texto((680, y), s, FS, 52, "Medium", mez(BLANCO, k), ancla="lm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g12 · sábado 28 de julio de 1945, 9:40
def g12(t):
    c = Lienzo()
    dur = DUR["g12"]
    k = ent(t, 0.0, 0.4)
    c.caja(470, 300, 870, 760, out=mez(BLANCO, k), w=5, r=14)
    c.caja(470, 300, 870, 390, fill=mez(GRIS_OSC, k), r=14)
    c.texto((670, 345), "SATURDAY", FS, 40, "Medium", mez(BLANCO, k), ancla="mm")
    c.texto((670, 520), "28", FT, 170, "Bold", mez(BLANCO, k), ancla="mm")
    c.texto((670, 680), "JULY 1945", FS, 46, "Medium", mez(BLANCO, k), ancla="mm")
    # reloj: las manecillas llegan a las 9:40
    cx, cy, r = 1250, 530, 200
    kr = ent(t, 0.5)
    c.elipse(cx, cy, r, r, out=mez(BLANCO, kr), w=5)
    for i in range(12):
        a = math.radians(i * 30 - 90)
        c.linea([(cx + math.cos(a) * r * 0.86, cy + math.sin(a) * r * 0.86), (cx + math.cos(a) * r * 0.96, cy + math.sin(a) * r * 0.96)],
                mez(GRIS, kr), 4)
    u = sal(tramo(t, 0.6, 2.2))
    minutos = lerp(-80, 40, u)                     # de las 8:40 a las 9:40
    horas = 9 + 40 / 60 - (1 - u)
    am = math.radians(minutos / 60 * 360 - 90)
    ah = math.radians(horas / 12 * 360 - 90)
    c.linea([(cx, cy), (cx + math.cos(ah) * r * 0.5, cy + math.sin(ah) * r * 0.5)], mez(BLANCO, kr), 9)
    c.linea([(cx, cy), (cx + math.cos(am) * r * 0.78, cy + math.sin(am) * r * 0.78)], mez(NAR, kr), 6, 0.8)
    c.elipse(cx, cy, 10, 10, fill=mez(BLANCO, kr))
    if t > 2.0:
        c.texto((cx, cy + r + 70), "9:40 a.m.", FT, 56, "Bold", mez(BLANCO, ent(t, 2.0)), ancla="mm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g13 · catorce personas
def g13(t):
    c = Lienzo()
    dur = DUR["g13"]
    k = ent(t, 0.0, 0.6)
    c.texto((W / 2, 470), "14", FT, 300, "Bold", mez(BLANCO, k), ancla="mm")
    c.texto((W / 2, 690), "people died that day", FS, 52, "Medium", mez(BLANCO, ent(t, 0.6)), ancla="mm")
    c.texto((W / 2, 770), "3 on the bomber · 11 in the building", FS, 40, "Medium", mez(GRIS, ent(t, 1.0)), ancla="mm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g14 · la cita
def g14(t):
    c = Lienzo()
    dur = DUR["g14"]
    palabras = "I was going down so fast that I just had to hang onto the sides.".split()
    lineas = [palabras[:6], palabras[6:]]
    c.texto((300, 330), "\u201c", FT, 200, "Bold", mez(NAR, ent(t, 0.0)), ancla="lm")
    n = 0
    for j, linea in enumerate(lineas):
        x = 330
        for p in linea:
            k = ent(t, 0.15 + n * 0.16, 0.25)
            if k > 0:
                c.texto((x, 470 + j * 110), p, FT, 72, "Bold", mez(BLANCO, k), ancla="lm")
            x += c.ancho(p + " ", FT, 72, "Bold")
            n += 1
    c.texto((330, 720), "\u2014 Betty Lou Oliver, to her sister", FS, 42, "Medium", mez(GRIS, ent(t, 1.0)), ancla="lm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g15 · más rápido, más empuje
def g15(t):
    c = Lienzo()
    dur = DUR["g15"]
    x0, y0, x1, y1 = 520, 860, 1520, 300
    c.linea([(x0, y0), (x1 + 40, y0)], GRIS, 4)
    c.linea([(x0, y0), (x0, y1 - 40)], GRIS, 4)
    c.texto(((x0 + x1) / 2, y0 + 60), "falling speed", FS, 40, "Medium", GRIS, ancla="mm")
    c.texto((x0 - 30, (y0 + y1) / 2), "air push", FS, 40, "Medium", GRIS, ancla="rm")
    pts = [(lerp(x0, x1, u), lerp(y0, y1, u * u)) for u in [i / 40 for i in range(41)]]
    k = sal(tramo(t, 0.3, 2.4))
    c.linea(pts, HIELO, 6, 0.7, k)
    if k > 0:
        u = k
        c.elipse(lerp(x0, x1, u), lerp(y0, y1, u * u), 16, 16, fill=NAR, glow=1.0)
    c.texto((200, 170), "20 floors", FT, 64, "Bold", mez(BLANCO, ent(t, 0.0)), ancla="lm")
    if t > 2.0:
        c.texto((x1 - 380, y1 + 40), "faster = harder", FS, 46, "Medium", mez(HIELO, ent(t, 2.0)), ancla="lm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g16 · el gobernador no se entera
def g16(t):
    c = Lienzo()
    dur = DUR["g16"]
    cx, cy, r = 760, 260, 90
    c.caja(500, 120, 1020, 420, out=GRIS_OSC, w=4, r=10)
    c.texto((520, 150), "machine room", FS, 32, "Medium", GRIS, ancla="lm")
    c.elipse(cx, cy, r, r, out=BLANCO, w=5)
    for i in range(6):     # rueda quieta
        a = math.radians(i * 60 + 15)
        c.linea([(cx, cy), (cx + math.cos(a) * r, cy + math.sin(a) * r)], mez(BLANCO, 0.6), 3)
    for sg in (-1, 1):     # pesas colgando (no se abren)
        c.linea([(cx, cy - r - 60), (cx + sg * 40, cy - r + 10)], BLANCO, 4)
        c.elipse(cx + sg * 44, cy - r + 16, 16, 16, fill=BLANCO)
    c.linea([(cx, cy - r - 60), (cx, cy - r)], BLANCO, 4)
    # el cable baja hacia la cabina y está cortado
    xc = cx + r
    c.linea([(xc, cy), (xc, 520)], HIELO, 4)
    c.linea([(xc, 600), (xc, 760)], HIELO, 4)
    kc = ent(t, 0.3)
    c.linea([(xc - 26, 545), (xc + 26, 575)], mez(NAR, kc), 6, 1.0)
    c.linea([(xc - 26, 575), (xc + 26, 545)], mez(NAR, kc), 6, 1.0)
    caida = suave(tramo(t, 0.2, dur)) * 120
    cabina(c, xc, 760 + caida, 150, 170, BLANCO, 5)
    c.linea([(xc, 600 + caida * 0.6), (xc, 760 + caida)], HIELO, 4)
    if t > 0.8:
        c.texto((1120, 300), "never feels", FT, 60, "Bold", mez(BLANCO, ent(t, 0.8)), ancla="lm")
        c.texto((1120, 375), "you falling", FT, 60, "Bold", mez(BLANCO, ent(t, 0.8)), ancla="lm")
    return c.salida(t, dur)


# ---------------------------------------------------------------- g17 · el aire no alcanza a salir y empuja
def g17(t):
    import random as _r
    c = Lienzo()
    dur = DUR["g17"]
    cx, ancho, top, fondo = 960, 300, 140, 960
    c.linea([(cx - ancho / 2 - 12, top), (cx - ancho / 2 - 12, fondo)], BLANCO, 5)
    c.linea([(cx + ancho / 2 + 12, top), (cx + ancho / 2 + 12, fondo)], BLANCO, 5)
    c.linea([(cx - ancho / 2 - 12, fondo), (cx + ancho / 2 + 12, fondo)], BLANCO, 5)
    baja = suave(tramo(t, 0.0, dur)) * 260
    yc, hc = 220 + baja, 190
    c.caja(cx - ancho / 2, yc, cx + ancho / 2, yc + hc, out=BLANCO, w=5, r=6)
    # aire: puntos que se apiñan bajo la cabina
    ya, yb = yc + hc + 8, fondo - 8
    rnd = _r.Random(7)
    n = 140
    for i in range(n):
        u, v = rnd.random(), rnd.random()
        x = cx - ancho / 2 + 10 + u * (ancho - 20)
        y = lerp(ya, yb, v ** 0.8)
        y += 3 * math.sin(t * 6 + i)
        c.elipse(x, y, 4, 4, fill=mez(HIELO, 0.5 + 0.5 * ent(t, 0.2)))
    # apenas un hilo de aire se escapa por las rendijas a los lados
    k = ent(t, 0.6)
    for sg in (-1, 1):
        xg = cx + sg * (ancho / 2 + 6)
        for j in range(3):
            fase = (t * 1.4 + j / 3) % 1.0
            yy = yc + hc - fase * (hc + 60)
            c.linea([(xg, yy + 16), (xg, yy - 16)], mez(HIELO, k * (1 - fase) * 0.9), 3)
    # empuja de vuelta: flechas naranjas contra el piso de la cabina, cada vez más grandes
    p = tramo(t, 1.6, dur)
    if p > 0:
        for dx in (-90, 0, 90):
            largo = 30 + 70 * p
            y0 = yc + hc + 18 + largo
            c.linea([(cx + dx, y0), (cx + dx, yc + hc + 14)], mez(NAR, ent(t, 1.6)), 6, 0.8)
            c.linea([(cx + dx - 16, yc + hc + 32), (cx + dx, yc + hc + 14), (cx + dx + 16, yc + hc + 32)], mez(NAR, ent(t, 1.6)), 6, 0.8)
    c.texto((cx - ancho / 2 - 60, 640), "can't get out", FS, 46, "Medium", mez(HIELO, ent(t, 0.6)), ancla="rm")
    if t > 1.6:
        c.texto((cx + ancho / 2 + 60, 560), "it pushes back", FT, 60, "Bold", mez(NAR, ent(t, 1.6)), ancla="lm")
    return c.salida(t, dur)


CLIPS = {"g01": g01, "g02": g02, "g03": g03, "g04": g04, "g05": g05, "g06": g06, "g07": g07, "g08": g08, "g09": g09,
         "g10": g10, "g11": g11, "g12": g12, "g13": g13, "g14": g14, "g15": g15, "g16": g16, "g17": g17}


# ================================================================ salida
def _cuadro(arg):
    clave, t = arg
    if not DUR:
        cargar_duraciones()
    return CLIPS[clave](t).tobytes()


def hacer(clave, dur, salida, pool):
    n = int(round(dur * FPS))
    salida.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-an", str(salida)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for b in pool.imap(_cuadro, [(clave, i / FPS) for i in range(n)], chunksize=4):
        ff.stdin.write(b)
    ff.stdin.close()
    ff.wait()
    print(f"{salida.name}: {dur}s ({n} cuadros)", flush=True)


def hoja(salida):
    cw, ch, cols = 640, 360, 3
    claves = sorted(TOMAS)
    filas = -(-len(claves) // cols)
    hj = Image.new("RGB", (cw * cols + 10 * (cols + 1), (ch + 34) * filas + 10), (0, 0, 0))
    dd = ImageDraw.Draw(hj)
    for i, k in enumerate(claves):
        im = CLIPS[k](DUR[k] * 0.7)
        x, y = 10 + (i % cols) * (cw + 10), 10 + (i // cols) * (ch + 34)
        hj.paste(im.resize((cw, ch), Image.LANCZOS), (x, y + 28))
        dd.text((x, y + 6), TOMAS[k][0], fill=(255, 255, 255))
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
        CLIPS[args[1][:3]](float(args[2])).save(args[3])
        sys.exit()
    claves = [k for k in sorted(TOMAS) if not args or any(k.startswith(a[:3]) for a in args)]
    with Pool() as pool:
        for k in claves:
            hacer(k, ficha[TOMAS[k][1]], VIDEO / "graficos" / f"{TOMAS[k][0]}.mp4", pool)
