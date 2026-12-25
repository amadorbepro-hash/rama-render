"""Miniatura clara del video 05: la torre a pleno día con el avión en llamas de fondo (foto T1) y la cabina abierta
con Betty Lou recortada encima (foto P4 y su máscara). Deja CL.png + CL_mascara.png + CL.json para que
miniaturas.py ponga las letras con la plantilla C.

    python miniatura_clara_elevador.py FOTOS SALIDA [alto_cabina=640] [x_cabina=40] [x_torre=1040]
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

W, H = 1280, 720


def curva(im, contraste=1.35, punto=0.55):
    a = np.asarray(im.convert("RGB"), np.float32) / 255
    a = np.clip((a - punto) * contraste + punto, 0, 1)
    a[..., 2] = np.clip(a[..., 2] * 1.06, 0, 1)   # el cielo un poco más azul
    return Image.fromarray((a * 255).astype(np.uint8))


def main():
    fotos, salida = Path(sys.argv[1]), Path(sys.argv[2])
    alto_cab = int(sys.argv[3]) if len(sys.argv) > 3 else 640
    x_cab = int(sys.argv[4]) if len(sys.argv) > 4 else 40
    x_torre = int(sys.argv[5]) if len(sys.argv) > 5 else 1040
    salida.mkdir(parents=True, exist_ok=True)
    # fondo: la torre, agrandada y corrida para que quede a la derecha
    t = Image.open(fotos / "T1.png").convert("RGB")
    tm = Image.open(fotos / "T1_mascara.png").convert("RGBA").split()[-1].resize(t.size)
    k = 1.15
    tw, th = int(W * k), int(H * k)
    t, tm = t.resize((tw, th), Image.LANCZOS), tm.resize((tw, th))
    cols = np.where(np.asarray(tm).astype(bool)[: th // 2].any(axis=0))[0]   # la torre (mitad de arriba)
    cx = int(np.median(cols)) if len(cols) else tw // 2
    x0 = int(np.clip(cx - x_torre, 0, tw - W))
    y0 = th - H
    fondo = curva(t.crop((x0, y0, x0 + W, y0 + H)))
    masc_t = tm.crop((x0, y0, x0 + W, y0 + H)).point(lambda v: 255 if v > 100 else 0)
    # la cabina recortada
    p = Image.open(fotos / "P4.png").convert("RGBA")
    pm = Image.open(fotos / "P4_mascara.png").convert("RGBA").split()[-1].resize(p.size).point(lambda v: 255 if v > 100 else 0)
    p.putalpha(pm.filter(ImageFilter.GaussianBlur(1.2)))
    caja = pm.getbbox()
    p, pm = p.crop(caja), pm.crop(caja)
    s = alto_cab / p.height
    p, pm = p.resize((int(p.width * s), alto_cab), Image.LANCZOS), pm.resize((int(pm.width * s), alto_cab))
    yc = H - alto_cab + 10                  # apoyada abajo (se corta un poco el bastidor)
    lienzo = fondo.convert("RGBA")
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sm = Image.new("L", (W, H), 0)
    sm.paste(pm, (x_cab + 14, yc + 18))
    sombra.putalpha(sm.filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * 0.45)))
    lienzo.alpha_composite(sombra)
    lienzo.alpha_composite(p, (x_cab, yc))
    lienzo.convert("RGB").save(salida / "CL.png")
    m = Image.new("L", (W, H), 0)
    m.paste(masc_t, (0, 0))
    m.paste(255, (x_cab, yc), pm)
    rgba = Image.new("RGBA", (W, H), (255, 255, 255, 0))
    rgba.putalpha(m)
    rgba.save(salida / "CL_mascara.png")
    d = json.load(open(fotos / "P4.json", encoding="utf-8"))
    u, v = d["foco"]
    fx = (x_cab + (u * 2560 - caja[0]) * s) / W
    fy = (yc + (v * 1440 - caja[1]) * s) / H
    json.dump({"foco": [round(fx, 4), round(fy, 4)], "foco_visible": True}, open(salida / "CL.json", "w"))
    v_med = np.asarray(Image.open(salida / "CL.png").convert("HSV"))[..., 2].mean() / 2.55
    print(f"CL.png listo · brillo medio {v_med:.0f}")


if __name__ == "__main__":
    main()
