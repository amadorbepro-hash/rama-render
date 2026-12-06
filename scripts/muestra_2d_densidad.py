"""Muestra de 5 s del estilo 2D "plano técnico animado": comparación de densidad de la basura.

Uso: python muestra_2d_densidad.py FUENTE_TITULO.ttf FUENTE_TEXTO.ttf SALIDA.mp4

Estilo (acordado 2026-12-06):
- Fondo azul marino oscuro, el del modo estudio; rejilla de plano muy tenue.
- Líneas finas blancas y cian que se dibujan solas; naranja de firma solo en lo importante.
- Merriweather Black para títulos, Roboto para datos. Números que cuentan; entradas con rebote leve.
Se dibuja con Pillow al doble de tamaño y se reduce (bordes suaves); ffmpeg arma el video.
Datos: EPA 2016 (basura mixta suelta 250-300 lb/yd3) y Heil PT1100 (hasta 1,000 lb/yd3 en el cuerpo).
"""
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

fuente_t, fuente_s, salida = sys.argv[1:4]
FPS, DUR = 30, 5.0
ESC = 2
W, H = 1920 * ESC, 1080 * ESC
FONDO = (16, 27, 44)
REJILLA = (28, 44, 68)
CIAN = (140, 210, 240)
BLANCO = (235, 240, 245)
NARANJA = (255, 138, 36)
GRIS = (120, 140, 165)


def fuente(ruta, tam, peso):
    f = ImageFont.truetype(ruta, tam * ESC)
    f.set_variation_by_name(peso)
    return f


F_TIT = fuente(fuente_t, 64, "Black")
F_NUM = fuente(fuente_t, 96, "Black")
F_DATO = fuente(fuente_s, 34, "Regular")
F_CHICO = fuente(fuente_s, 28, "Regular")


