"""Le da sensación de caída a una foto de miniatura: barre hacia arriba todo lo que NO está en la máscara (paredes del
hueco), le pone rayas de velocidad y la recorta para que el personaje se vea más grande. Escribe NUEVO.png,
NUEVO_mascara.png y NUEVO.json, listos para miniaturas.py.

    python miniatura_velocidad.py FOTOS NOMBRE NUEVO [zoom=1.25] [cx] [cy] [barrido=0.06] [rayas=40]

zoom > 1 recorta (centrado en cx, cy de 0 a 1; por omisión, el personaje). barrido = largo del barrido en fracción del
alto. La máscara (cabina y personaje) queda nítida.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def barrer(a, largo):
    """Desenfoque de movimiento vertical (caja de `largo` px) con sumas acumuladas."""
    c = np.cumsum(np.pad(a, ((largo, 0), (0, 0), (0, 0)), mode="edge"), axis=0)
    return (c[largo:] - c[:-largo]) / largo


def main():
    fotos, nombre, nuevo = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    zoom = float(sys.argv[4]) if len(sys.argv) > 4 else 1.25
    img = Image.open(fotos / f"{nombre}.png").convert("RGB")
    W, H = img.size
    m = Image.open(fotos / f"{nombre}_mascara.png").convert("RGBA").split()[-1].resize(img.size)
    d = json.loads((fotos / f"{nombre}.json").read_text(encoding="utf-8"))
    u0, v0, u1, v1 = d["personaje"]
    cx = float(sys.argv[5]) if len(sys.argv) > 5 else (u0 + u1) / 2
    cy = float(sys.argv[6]) if len(sys.argv) > 6 else (v0 + min(v1, 1.0)) / 2
    barrido = float(sys.argv[7]) if len(sys.argv) > 7 else 0.06
    n_rayas = int(sys.argv[8]) if len(sys.argv) > 8 else 40

    a = np.asarray(img, np.float32)
    b = barrer(a, max(2, int(H * barrido)))
    mk = np.asarray(m.filter(ImageFilter.GaussianBlur(H * 0.004)), np.float32)[..., None] / 255
    out = a * mk + b * (1 - mk)
    im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).convert("RGBA")
    # rayas de velocidad: trazos finos y claros, solo fuera de la máscara
    capa = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(capa)
    rng = np.random.default_rng(5)
    for _ in range(n_rayas):
        x = rng.uniform(0, W)
        y = rng.uniform(-0.2, 1.0) * H
        largo = rng.uniform(0.15, 0.45) * H
        dr.line([(x, y), (x, y + largo)], fill=(255, 240, 220, int(rng.uniform(40, 110))), width=max(1, int(H * rng.uniform(0.002, 0.005))))
    capa = capa.filter(ImageFilter.GaussianBlur(H * 0.0015))
    fuera = Image.fromarray((255 - np.asarray(m)).astype(np.uint8))
    capa.putalpha(Image.fromarray((np.asarray(capa.split()[-1], np.float32) * np.asarray(fuera, np.float32) / 255).astype(np.uint8)))
    im.alpha_composite(capa)
    im = im.convert("RGB")
    # recorte
    w, h = W / zoom, H / zoom
    x0 = min(max(cx * W - w / 2, 0), W - w)
    y0 = min(max(cy * H - h / 2, 0), H - h)
    caja = tuple(int(round(v)) for v in (x0, y0, x0 + w, y0 + h))
    im.crop(caja).resize((W, H), Image.LANCZOS).save(fotos / f"{nuevo}.png")
    Image.open(fotos / f"{nombre}_mascara.png").convert("RGBA").resize(img.size).crop(caja).resize((W, H)).save(fotos / f"{nuevo}_mascara.png")

    def u(x):
        return (x * W - caja[0]) / (caja[2] - caja[0])

    def v(y):
        return (y * H - caja[1]) / (caja[3] - caja[1])

    nd = dict(d)
    for k in ("foco", "cabeza"):
        if k in d:
            nd[k] = [u(d[k][0]), v(d[k][1])]
    nd["personaje"] = [u(u0), v(v0), u(u1), v(v1)]
    (fotos / f"{nuevo}.json").write_text(json.dumps(nd), encoding="utf-8")
    print(f"{nuevo}: recorte {caja}, personaje {[round(x, 2) for x in nd['personaje']]}")


if __name__ == "__main__":
    main()
