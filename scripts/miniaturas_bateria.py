"""Letras de las miniaturas del video 03: python miniaturas_bateria.py FOTOS SALIDA"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from miniaturas import AMARILLO, BLANCO, NARANJA, fondo_manchas, fuente, revisar, sombra_suave, texto, vista_telefono

F, S = Path(sys.argv[1]), Path(sys.argv[2])
MARINO = (14, 26, 62)


def brillo(im, fuerza=0.55, radio=22):
    """Resplandor alrededor de lo más encendido (la brasa y las chispas)."""
    a = np.asarray(im.convert("RGB"), np.float32)
    cal = np.clip((a[..., 0] - a[..., 2] - 70) / 90, 0, 1) * np.clip((a[..., 0] - 200) / 40, 0, 1)
    luz = Image.fromarray(np.clip(a * cal[..., None] * [1, .62, .28], 0, 255).astype(np.uint8))
    h = sum(np.asarray(luz.filter(ImageFilter.GaussianBlur(r)), np.float32) * k for r, k in ((6, .7), (radio, 1.0), (radio * 3, 1.2)))
    h *= fuerza
    return Image.fromarray((255 - (255 - a) * (255 - np.clip(h, 0, 255)) / 255).astype(np.uint8))


def avivar(foto, gama, zona):
    """Fuego más naranja y con más contraste: solo en `zona` (x0, y0, x1, y1, con orilla suave) y solo en lo cálido."""
    a = (np.asarray(foto.convert("RGB"), np.float32) / 255) ** gama
    m = Image.new("L", foto.size)
    ImageDraw.Draw(m).rectangle(zona, fill=255)
    m = np.asarray(m.filter(ImageFilter.GaussianBlur(24)), np.float32) / 255
    cal = np.clip((a[..., 0] - a[..., 2]) / 0.28, 0, 1) * m
    luz = a.mean(-1)
    lleno = np.stack([np.clip(luz * 1.25 + 0.32, 0, 1), np.clip(luz ** 1.9 * 1.25, 0, 1), np.clip(luz ** 4.5 * 0.9, 0, 1)], -1)
    k = (cal * 0.75)[..., None]
    return Image.fromarray((np.clip(a * (1 - k) + lleno * k, 0, 1) * 255).astype(np.uint8))


def bloque(d, x, y, renglones, paso=0.93, sombra=True):
    for cad, tam, color in renglones:
        y += round(tam * paso)
        texto(d, (x, y), cad, tam, color, sombra=sombra)


salen = []
for letra in (sys.argv[3] if len(sys.argv) > 3 else "ADE"):   # B y C: versiones descartadas el 2026-12-16
    if not (F / f"{letra}.png").exists():
        continue
    foto = Image.open(F / f"{letra}.png").convert("RGBA").resize((1280, 720), Image.LANCZOS)
    if letra == "A":
        m = Image.new("RGBA", foto.size)
        m.paste(foto, (34, 0))
        foto = m
        im = fondo_manchas()
        im.alpha_composite(sombra_suave(foto))
        im.alpha_composite(foto)
        im = brillo(im, 0.4)
        bloque(ImageDraw.Draw(im), 48, 150, [("INSIDE, UNFORTUNATELY", 38, AMARILLO), ("INSIDE", 116, BLANCO), ("A PHONE", 116, BLANCO), ("BATTERY", 116, BLANCO)])
    elif letra == "B":
        a = np.asarray(foto.convert("RGB"), np.float32) / 255
        im = brillo(Image.fromarray((np.clip(a ** 0.86 * 1.04, 0, 1) * 255).astype(np.uint8)), 0.55)
        bloque(ImageDraw.Draw(im), 44, 26, [("WHILE", 150, MARINO), ("YOU", 150, MARINO), ("SLEEP?", 150, (226, 60, 18))], 0.88, sombra=False)
    elif letra == "D":
        im = brillo(avivar(foto, 0.82, (500, -60, 735, 395)), 0.4)
        bloque(ImageDraw.Draw(im), 44, 6, [("WHILE", 132, BLANCO), ("YOU", 132, BLANCO), ("SLEEP", 132, AMARILLO)], 0.87)
    elif letra == "E":
        im = brillo(avivar(foto, 1.22, (830, -60, 1100, 430)), 0.4)
        bloque(ImageDraw.Draw(im), 44, 190, [("200°C", 196, BLANCO), ("NO WAY BACK", 80, AMARILLO)], 0.95)
    else:
        im = brillo(foto, 0.55)
        bloque(ImageDraw.Draw(im), 44, 34, [("ONE PHONE", 60, AMARILLO), ("EVERYONE", 106, BLANCO), ("OUT", 106, BLANCO)], 0.95)
    r = S / f"miniatura_{dict(A=1, B=2, C=3, D=2, E=3)[letra]}.jpg"
    im.convert("RGB").save(r, quality=94)
    revisar(r)
    print("   brillo medio", round(float(np.asarray(im.convert("HSV"))[..., 2].mean() / 2.55), 1))
    salen.append(r)
vista_telefono(salen, S / "comparacion_tamano_telefono.jpg")
