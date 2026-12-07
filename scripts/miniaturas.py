"""Miniaturas a partir de las fotos de render/escenas/render_miniaturas.py: fondo diseñado + letras.

Tres plantillas para "Probar y comparar" de YouTube (decidido 2026-12-07: en los primeros 10 videos
una va con la plantilla A y las otras dos con plantillas distintas):

  A  ficha técnica (tipo The Efficient Engineer): fondo oscuro con manchas de color, rótulo chico de
     la serie arriba, tema enorme en dos o tres renglones, el objeto a la derecha, una flecha.
  B  corte gigante: degradado de color, el objeto grande en rayos X a la derecha; a la izquierda, en lo
     oscuro, la frase en escalera con la letra de A, y un círculo que señala al personaje.
  C  la máquina en su lugar: foto de la calle con el camión y el personaje adentro; frase en escalera.
  (2026-12-07, el usuario: la letra de A es la buena; la barra naranja y la letra de C "se sienten baratas";
   la C anterior, solo la cara, no mostraba el camión.)

Uso: python miniaturas.py FOTOS_DIR SALIDA_DIR VIDEO.json
     VIDEO.json = {"serie": "HOW LONG WOULD YOU LAST", "tema": ["INSIDE A", "GARBAGE TRUCK?"],
                   "etiqueta_b": "INSIDE A GARBAGE TRUCK", "frase_b": ["NO", "WAY", "OUT?"],
                   "etiqueta_c": "HOW LONG WOULD YOU LAST", "frase_c": ["15", "SECONDS?"],
                   "A": {"foto": "A1.png", "flecha": [x0, y0, x1, y1]},
                   "B": {"foto": "B1.png", "circulo": [cx, cy, r]},
                   "C": {"foto": "C1.png"}}
     (coordenadas en la miniatura de 1280x720)
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ANCHO, ALTO = 1280, 720
NARANJA = (255, 138, 36)
AMARILLO = (255, 204, 51)
BLANCO = (255, 255, 255)
TINTA = (8, 10, 18)
FUENTES = Path(__file__).resolve().parents[2] / "identidad" / "fuentes"


def fuente(tam, peso="Black", nombre="Roboto.ttf"):
    f = ImageFont.truetype(str(FUENTES / nombre), tam)
    f.set_variation_by_name(peso)
    return f


def ruido(semilla, escalas=((6, 1.0), (14, 0.5), (40, 0.25))):
    """Ruido suave 0..1 (suma de ruido blanco agrandado a varias escalas)."""
    rng = np.random.default_rng(semilla)
    total = np.zeros((ALTO, ANCHO), np.float32)
    for celdas, peso in escalas:
        chico = rng.random((max(2, celdas * ALTO // ANCHO), celdas)).astype(np.float32)
        img = Image.fromarray((chico * 255).astype(np.uint8)).resize((ANCHO, ALTO), Image.BICUBIC)
        total += np.asarray(img, np.float32) / 255 * peso
    total -= total.min()
    return total / max(total.max(), 1e-6)


def fondo_manchas(semilla=7):
    """Azul marino con manchas rojizas y violetas y grano fino (como las de The Efficient Engineer)."""
    base = np.array([16, 22, 48], np.float32)
    rojo = np.array([150, 28, 60], np.float32)
    violeta = np.array([70, 30, 110], np.float32)
    a = ruido(semilla)[..., None]
    b = ruido(semilla + 1)[..., None]
    img = base + (rojo - base) * np.clip((a - 0.45) * 2.2, 0, 1) * 0.85
    img = img + (violeta - img) * np.clip((b - 0.5) * 2.0, 0, 1) * 0.6
    grano = np.random.default_rng(semilla + 2).normal(0, 7, (ALTO, ANCHO, 1)).astype(np.float32)
    img = np.clip(img + grano, 0, 255).astype(np.uint8)
    return Image.fromarray(img).filter(ImageFilter.GaussianBlur(0.6))


def fondo_degradado(arriba=(0, 120, 140), abajo=(6, 18, 40), brillo=(0.68, 0.45)):
    y = np.linspace(0, 1, ALTO)[:, None, None]
    img = np.array(arriba, np.float32) * (1 - y) + np.array(abajo, np.float32) * y
    xx, yy = np.meshgrid(np.linspace(0, 1, ANCHO), np.linspace(0, 1, ALTO))
    d = np.sqrt(((xx - brillo[0]) * 1.6) ** 2 + (yy - brillo[1]) ** 2)
    img = img + (np.clip(1 - d * 1.6, 0, 1) ** 2 * 70)[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGB")


def foto(ruta, cfg=None):
    """La foto en el lienzo de 1280x720; cfg puede traer "escala" (1 = llena el ancho) y "desplazo" [x, y]."""
    cfg = cfg or {}
    im = Image.open(ruta).convert("RGBA")
    k = cfg.get("escala", 1.0)
    im = im.resize((round(ANCHO * k), round(ALTO * k)), Image.LANCZOS)
    dx, dy = cfg.get("desplazo", (0, 0))
    lienzo = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    lienzo.alpha_composite(im, (round((ANCHO - im.width) / 2 + dx), round((ALTO - im.height) / 2 + dy)))
    return lienzo


def sombra_suave(capa, desplazo=(0, 18), desenfoque=26, fuerza=150):
    """Sombra del objeto (su silueta, oscurecida y borrosa) para que no flote."""
    alfa = capa.split()[-1].point(lambda v: min(fuerza, v))
    sombra = Image.new("RGBA", capa.size, (0, 0, 0, 0))
    sombra.putalpha(alfa.filter(ImageFilter.GaussianBlur(desenfoque)))
    lienzo = Image.new("RGBA", capa.size, (0, 0, 0, 0))
    lienzo.alpha_composite(sombra, desplazo)
    return lienzo


def texto(d, xy, cadena, tam, color, peso="Black", sombra=True, anchor="ls", borde=0):
    f = fuente(tam, peso)
    if sombra:
        d.text((xy[0] + 4, xy[1] + 6), cadena, font=f, fill=(0, 0, 0, 150), anchor=anchor)
    d.text(xy, cadena, font=f, fill=color, anchor=anchor, stroke_width=borde, stroke_fill=TINTA)
    return d.textbbox(xy, cadena, font=f, anchor=anchor)


def flecha(d, x0, y0, x1, y1, color=BLANCO, grosor=9, curva=0.25):
    """Flecha curva a mano alzada (una sola, como acento)."""
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    cx, cy = mx - (y1 - y0) * curva, my + (x1 - x0) * curva
    pts = [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t ** 2 * x1,
            (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t ** 2 * y1) for t in np.linspace(0, 1, 40)]
    d.line(pts, fill=color, width=grosor, joint="curve")
    (ax, ay), (bx, by) = pts[-4], pts[-1]
    v = np.array([bx - ax, by - ay])
    v = v / (np.linalg.norm(v) + 1e-6)
    n = np.array([-v[1], v[0]])
    punta = np.array([bx, by]) + v * 10
    d.polygon([tuple(punta), tuple(punta - v * 34 + n * 20), tuple(punta - v * 34 - n * 20)], fill=color)


def ajustar(cadena, ancho_max, tam, peso="Black"):
    """Baja el tamaño hasta que el renglón quepa."""
    while tam > 40 and fuente(tam, peso).getlength(cadena) > ancho_max:
        tam -= 4
    return tam


def plantilla_a(fotos, v):
    im = fondo_manchas().convert("RGBA")
    capa = foto(fotos / v["A"]["foto"], v["A"])
    im.alpha_composite(sombra_suave(capa))
    im.alpha_composite(capa)
    d = ImageDraw.Draw(im)
    x, y = 56, 112
    texto(d, (x, y), v["serie"], 40, AMARILLO, "Black", sombra=True)
    y += 20
    for renglon in v["tema"]:
        tam = ajustar(renglon, 640, 118)
        y += int(tam * 0.92)
        texto(d, (x - 4, y), renglon, tam, BLANCO, "Black")
    if v["A"].get("flecha"):
        flecha(d, *v["A"]["flecha"])
    return im.convert("RGB")


def escalera(d, x, y, etiqueta, renglones, tam=150, paso=46, ancho_max=600, colores=None):
    """Rótulo chico amarillo arriba y renglones grandes que bajan corriéndose a la derecha, como escalera.
    Misma letra que la plantilla A (Roboto Black blanca con sombra), que es la que gustó."""
    if etiqueta:
        texto(d, (x, y), etiqueta, 38, AMARILLO, "Black")
        y += 18
    for i, renglon in enumerate(renglones):
        t = ajustar(renglon, ancho_max - i * paso, tam)
        y += int(t * 0.9)
        color = (colores or {}).get(i, BLANCO)
        texto(d, (x + i * paso, y), renglon, t, color, "Black")
    return y


def oscurecer_izquierda(im, hasta=0.55, fuerza=0.75):
    """Sombra suave en el lado del texto, para que la letra siempre se lea."""
    xx = np.linspace(0, 1, ANCHO)[None, :, None]
    k = np.clip(1 - xx / hasta, 0, 1) ** 1.5 * fuerza
    arr = np.asarray(im.convert("RGB"), np.float32) * (1 - k)
    return Image.fromarray(arr.astype(np.uint8)).convert("RGBA")


def oscurecer_esquina(im, rx=0.72, ry=0.85, fuerza=0.82):
    """Sombra en la esquina de arriba a la izquierda (donde va el texto cuando abajo está la máquina)."""
    xx, yy = np.meshgrid(np.linspace(0, 1, ANCHO), np.linspace(0, 1, ALTO))
    k = (np.clip(1 - np.sqrt((xx / rx) ** 2 + (yy / ry) ** 2), 0, 1) ** 0.8 * fuerza)[..., None]
    arr = np.asarray(im.convert("RGB"), np.float32) * (1 - k)
    return Image.fromarray(arr.astype(np.uint8)).convert("RGBA")


def plantilla_b(fotos, v):
    """El camión a la derecha; a la izquierda, en lo oscuro, la frase en escalera y un círculo al personaje."""
    im = fondo_degradado(arriba=(0, 96, 120), abajo=(4, 12, 30), brillo=(0.78, 0.5)).convert("RGBA")
    capa = foto(fotos / v["B"]["foto"], v["B"])
    im.alpha_composite(sombra_suave(capa, (0, 24), 30, 170))
    im.alpha_composite(capa)
    im = oscurecer_izquierda(im, 0.5, 0.6)
    d = ImageDraw.Draw(im)
    if v["B"].get("circulo"):
        cx, cy, r = v["B"]["circulo"]
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=NARANJA, width=9)
    escalera(d, 56, 150, v.get("etiqueta_b", ""), v["frase_b"], tam=165, paso=52, ancho_max=520,
             colores={len(v["frase_b"]) - 1: NARANJA})
    return im.convert("RGB")


def plantilla_c(fotos, v):
    """La foto de la calle ocupa todo; la frase en escalera sobre el lado oscuro."""
    fondo = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 255))
    fondo.alpha_composite(foto(fotos / v["C"]["foto"], v["C"]))
    im = oscurecer_esquina(fondo)
    d = ImageDraw.Draw(im)
    escalera(d, 56, 92, v.get("etiqueta_c", ""), v["frase_c"], tam=150, paso=52, ancho_max=560,
             colores={0: AMARILLO})
    return im.convert("RGB")


def main():
    fotos, salida, cfg = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    v = json.loads(cfg.read_text(encoding="utf-8"))
    salida.mkdir(parents=True, exist_ok=True)
    for letra, hacer in (("A", plantilla_a), ("B", plantilla_b), ("C", plantilla_c)):
        if letra in v:
            ruta = salida / f"miniatura_{letra}.jpg"
            hacer(fotos, v).save(ruta, quality=93)
            print("listo", ruta)


if __name__ == "__main__":
    main()
