"""Gráficos 2D del video 01 completo, estilo "plano técnico animado" (aprobado 2026-12-06).

Uso: python graficos_2d_7min.py TIEMPOS.json FUENTE_TITULO.ttf FUENTE_TEXTO.ttf CARPETA_SALIDA [clip ...]

Cada clip se cuadra con la voz: los tiempos salen de tiempos_7min.json (inicio de cada frase).
Datos: solo los de videos/01_camion_basura/datos_camion.md; la fuente va en letra chica.
El bloque serio va sin naranja y sin rebotes.
"""
import json
import math
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FPS = 30
ESC = 2
W, H = 1920 * ESC, 1080 * ESC
FONDO = (16, 27, 44)
REJILLA = (28, 44, 68)
CIAN = (140, 210, 240)
BLANCO = (235, 240, 245)
NARANJA = (255, 138, 36)
GRIS = (120, 140, 165)

ARGS = sys.argv[1:]
TIEMPOS = json.loads(Path(ARGS[0]).read_text(encoding="utf-8"))
F_T, F_S = ARGS[1], ARGS[2]


def L(prefijo):
    """Segundo en que empieza la frase que comienza con `prefijo`."""
    return next(x["t"] for x in TIEMPOS["lineas"] if x["texto"].startswith(prefijo))


def fuente(ruta, tam, peso):
    f = ImageFont.truetype(ruta, int(tam * ESC))
    f.set_variation_by_name(peso)
    return f


F_GRANDE = fuente(F_T, 84, "Black")
F_TIT = fuente(F_T, 60, "Black")
F_NUM = fuente(F_T, 110, "Black")
F_NUM2 = fuente(F_T, 180, "Black")
F_DATO = fuente(F_S, 38, "Regular")
F_DATO_B = fuente(F_S, 40, "Bold")
F_CHICO = fuente(F_S, 28, "Regular")
F_FUENTE = fuente(F_S, 22, "Regular")


# ---------------------------------------------------------------- curvas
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


