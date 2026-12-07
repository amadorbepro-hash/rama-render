"""Paquete de publicación del video 01 v2, a partir del video final ya montado.

  - v2_final_1440p.mp4: escalado a 2560x1440 (YouTube da más bitrate a 1440p), con las dos pistas de audio
  - publicacion/short_1..3.mp4: 9:16 (1080x1920), fondo difuminado + video al ancho + título arriba, audio EN
  - publicacion/miniatura_1..3.jpg: 1280x720 con texto grande (los segundos se eligen mirando cuadros)

Uso: python publicar_v2.py CARPETA_VIDEO FINAL.mp4 [solo=1440|shorts|miniaturas]
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

base, final = Path(sys.argv[1]), Path(sys.argv[2])
solo = sys.argv[3] if len(sys.argv) > 3 else ""
RAIZ = base.parents[1]
PUB = base / "publicacion"
PUB.mkdir(exist_ok=True)
tmp = Path(tempfile.mkdtemp())

# (inicio, fin) en el video final; título arriba
SHORTS = [
    ([(91.02, 132.49)], "HOW A GARBAGE TRUCK\nPACKS YOU IN 4 MOVES"),
    ([(175.83, 215.62)], "HOW HARD DOES A\nGARBAGE TRUCK SQUEEZE?"),
    ([(0.0, 30.4), (383.86, 394.67)], "HOW LONG WOULD YOU LAST\nIN A GARBAGE TRUCK?"),
]
# (segundo del video final, texto, color del texto)
MINIATURAS = [(12.4, "15 SECONDS?", (255, 138, 36), 150), (171.5, "NO WAY OUT?", (255, 255, 255), 660),
              (213.0, "60,000 LB", (255, 138, 36), 690)]


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, a)], check=True)


def fuente(nombre, tam, peso):
    f = ImageFont.truetype(str(RAIZ / "identidad" / "fuentes" / nombre), tam)
    f.set_variation_by_name(peso)
    return f


if solo in ("", "1440"):
    ff("-i", final, "-map", "0", "-vf", "scale=2560:1440:flags=lanczos", "-c:v", "libx264", "-preset", "slow",
       "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "copy", base / "v2_final_1440p.mp4")
    print("listo 1440p")

if solo in ("", "shorts"):
    for n, (tramos, titulo) in enumerate(SHORTS, 1):
        # título como PNG transparente
        img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for i, renglon in enumerate(titulo.split("\n")):
            d.text((540, 300 + i * 92), renglon, font=fuente("Merriweather.ttf", 72, "Black"), fill=(255, 255, 255),
                   anchor="ms", stroke_width=6, stroke_fill=(10, 14, 22))
        d.text((540, 1700), "INSIDE, UNFORTUNATELY", font=fuente("Roboto.ttf", 40, "Bold"), fill=(255, 138, 36),
               anchor="ms")
        img.save(tmp / f"titulo{n}.png")
        partes = []
        for j, (a, b) in enumerate(tramos):
            p = tmp / f"s{n}_{j}.mp4"
            ff("-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", final, "-map", "0:v", "-map", "0:a:0", "-c:v",
               "libx264", "-preset", "fast", "-crf", "16", "-c:a", "aac", "-b:a", "192k", p)
            partes.append(p)
        lista = tmp / f"s{n}.txt"
        lista.write_text("".join(f"file '{p.as_posix()}'\n" for p in partes))
        ff("-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", tmp / f"s{n}.mp4")
        ff("-i", tmp / f"s{n}.mp4", "-i", tmp / f"titulo{n}.png", "-filter_complex",
           "[0:v]split[a][b];[a]scale=-2:1920,crop=1080:1920,boxblur=30:3,eq=brightness=-0.15[f];"
           "[b]scale=1080:-2[v];[f][v]overlay=(W-w)/2:(H-h)/2[c];[c][1:v]overlay=0:0,format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-c:a", "copy", PUB / f"short_{n}.mp4")
        print("listo short", n)

if solo in ("", "miniaturas"):
    for n, (t, texto, color, y) in enumerate(MINIATURAS, 1):
        png = tmp / f"m{n}.png"
        ff("-ss", f"{t:.3f}", "-i", final, "-frames:v", 1, png)
        im = Image.open(png).convert("RGB").resize((1280, 720), Image.LANCZOS)
        # viñeta para que el texto se lea
        v = Image.radial_gradient("L").resize((1280, 720)).point(lambda x: int(max(0, x - 90) * 0.9))
        im = Image.composite(Image.new("RGB", im.size, (0, 0, 0)), im, v)
        d = ImageDraw.Draw(im)
        f = fuente("Merriweather.ttf", 128, "Black")
        d.text((640 if y < 680 else 900, y), texto, font=f, fill=color, anchor="ms", stroke_width=10, stroke_fill=(8, 10, 16))
        im = im.filter(ImageFilter.UnsharpMask(2, 60, 2))
        im.save(PUB / f"miniatura_{n}.jpg", quality=92)
        print("listo miniatura", n)
