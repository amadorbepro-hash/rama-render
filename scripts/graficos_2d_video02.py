"""Insertos 2D del video 02 (motor a reaccion), estilo "plano tecnico animado" del video 01.

Uso (desde cualquier carpeta):
  python graficos_2d_video02.py                 -> los 32 mp4 en videos/02_motor_reaccion/graficos/
  python graficos_2d_video02.py g07 g12         -> solo esos (por prefijo)
  python graficos_2d_video02.py --hoja SALIDA   -> hojas de contacto (un cuadro por inserto)
Variable ESC=1 para pruebas rapidas (por defecto 2, supermuestreo).
Duraciones y rutas salen de render/escenas/fichas/video02_motor_v2.json (tomas con "video").
Cifras: solo de videos/02_motor_reaccion/datos.md y graficos_2d.md.
Helpers copiados de graficos_2d_7min.py (que no se toca).
"""
import json
import math
import os
import random
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[2]
VIDEO = RAIZ / "videos" / "02_motor_reaccion"
FICHA = RAIZ / "render" / "escenas" / "fichas" / "video02_motor_v2.json"
F_T = str(RAIZ / "identidad" / "fuentes" / "Merriweather.ttf")
F_S = str(RAIZ / "identidad" / "fuentes" / "Roboto.ttf")

FPS = 24
ESC = int(os.environ.get("ESC", "2"))
W, H = 1920 * ESC, 1080 * ESC
# Paleta D: negro como el 3D. El color significa algo:
#   azul hielo = frio (aire frio, bypass, ventilador); naranja/ambar = calor (llama, gas, temperaturas, metal al rojo);
#   blanco = cifras y texto; gris = secundario y metal.
FONDO = (9, 11, 15)
REJILLA = (16, 19, 25)
CIAN = (110, 170, 245)
BLANCO = (240, 242, 245)
NARANJA = (240, 120, 60)
AMBAR = (255, 186, 82)
GRIS = (130, 138, 150)
METAL = (168, 176, 190)
ROJO = (214, 60, 52)
GR = 1.6  # multiplicador global del grosor de linea


def fuente(ruta, tam, peso):
    f = ImageFont.truetype(ruta, int(tam * ESC))
    f.set_variation_by_name(peso)
    return f


F_STAGE = fuente(F_T, 190, "SemiBold")
F_NUM2 = fuente(F_T, 230, "SemiBold")
F_NUM = fuente(F_T, 140, "SemiBold")
F_MED = fuente(F_T, 96, "SemiBold")
F_TIT = fuente(F_T, 72, "SemiBold")
F_SUB = fuente(F_S, 52, "Medium")
F_DATO = fuente(F_S, 46, "Medium")
F_DATO_B = fuente(F_S, 50, "SemiBold")
F_ROT = fuente(F_S, 40, "SemiBold")
F_CHICO = fuente(F_S, 34, "Medium")
F_FUENTE = fuente(F_S, 24, "Regular")