def mezcla(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def A(color, k):
    return mezcla(FONDO, color, max(0.0, min(1.0, k)))


def e(v):
    return int(v * ESC)


# ---------------------------------------------------------------- piezas comunes
def lienzo(k_rejilla=1.0):
    img = Image.new("RGB", (W, H), FONDO)
    d = ImageDraw.Draw(img)
    paso = e(60)
    for x in range(0, W, paso):
        d.line(((x, 0), (x, H)), fill=A(REJILLA, k_rejilla), width=ESC)
    for y in range(0, H, paso):
        d.line(((0, y), (W, y)), fill=A(REJILLA, k_rejilla), width=ESC)
    return img, d


def texto(d, xy, t, f, color, ancla="la"):
    d.text((e(xy[0]), e(xy[1])), t, font=f, fill=color, anchor=ancla)


def titulo(d, t, t0, s, serio=False):
    k = suave(tramo(t, t0, t0 + 0.5))
    texto(d, (960, 95 + (0 if serio else (1 - k) * 18)), s, F_TIT, A(BLANCO, k), "ma")


def fuente_dato(d, t, t0, s):
    texto(d, (60, 1040), "Source: " + s, F_FUENTE, A(GRIS, suave(tramo(t, t0, t0 + 0.6)) * 0.8), "ls")


def linea(d, p0, p1, k, color, ancho):
    k = min(1.0, k)
    if k <= 0:
        return
    p = (p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k)
    d.line(((e(p0[0]), e(p0[1])), (e(p[0]), e(p[1]))), fill=color, width=e(ancho))


def caja(d, x0, y0, x1, y1, k, color, ancho=3):
    """Rectángulo que se dibuja solo (perímetro en orden)."""
    lados = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
    for i, (a, b) in enumerate(lados):
        linea(d, a, b, k * 4 - i, color, ancho)


def flecha(d, p0, p1, color, ancho=4, punta=18):
    linea(d, p0, p1, 1, color, ancho)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    pts = [p1, (p1[0] - punta * math.cos(ang - 0.45), p1[1] - punta * math.sin(ang - 0.45)),
           (p1[0] - punta * math.cos(ang + 0.45), p1[1] - punta * math.sin(ang + 0.45))]
    d.polygon([(e(x), e(y)) for x, y in pts], fill=color)


def persona(d, cx, piso, alto, color, ancho=4):
    """Silueta de línea (escala), sin rasgos."""
    r = alto * 0.11
    cab = (cx, piso - alto + r)
    d.ellipse((e(cab[0] - r), e(cab[1] - r), e(cab[0] + r), e(cab[1] + r)), outline=color, width=e(ancho))
    cuello, cadera = piso - alto + 2 * r, piso - alto * 0.45
    linea(d, (cx, cuello), (cx, cadera), 1, color, ancho)
    linea(d, (cx, cuello + alto * 0.08), (cx - alto * 0.18, cadera - alto * 0.02), 1, color, ancho)
    linea(d, (cx, cuello + alto * 0.08), (cx + alto * 0.18, cadera - alto * 0.02), 1, color, ancho)
    linea(d, (cx, cadera), (cx - alto * 0.12, piso), 1, color, ancho)
    linea(d, (cx, cadera), (cx + alto * 0.12, piso), 1, color, ancho)


def camion_perfil(d, x0, piso, largo, k, color, ancho=4):
    """Camión de carga trasera de perfil, en líneas (cabina a la izquierda)."""
    h = largo * 0.36
    pts = [
        ((x0, piso - h * 0.25), (x0, piso - h * 0.75)),                     # frente cabina
        ((x0, piso - h * 0.75), (x0 + largo * 0.06, piso - h * 0.85)),
        ((x0 + largo * 0.06, piso - h * 0.85), (x0 + largo * 0.2, piso - h * 0.85)),
        ((x0 + largo * 0.2, piso - h * 0.85), (x0 + largo * 0.2, piso - h * 0.25)),
        ((x0 + largo * 0.22, piso - h * 0.3), (x0 + largo * 0.22, piso - h)),  # cuerpo
        ((x0 + largo * 0.22, piso - h), (x0 + largo * 0.8, piso - h)),
        ((x0 + largo * 0.8, piso - h), (x0 + largo, piso - h * 0.82)),        # compuerta
        ((x0 + largo, piso - h * 0.82), (x0 + largo, piso - h * 0.3)),
        ((x0 + largo, piso - h * 0.3), (x0 + largo * 0.8, piso - h * 0.22)),
        ((x0, piso - h * 0.25), (x0 + largo, piso - h * 0.25)),              # chasis
    ]
    n = len(pts)
    for i, (a, b) in enumerate(pts):
        linea(d, a, b, k * n - i, color, ancho)
    kr = tramo(k, 0.7, 1.0)
    for rx in (0.12, 0.62, 0.74):
        cx, cy, r = x0 + largo * rx, piso - h * 0.13, h * 0.13
        if kr > 0:
            d.arc((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), 0, 360 * kr, fill=color, width=e(ancho))


def fundido(img, t, t0, t1, entra=0.35, sale=0.35):
    k = suave(tramo(t, t0, t0 + entra)) * (1 - suave(tramo(t, t1 - sale, t1)))
    if k >= 1:
        return img
    return Image.blend(Image.new("RGB", img.size, FONDO), img, k)


def cuenta(v0, v1, t, a, b):
    return v0 + (v1 - v0) * suave(tramo(t, a, b))


# ================================================================ REGLAS (118.65 - 144.45)
def reglas(t):
    img, d = lienzo()
    p1, p2, p3, p4 = L("Some safety rules"), L("Safety guidelines"), L("Even the workers"), L("You are not on the steps")
    fin = L("And notice the floor")
    if t < p2:
        titulo(d, t, p1, "Safety rules")
        # panel que avanza hacia una pared y se detiene antes
        k = suave(tramo(t, p1 + 0.6, p1 + 3.2))
        pared = 1300
        x = 520 + (pared - 160 - 520) * k
        linea(d, (pared, 330), (pared, 760), suave(tramo(t, p1, p1 + 0.6)), BLANCO, 5)
        for y in range(340, 760, 40):
            linea(d, (pared, y), (pared + 30, y - 30), suave(tramo(t, p1 + 0.2, p1 + 0.8)), A(GRIS, 0.8), 2)
        kp = suave(tramo(t, p1 + 0.3, p1 + 0.8))
        d.rectangle((e(x - 60), e(360), e(x), e(730)), outline=A(CIAN, kp), width=e(4))
        flecha(d, (x - 230, 545), (x - 75, 545), A(CIAN, kp * (1 - k * 0.6)))
        kc = suave(tramo(t, p1 + 3.2, p1 + 3.8))
        if kc > 0:
            col = A(NARANJA, kc)
            linea(d, (x + 8, 800), (pared - 8, 800), 1, col, 4)
            for xx in (x + 8, pared - 8):
                linea(d, (xx, 780), (xx, 820), 1, col, 4)
            texto(d, ((x + pared) / 2, 840), "6 – 16 in", F_DATO_B, col, "ma")
        texto(d, (960, 930), "If the controls are released, the panel must stop", F_DATO,
              A(BLANCO, suave(tramo(t, p1 + 1.0, p1 + 1.6))), "ma")
        texto(d, (960, 980), "short of any pinch point.", F_DATO, A(BLANCO, suave(tramo(t, p1 + 1.0, p1 + 1.6))), "ma")
        fuente_dato(d, t, p1, "Ontario workplace regulation (150–406 mm)")
        return fundido(img, t, p1, p2)
    if t < p3:
        titulo(d, t, p2, "Safety guidelines")
        k = suave(tramo(t, p2 + 0.2, p2 + 1.2))
        # tolva vista de lado y una persona dentro
        pts = [(700, 420), (760, 720), (1160, 720), (1240, 420)]
        for i in range(3):
            linea(d, pts[i], pts[i + 1], k * 3 - i, A(CIAN, 1), 5)
        persona(d, 960, 700, 220, A(BLANCO, suave(tramo(t, p2 + 0.8, p2 + 1.3))))
        kx = rebote(tramo(t, p2 + 1.6, p2 + 2.0))
        if kx > 0:
            r = 170 * kx
            linea(d, (960 - r, 590 - r), (960 + r, 590 + r), 1, NARANJA, 12)
            linea(d, (960 - r, 590 + r), (960 + r, 590 - r), 1, NARANJA, 12)
        texto(d, (960, 820), "No one should ever ride in the hopper.", F_DATO_B,
              A(BLANCO, suave(tramo(t, p2 + 1.0, p2 + 1.6))), "ma")
        fuente_dato(d, t, p2, "NIOSH 97-110")
        return fundido(img, t, p2, p3)
    if t < p4:
        titulo(d, t, p3, "Riding steps: the rules")
        filas = [("Not while backing up", None), ("Not above", (10, "mph")), ("Not for more than", (0.2, "mi"))]
        dur = p4 - p3
        for i, (txt, num) in enumerate(filas):
            a = p3 + 0.6 + i * dur * 0.27
            k = rebote(tramo(t, a, a + 0.45))
            y = 330 + i * 170
            caja(d, 430, y, 490, y + 60, suave(tramo(t, a, a + 0.4)), A(CIAN, 1), 4)
            if k > 0:  # palomita
                linea(d, (442, y + 32), (458, y + 48), min(1, k * 2), NARANJA, 6)
                linea(d, (458, y + 48), (482, y + 12), max(0, k * 2 - 1), NARANJA, 6)
            texto(d, (530 - (1 - k) * 20, y + 30), txt, F_DATO_B, A(BLANCO, suave(tramo(t, a, a + 0.4))), "lm")
            if num:
                v = cuenta(0, num[0], t, a + 0.2, a + 1.0)
                s = f"{v:.0f} {num[1]}" if num[0] >= 1 else f"{v:.1f} {num[1]}"
                ancho = d.textlength(txt, font=F_DATO_B) / ESC
                texto(d, (550 + ancho, y + 30), s, F_DATO_B, A(NARANJA, suave(tramo(t, a, a + 0.4))), "lm")
        fuente_dato(d, t, p3, "NIOSH 97-110")
        return fundido(img, t, p3, p4)
    titulo(d, t, p4, "Rules for riding in the hopper")
    k = suave(tramo(t, p4 + 0.3, p4 + 1.0))
    caja(d, 560, 330, 1360, 700, k, A(CIAN, 1), 4)
    for i in range(4):
        linea(d, (620, 400 + i * 80), (1300, 400 + i * 80), suave(tramo(t, p4 + 0.6, p4 + 1.2)), A(GRIS, 0.35), 2)
    kn = rebote(tramo(t, p4 + 2.0, p4 + 2.4))
    if kn > 0:
        texto(d, (960, 515), "None.", fuente(F_T, 90 * (0.8 + 0.2 * kn), "Black"), A(NARANJA, min(1, kn)), "mm")
    texto(d, (960, 800), "Nobody planned for it.", F_DATO, A(BLANCO, suave(tramo(t, p4 + 3.2, p4 + 3.8)) * 0.9), "ma")
    return fundido(img, t, p4, fin)


# ================================================================ DENSIDAD (155.06 - 192.15)
ANG = math.radians(30)


def iso(x, y, z, ox, oy, s):
    return ox + (x - y) * math.cos(ANG) * s, oy + (x + y) * math.sin(ANG) * s - z * s


def cubo(d, ox, oy, s, alto, k, color, ancho):
    v = {(x, y, z): iso(x, y, z * alto, ox, oy, s) for x in (0, 1) for y in (0, 1) for z in (0, 1)}
    aristas = [((0, 0, 0), (1, 0, 0)), ((1, 0, 0), (1, 1, 0)), ((1, 1, 0), (0, 1, 0)), ((0, 1, 0), (0, 0, 0)),
               ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((1, 1, 0), (1, 1, 1)), ((0, 1, 0), (0, 1, 1)),
               ((0, 0, 1), (1, 0, 1)), ((1, 0, 1), (1, 1, 1)), ((1, 1, 1), (0, 1, 1)), ((0, 1, 1), (0, 0, 1))]
    for i, (a, b) in enumerate(aristas):
        pa, pb = v[a], v[b]
        kk = min(1.0, k * 12 - i)
        if kk > 0:
            d.line(((pa[0], pa[1]), (pa[0] + (pb[0] - pa[0]) * kk, pa[1] + (pb[1] - pa[1]) * kk)), fill=color,
                   width=e(ancho))
    return v


import random  # noqa: E402

random.seed(5)
BASURA = [dict(u=random.uniform(0.15, 0.85), v=random.uniform(0.15, 0.85), w=random.uniform(0.08, 0.9),
               r=random.uniform(0.05, 0.09), lados=random.choice([3, 4, 5, 0]), giro=random.uniform(0, 6.28))
          for _ in range(26)]


def pedazos(d, ox, oy, s, alto, aplaste, k, color):
    for b in BASURA:
        cx, cy = iso(b["u"], b["v"], b["w"] * alto, ox, oy, s)
        rx, ry = b["r"] * s * (1 + 0.6 * aplaste), b["r"] * s * (1 - 0.65 * aplaste)
        if b["lados"] == 0:
            d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=A(color, k), width=2 * ESC)
        else:
            pts = [(cx + rx * math.cos(b["giro"] + 2 * math.pi * i / b["lados"]),
                    cy + ry * math.sin(b["giro"] + 2 * math.pi * i / b["lados"])) for i in range(b["lados"])]
            d.polygon(pts, outline=A(color, k), width=2 * ESC)


