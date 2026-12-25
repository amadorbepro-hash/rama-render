"""Letras de las miniaturas v4 del video 05 (primer plano de Betty Lou cayendo). La cabina llena el cuadro, así que la
colocación automática de miniaturas.py no encuentra lugar: aquí el encuadre ya deja libre la columna izquierda (pared
del hueco barrida por la velocidad) y las letras van ahí, con el estilo del canal (Roboto Black, amarillo/naranja/blanco,
sombra suave detrás).

    python miniaturas_elevador_v4.py FOTOS SALIDA

FOTOS trae G1/G2/G3 (.png + .json) de miniatura_velocidad.py.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from miniaturas import (ALTO, AMARILLO, ANCHO, BLANCO, NARANJA, flecha, fuente, revisar,  # noqa: E402
                        sombra_detras_letras, texto)

X = 44   # margen izquierdo


def cargar(fotos, n, vineta=0.45):
    """Foto a 1280x720 con viñeta centrada en el personaje: los bordes cargados se apagan y la vista va a Betty."""
    im = Image.open(fotos / f"{n}.png").convert("RGB").resize((ANCHO, ALTO), Image.LANCZOS)
    d = json.loads((fotos / f"{n}.json").read_text(encoding="utf-8"))
    u0, v0, u1, _ = d["personaje"]
    cx, cy = (u0 + u1) / 2 * ANCHO, (v0 + 0.25) * ALTO
    yy, xx = np.mgrid[0:ALTO, 0:ANCHO]
    r = np.hypot((xx - cx) / ANCHO, (yy - cy) / ALTO * 0.8)
    k = 1 - vineta * np.clip((r - 0.22) / 0.55, 0, 1) ** 1.4
    a = np.asarray(im, np.float32) * k[..., None]
    a = np.clip((a - 128) * 1.08 + 128, 0, 255)   # un poco más de contraste
    return Image.fromarray(a.astype(np.uint8)).convert("RGBA"), d


def ajustar(cadena, tam, ancho_max):
    while fuente(tam).getlength(cadena) > ancho_max and tam > 60:
        tam -= 4
    return tam


def renglones(im, lineas, y0):
    """lineas = [(cadena, tam, color)], apiladas desde y0 (línea base). Devuelve cajas y la imagen con sombra."""
    cajas, y = [], y0
    pos = []
    for cad, tam, color in lineas:
        y += int(tam * (0.0 if not pos else 0.92))
        b = fuente(tam).getbbox(cad, anchor="ls")
        cajas.append((X + b[0], y + b[1], X + b[2], y + b[3]))
        pos.append((y, cad, tam, color))
    im = sombra_detras_letras(im, cajas, 0.5, 60)
    d = ImageDraw.Draw(im)
    for y, cad, tam, color in pos:
        texto(d, (X, y), cad, tam, color)
    return im, cajas


def libre(d):
    """Ancho libre a la izquierda del personaje (px)."""
    return d["personaje"][0] * ANCHO - X - 40


def a(fotos, salida):
    im, d = cargar(fotos, "G1")
    w = libre(d)
    im, cajas = renglones(im, [("SHE FELL", 44, AMARILLO), ("75", ajustar("75", 230, w), BLANCO),
                               ("FLOORS", ajustar("FLOORS", 150, w), BLANCO)], 96)
    dr = ImageDraw.Draw(im)
    u0, v0, u1, _ = d["personaje"]   # la cabeza: arriba del recuadro del personaje
    cx, cy = (u0 + u1) / 2 * ANCHO - 30, v0 * ALTO + 70
    x0, y0 = cajas[2][2] + 24, (cajas[2][1] + cajas[2][3]) / 2   # del final de "FLOORS" hacia la cabeza
    v = np.array([cx - x0, cy - y0])
    fin = np.array([x0, y0]) + v * max(0.0, 1 - 95 / (np.linalg.norm(v) + 1e-6))
    flecha(dr, x0, y0, *fin, curva=-0.15)
    im.convert("RGB").save(salida / "miniatura_A.jpg", quality=92)


def b(fotos, salida):
    im, d = cargar(fotos, "G2")
    w = libre(d)
    t = min(ajustar("JUMP", 190, w), ajustar("NOW?", 190, w))
    im, cajas = renglones(im, [("JUMP", t, BLANCO), ("NOW?", t, NARANJA)], 70 + t)
    dr = ImageDraw.Draw(im)
    u0, v0, u1, _ = d["personaje"]
    cx = (u0 + u1) / 2 * ANCHO
    cy = v0 * ALTO + 0.36 * (u1 - u0) * ANCHO * 1.15   # cabeza y brazos
    r = (u1 - u0) * ANCHO * 0.62
    dr.ellipse((cx - r, cy - r, cx + r, cy + r), outline=NARANJA, width=10)
    im.convert("RGB").save(salida / "miniatura_B.jpg", quality=92)


def c(fotos, salida):
    im, d = cargar(fotos, "G3")
    w = libre(d)
    t1 = ajustar("1,000 FT", 170, w)
    t2 = ajustar("FREE FALL", 130, w)
    im, _ = renglones(im, [("1,000 FT", t1, AMARILLO), ("FREE FALL", t2, BLANCO)], 60 + t1)
    im.convert("RGB").save(salida / "miniatura_C.jpg", quality=92)


def main():
    fotos, salida = Path(sys.argv[1]), Path(sys.argv[2])
    salida.mkdir(parents=True, exist_ok=True)
    for f in (a, b, c):
        f(fotos, salida)
    for k in "ABC":
        p = salida / f"miniatura_{k}.jpg"
        revisar(p)
        v = np.asarray(Image.open(p).convert("HSV"))[..., 2].mean() / 2.55
        print(f"    brillo medio {v:.0f}")


if __name__ == "__main__":
    main()
