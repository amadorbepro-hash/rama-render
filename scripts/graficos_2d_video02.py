"""Insertos 2D del video 02 (motor a reaccion), estilo "plano tecnico animado" del video 01.

Uso (desde cualquier carpeta):
  python graficos_2d_video02.py                 -> los 32 mp4 en videos/02_motor_reaccion/graficos/
  python graficos_2d_video02.py g07 g12         -> solo esos (por prefijo)
  python graficos_2d_video02.py --hoja SALIDA   -> hojas de contacto (un cuadro por inserto)
Variable ESC=1 para pruebas rapidas (por defecto 2, supermuestreo).
Duraciones y rutas salen de render/escenas/fichas/video02_motor.json (tomas con "video").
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
FICHA = RAIZ / "render" / "escenas" / "fichas" / "video02_motor.json"
F_T = str(RAIZ / "identidad" / "fuentes" / "Merriweather.ttf")
F_S = str(RAIZ / "identidad" / "fuentes" / "Roboto.ttf")

FPS = 24
ESC = int(os.environ.get("ESC", "2"))
W, H = 1920 * ESC, 1080 * ESC
FONDO = (16, 27, 44)
REJILLA = (28, 44, 68)
CIAN = (140, 210, 240)
BLANCO = (235, 240, 245)
NARANJA = (255, 138, 36)
GRIS = (120, 140, 165)
ROJO = (214, 78, 78)


def fuente(ruta, tam, peso):
    f = ImageFont.truetype(ruta, int(tam * ESC))
    f.set_variation_by_name(peso)
    return f


F_STAGE = fuente(F_T, 170, "Black")
F_NUM2 = fuente(F_T, 180, "Black")
F_NUM = fuente(F_T, 110, "Black")
F_MED = fuente(F_T, 80, "Black")
F_TIT = fuente(F_T, 60, "Black")
F_DATO = fuente(F_S, 38, "Regular")
F_DATO_B = fuente(F_S, 40, "Bold")
F_ROT = fuente(F_S, 32, "Bold")
F_CHICO = fuente(F_S, 28, "Regular")
F_FUENTE = fuente(F_S, 22, "Regular")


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


def ap(t, a, dur=0.4):
    return suave(tramo(t, a, a + dur))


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
    d.line(((e(p0[0]), e(p0[1])), (e(p[0]), e(p[1]))), fill=color, width=e(ancho))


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
                   fill=color, width=e(ancho))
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
    d.ellipse((e(cab[0] - r), e(cab[1] - r), e(cab[0] + r), e(cab[1] + r)), outline=color, width=e(ancho))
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
        d.ellipse((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), outline=color, width=e(ancho))
    elif k > 0:
        d.arc((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), -90, -90 + 360 * k, fill=color, width=e(ancho))


def polar(cx, cy, r, a):
    return (cx + r * math.cos(a), cy + r * math.sin(a))


def ventilador(d, cx, cy, r, ang, n, color, ancho=3, k=1.0):
    circulo(d, cx, cy, r, color, ancho, k)
    circulo(d, cx, cy, r * 0.14, color, ancho)
    if k < 1:
        return
    for i in range(n):
        a = ang + 2 * math.pi * i / n
        pts = [polar(cx, cy, r * 0.15, a), polar(cx, cy, r * 0.93, a + 0.38),
               polar(cx, cy, r * 0.93, a + 0.38 + 2.6 / n), polar(cx, cy, r * 0.15, a + 0.16)]
        d.polygon([(e(x), e(y)) for x, y in pts], outline=color, width=e(ancho * 0.7))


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
    texto(d, (960, 520 + (1 - k) * 24), "THE " + ETAPAS[n - 1], F_TIT, A(CIAN if n < 99 else BLANCO, k * 0.9), "mm")
    w, sep, x0 = 290, 40, 130
    for i, nom in enumerate(ETAPAS):
        x = x0 + i * (w + sep)
        kb = ap(t, t0 + 0.05 + i * 0.05, 0.4)
        if i + 1 < n:
            col = CIAN
        elif i + 1 == n:
            col = NARANJA
        else:
            col = GRIS
        caja(d, x, 680, x + w, 780, kb, A(col, 1), 4 if i + 1 == n else 3)
        if i + 1 == n:
            kf = ap(t, t0 + 0.3, 0.9)
            d.rectangle((e(x + 4), e(682), e(x + 4 + (w - 8) * kf), e(778)), fill=mezcla(FONDO, NARANJA, 0.28))
        texto(d, (x + w / 2, 730), nom, F_ROT, A(col if i + 1 <= n else GRIS, kb), "mm")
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
                  A(col, lleno), "mm")
            if sub:
                for j, linea_s in enumerate(sub.split("\n")):
                    texto(d, (x + w / 2, yv + 70 + j * 34), linea_s, F_CHICO, A(BLANCO, lleno * 0.9), "mm")
    # peldanos: linea que une las casillas
    for i in range(2):
        linea(d, (xs[i] + w, base - hs[i]), (xs[i + 1], base - hs[i]), ap(t, t_caja + 0.3, 0.5), A(GRIS, 0.7), 3)
    linea(d, (200, base), (1720, base), ap(t, t_caja, 0.6), A(GRIS, 0.8), 3)


def hud(d, t, cells, y=915, t_caja=0.0):
    """La escalera en version compacta (una fila) para usarla bajo otro grafico."""
    w, sep = 540, 40
    x0 = (1920 - (3 * w + 2 * sep)) / 2
    for i, (nom, vacio, valor, col, t_on, sub) in enumerate(cells):
        x = x0 + i * (w + sep)
        kb = ap(t, t_caja + i * 0.1, 0.4)
        lleno = ap(t, t_on, 0.3) if t_on is not None else 0.0
        c = mezcla(GRIS, col, lleno)
        caja(d, x, y, x + w, y + 100, kb, A(c, 1), 3)
        if lleno and col == NARANJA:
            d.rectangle((e(x + 3), e(y + 3), e(x + w - 3), e(y + 97)), fill=mezcla(FONDO, NARANJA, 0.15 * lleno))
        texto(d, (x + 24, y + 50), nom, F_ROT, A(BLANCO if lleno else GRIS, kb), "lm")
        texto(d, (x + w - 24, y + 50), valor if lleno > 0.5 else vacio, F_DATO_B,
              A(col if lleno > 0.5 else GRIS, kb), "rm")


def cel_squeeze(t_on, col=NARANJA):
    return ("SQUEEZE", "×?", "×60", col, t_on, None)


def cel_heat(t_on, col=NARANJA):
    return ("HEAT", "? °C", "~1,400 °C", col, t_on, None)


def cel_push(t_on, col=NARANJA, largo=False):
    if largo:
        return ("PUSH", "?", "≥ 3/4", col, t_on, "from air that never\ntouched the fire")
    return ("PUSH", "?", "?", col, t_on, None)


# ---------------------------------------------------------------- corte del motor
MX0, MX1, MCY, MHH = 240, 1680, 470, 190
STG = [(0.0, 0.2), (0.2, 0.42), (0.42, 0.58), (0.58, 0.8), (0.8, 1.0)]


def cowl(u):
    return 1.0 - 0.22 * suave(tramo(u, 0.2, 0.62)) - 0.2 * suave(tramo(u, 0.62, 1.0))


def nucleo(u):
    return 0.30 + 0.07 * suave(tramo(u, 0.12, 0.42)) - 0.22 * suave(tramo(u, 0.72, 1.0))


def mx(u):
    return MX0 + u * (MX1 - MX0)


def motor(d, k, resalte=None, grosor=3, color=CIAN):
    """Corte lateral. resalte: {etapa(0-4): (color, intensidad)}"""
    resalte = resalte or {}
    for i, (c, a) in resalte.items():
        u0, u1 = STG[i]
        us = [u0 + (u1 - u0) * j / 12 for j in range(13)]
        arriba = [(mx(u), MCY - MHH * cowl(u)) for u in us]
        abajo = [(mx(u), MCY + MHH * cowl(u)) for u in reversed(us)]
        d.polygon([(e(x), e(y)) for x, y in arriba + abajo], fill=mezcla(FONDO, c, 0.28 * a))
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
        gl = A(color, 0.55 * kn)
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
        col = NARANJA if actual else CIAN
        texto(d, ((mx(u0) + mx(u1)) / 2, y), ETAPAS[i], F_ROT, A(col, k), "mm")


# ---------------------------------------------------------------- termometro
def termo(d, x, ytop, ybot, tmin, tmax, paso, t_ini, k_fluido, temp, col=NARANJA, escala=1.0, etiquetas=True):
    """Termometro vertical. Devuelve la funcion T->y."""
    def y(T):
        return ybot - (T - tmin) / (tmax - tmin) * (ybot - ytop)
    k = escala
    d.rounded_rectangle((e(x - 32), e(ytop - 20), e(x + 32), e(ybot + 10)), radius=e(32), outline=A(CIAN, k), width=e(4))
    circulo(d, x, ybot + 60, 62, A(CIAN, k), 4, k=k)
    if k > 0.99:
        d.rectangle((e(x - 33), e(ybot - 4), e(x + 33), e(ybot + 14)), fill=FONDO)
        for yy in (ybot - 3,):
            pass
    T = tmin
    while T <= tmax + 0.1:
        yy = y(T)
        linea(d, (x - 32, yy), (x - 62, yy), k, A(CIAN, 0.8), 3)
        if etiquetas:
            texto(d, (x - 78, yy), f"{int(T):,}", F_CHICO, A(GRIS, k), "rm")
        T += paso
    if k_fluido > 0:
        yt = y(min(temp, tmax))
        d.rectangle((e(x - 14), e(yt), e(x + 14), e(ybot + 40)), fill=A(col, k_fluido))
        circulo(d, x, ybot + 60, 48, col, 3, relleno=A(col, k_fluido))
    return y


# ================================================================ INSERTOS
def g01(t):
    img, d = lienzo()
    k = ap(t, 0.0, 0.2)
    # contador que no se decide
    cand = ["??%", "7?%", "?4%", "??%", "6?%", "?9%", "8?%", "??%", "?2%", "5?%"]
    s = cand[int(t * 9) % len(cand)] if t < 1.0 else "??%"  # termina en ??% (control visual)
    pul = 1 + 0.03 * math.sin(t * 14)
    texto(d, (960, 470), s, fuente(F_T, 260 * pul, "Black"), A(NARANJA, k), "mm")
    texto(d, (960, 650), "of the push", F_DATO, A(BLANCO, ap(t, 0.4, 0.4) * 0.9), "mm")
    linea(d, (700, 705), (700 + 520 * ap(t, 0.5, 0.9), 705), 1, A(GRIS, 0.7), 2)
    return img


def g02(t):
    img, d = lienzo()
    cx, cy, r = 960, 400, 250
    kc = ap(t, 0.0, 0.6)
    ventilador(d, cx, cy, r, t * 1.6, 18, A(CIAN, 1), 3, k=min(1.0, kc * 1.0 + (0 if kc < 1 else 0)))
    yc = cy + r + 70
    kd = tramo(t, 0.3, 1.2)
    cota(d, (cx - r, yc), (cx - r + 2 * r * suave(kd), yc), kd, A(NARANJA, 1), 4)
    if kd > 0:
        flecha(d, (cx + 0 - r + 2 * r * suave(kd) * 0 + 2 * r * suave(kd), yc), (cx - r + 2 * r * suave(kd) - 1, yc),
               NARANJA, 1, 1, 0) if False else None
    for xx in (cx - r, cx + r):
        linea(d, (xx, cy), (xx, yc + 14), ap(t, 0.2, 0.4), A(GRIS, 0.7), 2)
    texto(d, (cx, yc + 55), "134 in", F_NUM, A(NARANJA, ap(t, 1.0, 0.25)), "mm")
    texto(d, (cx, yc + 140), "≈ 3.4 m", F_DATO_B, A(BLANCO, ap(t, 1.2, 0.3)), "mm")
    return img


def g03(t):
    img, d = lienzo()
    cx, cy, r = 650, 520, 250
    piso = cy + r
    ventilador(d, cx, cy, r, t * 1.2, 18, A(CIAN, 1), 3)
    linea(d, (330, piso), (1650, piso), 1, A(GRIS, 0.6), 2)
    alto = 257
    ks = ap(t, 0.1, 0.5)
    px = 1180 + (1 - ks) * 300
    persona(d, px, piso, alto, A(BLANCO, ks))
    texto(d, (px, piso + 36), "1.75 m", F_CHICO, A(GRIS, ks), "mm")
    kg = ap(t, 1.0, 0.5)
    if kg > 0:
        persona(d, px, piso - alto - 4, alto, A(CIAN, kg * 0.7))
        rayas(d, (px - 130, piso - 2 * alto - 8), (px + 130, piso - 2 * alto - 8), A(GRIS, kg), 2)
    kf = ap(t, 1.8, 0.4)
    if kf > 0:
        texto(d, (1520, piso - alto - 4), "≈ 2×", fuente(F_T, 100, "Black"), A(NARANJA, kf), "mm")
        flecha(d, (1445, piso - alto - 4), (1330, piso - alto - 4), A(NARANJA, kf), 5)
    return img


def g04(t):
    img, d = lienzo()
    tiempos = [0.3, 1.0, 1.6, 2.2, 2.9]
    res = {}
    for i, ta in enumerate(tiempos):
        k = ap(t, ta, 0.35)
        if k > 0:
            actual = i == max(j for j, x in enumerate(tiempos) if t >= x)
            res[i] = (NARANJA if actual else CIAN, k if actual else 0.7)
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


def g07(t):
    img, d = lienzo()
    v = cuenta(0, 2510, t, 0.2, 3.5)
    ang = 7.0 * (0.25 * (t ** 2) if t < 1.5 else 0.5625 + (t - 1.5) * 1.5) * 0.9
    ventilador(d, 560, 500, 230, ang, 10, A(CIAN, 1), 3)
    texto(d, (1260, 420), f"{int(round(v)):,}", F_NUM2, A(NARANJA if v > 5 else BLANCO, 1), "mm")
    texto(d, (1260, 560), "RPM", F_TIT, A(BLANCO, 0.9), "mm")
    texto(d, (1260, 650), "GE figure", F_DATO, A(GRIS, ap(t, 0.5, 0.5)), "mm")
    texto(d, (560, 800), "FAN", F_ROT, A(CIAN, 1), "mm")
    fuente_dato(d, t, 0.3, "GE Aerospace, GE9X engine page")
    return img


def g08(t):
    img, d = lienzo()
    texto(d, (960, 120), "Rolls-Royce Trent XWB", F_TIT, A(BLANCO, ap(t, 0.0, 0.4)), "mm")
    bx0, by0, bx1, by1 = 560, 230, 1360, 780
    caja(d, bx0, by0, bx1, by1, ap(t, 0.0, 0.5), A(CIAN, 1), 4)
    texto(d, ((bx0 + bx1) / 2, by0 - 36), "1 tonne", F_DATO_B, A(CIAN, ap(t, 0.2, 0.3)), "mm")
    ciclos = [(0.2, 1.0), (1.1, 1.9), (2.0, 3.0)]
    cols, filas = 32, 20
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
    for c in range(cols):
        for r in range(filas):
            if rango[c * filas + r] / (cols * filas) < f:
                x = bx0 + 25 + c * (bx1 - bx0 - 50) / (cols - 1)
                y = by0 + 25 + r * (by1 - by0 - 50) / (filas - 1)
                circulo(d, x, y, 7, A(CIAN, 1), 2, relleno=A(CIAN, 0.55))
    # reloj de 1 s
    texto(d, (bx1 + 60, 360), "1 s", F_DATO_B, A(GRIS, 1), "lm")
    d.rectangle((e(bx1 + 60), e(400), e(bx1 + 60 + 160), e(412)), outline=A(GRIS, 1), width=e(2))
    d.rectangle((e(bx1 + 60), e(400), e(bx1 + 60 + 160 * seg), e(412)), fill=A(CIAN, 1))
    kt = ap(t, 2.0, 0.5)
    texto_multi(d, (960, 890), [("> 1 tonne", A(NARANJA, kt)), (" of air / second", A(BLANCO, kt))], F_NUM if False else F_MED)
    return img


def g09(t):
    img, d = lienzo()
    motor(d, 1.0, None)
    ys = [MHH * f for f in (0.50, 0.62, 0.74, 0.86, 0.96)]
    # naranja por el medio
    ko = tramo(t, 0.35, 1.0)
    if ko > 0:
        flecha(d, (MX0 - 230, MCY), (MX0 - 230 + 420, MCY), A(NARANJA, 1), 6, 22, k=ko)
    i = 0
    for lado in (-1, 1):
        for y in ys:
            a = 1.25 + i * 0.12
            kk = tramo(t, a, a + 0.5)
            if kk > 0:
                flecha(d, (MX0 - 230, MCY + lado * y), (MX0 - 230 + 330, MCY + lado * y), A(CIAN, 1), 4, 18, k=kk)
            i += 1
    texto(d, (MX0 - 130, MCY + MHH + 70), "1 through the core", F_CHICO, A(NARANJA, ap(t, 0.9, 0.3)), "mm") if False else None
    texto(d, (900, 800), "", F_CHICO, BLANCO)
    k2 = ap(t, 1.0, 0.4)
    texto(d, (mx(0.6), MCY + MHH + 100), "core", F_ROT, A(NARANJA, k2), "mm")
    k3 = ap(t, 2.5, 0.4)
    texto(d, (mx(0.12), MCY - MHH - 70), "bypass", F_ROT, A(CIAN, k3), "mm")
    k4 = rebote(tramo(t, 3.5, 3.9))
    if k4 > 0:
        texto_multi(d, (960, 940), [("10", A(CIAN, 1)), (" : ", A(BLANCO, 1)), ("1", A(NARANJA, 1))],
                    fuente(F_T, 130 * (0.8 + 0.2 * k4), "Black"))
    return img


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
                fuente(F_T, 150, "Black"))
    return img


def g12(t):
    img, d = lienzo()
    for i, (nom, x) in enumerate((("FAN", 500), ("CORE", 1420))):
        texto(d, (x, 250), nom, F_TIT, A(BLANCO, ap(t, 0.0, 0.3)), "mm")
        caja(d, x - 330, 330, x + 330, 700, ap(t, 0.0, 0.5), A(CIAN if i == 0 else NARANJA, 1), 3)
    texto(d, (500, 470), "2,510", F_NUM2, A(CIAN, ap(t, 0.0, 0.3)), "mm")
    texto(d, (500, 610), "RPM", F_DATO_B, A(CIAN, ap(t, 0.0, 0.3)), "mm")
    v = cuenta(0, 11119, t, 0.2, 4.0)
    texto(d, (1420, 470), f"{int(round(v)):,}", F_NUM2, A(NARANJA, 1), "mm")
    texto(d, (1420, 610), "RPM", F_DATO_B, A(NARANJA, 1), "mm")
    # fan quieto, nucleo girando
    ventilador(d, 500, 820, 70, 0.3, 10, A(CIAN, 0.8), 2)
    ventilador(d, 1420, 820, 70, 6.0 * t * (0.3 + 0.7 * tramo(t, 0.2, 2.0)), 14, A(NARANJA, 1), 2)
    k = ap(t, 4.0, 0.35)
    texto(d, (960, 520), "≈ 4.4× faster", F_TIT, A(BLANCO, k), "mm") if False else None
    texto_multi(d, (960, 960), [("≈ 4.4×", A(NARANJA, k)), (" faster", A(BLANCO, k))], F_MED)
    fuente_dato(d, t, 0.3, "GE Aerospace, GE9X engine page")
    return img


def g13(t):
    img, d = lienzo()
    cx, cy, R = 960, 450, 320
    kd = ap(t, 0.0, 0.5)
    # dial: de 150 a 390 grados (240 grados) -- 1x a 60x
    a0, a1 = math.radians(150), math.radians(390)
    pts = [polar(cx, cy, R, a0 + (a1 - a0) * j / 60) for j in range(61)]
    polilinea(d, pts, kd, A(CIAN, 1), 4)
    for v in (1, 10, 20, 30, 40, 50, 60):
        a = a0 + (a1 - a0) * (v - 1) / 59
        p, q = polar(cx, cy, R, a), polar(cx, cy, R - 30, a)
        linea(d, p, q, kd, A(CIAN, 0.9), 3)
        texto(d, polar(cx, cy, R - 70, a), f"{v}×", F_CHICO, A(GRIS, kd), "mm")
    kv = suave(tramo(t, 0.4, 2.0))
    v = 1 + 59 * kv
    a = a0 + (a1 - a0) * (v - 1) / 59
    col = A(NARANJA, 1) if kv > 0.02 else A(BLANCO, 1)
    linea(d, (cx, cy), polar(cx, cy, R - 40, a), 1, col, 7)
    circulo(d, cx, cy, 20, col, 4, relleno=col)
    texto(d, (cx - 250, cy + 215), "1× outside", F_CHICO, A(GRIS, ap(t, 0.0, 0.4)), "mm")
    kn = ap(t, 1.5, 0.4)
    texto(d, (cx, cy + 290), f"×{int(round(v))}" if kv < 1 else "×60", F_NUM2, A(NARANJA, 1 if kv > 0.02 else 0), "mm")
    cells = [cel_squeeze(2.0), cel_heat(None), cel_push(None)]
    hud(d, t, cells, y=915, t_caja=0.1)
    del kn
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


def g16(t):
    img, d = lienzo()
    # izquierda: pistón
    cx = 520
    kb = ap(t, 0.0, 0.3)
    caja(d, cx - 110, 300, cx + 110, 700, kb, A(CIAN, 1), 4)
    ph = 520 + 80 * math.sin((t - 0.1) * 11) if t > 0.1 else 560
    d.rectangle((e(cx - 104), e(ph - 36), e(cx + 104), e(ph + 36)), outline=A(BLANCO, kb), width=e(4))
    linea(d, (cx, ph + 36), (cx, 820), 1, A(BLANCO, kb), 5)
    circulo(d, cx, 840, 28, A(BLANCO, kb), 4)
    ciclo = ((t - 0.1) * 11 / (2 * math.pi)) % 1
    if t > 0.1 and 0.20 < ciclo < 0.40:
        fl = 1 - abs(ciclo - 0.3) / 0.1
        for j in range(8):
            a = j * math.pi / 4 + 0.3
            linea(d, polar(cx, 350, 24, a), polar(cx, 350, 24 + 70 * fl, a), 1, A(NARANJA, fl), 5)
    texto(d, (cx, 940), "CAR: bang, bang, bang", F_DATO_B, A(BLANCO, ap(t, 0.1, 0.3)), "mm")
    # derecha: llama continua
    kj = ap(t, 1.6, 0.4)
    jx = 1400
    if kj > 0:
        caja(d, jx - 260, 330, jx + 260, 700, kj, A(CIAN, 1), 4)
        for j in range(3):
            fase = t * 9 + j * 2
            h = 150 + 14 * math.sin(fase * 1.7)
            w = 90 - j * 24
            pts = [(jx - 230, 515 + (j - 1) * 4)]
            for s in range(1, 9):
                u = s / 8
                pts.append((jx - 230 + 460 * u * 0.9, 515 - (h / 2 - j * 20) * math.sin(math.pi * u) * (0.9 + 0.1 * math.sin(fase + s))))
            for s in range(8, -1, -1):
                u = s / 8
                pts.append((jx - 230 + 460 * u * 0.9, 515 + (h / 2 - j * 20) * math.sin(math.pi * u) * (0.9 + 0.1 * math.cos(fase + s))))
            col = NARANJA if j < 2 else mezcla(NARANJA, BLANCO, 0.6)
            d.polygon([(e(x), e(y)) for x, y in pts], outline=A(col, kj), width=e(3),
                      fill=mezcla(FONDO, col, 0.2 * kj))
            del w
        texto(d, (jx, 940), "JET: one steady flame", F_DATO_B, A(BLANCO, kj), "mm")
    linea(d, (960, 300), (960, 900), ap(t, 1.5, 0.4), A(GRIS, 0.5), 2)
    return img


def g17(t):
    img, d = lienzo()
    texto(d, (960, 100), "gas leaving the flame", F_TIT, A(BLANCO, ap(t, 0.0, 0.4)), "mm")
    texto(d, (960, 165), "modern airliner engine", F_DATO, A(GRIS, ap(t, 0.0, 0.4)), "mm")
    T = cuenta(20, 1400, t, 0.3, 4.3)
    ys = termo(d, 640, 280, 860, 0, 1600, 200, 0.0, ap(t, 0.1, 0.4), T, escala=ap(t, 0.0, 0.4))
    kf = ap(t, 0.3, 0.3)
    texto(d, (900, ys(T) if T > 20 else 860), f"{int(round(T, -1)):,}" + ("" if t < 4.3 else ""), F_NUM2,
          A(NARANJA, kf), "lm") if False else None
    yv = ys(min(T, 1400))
    linea(d, (672, yv), (860, yv), kf, A(NARANJA, 1), 3)
    s = f"{int(round(T, -1)):,}" if t < 4.3 else "~1,400"
    texto(d, (880, yv - 5), s, F_NUM, A(NARANJA, kf), "lm")
    texto(d, (880 + d.textlength(s, font=F_NUM) / ESC + 20, yv + 28), "°C", F_TIT, A(NARANJA, kf), "lm")
    fuente_dato(d, t, 0.3, "University of Cambridge, DoITPoMS (superalloys)")
    return img


def g18(t):
    img, d = lienzo()
    escalera(d, t, [cel_squeeze(0.0, CIAN), cel_heat(0.3), cel_push(None)], t_caja=0.0)
    return img


def g20(t):
    img, d = lienzo()
    x0, x1, y0, y1 = 360, 1560, 430, 600
    texto(d, (960, 340), "TOTAL THRUST", F_ROT, A(BLANCO, ap(t, 0.0, 0.3)), "mm")
    caja(d, x0, y0, x1, y1, ap(t, 0.0, 0.5), A(CIAN, 1), 4)
    # frontera que oscila sin decidirse
    f = 0.72 + 0.12 * math.sin(t * 3.1) + 0.05 * math.sin(t * 7.3 + 1)
    xb = x0 + (x1 - x0) * f
    d.rectangle((e(x0 + 3), e(y0 + 3), e(xb), e(y1 - 3)), fill=mezcla(FONDO, CIAN, 0.28))
    d.rectangle((e(xb), e(y0 + 3), e(x1 - 3), e(y1 - 3)), fill=mezcla(FONDO, GRIS, 0.2))
    linea(d, (xb, y0 - 40), (xb, y1 + 40), 1, A(NARANJA, 1), 5)
    texto(d, ((x0 + xb) / 2, 515), "FAN", F_DATO_B, A(BLANCO, 1), "mm")
    texto(d, ((xb + x1) / 2, 515), "CORE", F_DATO_B, A(BLANCO, 1), "mm") if x1 - xb > 150 else None
    texto(d, (xb, y1 + 90), "?", F_NUM, A(NARANJA, 1), "mm")
    k = ap(t, 1.0, 0.5)
    texto(d, (960, 850), "depends on the engine", F_DATO_B, A(BLANCO, k), "mm")
    texto(d, (960, 905), "and the phase of flight", F_DATO_B, A(BLANCO, k), "mm")
    return img


def g21(t):
    img, d = lienzo()
    x0, x1, y0, y1 = 360, 1560, 430, 600
    texto(d, (960, 340), "TOTAL THRUST", F_ROT, A(BLANCO, 1), "mm")
    caja(d, x0, y0, x1, y1, 1, A(CIAN, 1), 4)
    ks = rebote(tramo(t, 0.0, 1.0))
    f = 0.8 + (0.75 - 0.8) * ks + 0.07 * (1 - tramo(t, 0.0, 0.5)) * math.sin(t * 20)
    xb = x0 + (x1 - x0) * f
    d.rectangle((e(x0 + 3), e(y0 + 3), e(xb), e(y1 - 3)), fill=mezcla(FONDO, NARANJA, 0.3))
    d.rectangle((e(xb), e(y0 + 3), e(x1 - 3), e(y1 - 3)), fill=mezcla(FONDO, CIAN, 0.1))
    linea(d, (xb, y0 - 30), (xb, y1 + 30), 1, A(NARANJA, 1), 5)
    texto(d, ((x0 + xb) / 2, 515), "FAN", F_DATO_B, A(BLANCO, 1), "mm")
    texto(d, ((xb + x1) / 2, 515), "CORE", F_DATO_B, A(CIAN, 1), "mm")
    kt = ap(t, 0.2, 0.6)
    texto_multi(d, (960, 760), [("FAN AIR  ", A(NARANJA, kt)), ("≥ 3/4", A(NARANJA, kt))], F_NUM)
    texto(d, (960, 880), "CORE: the rest", F_DATO_B, A(CIAN, ap(t, 1.2, 0.4)), "mm")
    # llave sobre la parte del ventilador
    ky = ap(t, 0.8, 0.5)
    cota(d, (x0, 395), (x0 + (xb - x0) * ky, 395), ky, A(NARANJA, 1), 3)
    return img


def g22(t):
    img, d = lienzo()
    T = cuenta(1000, 1340, t, 0.3, 2.5)
    ys = termo(d, 560, 240, 840, 1000, 1600, 100, 0.0, ap(t, 0.0, 0.3), T, col=CIAN, escala=ap(t, 0.0, 0.4))
    kl = tramo(t, 2.5, 3.2)
    y = ys(1340)
    if kl > 0:
        linea(d, (600, y), (600 + 700 * suave(kl), y), 1, A(NARANJA, 1), 5)
        texto(d, (680, y - 38), "superalloy starts to melt", F_DATO_B, A(BLANCO, kl), "lm")
        texto(d, (680, y + 85), "~1,340 °C", F_NUM, A(NARANJA, kl), "lm")
    texto(d, (960, 110), "How hot can the metal get?", F_TIT, A(BLANCO, ap(t, 0.0, 0.5)), "mm")
    fuente_dato(d, t, 0.5, "BAM, CMSX-4 solidus (1,612 K)")
    return img


def g23(t):
    img, d = lienzo()
    ys = termo(d, 560, 240, 840, 1000, 1600, 100, 0.0, 0.0, 0, col=CIAN, escala=1.0)
    y13 = ys(1340)
    rayas(d, (600, y13), (1560, y13), A(GRIS, 1), 3, fase=t * 20)
    texto(d, (1580, y13 + 4), "~1,340 °C melts", F_CHICO, A(GRIS, 1), "lm") if False else None
    texto(d, (1100 + 480, y13 + 28), "alloy melts ~1,340 °C", F_CHICO, A(GRIS, 1), "rm")
    kb = suave(tramo(t, 0.2, 1.5))
    pul = 1.0 + (0.012 * math.sin((t - 3.1) * 7) if t > 3.1 else 0)
    T = 1000 + (1400 - 1000) * kb
    ytop = ys(T)
    if t > 3.1:
        ytop -= 3 * math.sin((t - 3.1) * 7)
    bx0, bx1 = 900, 1160
    d.rectangle((e(bx0), e(ytop), e(bx1), e(840)), fill=mezcla(FONDO, NARANJA, 0.35), outline=NARANJA, width=e(4))
    if T > 1340:
        al = 0.55 + (0.12 * math.sin((t - 3.1) * 7) if t > 3.1 else 0)
        d.rectangle((e(bx0 + 4), e(ytop + 4), e(bx1 - 4), e(y13)), fill=mezcla(FONDO, ROJO, min(1, al + 0.3)))
    texto(d, ((bx0 + bx1) / 2, 900), "GAS", F_ROT, A(BLANCO, kb), "mm")
    texto(d, (bx1 + 40, ytop - 45), "GAS ~1,400 °C", F_DATO_B, A(NARANJA, ap(t, 1.2, 0.4)), "lm")
    texto(d, (960, 110), "Gas hotter than the metal melts", F_TIT, A(BLANCO, ap(t, 0.0, 0.5)), "mm")
    del pul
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


def g25(t):
    img, d = lienzo()
    x_g, x_c, x_m, x_f, y0, y1 = 280, 860, 1000, 1560, 260, 780
    kg = ap(t, 0.0, 0.4)
    d.rectangle((e(x_g), e(y0), e(x_c), e(y1)), fill=mezcla(FONDO, NARANJA, 0.16 * kg))
    d.rectangle((e(x_c), e(y0), e(x_m), e(y1)), fill=mezcla(FONDO, CIAN, 0.32 * ap(t, 0.2, 0.5)))
    caja(d, x_g, y0, x_f, y1, ap(t, 0.0, 0.6), A(CIAN, 1), 3)
    linea(d, (x_c, y0), (x_c, y1), ap(t, 0.2, 0.4), A(CIAN, 1), 3)
    linea(d, (x_m, y0), (x_m, y1), ap(t, 0.3, 0.4), A(CIAN, 1), 3)
    km = ap(t, 0.4, 0.5)
    for y in range(y0 + 30, y1, 40):
        linea(d, (x_m + 20, y + 30), (x_m + 90, y - 30), km, A(GRIS, 0.5), 2)
    for y in range(y0 + 60, y1, 90):
        # particulas de gas que empujan
        xg = x_g + 40 + ((t * 160 + y * 1.7) % (x_c - x_g - 90))
        circulo(d, xg, y, 8, A(NARANJA, 0.9), 2)
    texto(d, ((x_g + x_c) / 2, y1 + 55), "GAS ~1,400 °C", F_DATO_B, A(NARANJA, ap(t, 0.2, 0.4)), "mm")
    texto(d, ((x_c + x_m) / 2, y1 + 55), "CERAMIC", F_ROT, A(CIAN, ap(t, 0.5, 0.4)), "mm")
    texto(d, ((x_m + x_f) / 2, y1 + 55), "METAL", F_DATO_B, A(BLANCO, km), "mm")
    kf = ap(t, 1.5, 0.5)
    if kf > 0:
        flecha(d, (930, y0 + 60), (930, y0 + 60 + 260 * kf), A(NARANJA, 1), 6, 24)
        texto(d, (930, y0 - 40), "−100 to −300 °C", F_DATO_B, A(NARANJA, kf), "mm")
    texto(d, (960, 120), "Ceramic coating: the metal sees a cooler surface", F_TIT if False else F_DATO_B,
          A(BLANCO, ap(t, 0.0, 0.5)), "mm")
    fuente_dato(d, t, 1.5, "University of Cambridge, DoITPoMS (coatings)")
    return img


def _perfil(u, esp=1.0):
    """semiespesor relativo (NACA 00xx)"""
    return 5 * 0.3 * esp * (0.2969 * math.sqrt(u) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.1015 * u ** 4)


def g26(t):
    img, d = lienzo()
    cx0, cy, ch = 560, 540, 760
    us = [(j / 60) ** 1.6 for j in range(61)]
    sup = [(cx0 + u * ch, cy - _perfil(u) * ch) for u in us]
    inf = [(cx0 + u * ch, cy + _perfil(u) * ch) for u in us]
    kdib = ap(t, 0.0, 0.6)
    polilinea(d, sup, kdib, A(BLANCO, 1), 5)
    polilinea(d, inf, kdib, A(BLANCO, 1), 5)
    # hueco interior
    ui = [0.08 + 0.7 * j / 30 for j in range(31)]
    polilinea(d, [(cx0 + u * ch, cy - _perfil(u, 0.62) * ch) for u in ui], kdib, A(GRIS, 0.8), 2)
    polilinea(d, [(cx0 + u * ch, cy + _perfil(u, 0.62) * ch) for u in ui], kdib, A(GRIS, 0.8), 2)
    # aire frio que entra por dentro
    kin = ap(t, 0.3, 0.6)
    for j, u in enumerate((0.15, 0.3, 0.45, 0.6)):
        xx = cx0 + u * ch
        fase = (t * 120 + j * 40) % 160
        flecha(d, (xx, cy + 8 + fase * 0.3 - 40), (xx, cy - 30 - 0.0 + fase * 0.3 - 40 + 30), A(CIAN, kin), 3, 12) if False else None
        yy = cy + _perfil(u, 0.62) * ch - 12 - ((t * 140 + j * 50) % 110)
        flecha(d, (xx, yy + 40), (xx, yy), A(CIAN, kin * 0.9), 3, 12)
    # agujeritos y pelicula
    huecos = (0.06, 0.16, 0.30, 0.46, 0.62)
    kp = tramo(t, 0.8, 2.5)
    for u in huecos:
        for lado in (-1, 1):
            px, py = cx0 + u * ch, cy + lado * _perfil(u) * ch
            circulo(d, px, py, 7, A(FONDO, 1), 3, relleno=FONDO)
            circulo(d, px, py, 7, A(CIAN, 1), 2)
    for lado in (-1, 1):
        for desf, ug in enumerate((0.06, 0.16, 0.30, 0.46)):
            pts = []
            for s in range(0, 16):
                u = ug + (0.98 - ug) * s / 15
                pts.append((cx0 + u * ch + 3, cy + lado * (_perfil(u) * ch + 20 + 4 * desf)))
            ut = pts[0]
            del ut
            polilinea(d, pts, tramo(kp, desf * 0.12, 0.75 + desf * 0.08), A(CIAN, 1), 3)
    # gas naranja desviado, con rayas que corren
    for lado in (-1, 1):
        for i, off in enumerate((70, 110, 150)):
            pts = []
            for s in range(0, 45):
                x = 120 + s * 40
                u = (x - cx0) / ch
                th = _perfil(max(0.0, min(1.0, u))) * ch if 0 <= u <= 1 else 0
                pts.append((x, cy + lado * (th + off) * (1 if th > 0 else 1) + (0 if th > 0 else lado * 0)))
            kg = ap(t, 0.2, 0.4)
            for a, b in zip(pts[:-1], pts[1:]):
                rayas(d, a, b, A(NARANJA, kg * 0.9), 3, fase=t * 150, seg=16, hueco=14)
    # linea central que choca y se divide (flecha)
    flecha(d, (120, cy), (cx0 - 50, cy), A(NARANJA, ap(t, 0.2, 0.4)), 4, 16)
    texto(d, (120, cy - 40), "GAS ~1,400 °C", F_ROT, A(NARANJA, ap(t, 0.2, 0.4)), "lm")
    texto(d, (cx0 + 0.36 * ch, cy), "cool air", F_ROT, A(CIAN, kin), "mm")
    texto(d, (960, 120), "A film of cool air wraps the blade", F_DATO_B, A(BLANCO, ap(t, 2.5, 0.4)), "mm")
    texto(d, (960, 990), "The hot gas never quite touches the metal.", F_DATO_B, A(BLANCO, ap(t, 3.0, 0.5)), "mm")
    return img


def g27(t):
    img, d = lienzo()
    ys = termo(d, 560, 240, 840, 600, 1600, 200, 0.0, 0.0, 0, col=CIAN, escala=1.0)
    T0 = ys(600)
    del T0
    filas = [(1400, "GAS", "~1,400 °C", BLANCO, 0.2), (1340, "MELT", "~1,340 °C", BLANCO, 1.0)]
    for T, nom, val, col, ta in filas:
        k = ap(t, ta, 0.4)
        y = ys(T)
        linea(d, (600, y), (600 + 120 * k, y), 1, A(col, 1), 4)
        dy = -22 if nom == "GAS" else 22
        texto(d, (740, y + dy), nom, F_ROT, A(col, k), "lm")
        texto(d, (860, y + dy), val, F_DATO_B, A(col, k), "lm")
    k = ap(t, 2.0, 0.5)
    ya, yb = ys(1000), ys(900)
    d.rectangle((e(596), e(ya), e(724), e(yb)), fill=mezcla(FONDO, NARANJA, 0.35 * k), outline=A(NARANJA, k), width=e(4))
    texto(d, (760, (ya + yb) / 2), "METAL", F_ROT, A(NARANJA, k), "lm")
    texto(d, (900, (ya + yb) / 2 + 55), "~900–1,000 °C", F_NUM, A(NARANJA, k), "lm")
    texto(d, (960, 110), "Where the metal actually sits", F_TIT, A(BLANCO, ap(t, 0.0, 0.5)), "mm")
    return img


def g29(t):
    img, d = lienzo()
    v = cuenta(0, 134300, t, 0.2, 4.8)
    texto(d, (960, 140), "GE9X", F_TIT, A(BLANCO, ap(t, 0.0, 0.4)), "mm")
    s = f"{int(round(v)):,}"
    texto(d, (960, 440), s, fuente(F_T, 230, "Black"), A(NARANJA, 1 if v > 5 else 0.0), "mm")
    texto(d, (960, 650), "lbf", F_MED, A(BLANCO, ap(t, 0.2, 0.4)), "mm")
    caja(d, 360, 760, 1560, 830, ap(t, 0.0, 0.5), A(CIAN, 1), 3)
    d.rectangle((e(366), e(766), e(366 + 1188 * (v / 134300)), e(824)), fill=mezcla(FONDO, NARANJA, 0.5))
    texto(d, (960, 900), "thrust at takeoff rating", F_CHICO, A(GRIS, 0.0), "mm") if False else None
    fuente_dato(d, t, 0.3, "GE Aerospace, GE9X engine page")
    return img


def g30(t):
    img, d = lienzo()
    ka = tramo(t, 0.15, 0.9)
    bob = 4 * math.sin(t * 5) * ap(t, 0.8, 0.3)
    yb = 520 + bob
    # flecha de empuje que sube
    flecha(d, (960, 1010), (960, 760 - 0 + 0), A(NARANJA, 1), 12, 40, k=ka) if False else None
    ytip = 1010 - (1010 - 700) * suave(ka)
    if ka > 0:
        d.rectangle((e(930), e(min(ytip + 30, 1010)), e(990), e(1010)), fill=mezcla(FONDO, NARANJA, 0.55), outline=NARANJA, width=e(4))
        d.polygon([(e(890), e(ytip + 40)), (e(1030), e(ytip + 40)), (e(960), e(ytip - 30))], fill=NARANJA)
    kb = rebote(tramo(t, 0.8, 1.2))
    if kb > 0:
        by = yb - (1 - kb) * 160
        d.rectangle((e(660), e(by - 180), e(1260), e(by + 90 + 0)), outline=A(BLANCO, 1), width=e(5),
                    fill=mezcla(FONDO, BLANCO, 0.08))
        texto(d, (960, by - 45), "≈ 61 tonnes", F_NUM if False else fuente(F_T, 92, "Black"), A(NARANJA, 1), "mm")
    texto(d, (1180, 900), "one engine", F_DATO_B, A(BLANCO, ap(t, 1.4, 0.5)), "lm")
    texto(d, (700, 900), "thrust", F_DATO_B, A(NARANJA, ap(t, 0.6, 0.4)), "rm")
    return img


def g31(t):
    img, d = lienzo()
    escalera(d, t, [cel_squeeze(3.3), cel_heat(None), cel_push(None)], t_caja=0.0)
    k = rebote(tramo(t, 1.0, 1.4))
    if k > 0:
        texto_multi(d, (960, 180), [("1", A(NARANJA, 1)), (" in 11", A(BLANCO, 1))], fuente(F_T, 120 * (0.8 + 0.2 * k), "Black"))
        texto(d, (960, 290), "of the air goes through the core", F_DATO, A(GRIS, ap(t, 1.2, 0.4)), "mm")
    return img


def g32(t):
    img, d = lienzo()
    escalera(d, t, [cel_squeeze(0.0, CIAN), cel_heat(0.0, CIAN), cel_push(1.0, NARANJA, largo=True)], t_caja=0.0)
    return img


CLIPS = {n[1:]: f for n, f in globals().items() if n.startswith("g") and n[1:].isdigit()}


def _tomas():
    ficha = json.loads(FICHA.read_text(encoding="utf-8"))
    return {Path(x["video"]).stem: x for x in ficha["tomas"] if "video" in x}


def _cuadro(arg):
    num, t = arg
    return CLIPS[num](t).resize((1920, 1080), Image.LANCZOS).tobytes()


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
