"""Insertos 2D del video 03 (bateria del telefono), estilo "plano tecnico animado" (paleta D, fondo casi negro).

Uso (desde cualquier carpeta):
  python graficos_2d_video03.py                 -> los 9 mp4 en videos/03_bateria_telefono/graficos/
  python graficos_2d_video03.py g02 g05         -> solo esos (por prefijo)
  python graficos_2d_video03.py --hoja SALIDA   -> hoja de contacto (un cuadro a mitad de cada mp4), SALIDA = .jpg
  python graficos_2d_video03.py --png g02 3.5 X -> un cuadro suelto (g02, segundo 3.5) en X.png (prueba rapida)
Variable ESC=1 para pruebas rapidas (por defecto 2, supermuestreo).
Duraciones y nombres salen de render/escenas/fichas/video03_bateria.json (tomas con "video").
Cifras: solo de videos/03_bateria_telefono/graficos_2d.md y datos.md.
Helpers copiados de graficos_2d_video02.py (que no se toca).
"""
import json
import math
import os
import random
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[2]
VIDEO = RAIZ / "videos" / "03_bateria_telefono"
FICHA = RAIZ / "render" / "escenas" / "fichas" / "video03_bateria.json"
F_T = str(RAIZ / "identidad" / "fuentes" / "Merriweather.ttf")
F_S = str(RAIZ / "identidad" / "fuentes" / "Roboto.ttf")

FPS = 24
ESC = int(os.environ.get("ESC", "2"))
W, H = 1920 * ESC, 1080 * ESC
# Azul marino. Celeste = frio / lo que sale; naranja = calor y SOLO la cifra que importa; blanco = texto.
FONDO = (9, 11, 15)
REJILLA = (16, 19, 25)
CIAN = (110, 170, 245)
BLANCO = (240, 242, 245)
NARANJA = (255, 150, 50)
GRIS = (130, 138, 150)
METAL = (170, 178, 192)
PELO = (222, 190, 150)
GR = 1.6


@lru_cache(maxsize=None)
def fuente(ruta, tam, peso):
    f = ImageFont.truetype(ruta, int(tam * ESC))
    f.set_variation_by_name(peso)
    return f


def F_TIT(n=72):
    return fuente(F_T, n, "SemiBold")


def F_SANS(n=46, peso="Medium"):
    return fuente(F_S, n, peso)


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
    return sal(tramo(t, a, a + dur * 0.8))