# ---------------------------------------------------------------- curvas y color
def tramo(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def suave(x):
    return x * x * (3 - 2 * x)


def rebote(x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    c = 1.6
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def sal(x):
    return 1 - (1 - x) ** 3


def ap(t, a, dur=0.4):
    """Entrada decidida: arranca rapido y asienta (ease-out)."""
    return sal(tramo(t, a, a + dur * 0.8))


def mezcla(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def A(color, k):
    return mezcla(FONDO, color, max(0.0, min(1.0, k)))


def e(v):
    return int(v * ESC)


def cuenta(v0, v1, t, a, b):
    return v0 + (v1 - v0) * suave(tramo(t, a, b))


# ---------------------------------------------------------------- primitivas
def lienzo():
    img = Image.new("RGB", (W, H), FONDO)
    d = ImageDraw.Draw(img)
    paso = e(60)
    for x in range(0, W, paso):
        d.line(((x, 0), (x, H)), fill=REJILLA, width=ESC)
    for y in range(0, H, paso):
        d.line(((0, y), (W, y)), fill=REJILLA, width=ESC)
    return img, d


def brillo(img, fuerza=0.9):
    """Resplandor tipo bloom: solo lo de color (saturado) se desenfoca y se suma encima."""
    import numpy as np
    from PIL import ImageFilter
    a = np.asarray(img).astype(np.float32)
    sat = a.max(axis=2) - a.min(axis=2)
    m = np.clip((sat - 40) / 120.0, 0, 1)[..., None]
    col = Image.fromarray((a * m).astype(np.uint8))
    out = a.copy()
    for div, rad, peso in ((4, 5, 0.9), (8, 9, 0.8)):
        pq = col.resize((img.width // div, img.height // div), Image.BILINEAR).filter(ImageFilter.GaussianBlur(rad))
        pq = pq.resize(img.size, Image.BICUBIC)
        out += np.asarray(pq).astype(np.float32) * peso * fuerza
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def texto(d, xy, t, f, color, ancla="la"):
    d.text((e(xy[0]), e(xy[1])), t, font=f, fill=color, anchor=ancla)


def texto_multi(d, xy, trozos, f, ancla_y="m"):
    """Trozos [(texto, color)] centrados en xy."""
    anchos = [d.textlength(s, font=f) / ESC for s, _ in trozos]
    x = xy[0] - sum(anchos) / 2
    for (s, c), a in zip(trozos, anchos):
        d.text((e(x), e(xy[1])), s, font=f, fill=c, anchor="l" + ancla_y)
        x += a


def fuente_dato(d, t, t0, s):
    texto(d, (60, 1040), "Source: " + s, F_FUENTE, A(GRIS, ap(t, t0, 0.6) * 0.8), "ls")


def linea(d, p0, p1, k, color, ancho):
    k = min(1.0, k)
    if k <= 0:
        return
    p = (p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k)
    d.line(((e(p0[0]), e(p0[1])), (e(p[0]), e(p[1]))), fill=color, width=e(ancho * GR))
    r = e(ancho * GR) // 2
    if r > 1:
        for q in (p0, p):
            d.ellipse((e(q[0]) - r, e(q[1]) - r, e(q[0]) + r, e(q[1]) + r), fill=color)


def polilinea(d, pts, k, color, ancho):
    """Dibuja la poligonal hasta la fraccion k de su largo."""
    if k <= 0:
        return
    tramos = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    quedan = min(1.0, k) * sum(tramos)
    for i, L in enumerate(tramos):
        if quedan <= 0:
            break
        linea(d, pts[i], pts[i + 1], min(1.0, quedan / L) if L else 1, color, ancho)
        quedan -= L


def rayas(d, p0, p1, color, ancho, fase=0.0, seg=22, hueco=16):
    """Linea discontinua que se puede desplazar con `fase` (px)."""
    L = math.dist(p0, p1)
    if L == 0:
        return
    ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
    s = -(fase % (seg + hueco))
    while s < L:
        a, b = max(s, 0), min(s + seg, L)
        if b > a:
            d.line(((e(p0[0] + ux * a), e(p0[1] + uy * a)), (e(p0[0] + ux * b), e(p0[1] + uy * b))),
                   fill=color, width=e(ancho * GR))
        s += seg + hueco


def caja(d, x0, y0, x1, y1, k, color, ancho=3):
    lados = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
    for i, (a, b) in enumerate(lados):
        linea(d, a, b, k * 4 - i, color, ancho)


def flecha(d, p0, p1, color, ancho=4, punta=18, k=1.0):
    if k <= 0:
        return
    q = (p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k)
    linea(d, p0, q, 1, color, ancho)
    if k < 0.15:
        return
    ang = math.atan2(q[1] - p0[1], q[0] - p0[0])
    pts = [q, (q[0] - punta * math.cos(ang - 0.45), q[1] - punta * math.sin(ang - 0.45)),
           (q[0] - punta * math.cos(ang + 0.45), q[1] - punta * math.sin(ang + 0.45))]
    d.polygon([(e(x), e(y)) for x, y in pts], fill=color)


def persona(d, cx, piso, alto, color, ancho=4):
    r = alto * 0.11
    cab = (cx, piso - alto + r)
    d.ellipse((e(cab[0] - r), e(cab[1] - r), e(cab[0] + r), e(cab[1] + r)), outline=color, width=e(ancho * GR))
    cuello, cadera = piso - alto + 2 * r, piso - alto * 0.45
    linea(d, (cx, cuello), (cx, cadera), 1, color, ancho)
    linea(d, (cx, cuello + alto * 0.08), (cx - alto * 0.18, cadera - alto * 0.02), 1, color, ancho)
    linea(d, (cx, cuello + alto * 0.08), (cx + alto * 0.18, cadera - alto * 0.02), 1, color, ancho)
    linea(d, (cx, cadera), (cx - alto * 0.12, piso), 1, color, ancho)
    linea(d, (cx, cadera), (cx + alto * 0.12, piso), 1, color, ancho)


def circulo(d, cx, cy, r, color, ancho=3, k=1.0, relleno=None):
    if relleno is not None:
        d.ellipse((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), fill=relleno)
    if k >= 1:
        d.ellipse((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), outline=color, width=e(ancho * GR))
    elif k > 0:
        d.arc((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), -90, -90 + 360 * k, fill=color, width=e(ancho * GR))


def polar(cx, cy, r, a):
    return (cx + r * math.cos(a), cy + r * math.sin(a))


def ventilador(d, cx, cy, r, ang, n, color, ancho=3, k=1.0, relleno=0.32):
    circulo(d, cx, cy, r, color, ancho, k, relleno=mezcla(FONDO, color, 0.08) if k >= 1 else None)
    if k < 1:
        return
    for i in range(n):
        a = ang + 2 * math.pi * i / n
        pts = [polar(cx, cy, r * 0.15, a), polar(cx, cy, r * 0.93, a + 0.38),
               polar(cx, cy, r * 0.93, a + 0.38 + 2.6 / n), polar(cx, cy, r * 0.15, a + 0.16)]
        d.polygon([(e(x), e(y)) for x, y in pts], fill=mezcla(FONDO, color, relleno), outline=color,
                  width=e(ancho * GR * 0.6))
    circulo(d, cx, cy, r * 0.15, color, ancho, relleno=mezcla(FONDO, color, 0.55))


def cota(d, p0, p1, k, color, ancho=3, marca=24):
    """Linea de cota con topes en los extremos; horizontal o vertical."""
    linea(d, p0, p1, k, color, ancho)
    horiz = abs(p1[1] - p0[1]) < abs(p1[0] - p0[0])
    for p, kk in ((p0, 1 if k > 0 else 0), (p1, 1 if k >= 1 else 0)):
        if kk:
            a = (p[0], p[1] - marca / 2) if horiz else (p[0] - marca / 2, p[1])
            b = (p[0], p[1] + marca / 2) if horiz else (p[0] + marca / 2, p[1])
            linea(d, a, b, 1, color, ancho)


# ---------------------------------------------------------------- piezas comunes del video 02
ETAPAS = ["FAN", "COMPRESSOR", "FIRE", "TURBINE", "NOZZLE"]


def tarjeta_etapa(t, n, t0):
    img, d = lienzo()
    k = ap(t, t0, 0.4)
    texto(d, (960, 350 + (1 - k) * 24), f"STAGE {n}", F_STAGE, A(BLANCO, k), "mm")
    texto(d, (960, 520 + (1 - k) * 24), "THE " + ETAPAS[n - 1], F_TIT, A(METAL, k * 0.9), "mm")
    w, sep, x0 = 290, 40, 130
    for i, nom in enumerate(ETAPAS):
        x = x0 + i * (w + sep)
        kb = ap(t, t0 + 0.05 + i * 0.05, 0.4)
        if i + 1 < n:
            col = METAL
        elif i + 1 == n:
            col = NARANJA
        else:
            col = GRIS
        caja(d, x, 680, x + w, 780, kb, A(col, 1), 4 if i + 1 == n else 3)
        if i + 1 == n:
            kf = ap(t, t0 + 0.3, 0.9)
            d.rectangle((e(x + 4), e(682), e(x + 4 + (w - 8) * kf), e(778)), fill=mezcla(FONDO, NARANJA, 0.28))
        texto(d, (x + w / 2, 730), nom, F_ROT, A(BLANCO if i + 1 <= n else GRIS, kb), "mm")
        if i < 4:
            linea(d, (x + w, 730), (x + w + sep, 730), kb, A(GRIS, 0.8), 3)
    return img


# casilla: (nombre, vacio, valor, color, t_on, sub, t_caja)
def escalera(d, t, cells, t_caja=0.0):
    xs, w, hs, base = [250, 760, 1270], 400, [250, 350, 450], 880
    for i, (nom, vacio, valor, col, t_on, sub) in enumerate(cells):
        x, h = xs[i], hs[i]
        top = base - h
        kb = ap(t, t_caja + i * 0.1, 0.5)
        lleno = ap(t, t_on, 0.3) if t_on is not None else 0.0
        c_borde = mezcla(A(GRIS, 1), A(col, 1), lleno) if lleno else GRIS
        caja(d, x, top, x + w, base, kb, A(c_borde, 1), 4)
        if lleno and col == NARANJA:
            d.rectangle((e(x + 4), e(top + 4), e(x + w - 4), e(base - 4)),
                        fill=mezcla(FONDO, NARANJA, 0.14 * lleno))
        texto(d, (x + w / 2, top + 45), nom, F_ROT, A(BLANCO if lleno else GRIS, kb), "mm")
        yv = top + 45 + (base - top - 45) / 2
        if sub and lleno:
            yv -= 25
        if lleno < 1:
            texto(d, (x + w / 2, yv), vacio, F_MED, A(GRIS, kb * (1 - lleno)), "mm")
        if lleno > 0:
            texto(d, (x + w / 2, yv + (1 - lleno) * 14), valor, F_MED if len(valor) < 11 else F_TIT,
                  A(NARANJA if "°C" in valor else BLANCO, lleno), "mm")
            if sub:
                for j, linea_s in enumerate(sub.split("\n")):
                    texto(d, (x + w / 2, yv + 70 + j * 34), linea_s, F_CHICO, A(BLANCO, lleno * 0.9), "mm")
    # peldanos: linea que une las casillas
    for i in range(2):
        linea(d, (xs[i] + w, base - hs[i]), (xs[i + 1], base - hs[i]), ap(t, t_caja + 0.3, 0.5), A(GRIS, 0.7), 3)
    linea(d, (200, base), (1720, base), ap(t, t_caja, 0.6), A(GRIS, 0.8), 3)


# ---------------------------------------------------------------- corte del motor
MX0, MX1, MCY, MHH = 250, 1700, 480, 250
STG = [(0.0, 0.2), (0.2, 0.42), (0.42, 0.58), (0.58, 0.8), (0.8, 1.0)]


def cowl(u):
    return 1.0 - 0.22 * suave(tramo(u, 0.2, 0.62)) - 0.2 * suave(tramo(u, 0.62, 1.0))


def nucleo(u):
    return 0.30 + 0.07 * suave(tramo(u, 0.12, 0.42)) - 0.22 * suave(tramo(u, 0.72, 1.0))


def mx(u):
    return MX0 + u * (MX1 - MX0)


# ---------------------------------------------------------------- termometro
# ================================================================ INSERTOS
def g01(t):
    img, d = lienzo()
    k = ap(t, 0.0, 0.2)
    # contador que no se decide
    cand = ["??%", "7?%", "?4%", "??%", "6?%", "?9%", "8?%", "??%", "?2%", "5?%"]
    s = cand[int(t * 9) % len(cand)] if t < 1.0 else "??%"  # termina en ??% (control visual)
    pul = 1 + 0.03 * math.sin(t * 14)
    texto(d, (960, 470), s, fuente(F_T, 260 * pul, "SemiBold"), A(NARANJA, k), "mm")
    texto(d, (960, 650), "of the push", F_DATO, A(BLANCO, ap(t, 0.4, 0.4) * 0.9), "mm")
    linea(d, (700, 705), (700 + 520 * ap(t, 0.5, 0.9), 705), 1, A(GRIS, 0.7), 2)
    return img


def g04(t):
    img, d = lienzo()
    tiempos = [0.3, 1.0, 1.6, 2.2, 2.9]
    res = {}
    for i, ta in enumerate(tiempos):
        k = ap(t, ta, 0.35)
        if k > 0:
            actual = i == max(j for j, x in enumerate(tiempos) if t >= x)
            res[i] = (NARANJA if actual else METAL, k if actual else 0.45)
    motor(d, ap(t, 0.0, 0.5), res)
    rotulos_etapas(d, t, [x for x in tiempos if t >= x], y=MCY + MHH + 90)
    return img


def g05(t):
    img, d = lienzo()
    escalera(d, t, [("SQUEEZE", "×?", "", GRIS, None, None), ("HEAT", "? °C", "", GRIS, None, None),
                    ("PUSH", "?", "", GRIS, None, None)], t_caja=0.0)
    # cada casilla "se enciende": aparece su signo ? en el segundo de la voz
    for i, ta in enumerate((0.2, 1.3, 2.4)):
        k = ap(t, ta, 0.35)
        x = [250, 760, 1270][i] + 200
        circulo(d, x, 880 - [250, 350, 450][i] - 36, 14 * rebote(tramo(t, ta, ta + 0.35)), NARANJA, 3)
        del k
    return img


def g06(t):
    return tarjeta_etapa(t, 1, 0.3)


def g11(t):
    return tarjeta_etapa(t, 2, 0.2)


def g15(t):
    return tarjeta_etapa(t, 3, 0.3)


def g19(t):
    return tarjeta_etapa(t, 4, 0.2)


def g28(t):
    return tarjeta_etapa(t, 5, 0.3)


def g10(t):
    img, d = lienzo()
    for i in range(11):
        x = 960 - 5 * 120 + i * 120
        k = ap(t, i * 0.025, 0.2)
        if i == 5:
            kk = ap(t, 0.3, 0.5)
            y = 470 - 130 * kk
            circulo(d, x, y, 36, NARANJA, 4, relleno=mezcla(FONDO, NARANJA, 0.5))
        else:
            circulo(d, x, 470, 36, A(CIAN, k), 4)
    texto_multi(d, (960, 780), [("1", A(NARANJA, ap(t, 0.5, 0.3))), (" in 11", A(BLANCO, ap(t, 0.6, 0.3)))],
                fuente(F_T, 150, "SemiBold"))
    return img


def g14(t):
    img, d = lienzo()
    rnd = random.Random(11)
    kk = suave(tramo(t, 0.5, 2.3))
    # espacio de uno: cuadro discontinuo al centro
    cx, cy, lado = 960, 520, 200
    pul = 0.0
    for i in range(60):
        x0, y0 = rnd.uniform(160, 1760), rnd.uniform(220, 880)
        c, r = i % 10, i // 10
        x1 = cx - lado / 2 + 14 + c * (lado - 28) / 9
        y1 = cy - lado / 2 + 14 + r * (lado - 28) / 5
        k = max(0.0, min(1.0, kk * 1.15 - 0.15 * (i / 59)))
        x, y = x0 + (x1 - x0) * suave(k), y0 + (y1 - y0) * suave(k)
        rad = 30 + (7 - 30) * suave(k)
        circulo(d, x, y, rad, A(CIAN, 1), 2)
    kb = ap(t, 1.4, 0.6)
    rayas(d, (cx - lado / 2 - 14, cy - lado / 2 - 14), (cx + lado / 2 + 14, cy - lado / 2 - 14), A(NARANJA, kb), 3)
    rayas(d, (cx + lado / 2 + 14, cy - lado / 2 - 14), (cx + lado / 2 + 14, cy + lado / 2 + 14), A(NARANJA, kb), 3)
    rayas(d, (cx + lado / 2 + 14, cy + lado / 2 + 14), (cx - lado / 2 - 14, cy + lado / 2 + 14), A(NARANJA, kb), 3)
    rayas(d, (cx - lado / 2 - 14, cy + lado / 2 + 14), (cx - lado / 2 - 14, cy - lado / 2 - 14), A(NARANJA, kb), 3)
    texto(d, (960, 130), "60 puffs of air", F_TIT, A(BLANCO, ap(t, 0.0, 0.4)), "mm")
    texto_multi(d, (960, 880), [("into the space of ", A(BLANCO, ap(t, 1.6, 0.4))), ("1", A(NARANJA, ap(t, 2.2, 0.3)))],
                F_MED)
    return img


def g18(t):
    img, d = lienzo()
    escalera(d, t, [cel_squeeze(0.0), cel_heat(0.3), cel_push(None)], t_caja=0.0)
    return img


def g24(t):
    img, d = lienzo()
    k = ap(t, 0.3, 0.3)
    texto(d, (960, 270), "TWO THINGS KEEP THE BLADE SOLID", F_ROT, A(GRIS, ap(t, 0.0, 0.3)), "mm")
    GR = mezcla(GRIS, BLANCO, 0.35)
    for i, s in enumerate(("1 · CERAMIC COATING", "2 · TINY HOLES")):
        y = 460 + i * 140
        caja(d, 480, y - 52, 1440, y + 52, k, A(GR, 1), 3)
        texto(d, (960, y), s, F_MED, A(GR, k), "mm")
    return img


def g31(t):
    img, d = lienzo()
    escalera(d, t, [cel_squeeze(3.3), cel_heat(None), cel_push(None)], t_caja=0.0)
    k = rebote(tramo(t, 1.0, 1.4))
    if k > 0:
        texto_multi(d, (960, 180), [("1", A(NARANJA, 1)), (" in 11", A(BLANCO, 1))], fuente(F_T, 120 * (0.8 + 0.2 * k), "SemiBold"))
        texto(d, (960, 290), "of the air goes through the core", F_DATO, A(GRIS, ap(t, 1.2, 0.4)), "mm")
    return img


def g32(t):
    img, d = lienzo()
    escalera(d, t, [cel_squeeze(0.0), cel_heat(0.0), cel_push(1.0, largo=True)], t_caja=0.0)
    return img


# ---------------------------------------------------------------- casillas de la escalera (color = significado)
def cel_squeeze(t_on, col=None):
    return ("SQUEEZE", "×?", "×60", METAL, t_on, None)


def cel_heat(t_on, col=None):
    return ("HEAT", "? °C", "~1,400 °C", NARANJA, t_on, None)


def cel_push(t_on, col=None, largo=False):
    if largo:
        return ("PUSH", "?", "≥ 3/4", NARANJA, t_on, "from air that never\ntouched the fire")
    return ("PUSH", "?", "?", NARANJA, t_on, None)


def hud(d, t, cells, y=915, t_caja=0.0):
    """La escalera en version compacta (una fila) para usarla bajo otro grafico."""
    w, sep = 580, 30
    x0 = (1920 - (3 * w + 2 * sep)) / 2
    for i, (nom, vacio, valor, col, t_on, sub) in enumerate(cells):
        x = x0 + i * (w + sep)
        kb = ap(t, t_caja + i * 0.1, 0.4)
        lleno = ap(t, t_on, 0.3) if t_on is not None else 0.0
        c = mezcla(GRIS, col, lleno)
        caja(d, x, y, x + w, y + 110, kb, A(c, 1), 3)
        if lleno:
            d.rectangle((e(x + 4), e(y + 4), e(x + w - 4), e(y + 106)), fill=mezcla(FONDO, col, 0.18 * lleno))
        texto(d, (x + 26, y + 55), nom, F_ROT, A(BLANCO if lleno else GRIS, kb), "lm")
        cv = NARANJA if "°C" in valor else BLANCO
        texto(d, (x + w - 26, y + 55), valor if lleno > 0.5 else vacio, F_DATO_B, A(cv if lleno > 0.5 else GRIS, kb), "rm")


# ---------------------------------------------------------------- corte del motor
def motor(d, k, resalte=None, grosor=4.5, color=METAL):
    """Corte lateral. resalte: {etapa(0-4): (color, intensidad)}"""
    resalte = resalte or {}
    for i, (c, a) in resalte.items():
        u0, u1 = STG[i]
        us = [u0 + (u1 - u0) * j / 12 for j in range(13)]
        arriba = [(mx(u), MCY - MHH * cowl(u)) for u in us]
        abajo = [(mx(u), MCY + MHH * cowl(u)) for u in reversed(us)]
        d.polygon([(e(x), e(y)) for x, y in arriba + abajo], fill=mezcla(FONDO, c, 0.42 * a))
    us = [j / 50 for j in range(51)]
    sup = [(mx(u), MCY - MHH * cowl(u)) for u in us]
    inf = [(mx(u), MCY + MHH * cowl(u)) for u in us]
    polilinea(d, sup, k, A(color, 1), grosor)
    polilinea(d, inf, k, A(color, 1), grosor)
    kn = tramo(k, 0.3, 1.0)
    if kn > 0:
        u_n = [0.12 + (1 - 0.12) * j / 40 for j in range(41)]
        polilinea(d, [(mx(u), MCY - MHH * nucleo(u)) for u in u_n], kn, A(color, 1), grosor)
        polilinea(d, [(mx(u), MCY + MHH * nucleo(u)) for u in u_n], kn, A(color, 1), grosor)
        gl = A(color, 0.7 * kn)
        # fan (aspas largas), compresor, camara, turbina, tobera
        linea(d, (mx(0.09), MCY - MHH * 0.97), (mx(0.09), MCY + MHH * 0.97), 1, gl, 4)
        for j in range(7):
            u = 0.22 + j * 0.03
            h = MHH * nucleo(u) * 0.8
            linea(d, (mx(u), MCY - h), (mx(u), MCY + h), 1, gl, 2)
        caja(d, mx(0.44), MCY - MHH * 0.34, mx(0.56), MCY + MHH * 0.34, 1, gl, 2)
        for j in range(5):
            u = 0.6 + j * 0.035
            h = MHH * nucleo(u) * 0.85
            linea(d, (mx(u), MCY - h), (mx(u), MCY + h), 1, gl, 2)
        linea(d, (mx(0.12), MCY), (mx(0.98), MCY), 1, A(color, 0.3 * kn), 2)


def rotulos_etapas(d, t, tiempos, y=MCY + MHH + 80):
    for i, ta in enumerate(tiempos):
        k = ap(t, ta, 0.3)
        if k <= 0:
            continue
        u0, u1 = STG[i]
        actual = (i == len(tiempos) - 1) or t < tiempos[i + 1]
        texto(d, ((mx(u0) + mx(u1)) / 2, y), ETAPAS[i], F_ROT, A(NARANJA if actual else GRIS, k), "mm")


# ---------------------------------------------------------------- termometro
def termo(d, x, ytop, ybot, tmin, tmax, paso, k_fluido, temp, col=None, escala=1.0):
    """Termometro vertical grande. Devuelve la funcion T->y. El liquido es calor: naranja."""
    col = col or NARANJA

    def y(T):
        return ybot - (T - tmin) / (tmax - tmin) * (ybot - ytop)
    k = escala
    vidrio = A(METAL, k)
    d.rounded_rectangle((e(x - 46), e(ytop - 24), e(x + 46), e(ybot + 30)), radius=e(46), outline=vidrio, width=e(4 * GR))
    circulo(d, x, ybot + 80, 84, vidrio, 4, k=k)
    d.rectangle((e(x - 44), e(ybot + 10), e(x + 44), e(ybot + 36)), fill=FONDO)
    if k_fluido > 0:
        yt = y(min(temp, tmax))
        d.rectangle((e(x - 22), e(yt), e(x + 22), e(ybot + 60)), fill=A(col, k_fluido))
        circulo(d, x, ybot + 80, 64, col, 3, relleno=A(col, k_fluido))
    T = tmin
    while T <= tmax + 0.1:
        yy = y(T)
        linea(d, (x - 46, yy), (x - 84, yy), k, A(METAL, 0.8), 3)
        texto(d, (x - 100, yy), f"{int(T):,}", F_CHICO, A(GRIS, k), "rm")
        T += paso
    return y


def titulo(d, t, s, y=95, a=0.0):
    k = ap(t, a, 0.4)
    texto(d, (960, y + (1 - k) * 20), s, F_TIT, A(BLANCO, k), "mm")


# ================================================================ INSERTOS NUEVOS (paleta D)
def g02(t):
    img, d = lienzo()
    cx, cy, r = 960, 390, 300
    kc = ap(t, 0.0, 0.5)
    ventilador(d, cx, cy, r, t * 1.6, 18, CIAN, 3, k=kc)
    yc = cy + r + 70
    kd = tramo(t, 0.25, 1.0)
    cota(d, (cx - r, yc), (cx - r + 2 * r * sal(kd), yc), kd, A(BLANCO, 1), 4, marca=36)
    for xx in (cx - r, cx + r):
        linea(d, (xx, cy + r - 20), (xx, yc + 18), ap(t, 0.15, 0.3), A(GRIS, 0.8), 2)
    k1 = ap(t, 0.8, 0.3)
    texto_multi(d, (960, 905 + (1 - k1) * 20), [("134 in", A(BLANCO, k1)), ("   ≈ 3.4 m", A(GRIS, ap(t, 1.0, 0.3)))],
                F_NUM)
    return img


def g03(t):
    img, d = lienzo()
    cx, cy, r = 600, 520, 320
    piso = cy + r
    ventilador(d, cx, cy, r, t * 1.2, 18, CIAN, 3)
    linea(d, (140, piso), (1780, piso), 1, A(GRIS, 0.6), 2)
    alto = 330
    ks = ap(t, 0.1, 0.4)
    px = 1240 + (1 - ks) * 300
    persona(d, px, piso, alto, A(BLANCO, ks), 5)
    texto(d, (px, piso + 50), "1.75 m", F_DATO, A(BLANCO, ks), "mm")
    kg = ap(t, 1.0, 0.4)
    if kg > 0:
        persona(d, px, piso - alto - 4, alto, A(GRIS, kg * 0.8), 5)
        rayas(d, (px - 150, piso - 2 * alto - 8), (px + 150, piso - 2 * alto - 8), A(GRIS, kg), 3)
    kf = ap(t, 1.7, 0.4)
    if kf > 0:
        texto(d, (1640 + (1 - kf) * 40, piso - alto - 4), "≈ 2×", F_NUM2, A(BLANCO, kf), "mm")
    return img


def g07(t):
    img, d = lienzo()
    v = cuenta(0, 2510, t, 0.2, 3.4)
    ang = 7.0 * (0.25 * (t ** 2) if t < 1.5 else 0.5625 + (t - 1.5) * 1.5) * 0.9
    ventilador(d, 520, 500, 340, ang, 10, CIAN, 3)
    k = ap(t, 0.0, 0.3)
    texto(d, (1340, 420 + (1 - k) * 20), f"{int(round(v)):,}", F_NUM2 if False else fuente(F_T, 270, "SemiBold"), A(BLANCO, k), "mm")
    texto(d, (1340, 600), "RPM", F_MED, A(BLANCO, 0.9), "mm")
    texto(d, (1340, 700), "GE figure", F_DATO, A(GRIS, ap(t, 0.5, 0.5)), "mm")
    texto(d, (520, 900), "FAN", F_SUB, A(CIAN, 1), "mm")
    fuente_dato(d, t, 0.3, "GE Aerospace, GE9X engine page")
    return img


def g08(t):
    img, d = lienzo()
    titulo(d, t, "Rolls-Royce Trent XWB", 85)
    bx0, by0, bx1, by1 = 400, 190, 1240, 770
    caja(d, bx0, by0, bx1, by1, ap(t, 0.0, 0.5), A(CIAN, 1), 4)
    d.rectangle((e(bx0 + 4), e(by0 + 4), e(bx1 - 4), e(by1 - 4)), fill=mezcla(FONDO, CIAN, 0.06 * ap(t, 0, 0.5)))
    texto(d, ((bx0 + bx1) / 2, by0 - 0), "", F_DATO_B, BLANCO)
    ciclos = [(0.2, 1.0), (1.1, 1.9), (2.0, 3.0)]
    cols, filas = 28, 18
    rnd = random.Random(7)
    orden = list(range(cols * filas))
    rnd.shuffle(orden)
    rango = {c: i for i, c in enumerate(orden)}
    f = 0.0
    seg = 0.0
    for a, b in ciclos:
        if a <= t <= b + 0.1:
            f = suave(tramo(t, a, b))
            seg = tramo(t, a, b)
            if t > b and (a, b) != ciclos[-1]:
                f = max(0.0, 1 - (t - b) / 0.1)
    if t > ciclos[-1][1]:
        f, seg = 1.0, 1.0
    for c in range(cols):
        for r in range(filas):
            if rango[c * filas + r] / (cols * filas) < f:
                x = bx0 + 34 + c * (bx1 - bx0 - 68) / (cols - 1)
                y = by0 + 34 + r * (by1 - by0 - 68) / (filas - 1)
                circulo(d, x, y, 11, A(CIAN, 1), 2, relleno=A(CIAN, 0.6))
    ktt = ap(t, 0.2, 0.3)
    texto(d, ((bx0 + bx1) / 2, by1 + 50), "1 tonne", F_SUB, A(BLANCO, ktt), "mm")
    # reloj de 1 s
    texto(d, (1330, 400), "1 s", F_MED, A(BLANCO, 1), "lm")
    d.rectangle((e(1330), e(470), e(1330 + 440), e(494)), outline=A(GRIS, 1), width=e(3))
    d.rectangle((e(1330), e(470), e(1330 + 440 * seg), e(494)), fill=A(BLANCO, 0.9))
    kt = ap(t, 2.0, 0.4)
    texto_multi(d, (960, 940 + (1 - kt) * 20), [("> 1 tonne", A(BLANCO, kt)), (" of air / second", A(GRIS, kt))], F_MED)
    return img


def g09(t):
    img, d = lienzo()
    kf = ap(t, 0.3, 0.6)
    u_n = [0.12 + 0.88 * j / 40 for j in range(41)]
    d.polygon([(e(mx(u)), e(MCY - MHH * nucleo(u))) for u in u_n] + [(e(mx(u)), e(MCY + MHH * nucleo(u))) for u in reversed(u_n)],
              fill=mezcla(FONDO, NARANJA, 0.20 * kf))
    us = [0.09 + 0.91 * j / 40 for j in range(41)]
    for lado in (-1, 1):
        d.polygon([(e(mx(u)), e(MCY + lado * MHH * cowl(u))) for u in us] + [(e(mx(u)), e(MCY + lado * MHH * nucleo(u))) for u in reversed(us) if u >= 0.12] ,
                  fill=mezcla(FONDO, CIAN, 0.13 * kf))
    motor(d, 1.0, None)
    ys = [MHH * f for f in (0.45, 0.58, 0.72, 0.86, 0.97)]
    x0 = 40
    ko = tramo(t, 0.3, 0.9)
    if ko > 0:
        flecha(d, (x0, MCY), (x0 + 420, MCY), A(NARANJA, 1), 9, 30, k=ko)
    i = 0
    for lado in (-1, 1):
        for y in ys:
            a = 1.0 + i * 0.1
            kk = tramo(t, a, a + 0.4)
            if kk > 0:
                flecha(d, (x0, MCY + lado * y), (x0 + 330, MCY + lado * y), A(CIAN, 1), 5, 22, k=kk)
            i += 1
    k2 = ap(t, 0.9, 0.3)
    texto(d, (mx(0.6), MCY + MHH + 55), "core", F_SUB, A(NARANJA, k2), "mm")
    k3 = ap(t, 2.4, 0.3)
    texto(d, (mx(0.2), MCY - MHH - 55), "bypass", F_SUB, A(CIAN, k3), "mm")
    k4 = rebote(tramo(t, 3.4, 3.9))
    if k4 > 0:
        texto_multi(d, (960, 955), [("10", A(CIAN, 1)), (" : ", A(BLANCO, 1)), ("1", A(NARANJA, 1))],
                    fuente(F_T, 170 * (0.8 + 0.2 * k4), "SemiBold"))
    return img


def g12(t):
    img, d = lienzo()
    xs = (500, 1420)
    for i, (nom, x) in enumerate((("FAN", xs[0]), ("CORE", xs[1]))):
        texto(d, (x, 160), nom, F_TIT, A(BLANCO, ap(t, 0.0, 0.3)), "mm")
        col = CIAN if i == 0 else NARANJA
        caja(d, x - 420, 230, x + 420, 640, ap(t, 0.0, 0.5), A(col, 1), 3)
        d.rectangle((e(x - 416), e(234), e(x + 416), e(636)), fill=mezcla(FONDO, col, 0.10 * ap(t, 0.2, 0.4)))
    f200 = fuente(F_T, 210, "SemiBold")
    k = ap(t, 0.0, 0.3)
    texto(d, (xs[0], 395), "2,510", f200, A(BLANCO, k), "mm")
    texto(d, (xs[0], 545), "RPM", F_SUB, A(BLANCO, 0.9 * k), "mm")
    v = cuenta(0, 11119, t, 0.2, 4.0)
    texto(d, (xs[1], 395), f"{int(round(v)):,}", f200, A(BLANCO, 1), "mm")
    texto(d, (xs[1], 545), "RPM", F_SUB, A(BLANCO, 0.9), "mm")
    ventilador(d, xs[0], 770, 105, 0.3, 10, CIAN, 3)
    ventilador(d, xs[1], 770, 105, 6.0 * t * (0.3 + 0.7 * tramo(t, 0.2, 2.0)), 14, NARANJA, 3)
    k = ap(t, 4.0, 0.35)
    texto_multi(d, (960, 975 + (1 - k) * 16), [("≈ 4.4×", A(BLANCO, k)), (" faster", A(GRIS, k))], F_MED)
    fuente_dato(d, t, 0.3, "GE Aerospace, GE9X engine page")
    return img


def g13(t):
    img, d = lienzo()
    cx, cy, R = 960, 470, 370
    kd = ap(t, 0.0, 0.5)
    a0, a1 = math.radians(150), math.radians(390)
    pts = [polar(cx, cy, R, a0 + (a1 - a0) * j / 60) for j in range(61)]
    polilinea(d, pts, kd, A(METAL, 1), 5)
    for v in (1, 10, 20, 30, 40, 50, 60):
        a = a0 + (a1 - a0) * (v - 1) / 59
        linea(d, polar(cx, cy, R, a), polar(cx, cy, R - 34, a), kd, A(METAL, 0.9), 4)
        texto(d, polar(cx, cy, R - 82, a), f"{v}×", F_CHICO, A(GRIS, kd), "mm")
    kv = suave(tramo(t, 0.4, 2.0))
    v = 1 + 59 * kv
    a = a0 + (a1 - a0) * (v - 1) / 59
    # el arco recorrido se llena (acento de calor al comprimir)
    if kv > 0.01:
        recorrido = [polar(cx, cy, R, a0 + (a - a0) * j / 40) for j in range(41)]
        polilinea(d, recorrido, 1, A(BLANCO, 0.85), 9)
        linea(d, (cx, cy), polar(cx, cy, R - 125, a), 1, A(BLANCO, 1), 8)
    circulo(d, cx, cy, 22, A(BLANCO, 1), 4, relleno=A(BLANCO, 1))
    texto(d, (cx - 470, cy + 250), "1× outside", F_CHICO, A(GRIS, ap(t, 0.0, 0.4)), "mm")
    texto(d, (cx, cy + 285), f"×{int(round(v))}" if kv < 1 else "×60", F_NUM2, A(BLANCO, 1 if kv > 0.02 else 0), "mm")
    hud(d, t, [cel_squeeze(2.0), cel_heat(None), cel_push(None)], y=935, t_caja=0.1)
    return img


def g16(t):
    img, d = lienzo()
    cx = 480
    kb = ap(t, 0.0, 0.3)
    caja(d, cx - 150, 230, cx + 150, 700, kb, A(METAL, 1), 4)
    ph = 520 + 100 * math.sin((t - 0.1) * 11) if t > 0.1 else 560
    d.rectangle((e(cx - 143), e(ph - 44), e(cx + 143), e(ph + 44)), fill=mezcla(FONDO, METAL, 0.35 * kb),
                outline=A(BLANCO, kb), width=e(4 * GR))
    linea(d, (cx, ph + 44), (cx, 830), 1, A(BLANCO, kb), 6)
    circulo(d, cx, 860, 34, A(BLANCO, kb), 4)
    ciclo = ((t - 0.1) * 11 / (2 * math.pi)) % 1
    if t > 0.1 and 0.20 < ciclo < 0.40:
        fl = 1 - abs(ciclo - 0.3) / 0.1
        for j in range(8):
            a = j * math.pi / 4 + 0.3
            linea(d, polar(cx, 290, 30, a), polar(cx, 290, 30 + 100 * fl, a), 1, A(NARANJA, fl), 6)
    texto(d, (cx, 970), "CAR: bang, bang, bang", F_DATO_B, A(BLANCO, ap(t, 0.1, 0.3)), "mm")
    kj = ap(t, 1.5, 0.3)
    jx = 1400
    if kj > 0:
        caja(d, jx - 330, 260, jx + 330, 740, kj, A(METAL, 1), 4)
        for j in range(3):
            fase = t * 9 + j * 2
            h = 250 + 20 * math.sin(fase * 1.7) - j * 40
            pts = [(jx - 300, 500 + (j - 1) * 4)]
            for s in range(1, 9):
                u = s / 8
                pts.append((jx - 300 + 600 * u * 0.9, 500 - (h / 2) * math.sin(math.pi * u) * (0.9 + 0.1 * math.sin(fase + s))))
            for s in range(8, -1, -1):
                u = s / 8
                pts.append((jx - 300 + 600 * u * 0.9, 500 + (h / 2) * math.sin(math.pi * u) * (0.9 + 0.1 * math.cos(fase + s))))
            col = (NARANJA, AMBAR, mezcla(AMBAR, BLANCO, 0.55))[j]
            d.polygon([(e(x), e(y)) for x, y in pts], outline=A(col, kj), width=e(3 * GR),
                      fill=mezcla(FONDO, col, 0.38 * kj))
        texto(d, (jx, 970), "JET: one steady flame", F_DATO_B, A(BLANCO, kj), "mm")
    linea(d, (960, 230), (960, 920), ap(t, 1.4, 0.3), A(GRIS, 0.5), 2)
    return img


def g17(t):
    img, d = lienzo()
    titulo(d, t, "gas leaving the flame", 80)
    texto(d, (960, 160), "modern airliner engine", F_DATO, A(GRIS, ap(t, 0.0, 0.4)), "mm")
    T = cuenta(20, 1400, t, 0.3, 4.3)
    ys = termo(d, 600, 250, 800, 0, 1600, 200, ap(t, 0.1, 0.3), T, escala=ap(t, 0.0, 0.4))
    kf = ap(t, 0.3, 0.3)
    yv = ys(min(T, 1400))
    linea(d, (660, yv), (760, yv), kf, A(NARANJA, 1), 4)
    s = f"{int(round(T, -1)):,}" if t < 4.3 else "~1,400"
    f200 = fuente(F_T, 240, "SemiBold")
    texto(d, (780, yv + 30), s, f200, A(NARANJA, kf), "lm")
    texto(d, (780 + d.textlength(s, font=f200) / ESC + 24, yv + 80), "°C", F_MED, A(NARANJA, kf), "lm")
    fuente_dato(d, t, 0.3, "University of Cambridge, DoITPoMS (superalloys)")
    return img


def barra_empuje(d, t, f, x0=220, x1=1700, y0=360, y1=620, col_fan=CIAN, col_core=NARANJA, k=1.0):
    caja(d, x0, y0, x1, y1, k, A(METAL, 1), 4)
    xb = x0 + (x1 - x0) * f
    d.rectangle((e(x0 + 4), e(y0 + 4), e(xb), e(y1 - 4)), fill=mezcla(FONDO, col_fan, 0.38 * k))
    d.rectangle((e(xb), e(y0 + 4), e(x1 - 4), e(y1 - 4)), fill=mezcla(FONDO, col_core, 0.30 * k))
    linea(d, (xb, y0 - 40), (xb, y1 + 40), 1, A(BLANCO, 1), 6)
    texto(d, ((x0 + xb) / 2, (y0 + y1) / 2), "FAN", F_SUB, A(BLANCO, 1), "mm")
    if x1 - xb > 190:
        texto(d, ((xb + x1) / 2, (y0 + y1) / 2), "CORE", F_SUB, A(BLANCO, 1), "mm")
    return xb


def g20(t):
    img, d = lienzo()
    titulo(d, t, "TOTAL THRUST", 265)
    f = 0.72 + 0.12 * math.sin(t * 3.1) + 0.05 * math.sin(t * 7.3 + 1)
    xb = barra_empuje(d, t, f, k=ap(t, 0.0, 0.5))
    texto(d, (xb, 775), "?", F_NUM2, A(BLANCO, 1), "mm")
    k = ap(t, 1.0, 0.4)
    texto(d, (960, 915 + (1 - k) * 18), "depends on the engine", F_SUB, A(BLANCO, k), "mm")
    texto(d, (960, 985 + (1 - k) * 18), "and the phase of flight", F_SUB, A(GRIS, k), "mm")
    return img


def g21(t):
    img, d = lienzo()
    titulo(d, t, "TOTAL THRUST", 265)
    ks = rebote(tramo(t, 0.0, 1.0))
    f = 0.8 + (0.75 - 0.8) * ks + 0.07 * (1 - tramo(t, 0.0, 0.5)) * math.sin(t * 20)
    xb = barra_empuje(d, t, f)
    kt = ap(t, 0.2, 0.4)
    texto_multi(d, (960, 760 + (1 - kt) * 20), [("FAN AIR  ", A(CIAN, kt)), ("≥ 3/4", A(BLANCO, kt))], F_NUM)
    texto(d, (960, 900), "CORE: the rest", F_SUB, A(NARANJA, ap(t, 1.0, 0.4)), "mm")
    ky = ap(t, 0.7, 0.4)
    cota(d, (220, 330), (220 + (xb - 220) * ky, 330), ky, A(BLANCO, 1), 3, marca=30)
    return img


def g22(t):
    img, d = lienzo()
    T = cuenta(1000, 1340, t, 0.3, 2.5)
    ys = termo(d, 480, 230, 800, 1000, 1600, 100, ap(t, 0.0, 0.3), T, escala=ap(t, 0.0, 0.4))
    kl = tramo(t, 2.5, 3.1)
    y = ys(1340)
    if kl > 0:
        linea(d, (540, y), (540 + 1000 * sal(kl), y), 1, A(AMBAR, 1), 6)
        texto(d, (640, y - 50), "superalloy starts to melt", F_SUB, A(BLANCO, kl), "lm")
        texto(d, (640, y + 90), "~1,340 °C", fuente(F_T, 170, "SemiBold"), A(NARANJA, kl), "lm")
    titulo(d, t, "How hot can the metal get?", 90)
    fuente_dato(d, t, 0.5, "BAM, CMSX-4 solidus (1,612 K)")
    return img


def g23(t):
    img, d = lienzo()
    T = 1000 + (1400 - 1000) * sal(tramo(t, 0.2, 1.4))
    ys = termo(d, 480, 230, 800, 1000, 1600, 100, 1.0, T, escala=1.0)
    y13 = ys(1340)
    rayas(d, (540, y13), (1760, y13), A(METAL, 1), 4, fase=t * 20)
    texto(d, (1760, y13 + 36), "alloy melts ~1,340 °C", F_CHICO, A(AMBAR, 1), "rm")
    kb = sal(tramo(t, 0.2, 1.4))
    T = 1000 + (1400 - 1000) * kb
    ytop = ys(T)
    if t > 3.1:
        ytop -= 4 * math.sin((t - 3.1) * 7)
    bx0, bx1 = 820, 1220
    d.rectangle((e(bx0), e(ytop), e(bx1), e(800)), fill=mezcla(FONDO, NARANJA, 0.45), outline=NARANJA, width=e(4 * GR))
    if T > 1340:
        al = 0.6 + (0.12 * math.sin((t - 3.1) * 7) if t > 3.1 else 0)
        d.rectangle((e(bx0 + 6), e(ytop + 6), e(bx1 - 6), e(y13)), fill=mezcla(FONDO, ROJO, min(1, al + 0.25)))
    texto(d, ((bx0 + bx1) / 2, 880), "GAS", F_SUB, A(BLANCO, kb), "mm")
    texto(d, (bx1 + 40, ytop - 15), "GAS ~1,400 °C", F_SUB, A(NARANJA, ap(t, 1.1, 0.3)), "lm")
    titulo(d, t, "Gas hotter than the metal melts", 90)
    return img


def g25(t):
    img, d = lienzo()
    x_g, x_c, x_m, x_f, y0, y1 = 200, 830, 1010, 1720, 290, 820
    kg = ap(t, 0.0, 0.4)
    d.rectangle((e(x_g), e(y0), e(x_c), e(y1)), fill=mezcla(FONDO, NARANJA, 0.22 * kg))
    d.rectangle((e(x_c), e(y0), e(x_m), e(y1)), fill=mezcla(FONDO, METAL, 0.40 * ap(t, 0.2, 0.4)))
    d.rectangle((e(x_m), e(y0), e(x_f), e(y1)), fill=mezcla(FONDO, GRIS, 0.16 * ap(t, 0.4, 0.4)))
    caja(d, x_g, y0, x_f, y1, ap(t, 0.0, 0.5), A(METAL, 1), 3)
    linea(d, (x_c, y0), (x_c, y1), ap(t, 0.2, 0.3), A(METAL, 1), 3)
    linea(d, (x_m, y0), (x_m, y1), ap(t, 0.3, 0.3), A(METAL, 1), 3)
    km = ap(t, 0.4, 0.4)
    for y in range(y0 + 30, y1, 44):
        linea(d, (x_m + 20, y + 30), (x_m + 90, y - 30), km, A(GRIS, 0.5), 2)
    for y in range(y0 + 60, y1, 90):
        xg = x_g + 50 + ((t * 170 + y * 1.7) % (x_c - x_g - 110))
        circulo(d, xg, y, 12, A(NARANJA, 1), 2, relleno=A(NARANJA, 0.7))
    texto(d, ((x_g + x_c) / 2, y1 + 60), "GAS ~1,400 °C", F_SUB, A(NARANJA, ap(t, 0.2, 0.3)), "mm")
    texto(d, ((x_c + x_m) / 2, y1 + 60), "CERAMIC", F_ROT, A(METAL, ap(t, 0.5, 0.3)), "mm")
    texto(d, ((x_m + x_f) / 2, y1 + 60), "METAL", F_SUB, A(BLANCO, km), "mm")
    kf = ap(t, 1.4, 0.4)
    if kf > 0:
        flecha(d, (920, y0 + 70), (920, y0 + 70 + 300 * kf), A(AMBAR, 1), 9, 34)
        texto(d, (920, y0 - 40), "−100 to −300 °C", F_SUB, A(NARANJA, kf), "mm")
    titulo(d, t, "Ceramic coating: the metal sees a cooler surface", 90)
    fuente_dato(d, t, 1.5, "University of Cambridge, DoITPoMS (coatings)")
    return img


def _perfil(u, esp=1.0):
    """semiespesor relativo (NACA 00xx)"""
    return 5 * 0.3 * esp * (0.2969 * math.sqrt(u) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.1015 * u ** 4)


def g26(t):
    img, d = lienzo()
    cx0, cy, ch = 520, 540, 1040
    us = [(j / 60) ** 1.6 for j in range(61)]
    sup = [(cx0 + u * ch, cy - _perfil(u) * ch) for u in us]
    inf = [(cx0 + u * ch, cy + _perfil(u) * ch) for u in us]
    kdib = ap(t, 0.0, 0.5)
    if kdib >= 1:
        d.polygon([(e(x), e(y)) for x, y in sup + inf[::-1]], fill=mezcla(FONDO, METAL, 0.14))
    polilinea(d, sup, kdib, A(METAL, 1), 6)
    polilinea(d, inf, kdib, A(METAL, 1), 6)
    ui = [0.08 + 0.7 * j / 30 for j in range(31)]
    polilinea(d, [(cx0 + u * ch, cy - _perfil(u, 0.62) * ch) for u in ui], kdib, A(GRIS, 0.8), 3)
    polilinea(d, [(cx0 + u * ch, cy + _perfil(u, 0.62) * ch) for u in ui], kdib, A(GRIS, 0.8), 3)
    kin = ap(t, 0.3, 0.5)
    for j, u in enumerate((0.15, 0.3, 0.45, 0.6)):
        xx = cx0 + u * ch
        yy = cy + _perfil(u, 0.62) * ch - 16 - ((t * 150 + j * 50) % 120)
        flecha(d, (xx, yy + 44), (xx, yy), A(CIAN, kin), 5, 16)
    huecos = (0.06, 0.16, 0.30, 0.46, 0.62)
    kp = tramo(t, 0.8, 2.3)
    for u in huecos:
        for lado in (-1, 1):
            px, py = cx0 + u * ch, cy + lado * _perfil(u) * ch
            circulo(d, px, py, 10, A(FONDO, 1), 3, relleno=FONDO)
            circulo(d, px, py, 10, A(CIAN, 1), 3)
    for lado in (-1, 1):
        for desf, ug in enumerate((0.06, 0.16, 0.30, 0.46)):
            pts = []
            for s in range(0, 16):
                u = ug + (0.98 - ug) * s / 15
                pts.append((cx0 + u * ch + 3, cy + lado * (_perfil(u) * ch + 24 + 6 * desf)))
            polilinea(d, pts, tramo(kp, desf * 0.12, 0.75 + desf * 0.08), A(CIAN, 1), 4)
    for lado in (-1, 1):
        for i, off in enumerate((95, 150, 205)):
            pts = []
            for s in range(0, 45):
                x = 60 + s * 42
                u = (x - cx0) / ch
                th = _perfil(max(0.0, min(1.0, u))) * ch if 0 <= u <= 1 else 0
                pts.append((x, cy + lado * (th + off)))
            kg = ap(t, 0.2, 0.4)
            for a, b in zip(pts[:-1], pts[1:]):
                rayas(d, a, b, A(NARANJA, kg), 4, fase=t * 150, seg=18, hueco=14)
    flecha(d, (60, cy), (cx0 - 40, cy), A(NARANJA, ap(t, 0.2, 0.4)), 7, 26)
    texto(d, (60, cy - 55), "GAS ~1,400 °C", F_ROT, A(NARANJA, ap(t, 0.2, 0.4)), "lm")
    texto(d, (cx0 + 0.36 * ch, cy), "cool air", F_ROT, A(CIAN, kin), "mm")
    texto(d, (960, 100), "A film of cool air wraps the blade", F_SUB, A(BLANCO, ap(t, 2.4, 0.4)), "mm")
    texto(d, (960, 1000), "The hot gas never quite touches the metal.", F_SUB, A(BLANCO, ap(t, 3.0, 0.5)), "mm")
    return img


def g27(t):
    img, d = lienzo()
    ys = termo(d, 480, 230, 800, 600, 1600, 200, 0.0, 0, escala=1.0)
    filas = [(1400, "GAS", "~1,400 °C", NARANJA, 0.2, -34), (1340, "MELTS", "~1,340 °C", AMBAR, 1.0, 34)]
    for T, nom, val, col, ta, dy in filas:
        k = ap(t, ta, 0.4)
        y = ys(T)
        linea(d, (540, y), (540 + 200 * k, y), 1, A(col, 1), 5)
        texto(d, (780, y + dy), nom, F_SUB, A(BLANCO, k), "lm")
        texto(d, (1000, y + dy), val, F_SUB, A(col, k), "lm")
    k = ap(t, 2.0, 0.5)
    ya, yb = ys(1000), ys(900)
    d.rectangle((e(536), e(ya), e(740), e(yb)), fill=mezcla(FONDO, NARANJA, 0.55 * k), outline=A(NARANJA, k), width=e(4 * GR))
    texto(d, (780, (ya + yb) / 2), "METAL", F_SUB, A(BLANCO, k), "lm")
    texto(d, (780, (ya + yb) / 2 + 110), "~900–1,000 °C", fuente(F_T, 130, "SemiBold"), A(NARANJA, k), "lm")
    titulo(d, t, "Where the metal actually sits", 95)
    return img


def g29(t):
    img, d = lienzo()
    v = cuenta(0, 134300, t, 0.2, 4.8)
    titulo(d, t, "GE9X", 130)
    s = f"{int(round(v)):,}"
    texto(d, (960, 450), s, fuente(F_T, 310, "SemiBold"), A(BLANCO, 1 if v > 5 else 0.0), "mm")
    texto(d, (960, 725), "lbf", F_MED, A(BLANCO, ap(t, 0.2, 0.4)), "mm")
    caja(d, 220, 820, 1700, 910, ap(t, 0.0, 0.5), A(METAL, 1), 4)
    d.rectangle((e(228), e(828), e(228 + 1464 * (v / 134300)), e(902)), fill=mezcla(FONDO, BLANCO, 0.8))
    fuente_dato(d, t, 0.3, "GE Aerospace, GE9X engine page")
    return img


def g30(t):
    img, d = lienzo()
    ka = tramo(t, 0.15, 0.8)
    bob = 5 * math.sin(t * 5) * ap(t, 0.8, 0.3)
    yb = 440 + bob
    ytip = 1020 - (1020 - 640) * sal(ka)
    if ka > 0:
        d.rectangle((e(900), e(min(ytip + 40, 1020)), e(1020), e(1020)), fill=mezcla(FONDO, BLANCO, 0.75),
                    outline=BLANCO, width=e(4 * GR))
        d.polygon([(e(820), e(ytip + 50)), (e(1100), e(ytip + 50)), (e(960), e(ytip - 50))], fill=BLANCO)
    kb = rebote(tramo(t, 0.7, 1.1))
    if kb > 0:
        by = yb - (1 - kb) * 160
        d.rectangle((e(440), e(by - 210), e(1480), e(by + 120)), outline=A(METAL, 1), width=e(5 * GR),
                    fill=mezcla(FONDO, METAL, 0.16))
        texto(d, (960, by - 45), "≈ 61 tonnes", fuente(F_T, 150, "SemiBold"), A(BLANCO, 1), "mm")
    texto(d, (1180, 880), "one engine", F_SUB, A(BLANCO, ap(t, 1.3, 0.4)), "lm")
    texto(d, (740, 880), "thrust", F_SUB, A(BLANCO, ap(t, 0.6, 0.3)), "rm")
    return img


CLIPS = {n[1:]: f for n, f in globals().items() if n.startswith("g") and n[1:].isdigit()}


def _tomas():
    ficha = json.loads(FICHA.read_text(encoding="utf-8"))
    return {Path(x["video"]).stem: x for x in ficha["tomas"] if "video" in x}


def _cuadro(arg):
    num, t = arg
    return brillo(CLIPS[num](t).resize((1920, 1080), Image.LANCZOS)).tobytes()


def hacer(nombre, dur, salida):
    num = nombre.split("_")[0][1:]
    n = int(round(dur * FPS))
    salida.parent.mkdir(parents=True, exist_ok=True)
    ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", "1920x1080", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16",
                           "-pix_fmt", "yuv420p", "-an", str(salida)], stdin=subprocess.PIPE)
    with Pool() as pool:
        for b in pool.imap(_cuadro, [(num, i / FPS) for i in range(n)], chunksize=4):
            ff.stdin.write(b)
    ff.stdin.close()
    ff.wait()
    print(f"{nombre}: {dur}s ({n} cuadros)", flush=True)


def hoja(salida):
    """Hojas de contacto: un cuadro (a 2/3 de la duracion) de cada mp4."""
    tomas = _tomas()
    carpeta = VIDEO / "graficos"
    miniaturas = []
    for nombre, x in sorted(tomas.items()):
        mp4 = carpeta / f"{nombre}.mp4"
        tmp = Path(salida).parent / f"_c_{nombre}.png"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{x['dur'] * 0.7:.2f}", "-i",
                        str(mp4), "-frames:v", "1", "-vf", "scale=640:360", str(tmp)], check=True)
        miniaturas.append((nombre, Image.open(tmp).convert("RGB")))
        tmp.unlink()
    for h in range(2):
        grupo = miniaturas[h * 16:(h + 1) * 16]
        hojaimg = Image.new("RGB", (640 * 4 + 50, (360 + 30) * 4 + 10), (0, 0, 0))
        dd = ImageDraw.Draw(hojaimg)
        for i, (nom, im) in enumerate(grupo):
            x, y = 10 + (i % 4) * 650, 10 + (i // 4) * 390
            hojaimg.paste(im, (x, y + 24))
            dd.text((x, y + 4), nom, fill=(255, 255, 255))
        hojaimg.save(f"{salida}_{h + 1}.png")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--hoja":
        hoja(args[1])
        sys.exit()
    tomas = _tomas()
    pedidos = [n for n in sorted(tomas) if not args or any(n.startswith(a + "_") or n == a for a in args)]
    for n in pedidos:
        hacer(n, tomas[n]["dur"], VIDEO / "graficos" / f"{n}.mp4")
