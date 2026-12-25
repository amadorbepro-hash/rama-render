"""Miniatura clara del video 05 (v2, con lupa): el Empire State a pleno día con el avión en llamas (foto T1), el hueco
del elevador marcado en naranja por dentro de la torre y una lupa que muestra en grande la cabina abierta con Betty
Lou gritando (foto P2). Así la cabina se ve grande sin tamaños imposibles: la lupa lo justifica.

    python miniatura_clara_elevador.py FOTOS SALIDA.jpg "SHE SURVIVED"

La versión 1 (cabina recortada pegada junto a la torre) se descartó: se leía como calcomanía.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from miniaturas import AMARILLO, BLANCO, NARANJA, fuente, revisar  # noqa: E402

W, H = 1280, 720


def torre(fotos):
    t = Image.open(fotos / "T1.png").convert("RGB")
    m = Image.open(fotos / "T1_mascara.png").convert("RGBA").split()[-1].resize(t.size)
    mb = np.asarray(m) > 100
    ys, xs = np.where(mb[:1000])
    cx = int(np.median(xs[ys < ys.min() + 300]))          # eje de la torre (parte alta)
    alto = 1080
    ancho = alto * 16 // 9
    x0 = int(np.clip(cx - 0.74 * ancho, 0, t.width - ancho))
    y0 = max(0, ys.min() - 80)
    caja = (x0, y0, x0 + ancho, y0 + alto)
    a = np.asarray(t.crop(caja).resize((W, H), Image.LANCZOS), np.float32) / 255
    mk = np.asarray(m.crop(caja).resize((W, H)), np.float32)[..., None] / 255
    mk = np.asarray(Image.fromarray((mk[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), np.float32)[..., None] / 255
    # torre: quitar la neblina (más contraste, ventanas más vivas)
    tor = np.clip((a - 0.56) * 2.3 + 0.48, 0, 1)
    # cielo: degradado de día, azul más hondo arriba
    yy = np.linspace(0, 1, H)[:, None, None]
    cielo = (1 - yy) * np.array([0.20, 0.42, 0.72]) + yy * np.array([0.62, 0.74, 0.84])
    cielo = cielo * 0.85 + a * 0.15
    out = tor * mk + cielo * (1 - mk)
    # el fuego del avión conserva su color (no lo lava el contraste)
    fuego = ((a[..., 0] > 0.75) & (a[..., 1] < 0.6))[..., None]
    out = np.where(fuego, np.clip(a * 1.1, 0, 1), out)
    # eje de la torre: recta ajustada a los centros de cada fila (el fuego no lo tuerce)
    mm = mk[..., 0] > 0.5
    filas = [(y, np.where(mm[y])[0].mean()) for y in range(H) if mm[y].sum() > 20]
    k = np.polyfit([f[0] for f in filas], [f[1] for f in filas], 1)
    y_top = filas[0][0] if filas else 0
    eje = [int(np.polyval(k, y)) if y >= y_top else None for y in range(H)]
    fy, fx = np.where(fuego[..., 0])
    return Image.fromarray((out * 255).astype(np.uint8)), eje, (int(fx.mean()), int(fy.mean())) if len(fx) else (900, 250)


def hueco(im, eje, y0):
    """Línea naranja que brilla por dentro de la torre: el hueco del elevador en rayos X."""
    capa = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    pts = [(eje[y], y) for y in range(y0, H, 6) if eje[y] is not None]
    d.line(pts, fill=(255, 150, 40, 255), width=9)
    brillo = capa.filter(ImageFilter.GaussianBlur(10))
    out = im.convert("RGBA")
    out.alpha_composite(brillo)
    out.alpha_composite(brillo)
    out.alpha_composite(capa)
    return out


def lupa(im, fotos, centro, r, punto):
    p = Image.open(fotos / "P2.png").convert("RGB")
    import json
    d = json.load(open(fotos / "P2.json", encoding="utf-8"))
    u0, v0, u1, v1 = d["personaje"]
    lado = int(p.height * 0.64)   # Betty grande (lo que cuenta aquí es su pánico); el recorte no sale de la foto
    cx, cy = (u0 + u1) / 2 * p.width, p.height - lado / 2
    sub = p.crop((int(cx - lado / 2), int(cy - lado / 2), int(cx + lado / 2), int(cy + lado / 2))).resize((2 * r, 2 * r), Image.LANCZOS)
    masc = Image.new("L", (2 * r, 2 * r), 0)
    ImageDraw.Draw(masc).ellipse((0, 0, 2 * r - 1, 2 * r - 1), fill=255)
    out = im.copy()
    dd = ImageDraw.Draw(out)
    # rayos de la lupa: tangentes del punto del hueco al círculo
    px, py = punto
    vx, vy = centro[0] - px, centro[1] - py
    dist = (vx * vx + vy * vy) ** 0.5
    ang = np.arctan2(vy, vx)
    da = np.arcsin(min(1, r / dist))
    for s in (-1, 1):
        a = ang + s * da
        largo = (dist * dist - r * r) ** 0.5
        tx, ty = px + np.cos(a) * largo, py + np.sin(a) * largo
        dd.line([(px, py), (tx, ty)], fill=(255, 255, 255, 230), width=5)
    sombra = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(sombra).ellipse((centro[0] - r + 8, centro[1] - r + 16, centro[0] + r + 8, centro[1] + r + 16), fill=(0, 0, 0, 120))
    out.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(14)))
    out.paste(sub, (centro[0] - r, centro[1] - r), masc)
    dd = ImageDraw.Draw(out)
    dd.ellipse((centro[0] - r, centro[1] - r, centro[0] + r, centro[1] + r), outline=BLANCO, width=12)
    dd.ellipse((px - 14, py - 14, px + 14, py + 14), fill=BLANCO)
    dd.ellipse((px - 8, py - 8, px + 8, py + 8), fill=NARANJA)
    return out


def letras(im, frase, xy, tam):
    d = ImageDraw.Draw(im)
    f = fuente(tam)
    x, y = xy
    uno, resto = frase.split(" ", 1)
    for dx, dy, a in ((5, 7, 170), (2, 3, 200)):
        d.text((x + dx, y + dy), frase, font=f, fill=(0, 0, 0, a), anchor="ls")
    d.text((x, y), uno + " ", font=f, fill=AMARILLO, anchor="ls")
    d.text((x + f.getlength(uno + " "), y), resto, font=f, fill=BLANCO, anchor="ls")


def main():
    fotos, salida = Path(sys.argv[1]), Path(sys.argv[2])
    frase = sys.argv[3] if len(sys.argv) > 3 else "SHE SURVIVED"
    im, eje, fuego = torre(fotos)
    im = hueco(im, eje, fuego[1] + 30)
    yp = fuego[1] + 150
    punto = (eje[yp], yp)
    im = lupa(im, fotos, (330, 455), 225, punto)
    letras(im, frase, (40, 150), 112)
    im = im.convert("RGB")
    im.save(salida, quality=93)
    revisar(salida)
    v = np.asarray(im.convert("HSV"))[..., 2].mean() / 2.55
    print(f"brillo medio {v:.0f}")


if __name__ == "__main__":
    main()