def cubos_densidad(d, ts):
    """La muestra aprobada (densidad_5s.mp4), con su tiempo propio ts de 0 a 4.6."""
    texto(d, (960, 95), "Same trash. Less space.", F_TIT, A(BLANCO, suave(tramo(ts, 0.1, 0.6))), "ma")
    s, base_y = e(230), e(700)
    ox_i, oy_i = e(620), base_y - s
    cubo(d, ox_i, oy_i, s, 1.0, tramo(ts, 0.3, 1.3), CIAN, 3)
    pedazos(d, ox_i, oy_i, s, 1.0, 0.0, suave(tramo(ts, 1.0, 1.6)) * 0.7, CIAN)
    kn = suave(tramo(ts, 0.8, 1.6))
    texto(d, (620, 750), "Loose trash", F_DATO, A(GRIS, kn), "ma")
    texto(d, (620, 795), f"{int(cuenta(250, 300, ts, 0.8, 1.6)):,} lb", F_NUM, A(BLANCO, kn), "ma")
    texto(d, (620, 935), "per cubic yard", F_CHICO, A(GRIS, kn), "ma")
    ox_d = e(1300)
    aplaste = suave(tramo(ts, 2.0, 3.2))
    alto = 1.0 - 0.7 * aplaste
    cubo(d, ox_d, oy_i, s, alto, tramo(ts, 1.2, 2.0), CIAN, 3)
    pedazos(d, ox_d, oy_i, s, alto, aplaste, suave(tramo(ts, 1.6, 2.1)) * 0.7, CIAN)
    kp = rebote(tramo(ts, 1.7, 2.1))
    if kp > 0:
        hp = alto + 0.55 * (1 - kp) + 0.02
        tapa = [iso(x, y, hp, ox_d, oy_i, s) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
        d.polygon(tapa, fill=mezcla(FONDO, NARANJA, 0.18), outline=NARANJA, width=4 * ESC)
        cx, cy = iso(0.5, 0.5, hp, ox_d, oy_i, s)
        d.line(((cx, cy), (cx, cy - e(190))), fill=NARANJA, width=e(10))
    kn2 = suave(tramo(ts, 1.6, 2.2))
    texto(d, (1300, 750), "Inside the truck", F_DATO, A(GRIS, kn2), "ma")
    col = mezcla(BLANCO, NARANJA, suave(tramo(ts, 2.8, 3.3)))
    texto(d, (1300, 795), f"up to {int(cuenta(300, 1000, ts, 2.0, 3.2)):,} lb", F_NUM, A(col, kn2), "ma")
    texto(d, (1300, 935), "per cubic yard", F_CHICO, A(GRIS, kn2), "ma")
    kc = suave(tramo(ts, 3.3, 3.9))
    if kc > 0:
        a, b = iso(1, 0, 0, ox_d, oy_i, s), iso(1, 0, alto, ox_d, oy_i, s)
        x = a[0] + e(70)
        c = A(NARANJA, kc)
        d.line(((x, a[1]), (x, b[1])), fill=c, width=e(4))
        for y in (a[1], b[1]):
            d.line(((x - e(16), y), (x + e(16), y)), fill=c, width=e(4))
        d.text((x + e(30), (a[1] + b[1]) / 2), "≈ 1/3 of the space", font=F_DATO, fill=c, anchor="lm")
    texto(d, (960, 1000), "Unfortunately, that includes you.", F_DATO, A(BLANCO, suave(tramo(ts, 4.0, 4.5)) * 0.85),
          "ms")


def densidad(t):
    img, d = lienzo()
    p1, p2, p3 = L("So how hard"), L("Honest answer"), L("A cubic yard")
    p4, p5 = L("Inside the truck, that same"), L("Same trash.")
    p6, p7, p8, p9 = L("Take a twenty"), L("That's our math"), L("And the truck itself"), L("You do not.")
    fin = L("Let's say you missed")
    if t < p3:
        k = suave(tramo(t, p1, p1 + 0.5))
        texto(d, (960, 200 + (1 - k) * 20), "How hard does it squeeze?", F_GRANDE, A(BLANCO, k), "ma")
        for i, (nom, estado, col, discontinua) in enumerate(
                (("Total force", "not published", GRIS, True), ("Density", "published", NARANJA, False))):
            a = p2 + 0.4 + i * 1.6
            kk = suave(tramo(t, a, a + 0.6))
            x0 = 430 + i * 560
            if discontinua:
                for j in range(0, 500, 40):
                    linea(d, (x0 + j, 430), (x0 + j + 22, 430), kk, A(GRIS, kk), 3)
                    linea(d, (x0 + j, 760), (x0 + j + 22, 760), kk, A(GRIS, kk), 3)
                for j in range(0, 330, 40):
                    linea(d, (x0, 430 + j), (x0, 430 + j + 22), kk, A(GRIS, kk), 3)
                    linea(d, (x0 + 500, 430 + j), (x0 + 500, 430 + j + 22), kk, A(GRIS, kk), 3)
                texto(d, (x0 + 250, 560), "?", F_NUM, A(GRIS, kk), "mm")
            else:
                caja(d, x0, 430, x0 + 500, 760, kk, A(CIAN, 1), 4)
                texto(d, (x0 + 250, 560), "lb / yd³", F_NUM, A(CIAN, kk), "mm")
            texto(d, (x0 + 250, 680), nom, F_DATO_B, A(BLANCO, kk), "mm")
            texto(d, (x0 + 250, 810), estado, F_DATO_B, A(col, suave(tramo(t, a + 0.6, a + 1.0))), "ma")
        return fundido(img, t, p1, p3)
    if t < p6:
        # la muestra aprobada, estirada a la voz
        if t < p4 - 0.3:
            ts = 1.9 * tramo(t, p3, p4 - 0.3)
        elif t < p5:
            ts = 1.9 + (3.5 - 1.9) * tramo(t, p4 - 0.3, p5)
        else:
            ts = 3.5 + 1.1 * tramo(t, p5, p5 + 1.5)
        cubos_densidad(d, ts)
        fuente_dato(d, t, p3, "U.S. EPA (2016); Heil PT1100 spec sheet")
        return fundido(img, t, p3, p6)
    if t < p8:
        titulo(d, t, p6, "A full body, roughly")
        k = suave(tramo(t, p6 + 0.3, p6 + 1.0))
        caja(d, 360, 380, 1560, 660, k, A(CIAN, 1), 4)
        llenado = suave(tramo(t, p6 + 1.2, p6 + 4.5))
        if llenado > 0:
            d.rectangle((e(366), e(386), e(366 + 1188 * llenado), e(654)), fill=mezcla(FONDO, NARANJA, 0.22))
        texto(d, (960, 520), "20 yd³", F_NUM, A(BLANCO, k), "mm")
        texto(d, (960, 730), "20 yd³  ×  800 lb/yd³  =", F_DATO_B, A(BLANCO, suave(tramo(t, p6 + 1.0, p6 + 1.6))), "ma")
        v = cuenta(0, 16000, t, p6 + 1.2, p6 + 4.5)
        texto(d, (960, 790), f"{int(round(v, -1)):,} lb", F_NUM, A(NARANJA, suave(tramo(t, p6 + 1.0, p6 + 1.6))), "ma")
        texto(d, (960, 975), "Our math, not a spec sheet.", F_DATO, A(GRIS, suave(tramo(t, p7, p7 + 0.5))), "ma")
        fuente_dato(d, t, p6, "our calculation with Heil PT1000 body sizes and density")
        return fundido(img, t, p6, p8)
    titulo(d, t, p8, "Who weighs more")
    k = tramo(t, p8 + 0.1, p8 + 1.6)
    camion_perfil(d, 330, 760, 1000, k, A(CIAN, 1), 5)
    v = cuenta(0, 40000, t, p8 + 0.4, p8 + 1.8)
    s = f"{int(round(v, -3)):,}" + (" – 60,000 lb" if t > p8 + 1.8 else " lb")
    texto(d, (830, 830), s, F_DATO_B, A(BLANCO, suave(tramo(t, p8 + 0.3, p8 + 0.8))), "ma")
    kp = suave(tramo(t, p8 + 1.4, p8 + 2.0))
    persona(d, 1540, 760, 175, A(BLANCO, kp))
    texto(d, (1540, 830), "You", F_DATO_B, A(NARANJA, suave(tramo(t, p9, p9 + 0.3))), "ma")
    fuente_dato(d, t, p8, "Popular Science")
    return fundido(img, t, p8, fin)


# ================================================================ VERTEDERO (259.58 - 279.81)
def vertedero(t):
    img, d = lienzo()
    p1, p2, p3, p4 = L("At a landfill"), L("Down there, bacteria"), L("And the gas it makes"), L("And then the truck goes back")
    fin = L("Now, the serious part")
    if t < p2:
        titulo(d, t, p1, "At the landfill")
        k = suave(tramo(t, p1 + 0.2, p1 + 1.0))
        linea(d, (200, 520), (1720, 520), k, A(BLANCO, 1), 4)
        for i in range(4):  # capas
            y = 600 + i * 90
            linea(d, (260, y), (1660, y), suave(tramo(t, p1 + 0.4 + i * 0.2, p1 + 1.2 + i * 0.2)), A(CIAN, 0.55), 3)
        kb = suave(tramo(t, p1 + 1.2, p1 + 2.2))
        y = 300 + (530 - 300) * kb
        d.rectangle((e(860), e(y - 120), e(1060), e(y)), outline=A(NARANJA, 1), width=e(5))
        return fundido(img, t, p1, p2)
    if t < p3:
        titulo(d, t, p2, "Inside a landfill")
        k = suave(tramo(t, p2 + 0.2, p2 + 0.9))
        d.rounded_rectangle((e(560), e(260), e(640), e(760)), radius=e(40), outline=A(CIAN, k), width=e(5))
        d.ellipse((e(530), e(730), e(670), e(870)), outline=A(CIAN, k), width=e(5))
        nivel = suave(tramo(t, p2 + 0.6, p2 + 2.6))
        d.rectangle((e(585), e(740 - 400 * nivel), e(615), e(800)), fill=A(NARANJA, k))
        d.ellipse((e(555), e(755), e(645), e(845)), fill=A(NARANJA, k))
        v0, v1 = cuenta(0, 77, t, p2 + 0.6, p2 + 1.8), cuenta(77, 113, t, p2 + 1.8, p2 + 2.6)
        texto(d, (760, 440), f"{v0:.0f} – {v1:.0f} °F", F_NUM, A(BLANCO, k), "lm")
        texto(d, (760, 600), "kept warm by bacteria", F_DATO, A(GRIS, suave(tramo(t, p2 + 1.5, p2 + 2.0))), "lm")
        fuente_dato(d, t, p2, "ATSDR, Landfill Gas Primer, ch. 2")
        return fundido(img, t, p2, p3)
    if t < p4:
        titulo(d, t, p3, "Landfill gas")
        k = suave(tramo(t, p3 + 0.2, p3 + 0.8))
        caja(d, 360, 420, 1560, 600, k, A(BLANCO, 1), 4)
        km = suave(tramo(t, p3 + 0.8, p3 + 2.0))
        d.rectangle((e(366), e(426), e(366 + 594 * km), e(594)), fill=mezcla(FONDO, NARANJA, 0.55))
        kc = suave(tramo(t, p3 + 1.6, p3 + 2.8))
        d.rectangle((e(960), e(426), e(960 + 594 * kc), e(594)), fill=mezcla(FONDO, CIAN, 0.4))
        texto(d, (660, 650), "Methane  ~50%", F_DATO_B, A(BLANCO, km), "ma")
        texto(d, (1260, 650), "Carbon dioxide  ~50%", F_DATO_B, A(BLANCO, kc), "ma")
        texto(d, (960, 860), "That's the landfill, not the truck.", F_DATO, A(GRIS, suave(tramo(t, p3 + 3.6, p3 + 4.2))),
              "ma")
        fuente_dato(d, t, p3, "ATSDR, Landfill Gas Primer, table 2-1")
        return fundido(img, t, p3, p4)
    k = tramo(t, p4, p4 + 2.6)
    camion_perfil(d, 300 + 900 * suave(k), 700, 700, 1.0, A(CIAN, 1), 5)
    texto(d, (960, 860), "Next route.", F_DATO_B, A(BLANCO, suave(tramo(t, p4 + 0.5, p4 + 1.0))), "ma")
    return fundido(img, t, p4, fin, sale=0.6)


# ================================================================ BLOQUE SERIO (279.81 - 332.11): sin naranja, sin rebotes
def serio(t):
    img, d = lienzo(0.6)
    p1, p2, p3, p4 = L("Now, the serious"), L("People really do"), L("In one year"), L("In the U.K.")
    p5, p6, p7, p8 = L("And between 2012"), L("Most of those"), L("In California in 2004"), L("The investigators")
    p9, fin = L("So, if you ever need"), L("So. How long")
    if t < p3:
        k = suave(tramo(t, p1, p1 + 0.8))
        texto(d, (960, 430), "The serious part.", F_GRANDE, A(BLANCO, k), "mm")
        k2 = suave(tramo(t, p2, p2 + 0.8))
        texto(d, (960, 600), "People do end up in garbage trucks:", F_DATO, A(BLANCO, k2), "mm")
        texto(d, (960, 660), "by sleeping in dumpsters.", F_DATO, A(BLANCO, k2), "mm")
        return fundido(img, t, p1, p3, entra=0.8, sale=0.6)
    if t < p4:
        k = suave(tramo(t, p3, p3 + 0.8))
        texto(d, (960, 420), f"{int(cuenta(0, 175, t, p3 + 0.3, p3 + 2.3))}", F_NUM2, A(BLANCO, k), "mm")
        texto(d, (960, 610), "people found sleeping in bins", F_DATO_B, A(BLANCO, k), "mm")
        texto(d, (960, 670), "one U.K. waste company, in one year", F_DATO, A(GRIS, k), "mm")
        fuente_dato(d, t, p3, "Waste Dive (2017), Biffa")
        return fundido(img, t, p3, p4, entra=0.6, sale=0.5)
    if t < p5:
        k = suave(tramo(t, p4, p4 + 0.8))
        texto(d, (960, 400), "11", F_NUM2, A(BLANCO, k), "mm")
        for i in range(11):
            ki = suave(tramo(t, p4 + 0.5 + i * 0.12, p4 + 0.8 + i * 0.12))
            x = 960 - 5 * 50 + i * 50
            linea(d, (x, 560), (x, 620), ki, A(BLANCO, ki), 5)
        texto(d, (960, 690), "deaths in the U.K. in five years, at least", F_DATO_B, A(BLANCO, k), "mm")
        fuente_dato(d, t, p4, "Waste Dive (2017)")
        return fundido(img, t, p4, p5, entra=0.6, sale=0.5)
    if t < p7:
        k = suave(tramo(t, p5, p5 + 0.8))
        texto(d, (960, 150), "310", F_NUM, A(BLANCO, k), "mm")
        texto(d, (960, 250), "U.S. workers killed in incidents involving garbage trucks, 2012–2022", F_DATO,
              A(BLANCO, k), "mm")
        trafico = int(310 * 0.74)
        kd = suave(tramo(t, p6, p6 + 1.0))
        for i in range(310):
            fila, col = divmod(i, 31)
            x, y = 960 - 15 * 34 + col * 34, 350 + fila * 46
            ki = tramo(t, p5 + 0.4 + i * 0.012, p5 + 0.6 + i * 0.012)
            color = mezcla(BLANCO, GRIS, 0.75 * kd) if i < trafico else BLANCO
            r = 9
            if ki > 0:
                d.ellipse((e(x - r), e(y - r), e(x + r), e(y + r)), fill=A(color, ki * (0.55 if i < trafico and kd else 1)))
        texto(d, (960, 860), "Most were traffic incidents (74%). But not all.", F_DATO_B, A(BLANCO, kd), "mm")
        fuente_dato(d, t, p5, "NIOSH 2024-123")
        return fundido(img, t, p5, p7, entra=0.6, sale=0.5)
    if t < p9:
        k = suave(tramo(t, p7, p7 + 0.8))
        texto(d, (960, 170), "California, 2004", F_TIT, A(BLANCO, k), "mm")
        linea(d, (560, 230), (1360, 230), k, A(GRIS, 0.6), 2)
        frases = [(p7 + 0.2, "A worker reached into a hopper during the cycle."),
                  (p7 + 3.0, "The operator was watching traffic."),
                  (p7 + 5.6, "The packer panel struck him.")]
        for i, (a, s) in enumerate(frases):
            texto(d, (960, 330 + i * 80), s, F_DATO, A(BLANCO, suave(tramo(t, a, a + 0.8))), "mm")
        kc = suave(tramo(t, p8, p8 + 0.8))
        caja(d, 380, 640, 1540, 800, kc, A(BLANCO, 1), 3)
        texto(d, (960, 720), "Never reach into a hopper while it's cycling.", F_DATO_B, A(BLANCO, kc), "mm")
        fuente_dato(d, t, p7, "California FACE report 04CA005")
        return fundido(img, t, p7, p9, entra=0.6, sale=0.5)
    k = suave(tramo(t, p9, p9 + 0.8))
    texto(d, (960, 450), "Never sleep in a dumpster.", F_GRANDE, A(BLANCO, k), "mm")
    k2 = suave(tramo(t, p9 + 3.0, p9 + 3.8))
    texto(d, (960, 600), "If you see someone in one, tell the driver.", F_DATO_B, A(BLANCO, k2), "mm")
    return fundido(img, t, p9, fin, entra=0.6, sale=0.8)


# ================================================================ RESPUESTA Y CIERRE
def respuesta(t):
    img, d = lienzo()
    p1, p2, fin = L("In the hopper, about"), L("After that"), L("And yet, in 2015")
    k = suave(tramo(t, p1, p1 + 0.5))
    texto(d, (960, 110), "How long would you last?", F_TIT, A(BLANCO, k), "ma")
    cx, cy, r = 700, 560, 220
    d.ellipse((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), outline=A(GRIS, k * 0.5), width=e(6))
    resto = 1 - tramo(t, p1 + 0.8, p1 + 4.8)  # 15 s de verdad no caben: el reloj corre comprimido
    if resto > 0:
        d.arc((e(cx - r), e(cy - r), e(cx + r), e(cy + r)), -90, -90 + 360 * resto, fill=A(NARANJA, k), width=e(14))
    texto(d, (cx, cy), f"{math.ceil(15 * resto) if t > p1 + 0.8 else 15}", F_NUM2, A(BLANCO, k), "mm")
    texto(d, (cx, cy + 290), "seconds, about", F_DATO, A(GRIS, k), "ma")
    k2 = suave(tramo(t, p1 + 2.0, p1 + 2.6))
    caja(d, 1150, 380, 1610, 740, k2, A(CIAN, 1), 5)
    flecha(d, (1180, 790), (1580, 790), A(CIAN, k2))
    flecha(d, (1580, 790), (1180, 790), A(CIAN, k2))
    texto(d, (1380, 830), "80 in", F_DATO_B, A(BLANCO, k2), "ma")
    texto(d, (1380, 560), "the way out", F_DATO, A(GRIS, k2), "mm")
    k3 = suave(tramo(t, p2, p2 + 0.5))
    texto(d, (960, 1000), "After that, it's not up to you.", F_DATO_B, A(BLANCO, k3), "ms")
    return fundido(img, t, p1, fin, entra=0.3, sale=0.4)


def sobreviviente(t):
    img, d = lienzo()
    p1, p2, fin = L("And yet, in 2015"), L("So it is possible"), L("I'm going to go wash")
    k = suave(tramo(t, p1, p1 + 0.6))
    texto(d, (960, 230), "California, 2015", F_TIT, A(BLANCO, k), "mm")
    for i in range(2):
        a = p1 + 1.2 + i * 1.0
        ki = rebote(tramo(t, a, a + 0.4))
        cx = 820 + i * 280
        d.arc((e(cx - 90), e(460), e(cx + 90), e(640)), -90, -90 + 340 * min(1, ki), fill=A(CIAN, 1), width=e(8))
        texto(d, (cx, 550), f"{i + 1}", F_TIT, A(BLANCO, min(1, ki)), "mm")
    texto(d, (960, 720), "compaction cycles. He survived.", F_DATO_B, A(BLANCO, suave(tramo(t, p1 + 3.2, p1 + 3.8))),
          "mm")
    k2 = suave(tramo(t, p2 + 1.0, p2 + 1.5))
    texto(d, (960, 880), "Possible. Not a plan.", F_DATO_B, A(NARANJA, k2), "mm")
    fuente_dato(d, t, p1, "Waste Dive (2017)")
    return fundido(img, t, p1, fin, entra=0.4, sale=0.4)


def cierre(t):
    img, d = lienzo()
    p1 = L("I'm going to go wash")
    k = suave(tramo(t, p1, p1 + 0.8))
    texto(d, (960, 470 + (1 - k) * 20), "INSIDE, UNFORTUNATELY", fuente(F_S, 72, "Bold"), A(BLANCO, k), "mm")
    linea(d, (700, 540), (700 + 520 * suave(tramo(t, p1 + 0.5, p1 + 1.3)), 540), 1, A(NARANJA, k), 6)
    texto(d, (960, 620), "See you inside the next one.", F_DATO, A(GRIS, suave(tramo(t, p1 + 2.0, p1 + 2.6))), "mm")
    return fundido(img, t, p1, TIEMPOS["total"] + 2.0, entra=0.6, sale=1.0)


CLIPS = {
    "reglas": (reglas, lambda: (L("Some safety rules"), L("And notice the floor"))),
    "densidad": (densidad, lambda: (L("So how hard"), L("Let's say you missed"))),
    "vertedero": (vertedero, lambda: (L("At a landfill"), L("Now, the serious part"))),
    "serio": (serio, lambda: (L("Now, the serious part"), L("So. How long"))),
    "respuesta": (respuesta, lambda: (L("In the hopper, about"), L("And yet, in 2015"))),
    "sobreviviente": (sobreviviente, lambda: (L("And yet, in 2015"), L("I'm going to go wash"))),
    "cierre": (cierre, lambda: (L("I'm going to go wash"), TIEMPOS["total"] + 2.0)),
}


def _cuadro(arg):
    nombre, t = arg
    return CLIPS[nombre][0](t).resize((1920, 1080), Image.LANCZOS).tobytes()


def hacer(nombre, salida):
    t0, t1 = CLIPS[nombre][1]()
    n = int(round((t1 - t0) * FPS))
    ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", "1920x1080", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16",
                           "-pix_fmt", "yuv420p", str(salida)], stdin=subprocess.PIPE)
    with Pool() as pool:
        for b in pool.imap(_cuadro, [(nombre, t0 + i / FPS) for i in range(n)], chunksize=8):
            ff.stdin.write(b)
    ff.stdin.close()
    ff.wait()
    print(f"{nombre}: {t0:.2f}-{t1:.2f} s ({n} cuadros) -> {salida}", flush=True)
    return t0, t1


if __name__ == "__main__":
    carpeta = Path(ARGS[3])
    carpeta.mkdir(parents=True, exist_ok=True)
    pedidos = ARGS[4:] or list(CLIPS)
    indice = {}
    for nombre in pedidos:
        t0, t1 = hacer(nombre, carpeta / f"{nombre}.mp4")
        indice[nombre] = dict(inicio=t0, fin=t1)
    ruta = carpeta / "indice.json"
    viejo = json.loads(ruta.read_text()) if ruta.exists() else {}
    viejo.update(indice)
    ruta.write_text(json.dumps(viejo, indent=1))