def mezcla(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def A(color, k):
    return mezcla(FONDO, color, max(0.0, min(1.0, k)))


def e(v):
    return int(v * ESC)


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


def brillo(img, fuerza=0.8):
    import numpy as np
    from PIL import ImageFilter
    a = np.asarray(img).astype(np.float32)
    sat = a.max(axis=2) - a.min(axis=2)
    m = np.clip((sat - 90) / 120.0, 0, 1)[..., None]
    col = Image.fromarray((a * m).astype(np.uint8))
    out = a.copy()
    for div, rad, peso in ((4, 5, 0.8), (8, 9, 0.7)):
        pq = col.resize((img.width // div, img.height // div), Image.BILINEAR).filter(ImageFilter.GaussianBlur(rad))
        pq = pq.resize(img.size, Image.BICUBIC)
        out += np.asarray(pq).astype(np.float32) * peso * fuerza
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def texto(d, xy, t, f, color, ancla="la", borde=0):
    kw = {"stroke_width": e(borde), "stroke_fill": FONDO} if borde else {}
    d.text((e(xy[0]), e(xy[1])), t, font=f, fill=color, anchor=ancla, **kw)


def texto_fit(d, xy, s, tam, maxw, color, ancla="la", ruta=F_T, peso="SemiBold"):
    while tam > 20 and d.textlength(s, font=fuente(ruta, tam, peso)) / ESC > maxw:
        tam -= 3
    texto(d, xy, s, fuente(ruta, tam, peso), color, ancla)


def multi_fit(d, xy, trozos, tam, maxw, ruta=F_T, peso="SemiBold", ancla_y="m"):
    """Trozos [(texto, color)] centrados en xy, con el tamano reducido hasta caber en maxw."""
    def ancho(tm):
        f = fuente(ruta, tm, peso)
        return sum(d.textlength(s, font=f) for s, _ in trozos) / ESC
    while tam > 20 and ancho(tam) > maxw:
        tam -= 3
    f = fuente(ruta, tam, peso)
    x = xy[0] - ancho(tam) / 2
    for s, c in trozos:
        d.text((e(x), e(xy[1])), s, font=f, fill=c, anchor="l" + ancla_y)
        x += d.textlength(s, font=f) / ESC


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


def rayas(d, p0, p1, color, ancho, fase=0.0, seg=22, hueco=16):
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


def circulo(d, cx, cy, r, color, ancho=3, k=1.0, relleno=None):
    if relleno is not None:
        d.ellipse((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), fill=relleno)
    if k >= 1:
        d.ellipse((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), outline=color, width=e(ancho * GR))
    elif k > 0:
        d.arc((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), -90, -90 + 360 * k, fill=color, width=e(ancho * GR))


def poli(d, pts, color, ancho=3, relleno=None):
    d.polygon([(e(x), e(y)) for x, y in pts], fill=relleno, outline=color, width=e(ancho * GR))


def cota_v(d, x, y0, y1, k, color, ancho=3, marca=30):
    linea(d, (x, y0), (x, y1), k, color, ancho)
    if k > 0:
        linea(d, (x - marca / 2, y0), (x + marca / 2, y0), 1, color, ancho)
    if k >= 1:
        linea(d, (x - marca / 2, y1), (x + marca / 2, y1), 1, color, ancho)


def bloque(d, xa, y, L, th, sentido, col, k=1.0):
    """Flecha gruesa horizontal de largo L que parte de xa (sentido +1 = apunta a la derecha, -1 = a la izquierda)."""
    if L <= 6 or k <= 0:
        return
    head = min(L * 0.5, th * 1.2 + 30)
    hh = th * 0.5 + 24
    if sentido > 0:
        tail, tip = xa, xa + L
        sx = tip - head
    else:
        tail, tip = xa + L, xa
        sx = tip + head
    pts = [(tail, y - th / 2), (sx, y - th / 2), (sx, y - hh), (tip, y), (sx, y + hh), (sx, y + th / 2), (tail, y + th / 2)]
    poli(d, pts, A(col, k), 3, mezcla(FONDO, col, 0.30 * k))


# ---------------------------------------------------------------- termometro comun (g01, g03, g04, g05, g06)
TX, YT, YB = 330, 140, 830
MARCA_X = 990  # hasta donde llegan las lineas fijas de 100 y 130


def ty(T):
    return YB - T * (YB - YT) / 250.0


def termo(d, T, col=NARANJA, k=1.0, fade_arriba=False, resalte130=1.0, rayas130=True, fase=0.0, k130=1.0, lab100=1.0):
    """Termometro 0-250 C, marcas cada 50, marcas fijas: 100 (agua hierve) y 130 (separador se derrite)."""
    vidrio = A(METAL, k)
    d.rounded_rectangle((e(TX - 34), e(YT - 24), e(TX + 34), e(YB + 12)), radius=e(34), outline=vidrio, width=e(4 * GR))
    d.ellipse((e(TX - 62), e(YB + 4), e(TX + 62), e(YB + 128)), fill=FONDO)
    d.ellipse((e(TX - 62), e(YB + 4), e(TX + 62), e(YB + 128)), outline=vidrio, width=e(4 * GR))
    d.rectangle((e(TX - 31), e(YB + 4), e(TX + 31), e(YB + 18)), fill=FONDO)
    # liquido
    if T > 0 and k > 0:
        d.ellipse((e(TX - 46), e(YB + 20), e(TX + 46), e(YB + 112)), fill=A(col, k))
        ytop = ty(min(T, 250))
        paso = 6
        y = ytop
        while y < YB + 40:
            a = 1.0
            if fade_arriba and y < ty(200):
                a = max(0.0, 1.0 - 1.05 * (ty(200) - y) / (ty(200) - ty(250)))
            d.rectangle((e(TX - 18), e(y), e(TX + 18), e(min(y + paso, YB + 40))), fill=A(col, k * a))
            y += paso
    # escala
    for T50 in range(0, 251, 50):
        yy = ty(T50)
        linea(d, (TX - 34, yy), (TX - 62, yy), 1, A(METAL, 0.85 * k), 3)
        texto(d, (TX - 74, yy), str(T50), F_SANS(50), A(GRIS, k), "rm")
    # marca 100: linea fina celeste continua
    y100 = ty(100)
    linea(d, (TX + 34, y100), (MARCA_X, y100), k * lab100, A(CIAN, 0.9), 2)
    texto(d, (TX + 56, y100 - 30), "100 °C · water boils", F_SANS(52, "SemiBold"), A(CIAN, k * lab100), "lm")
    # marca 130: discontinua
    y130 = ty(130)
    if rayas130 and k130 > 0:
        rayas(d, (TX + 34, y130), (MARCA_X, y130), A(BLANCO, 0.85 * resalte130 * k130), 2, fase=fase)
    texto(d, (TX + 56, y130 - 30), "130 °C · separator melts", F_SANS(52, "SemiBold"),
          A(BLANCO, 0.9 * resalte130 * k130 * k), "lm")


def lectura(d, x, y, T, col=NARANJA, k=1.0, tam=210):
    s = f"{int(round(T))}"
    f1, f2 = F_TIT(tam), F_TIT(tam * 0.5)
    w1 = d.textlength(s, font=f1) / ESC
    w2 = d.textlength(" °C", font=f2) / ESC
    x0 = x - (w1 + w2) / 2
    d.text((e(x0), e(y)), s, font=f1, fill=A(col, k), anchor="lm")
    d.text((e(x0 + w1), e(y + tam * 0.1)), " °C", font=f2, fill=A(col, k), anchor="lm")


# ================================================================ g01
def g01(t):
    img, d = lienzo()
    T = 20 + 235 * suave(tramo(t, 0.15, 1.5))
    termo(d, T, col=CIAN, fade_arriba=True)
    k = ap(t, 1.8, 0.35)
    if k > 0:
        rayas(d, (TX + 34, ty(200)), (1560, ty(200)), A(NARANJA, k), 3, fase=-t * 40)
        texto(d, (400, ty(200) - 62), "THE POINT OF NO RETURN", F_TIT(76), A(BLANCO, k), "lm")
        kq = rebote(tramo(t, 1.8, 2.3))
        texto(d, (1680, ty(200) + 8), "?", F_TIT(330 * (0.7 + 0.3 * kq)), A(NARANJA, 1), "mm")
    return img


# ================================================================ g03 / g04 / g05
def g03(t):
    img, d = lienzo()
    T = 76 + 14 * suave(tramo(t, 0.0, 0.35))
    termo(d, T)
    lectura(d, 1450, 150, 90)
    # el calor que se hace: flecha pequena naranja que entra
    km = ap(t, 0.5, 0.35)
    bloque(d, 1060, 360, 170 * sal(tramo(t, 0.5, 0.9)), 26, -1, NARANJA, km)
    texto(d, (1060, 292), "HEAT MADE", F_SANS(62, "SemiBold"), A(NARANJA, km), "lm")
    # el calor que se pierde: flecha grande celeste que late
    kl = ap(t, 1.6, 0.35)
    pulso = 0.5 + 0.5 * math.sin((t - 1.6) * 7.5) if t > 1.6 else 0
    bloque(d, 1060, 570, (600 + 40 * pulso) * sal(tramo(t, 1.6, 2.0)), 62 + 14 * pulso, 1, CIAN, kl)
    texto(d, (1060, 478), "HEAT LOST", F_SANS(62, "SemiBold"), A(CIAN, kl), "lm")
    ks = ap(t, 0.3, 0.35)
    texto_fit(d, (1450, 880 + (1 - ks) * 14), "STILL STOPPABLE", 92, 860, A(BLANCO, ks), "mm")
    return img


def _frase(d, xy, signo, k, tam=70):
    multi_fit(d, xy, [("HEAT MADE", A(NARANJA, k)), (f" {signo} ", A(BLANCO, k)), ("HEAT LOST", A(CIAN, k))], tam, 860,
              ruta=F_S, peso="SemiBold")


def g04(t):
    img, d = lienzo()
    u = suave(tramo(t, 0.0, 1.0))
    T = 90 + 20 * u
    parp = 0.55 + 0.45 * math.sin((t - 1.2) * 6.0) if t > 1.2 else 1.0
    termo(d, T, resalte130=parp if t > 1.2 else 0.8, fase=t * 30)
    lectura(d, 1450, 150, T if u < 1 else 110)
    bloque(d, 1060, 340, 170 + 250 * u, 26 + 22 * u, -1, NARANJA)
    bloque(d, 1060, 490, 600 - 160 * u, 62 - 16 * u, 1, CIAN)
    _frase(d, (1450, 665), "≈", ap(t, 0.8, 0.35))
    kb = ap(t, 0.2, 0.35)
    texto_fit(d, (1450, 850 + (1 - kb) * 14), "BARELY", 170, 860, A(BLANCO, kb), "mm")
    return img


def g05(t):
    img, d = lienzo()
    T = 110 + 20 * suave(tramo(t, 0.0, 2.2)) + 4 * suave(tramo(t, 2.2, 2.9))
    termo(d, T, rayas130=False)
    u = tramo(t, 2.2, 3.0)
    u = suave(u)
    # la linea de 130 se quiebra a partir de seg 2.2
    y130 = ty(130)
    if t < 2.2:
        rayas(d, (TX + 34, y130), (MARCA_X, y130), A(BLANCO, 0.9), 2, fase=t * 30)
    else:
        rnd = random.Random(5)
        s = 0.0
        tt = t - 2.2
        x = TX + 34
        while x < MARCA_X:
            x1 = min(x + 22, MARCA_X)
            dx, dy = rnd.uniform(-30, 30) * tt, rnd.uniform(-10, 60) * tt + 520 * tt * tt * rnd.uniform(0.5, 1.3)
            a = max(0.0, 1 - tt / 0.8)
            if a > 0:
                d.line(((e(x + dx), e(y130 + dy)), (e(x1 + dx), e(y130 + dy))), fill=A(BLANCO, 0.9 * a), width=e(2 * GR))
            x += 38
    lectura(d, 1450, 150, min(T, 130))
    bloque(d, 1060, 340, 420 + 140 * u, 48 + 22 * u, -1, NARANJA)
    bloque(d, 1060, 490, 440 - 60 * u, 46 - 6 * u, 1, CIAN)
    _frase(d, (1450, 665), "≈" if t < 2.2 else ">", ap(t, 0.2, 0.35))
    kb = ap(t, 2.2, 0.3)
    texto_fit(d, (1450, 850 + (1 - kb) * 14), "SEPARATOR MELTS", 120, 860, A(NARANJA, kb), "mm")
    return img


# ================================================================ g06
def horno(d, t, k0, cx=1500, cy=300):
    x0, x1, y0, y1 = cx - 260, cx + 260, cy - 230, cy + 220
    c = A(METAL, 1)
    kc = tramo(t, k0, k0 + 0.8)
    caja(d, x0, y0, x1, y1, kc, c, 4)
    if kc < 1:
        return
    ka = ap(t, k0 + 0.6, 0.4)
    # panel con perillas
    linea(d, (x0, y0 + 85), (x1, y0 + 85), ka, c, 3)
    for i in range(3):
        circulo(d, x0 + 90 + i * 100, y0 + 42, 22, A(GRIS, ka), 3)
    texto(d, (x1 - 40, y0 + 42), "200", F_SANS(52, "SemiBold"), A(NARANJA, ka), "rm")
    # puerta y ventana
    d.rectangle((e(x0 + 34), e(y0 + 120), e(x1 - 34), e(y1 - 28)), outline=A(GRIS, ka), width=e(3 * GR))
    linea(d, (x0 + 90, y0 + 148), (x1 - 90, y0 + 148), ka, A(METAL, 1), 6)  # manija
    wx0, wy0, wx1, wy1 = x0 + 80, y0 + 180, x1 - 80, y1 - 70
    d.rectangle((e(wx0), e(wy0), e(wx1), e(wy1)), fill=mezcla(FONDO, NARANJA, 0.18 * ka), outline=A(METAL, ka),
                width=e(3 * GR))
    # hogaza: domo con cortes
    kh = ap(t, k0 + 0.9, 0.4)
    if kh > 0:
        bx, by = cx, wy1 - 14
        pts = [(bx - 120, by)]
        for j in range(25):
            a = math.pi * j / 24
            pts.append((bx - 120 * math.cos(a), by - 78 * math.sin(a) * kh))
        pts.append((bx + 120, by))
        poli(d, pts, A(mezcla(NARANJA, BLANCO, 0.35), kh), 3, mezcla(FONDO, NARANJA, 0.30 * kh))
        for j in (-60, 0, 60):
            linea(d, (bx + j - 14, by - 62 * kh + abs(j) * 0.12), (bx + j + 14, by - 30 * kh + abs(j) * 0.12), 1,
                  A(mezcla(NARANJA, BLANCO, 0.5), kh), 3)
        # vapor
        for j, off in enumerate((-60, 0, 60)):
            pp = []
            for s in range(0, 11):
                yy = by - 90 - s * 8
                pp.append((bx + off + 9 * math.sin(t * 5 + s * 0.8 + j), yy))
            for a_, b_ in zip(pp, pp[1:]):
                linea(d, a_, b_, 1, A(NARANJA, 0.55 * kh * (1 - 0.06 * pp.index(a_))), 2)
    return x0


def g06(t):
    img, d = lienzo()
    T = 130 + 70 * suave(tramo(t, 0.0, 0.5))
    termo(d, T)
    kl = tramo(t, 0.6, 1.2)
    xo = 1500 - 260
    yl = ty(200)
    linea(d, (TX + 34, yl), (xo, yl), kl, A(NARANJA, 1), 3)
    if kl > 0:
        rayas(d, (TX + 34, yl - 14), (xo, yl - 14), A(CIAN, 0.0), 2)
    horno(d, t, 0.6, 1500, 300)
    ko = ap(t, 1.0, 0.35)
    texto_fit(d, (1500, 640), "OVEN BAKING BREAD", 72, 740, A(BLANCO, ko), "mm", ruta=F_S, peso="SemiBold")
    k2 = ap(t, 1.3, 0.35)
    multi_fit(d, (1500, 800), [("≈ ", A(BLANCO, k2)), ("200 °C", A(NARANJA, k2))], 190, 700)
    return img


# ================================================================ g02 separador vs pelo
PX = 6.0  # px por micra: 25 um = 150 px, 70 um = 420 px
CY = 540


def tira(d, x0, y0, k=1.0, k_relleno=1.0, w=380):
    y1 = y0 + 25 * PX
    if k_relleno > 0:
        d.rectangle((e(x0), e(y0), e(x0 + w), e(y1)), fill=mezcla(FONDO, BLANCO, 0.20 * k_relleno))
    caja(d, x0, y0, x0 + w, y1, k, A(BLANCO, 1), 3)
    if k >= 1:
        # un par de poros finos para que se lea como pelicula porosa
        rnd = random.Random(2)
        for _ in range(22):
            px, py = x0 + rnd.uniform(14, w - 14), y0 + rnd.uniform(14, 25 * PX - 14)
            circulo(d, px, py, 3, A(BLANCO, 0.5 * k_relleno), 1)


def pelo(d, x0, x1, cy, th, k=1.0, fase=0.0):
    """Pelo visto de canto: cilindro con cutícula, hebras del cortex y medula; extremo cortado elíptico."""
    ala = th / 2
    d.rectangle((e(x0), e(cy - ala), e(x1), e(cy + ala)), fill=mezcla(FONDO, PELO, 0.10 * k))
    c = A(PELO, k)
    # bordes
    linea(d, (x0, cy - ala), (x1, cy - ala), 1, c, 3)
    linea(d, (x0, cy + ala), (x1, cy + ala), 1, c, 3)
    # cuticula: banda exterior con escamas solapadas (arcos suaves)
    ban = 38
    for sg in (-1, 1):
        yb = cy + sg * (ala - ban)
        linea(d, (x0, yb), (x1, yb), 1, A(PELO, 0.45 * k), 2)
        x = x0 + 30
        i = 0
        while x < x1:
            y_in = cy + sg * (ala - ban * (0.55 + 0.45 * ((i * 7) % 3) / 2))
            pts = []
            for j in range(7):
                u = j / 6
                pts.append((e(x + 10 * u * 3 - 6 * math.sin(math.pi * u)), e(cy + sg * ala + (y_in - cy - sg * ala) * u)))
            d.line(pts, fill=A(PELO, 0.5 * k), width=e(2 * GR), joint="curve")
            x += 41
            i += 1
    # cortex: hebras largas, mas densas, con leve ondulacion
    n = 26
    for i in range(n):
        off = (-(ala - ban - 10)) + i * (2 * (ala - ban - 10)) / (n - 1)
        if abs(off) < 40:
            continue
        pts = []
        xx = x0
        while xx <= x1 + 24:
            pts.append((e(xx), e(cy + off + 4 * math.sin(xx * 0.013 + i * 1.9 + fase) + 2 * math.sin(xx * 0.04 + i))))
            xx += 20
        d.line(pts, fill=A(PELO, (0.28 + 0.14 * (i % 4)) * k), width=e((1.4 + 0.6 * (i % 2)) * GR), joint="curve")
    # pigmento: granitos alargados en el cortex
    rnd = random.Random(8)
    for _ in range(170):
        gx, gy = rnd.uniform(x0 + 140, min(x1, 1930)), cy + rnd.uniform(-(ala - ban - 14), ala - ban - 14)
        if abs(gy - cy) < 40:
            continue
        d.line(((e(gx), e(gy)), (e(gx + rnd.uniform(8, 20)), e(gy))), fill=A(PELO, 0.55 * k), width=e(2 * GR))
    # medula: banda central discontinua
    for sg in (-1, 1):
        rayas(d, (x0, cy + sg * 36), (x1, cy + sg * 36), A(PELO, 0.45 * k), 1.5, seg=8, hueco=14)
    xx = x0 + 30
    while xx < x1:
        d.ellipse((e(xx - 9), e(cy - 5), e(xx + 9), e(cy + 5)), outline=A(PELO, 0.4 * k), width=e(1.5 * GR))
        xx += 36
    # extremo cortado: elipse con cutícula, fibras radiales y medula
    ew = 100
    d.ellipse((e(x0 - ew / 2), e(cy - ala), e(x0 + ew / 2), e(cy + ala)), fill=mezcla(FONDO, PELO, 0.20 * k))
    d.ellipse((e(x0 - ew * 0.40), e(cy - ala * 0.84), e(x0 + ew * 0.40), e(cy + ala * 0.84)),
              outline=A(PELO, 0.55 * k), width=e(2 * GR))
    rr = random.Random(3)
    for _ in range(46):
        a = rr.uniform(0, 2 * math.pi)
        r0, r1 = rr.uniform(0.2, 0.35), rr.uniform(0.55, 0.8)
        linea(d, (x0 + math.cos(a) * ew * 0.5 * r0, cy + math.sin(a) * ala * r0),
              (x0 + math.cos(a) * ew * 0.5 * r1, cy + math.sin(a) * ala * r1), k, A(PELO, 0.45 * k), 1.3)
    d.ellipse((e(x0 - ew * 0.12), e(cy - ala * 0.22), e(x0 + ew * 0.12), e(cy + ala * 0.22)), fill=mezcla(FONDO, PELO, 0.05),
              outline=A(PELO, 0.6 * k), width=e(2 * GR))
    d.ellipse((e(x0 - ew / 2), e(cy - ala), e(x0 + ew / 2), e(cy + ala)), outline=A(PELO, k), width=e(3 * GR))


def g02(t):
    img, d = lienzo()
    # 1) separador
    k1 = tramo(t, 0.2, 1.0)
    ys = CY - 25 * PX / 2
    tira(d, 200, ys, k1, ap(t, 0.7, 0.5))
    kc = ap(t, 0.7, 0.4)
    cota_v(d, 150, ys, ys + 25 * PX, kc, A(NARANJA, 1), 3)
    k25 = ap(t, 1.2, 0.35)
    texto(d, (390, 190), "~25 µm", F_TIT(112), A(NARANJA, k25), "mm")
    texto(d, (390, 290), "SEPARATOR", F_SANS(62, "SemiBold"), A(BLANCO, ap(t, 0.8, 0.4)), "mm")
    # 2) pelo: entra desde la derecha y se coloca
    ke = tramo(t, 3.4, 4.5)
    if ke > 0:
        hx0 = 1235 + (1 - suave(ke)) * 800
        pelo(d, hx0, 2100, CY, 70 * PX, min(1.0, ke * 2.0), fase=t * 0.8)
    kh = ap(t, 4.5, 0.4)
    if kh > 0:
        cota_v(d, 1138, CY - 70 * PX / 2, CY + 70 * PX / 2, kh, A(BLANCO, 1), 3)
        texto(d, (1560, 190), "~70 µm", F_TIT(112), A(BLANCO, kh), "mm")
        texto(d, (1560, 290), "HUMAN HAIR", F_SANS(62, "SemiBold"), A(BLANCO, kh), "mm")
    # 3) tres copias se apilan hasta igualar el grosor
    sx = 690
    slots = [CY - 75 * PX / 2 + i * 25 * PX for i in range(3)]
    ini = (5.0, 5.35, 5.7)
    orden = (1, 0, 2)  # centro primero, luego arriba y abajo
    for t0, i in zip(ini, orden):
        u = suave(tramo(t, t0, t0 + 0.7))
        if u <= 0:
            continue
        x = 200 + (sx - 200) * u
        y = ys + (slots[i] - ys) * u
        tira(d, x, y, 1.0, 1.0)
    kt = rebote(tramo(t, 6.3, 6.8))
    if kt > 0:
        multi_fit(d, (960, 905), [("≈ 1/3", A(NARANJA, 1)), (" as thick", A(BLANCO, 1))], 130 * (0.8 + 0.2 * kt), 900)
    return img


# ================================================================ g07
def g07(t):
    img, d = lienzo()
    kt = ap(t, 0.0, 0.4)
    texto_fit(d, (960, 105), "FASTEST CELL TESTED", 90, 1500, A(BLANCO, kt), "mm")
    # reloj de segundos
    cx, cy, R = 480, 570, 250
    kd = tramo(t, 0.2, 1.1)
    circulo(d, cx, cy, R, A(METAL, 1), 4, k=kd)
    for i in range(12):
        a = math.radians(30 * i - 90)
        r0 = R - (34 if i % 3 == 0 else 20)
        linea(d, (cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + R * math.cos(a), cy + R * math.sin(a)), kd,
              A(METAL, 0.9), 3)
    tics = (2.0, 3.0, 4.0, 5.0)
    n_tics = sum(1 for x in tics if t >= x)
    for i, lab in enumerate(("0", "1", "2", "3", "4")):
        a = math.radians(30 * i - 90)
        lit = i == n_tics and i > 0
        texto(d, (cx + 175 * math.cos(a), cy + 175 * math.sin(a)), lab, F_TIT(78), A(NARANJA if lit else (BLANCO if i else GRIS),
              ap(t, 0.5 + i * 0.1, 0.3)), "mm")
    ang = 0.0
    for i, x in enumerate(tics):
        ang = 30 * (i + 1) if t >= x + 0.3 else (30 * i + 30 * rebote(tramo(t, x, x + 0.3)) if t >= x else ang)
    ang = 30 * sum(1 for x in tics if t >= x + 0.3)
    for i, x in enumerate(tics):
        if x <= t < x + 0.3:
            ang = 30 * i + 30 * rebote(tramo(t, x, x + 0.3))
    a = math.radians(ang - 90)
    linea(d, (cx - 40 * math.cos(a), cy - 40 * math.sin(a)), (cx + 205 * math.cos(a), cy + 205 * math.sin(a)), 1,
          A(BLANCO, 1), 5)
    circulo(d, cx, cy, 14, A(BLANCO, 1), 3, relleno=A(BLANCO, 1))
    texto(d, (cx, cy + R + 55), "SECONDS", F_SANS(54, "SemiBold"), A(GRIS, kd), "mm")
    # barra de temperatura
    bx0, bx1, base, paso = 1090, 1250, 850, 120
    caja(d, bx0, base - 4 * paso - 10, bx1, base, tramo(t, 0.3, 1.1), A(METAL, 1), 3)
    nivel = 0.0
    for i, x in enumerate(tics):
        nivel += min(1.0, max(0.0, rebote(tramo(t, x, x + 0.22))))
    nivel = min(nivel, 4.0)
    h = nivel * paso
    if h > 0:
        d.rectangle((e(bx0 + 5), e(base - h), e(bx1 - 5), e(base - 3)), fill=mezcla(FONDO, NARANJA, 0.85))
    for i in range(4):
        yy = base - (i + 1) * paso
        linea(d, (bx0, yy), (bx1, yy), tramo(t, 0.4, 1.1), A(METAL, 0.6), 2)
    for i, x in enumerate(tics):
        k = ap(t, x + 0.05, 0.3)
        if k > 0:
            yc = base - (i + 0.5) * paso
            actual = i == n_tics - 1
            texto(d, (bx1 + 40, yc), "+100 °C", F_TIT(78), A(NARANJA, k * (1.0 if actual else 0.55)), "lm")
    kf = ap(t, 4.5, 0.4)
    if kf > 0:
        multi_fit(d, (960, 985), [("> 100 °C", A(NARANJA, kf)), (" EVERY SECOND", A(BLANCO, kf))], 84, 1300)
    return img


# ================================================================ linea de tiempo (g08, g09)
LY = 690
P0, P1, P2, P3 = 130, 520, 1060, 1600


def telefono(d, cx, cy, w, h, col, k=1.0):
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    d.rounded_rectangle((e(x0), e(y0), e(x1), e(y1)), radius=e(w * 0.16), outline=A(col, k), width=e(4 * GR),
                        fill=mezcla(FONDO, col, 0.12 * k))
    d.rounded_rectangle((e(x0 + w * 0.10), e(y0 + h * 0.12), e(x1 - w * 0.10), e(y1 - h * 0.12)), radius=e(w * 0.05),
                        outline=A(col, 0.6 * k), width=e(2 * GR))
    linea(d, (cx - w * 0.12, y0 + h * 0.06), (cx + w * 0.12, y0 + h * 0.06), 1, A(col, 0.7 * k), 3)
    circulo(d, cx, y1 - h * 0.06, w * 0.045, A(col, 0.7 * k), 2)


def tachado(d, cx, cy, w, h, k, col=NARANJA):
    linea(d, (cx - w * 0.5, cy - h * 0.40), (cx + w * 0.5, cy + h * 0.40), k, A(col, 1), 6)
    linea(d, (cx + w * 0.5, cy - h * 0.40), (cx - w * 0.5, cy + h * 0.40), k - 0.5, A(col, 1), 6)


def eje(d, t, k_ini, k_fin, hasta, resto=True):
    """Linea de tiempo: se dibuja entre k_ini y k_fin hasta el punto `hasta`; con un pulso que viaja."""
    kk = tramo(t, k_ini, k_fin)
    linea(d, (80, LY), (80 + (hasta - 80) * suave(kk), LY), 1, A(METAL, 1), 4)
    if kk >= 1:
        # pulso que viaja
        u = ((t - k_fin) * 0.35) % 1.0
        xp = 80 + (hasta - 80) * u
        circulo(d, xp, LY, 7, A(CIAN, 0.9), 2, relleno=A(CIAN, 0.9))


def punto(d, x, col, k=1.0, r=17):
    circulo(d, x, LY, r, A(col, k), 4, relleno=mezcla(FONDO, col, 0.55 * k))
    linea(d, (x, LY - r - 2), (x, LY - r - 40), k, A(col, 1), 3)


def g08(t):
    img, d = lienzo()
    eje(d, t, 0.2, 1.2, 1840)
    kp = ap(t, 0.9, 0.35)
    punto(d, P0, METAL, kp)
    texto(d, (80, 150), "2016", F_TIT(150), A(BLANCO, ap(t, 0.3, 0.4)), "lm")
    texto(d, (80, 270), "SAMSUNG GALAXY NOTE 7", F_SANS(62, "SemiBold"), A(GRIS if False else BLANCO, ap(t, 0.8, 0.4)), "lm")
    kt = ap(t, 0.9, 0.4)
    telefono(d, P0 + 20, 480, 190, 330, A(METAL, 1), kt)
    kx = tramo(t, 1.3, 1.8)
    pul = 1.0 if t < 1.8 else 0.7 + 0.3 * math.sin((t - 1.8) * 6.0)
    tachado(d, P0 + 20, 480, 190, 330, kx, mezcla(FONDO, NARANJA, 0.0) if False else NARANJA)
    kr = ap(t, 1.5, 0.35)
    texto_fit(d, (80, 800), "SEPT · RECALL", 110, 900, A(NARANJA, kr * pul if kx >= 1 else kr), "lm")
    # t75 (desde 4.6 s): los telefonos de reemplazo, nuevos, cada uno con su marca de OK
    for i in range(3):
        t0 = 4.7 + i * 0.35
        ke = tramo(t, t0, t0 + 0.6)
        if ke <= 0:
            continue
        x = 540 + i * 250
        telefono(d, x - (1 - suave(ke)) * 500, 480, 190, 330, A(CIAN, 1), min(1.0, ke * 2))
        ko = tramo(t, t0 + 0.7, t0 + 1.1)
        if ko > 0:
            bx, by = x + 80, 345
            circulo(d, bx, by, 38 * (0.6 + 0.4 * rebote(ko)), A(CIAN, 1), 4, relleno=mezcla(FONDO, CIAN, 0.5))
            linea(d, (bx - 16, by + 2), (bx - 4, by + 14), ko * 2, BLANCO, 5)
            linea(d, (bx - 4, by + 14), (bx + 18, by - 12), ko * 2 - 1, BLANCO, 5)
    texto(d, (1290, 480), "REPLACEMENTS", F_SANS(68, "SemiBold"), A(CIAN, ap(t, 5.2, 0.4)), "lm")
    texto(d, (1290, 568), "OK", F_TIT(96), A(CIAN, ap(t, 6.2, 0.4)), "lm")
    return img


# ================================================================ g09
def avion(d, cx, cy, s, col, k=1.0):
    mitad = [(1.0, 0), (0.78, -0.07), (0.2, -0.10), (-0.12, -0.78), (-0.32, -0.78), (-0.40, -0.10), (-0.8, -0.09),
             (-0.95, -0.32), (-1.05, -0.32), (-1.02, 0)]
    pts = mitad + [(x, -y) for x, y in reversed(mitad[1:-1])]
    poli(d, [(cx + x * s, cy + y * s) for x, y in pts], A(col, k), 4, mezcla(FONDO, col, 0.15 * k))


# silueta aproximada de EE. UU. continental (lon, lat)
EEUU = [(-124.7, 48.4), (-123.0, 48.3), (-122.8, 49.0), (-95.2, 49.0), (-95.2, 49.4), (-94.6, 48.7), (-93.0, 48.6),
        (-91.5, 48.1), (-89.6, 48.0), (-88.4, 48.3), (-84.8, 46.9), (-84.5, 46.5), (-83.5, 45.3), (-82.4, 43.0),
        (-83.0, 42.0), (-82.5, 41.7), (-79.0, 42.8), (-79.0, 43.3), (-76.5, 43.6), (-75.0, 45.0), (-71.5, 45.0),
        (-70.2, 46.7), (-69.2, 47.4), (-68.0, 47.3), (-67.8, 45.7), (-67.0, 44.8), (-70.0, 43.7), (-70.7, 42.7),
        (-70.0, 41.8), (-71.2, 41.5), (-73.7, 40.9), (-74.0, 40.4), (-74.0, 39.6), (-75.0, 38.4), (-76.0, 37.0),
        (-75.5, 35.3), (-77.0, 34.5), (-79.0, 33.3), (-80.9, 32.0), (-81.3, 30.3), (-80.0, 27.0), (-80.3, 25.2),
        (-81.2, 25.2), (-82.7, 27.8), (-82.8, 29.2), (-84.0, 30.0), (-85.3, 29.7), (-87.0, 30.4), (-89.0, 30.2),
        (-89.5, 29.2), (-91.0, 29.2), (-93.8, 29.7), (-95.0, 29.0), (-97.2, 27.6), (-97.2, 25.9), (-99.2, 26.5),
        (-100.6, 28.7), (-101.4, 29.8), (-102.7, 29.7), (-104.5, 29.6), (-106.5, 31.8), (-108.2, 31.8),
        (-108.2, 31.3), (-111.0, 31.3), (-114.8, 32.5), (-117.1, 32.5), (-118.5, 34.0), (-120.6, 34.5),
        (-121.9, 36.6), (-122.5, 37.8), (-123.8, 39.5), (-124.3, 40.4), (-124.1, 42.0), (-124.5, 43.0),
        (-124.0, 46.2)]
MAPA_C, MAPA_W = (1020, 330), 720


def _proy(lon, lat):
    k = MAPA_W / (58 * math.cos(math.radians(38)))
    return (MAPA_C[0] + (lon + 96) * math.cos(math.radians(38)) * k, MAPA_C[1] - (lat - 37.0) * k)


def _dentro(p, poly):
    x, y = p
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        if (poly[i][1] > y) != (poly[j][1] > y) and x < (poly[j][0] - poly[i][0]) * (y - poly[i][1]) / (poly[j][1] - poly[i][1]) + poly[i][0]:
            c = not c
        j = i
    return c


@lru_cache(maxsize=None)
def _puntos96():
    rnd = random.Random(96)
    poly = [_proy(*p) for p in EEUU]
    pts = []
    while len(pts) < 96:
        p = (rnd.uniform(MAPA_C[0] - MAPA_W / 2, MAPA_C[0] + MAPA_W / 2), rnd.uniform(MAPA_C[1] - 230, MAPA_C[1] + 230))
        if _dentro(p, poly) and all(math.dist(p, q) > 30 for q in pts):
            pts.append(p)
    return pts


def etiqueta(d, x, lineas, k, cols, tam=62, y0=760, paso=70, maxw=500):
    for i, (s, c) in enumerate(zip(lineas, cols)):
        texto_fit(d, (x, y0 + i * paso), s, tam, maxw, A(c, k), "mm", ruta=F_S, peso="SemiBold")


def g09(t):
    img, d = lienzo()
    # eje: lo anterior (SEPT) ya esta, y continua hacia OCT 5 / mid-Oct / OCT 15
    linea(d, (80, LY), (P2 if t < 5.6 else 1840, LY), 1, A(METAL, 1), 4)
    k2 = tramo(t, 0.9, 1.6)
    k3 = tramo(t, 5.4, 6.2)
    if k3 > 0:
        linea(d, (P2, LY), (P2 + (1840 - P2) * suave(k3), LY), 1, A(METAL, 1), 4)
    # puntos
    circulo(d, P0, LY, 12, A(METAL, 0.8), 3, relleno=mezcla(FONDO, METAL, 0.4))
    texto(d, (P0, LY + 46), "SEPT", F_SANS(54, "SemiBold"), A(GRIS, 1), "mm")
    punto(d, P1, CIAN, 1.0)
    avion(d, P1, LY - 105, 70, CIAN, 1.0)
    etiqueta(d, P1, ["OCT 5", "FLIGHT 944", "LOUISVILLE"], 1.0, [CIAN, CIAN, CIAN], tam=70, y0=770, paso=78, maxw=520)
    # mid-oct: contador + mapa
    kp = ap(t, 0.7, 0.4)
    if kp > 0:
        punto(d, P2, BLANCO, kp)
    km = ap(t, 0.5, 0.5)
    poli(d, [_proy(*p) for p in EEUU], A(METAL, 0.65 * km), 3, mezcla(FONDO, METAL, 0.07 * km))
    n = int(round(96 * suave(tramo(t, 0.7, 2.3))))
    pts = _puntos96()
    for i in range(n):
        x, y = pts[i]
        tw = 0.75 + 0.25 * math.sin(t * 3.3 + i) if t > 2.3 else 1.0
        circulo(d, x, y, 10, A(BLANCO, 0.9 * tw), 2, relleno=A(BLANCO, 0.85 * tw))
    texto(d, MAPA_C, str(n if t < 2.3 else 96), F_TIT(330), A(NARANJA, ap(t, 0.7, 0.3)), "mm", borde=12)
    kl = ap(t, 1.0, 0.4)
    etiqueta(d, P2, ["96 REPORTS", "OF OVERHEATING", "(U.S.)"], kl, [NARANJA, BLANCO, BLANCO], tam=70, y0=770, paso=78,
             maxw=480)
    # OCT 15: avion + telefono tachado
    k15 = ap(t, 6.2, 0.4)
    if k15 > 0:
        punto(d, P3, NARANJA, k15)
        xa = P3 - 260 * (1 - sal(tramo(t, 6.2, 7.0)))
        avion(d, xa + 70, 250, 150, BLANCO, k15)
        telefono(d, P3, 520, 150, 250, A(METAL, 1), ap(t, 6.7, 0.4))
        tachado(d, P3, 520, 150, 250, tramo(t, 7.1, 7.6))
        etiqueta(d, P3, ["OCT 15", "BANNED FROM", "U.S. FLIGHTS"], k15, [NARANJA, BLANCO, BLANCO], tam=70, y0=770, paso=78,
                 maxw=520)
    return img


# ================================================================ salida
CLIPS = {n[1:]: f for n, f in globals().items() if n.startswith("g") and n[1:].isdigit()}


def _tomas():
    ficha = json.loads(FICHA.read_text(encoding="utf-8"))
    out = {Path(x["video"]).stem: dict(x) for x in ficha["tomas"] if "video" in x}
    por_id = {x["id"]: x for x in ficha["tomas"]}
    # g08 se alarga para cubrir t74 + t75 (la ficha solo lista t74 con video)
    out["g08_note7_retiro"]["dur"] = round(por_id["t74"]["dur"] + por_id["t75"]["dur"], 2)
    return out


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
    """Hoja de contacto 3x3: un cuadro a mitad de la duracion de cada mp4."""
    tomas = _tomas()
    carpeta = VIDEO / "graficos"
    mini = []
    for nombre, x in sorted(tomas.items()):
        tmp = Path(salida).parent / f"_c_{nombre}.png"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{x['dur'] * 0.5:.2f}", "-i",
                        str(carpeta / f"{nombre}.mp4"), "-frames:v", "1", "-vf", "scale=640:360", str(tmp)], check=True)
        mini.append((nombre, Image.open(tmp).convert("RGB")))
        tmp.unlink()
    hj = Image.new("RGB", (640 * 3 + 40, (360 + 30) * 3 + 10), (0, 0, 0))
    dd = ImageDraw.Draw(hj)
    for i, (nom, im) in enumerate(mini):
        x, y = 10 + (i % 3) * 650, 10 + (i // 3) * 390
        hj.paste(im, (x, y + 24))
        dd.text((x, y + 4), nom, fill=(255, 255, 255))
    hj.save(salida, quality=90)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--hoja":
        hoja(args[1])
        sys.exit()
    if args and args[0] == "--png":
        brillo(CLIPS[args[1][1:]](float(args[2])).resize((1920, 1080), Image.LANCZOS)).save(args[3])
        sys.exit()
    tomas = _tomas()
    pedidos = [n for n in sorted(tomas) if not args or any(n.startswith(a + "_") or n == a for a in args)]
    for n in pedidos:
        hacer(n, tomas[n]["dur"], VIDEO / "graficos" / f"{n}.mp4")