# ---------- curvas de tiempo ----------
def tramo(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def suave(x):
    return x * x * (3 - 2 * x)


def rebote(x):
    """Sale un poco de más y regresa (entrada con rebote leve)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    c = 1.6
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def mezcla(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def con_alfa(color, k):
    return mezcla(FONDO, color, k)


# ---------- geometría isométrica ----------
ANG = math.radians(30)


def iso(x, y, z, ox, oy, s):
    """x a la derecha-abajo, y a la izquierda-abajo, z arriba (en unidades del cubo)."""
    px = ox + (x - y) * math.cos(ANG) * s
    py = oy + (x + y) * math.sin(ANG) * s - z * s
    return px, py


def linea_parcial(d, p0, p1, k, color, ancho):
    k = min(1.0, k)
    if k <= 0:
        return
    p = (p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k)
    d.line((p0, p), fill=color, width=ancho)


def cubo(d, ox, oy, s, alto, k_dibujo, color, ancho):
    """Cubo de alambre de base 1x1 y altura `alto`; las aristas se dibujan en orden."""
    v = {(x, y, z): iso(x, y, z * alto, ox, oy, s) for x in (0, 1) for y in (0, 1) for z in (0, 1)}
    aristas = [((0, 0, 0), (1, 0, 0)), ((1, 0, 0), (1, 1, 0)), ((1, 1, 0), (0, 1, 0)), ((0, 1, 0), (0, 0, 0)),
               ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((1, 1, 0), (1, 1, 1)), ((0, 1, 0), (0, 1, 1)),
               ((0, 0, 1), (1, 0, 1)), ((1, 0, 1), (1, 1, 1)), ((1, 1, 1), (0, 1, 1)), ((0, 1, 1), (0, 0, 1))]
    n = len(aristas)
    for i, (a, b) in enumerate(aristas):
        linea_parcial(d, v[a], v[b], k_dibujo * n - i, color, ancho)
    return v


random.seed(5)
BASURA = []  # pedazos dentro del cubo: posición (u, v, w) en 0..1 y forma
for _ in range(26):
    BASURA.append(dict(u=random.uniform(0.15, 0.85), v=random.uniform(0.15, 0.85), w=random.uniform(0.08, 0.9),
                       r=random.uniform(0.05, 0.09), lados=random.choice([3, 4, 5, 0]),
                       giro=random.uniform(0, 6.28)))


def pedazos(d, ox, oy, s, alto, aplaste, k, color):
    for b in BASURA:
        cx, cy = iso(b["u"], b["v"], b["w"] * alto, ox, oy, s)
        rx = b["r"] * s * (1 + 0.6 * aplaste)
        ry = b["r"] * s * (1 - 0.65 * aplaste)
        if b["lados"] == 0:
            d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=con_alfa(color, k), width=2 * ESC)
        else:
            pts = [(cx + rx * math.cos(b["giro"] + 2 * math.pi * i / b["lados"]),
                    cy + ry * math.sin(b["giro"] + 2 * math.pi * i / b["lados"])) for i in range(b["lados"])]
            d.polygon(pts, outline=con_alfa(color, k), width=2 * ESC)


def texto(d, xy, t, f, color, ancla="la"):
    d.text(xy, t, font=f, fill=color, anchor=ancla)


def cuadro(t):
    img = Image.new("RGB", (W, H), FONDO)
    d = ImageDraw.Draw(img)

    # Rejilla de plano: aparece de 0 a 0.6 s.
    kr = suave(tramo(t, 0.0, 0.6))
    paso = 60 * ESC
    for x in range(0, W, paso):
        d.line(((x, 0), (x, H)), fill=con_alfa(REJILLA, kr), width=1 * ESC)
    for y in range(0, H, paso):
        d.line(((0, y), (W, y)), fill=con_alfa(REJILLA, kr), width=1 * ESC)

    # Título.
    kt = suave(tramo(t, 0.1, 0.6))
    texto(d, (W // 2, 90 * ESC + (1 - kt) * 20 * ESC), "Same trash. Less space.", F_TIT, con_alfa(BLANCO, kt), "ma")

    s = 230 * ESC
    base_y = 700 * ESC  # vértice de abajo del cubo; los textos van debajo
    # ---------- Izquierda: basura suelta ----------
    ox_i, oy_i = 620 * ESC, base_y - s
    k_i = tramo(t, 0.3, 1.3)
    cubo(d, ox_i, oy_i, s, 1.0, k_i, con_alfa(CIAN, 1), 3 * ESC)
    pedazos(d, ox_i, oy_i, s, 1.0, 0.0, suave(tramo(t, 1.0, 1.6)) * 0.7, CIAN)
    kn = suave(tramo(t, 0.8, 1.6))
    texto(d, (ox_i, base_y + 50 * ESC), "Loose trash", F_DATO, con_alfa(GRIS, kn), "ma")
    texto(d, (ox_i, base_y + 95 * ESC), f"{int(300 * kn):,} lb", F_NUM, con_alfa(BLANCO, kn), "ma")
    texto(d, (ox_i, base_y + 210 * ESC), "per cubic yard", F_CHICO, con_alfa(GRIS, kn), "ma")

    # ---------- Derecha: la misma basura, compactada ----------
    ox_d, oy_d = 1300 * ESC, oy_i
    k_d = tramo(t, 1.2, 2.0)
    aplaste = suave(tramo(t, 2.0, 3.2))
    alto = 1.0 - 0.7 * aplaste  # queda en ~un tercio (300 -> 1,000 lb/yd3)
    v = cubo(d, ox_d, oy_d, s, alto, k_d, con_alfa(CIAN, 1), 3 * ESC)
    pedazos(d, ox_d, oy_d, s, alto, aplaste, suave(tramo(t, 1.6, 2.1)) * 0.7, CIAN)

    # Pala que baja (naranja): placa sobre la cara de arriba.
    kp = rebote(tramo(t, 1.7, 2.1))
    if kp > 0:
        altura_pala = alto + 0.55 * (1 - kp) + 0.02
        tapa = [iso(x, y, altura_pala, ox_d, oy_d, s) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
        d.polygon(tapa, fill=mezcla(FONDO, NARANJA, 0.18), outline=NARANJA, width=4 * ESC)
        cx, cy = iso(0.5, 0.5, altura_pala, ox_d, oy_d, s)
        d.line(((cx, cy), (cx, cy - 190 * ESC)), fill=NARANJA, width=10 * ESC)  # vástago
        # flechas de fuerza mientras aplasta
        kf = suave(tramo(t, 2.0, 2.4)) * (1 - suave(tramo(t, 3.1, 3.5)))
        for dx in (-140, 140):
            x0 = cx + dx * ESC
            y0 = cy - 170 * ESC
            col = con_alfa(NARANJA, kf)
            d.line(((x0, y0), (x0, y0 + 110 * ESC)), fill=col, width=5 * ESC)
            d.polygon([(x0 - 18 * ESC, y0 + 100 * ESC), (x0 + 18 * ESC, y0 + 100 * ESC), (x0, y0 + 135 * ESC)],
                      fill=col)

    kn2 = suave(tramo(t, 1.6, 2.2))
    texto(d, (ox_d, base_y + 50 * ESC), "Inside the truck", F_DATO, con_alfa(GRIS, kn2), "ma")
    numero = 300 + 700 * suave(tramo(t, 2.0, 3.2))
    col_num = mezcla(BLANCO, NARANJA, suave(tramo(t, 2.8, 3.3)))
    texto(d, (ox_d, base_y + 95 * ESC), f"{int(numero):,} lb", F_NUM, con_alfa(col_num, kn2), "ma")
    texto(d, (ox_d, base_y + 210 * ESC), "per cubic yard", F_CHICO, con_alfa(GRIS, kn2), "ma")

    # Llave de cota: "≈ 1/3 of the space" junto al cubo aplastado.
    kc = suave(tramo(t, 3.3, 3.9))
    if kc > 0:
        a = iso(1, 0, 0, ox_d, oy_d, s)
        b = iso(1, 0, alto, ox_d, oy_d, s)
        x = a[0] + 70 * ESC
        col = con_alfa(NARANJA, kc)
        d.line(((x, a[1]), (x, b[1])), fill=col, width=4 * ESC)
        for y in (a[1], b[1]):
            d.line(((x - 16 * ESC, y), (x + 16 * ESC, y)), fill=col, width=4 * ESC)
        texto(d, (x + 30 * ESC, (a[1] + b[1]) / 2), "≈ 1/3 of the space", F_DATO, col, "lm")

    # Remate seco abajo.
    kr2 = suave(tramo(t, 4.0, 4.5))
    texto(d, (W // 2, 1045 * ESC), "Unfortunately, that includes you.", F_DATO, con_alfa(BLANCO, kr2 * 0.85), "ms")

    # Salida con fundido.
    kf = suave(tramo(t, 4.7, 5.0))
    if kf > 0:
        img = Image.blend(img, Image.new("RGB", (W, H), FONDO), kf)
    return img.resize((W // ESC, H // ESC), Image.LANCZOS)


tmp = Path(tempfile.mkdtemp())
n = int(FPS * DUR)
for i in range(n):
    cuadro(i / FPS).save(tmp / f"c_{i:04d}.png")
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(FPS),
                "-i", str(tmp / "c_%04d.png"), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", salida],
               check=True)
print("listo", salida)
