"""t29 de la prueba de viaje: 'More surface means more energy.' Paleta D (video 02). Pillow.
Uso: python grafico_viaje_t29.py SALIDA_DIR [t1,t2,...]  -> t en segundos (por defecto 0.2,1.5,2.9). Duracion 2.96 s."""
import math, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
RAIZ = Path(__file__).resolve().parents[2]
FT = str(RAIZ / "identidad" / "fuentes" / "Merriweather.ttf")
FS = str(RAIZ / "identidad" / "fuentes" / "Roboto.ttf")
W, H = 1920, 1080
FONDO, REJ, CIAN, BLANCO, GRIS = (9, 11, 15), (16, 19, 25), (110, 170, 245), (240, 242, 245), (130, 138, 150)
DUR = 2.96

def fu(r, t, p):
    f = ImageFont.truetype(r, t); f.set_variation_by_name(p); return f
def tramo(t, a, b): return min(1, max(0, (t - a) / (b - a)))
def sal(x): return 1 - (1 - x) ** 3
def mez(c, k): return tuple(int(f + (a - f) * max(0, min(1, k))) for f, a in zip(FONDO, c))

def iones(rnd, n, x0, y0, x1, y1):
    return [(rnd.uniform(x0 + 40, x1 - 40), rnd.uniform(y0 + 40, y1 - 40)) for _ in range(n)]

def cuadro(t):
    img = Image.new("RGB", (W, H), FONDO); d = ImageDraw.Draw(img)
    for x in range(0, W, 60): d.line(((x, 0), (x, H)), fill=REJ, width=1)
    for y in range(0, H, 60): d.line(((0, y), (W, y)), fill=REJ, width=1)
    glow = Image.new("RGB", (W, H), (0, 0, 0)); g = ImageDraw.Draw(glow)
    # dos laminas: chica a la izquierda, grande a la derecha (misma densidad de iones)
    A = (150, 400, 560, 700)    # chica
    B = (820, 300, 1740, 860)   # grande
    for (r, n, ini) in ((A, 5, 0.05), (B, 36, 0.20)):
        k = sal(tramo(t, ini, ini + 0.35))
        x0, y0, x1, y1 = r
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        r2 = (cx - (cx - x0) * k, cy - (cy - y0) * k, cx + (x1 - cx) * k, cy + (y1 - cy) * k)
        if k < 0.05: continue
        d.rounded_rectangle(r2, 18, fill=(22, 28, 40), outline=(168, 176, 190), width=5)
        d.rounded_rectangle((r2[0] + 14, r2[1] + 14, r2[2] - 14, r2[3] - 14), 12, outline=(60, 72, 92), width=2)
        rnd = random.Random(n)
        for i, (px, py) in enumerate(iones(rnd, n, *r)):
            a = tramo(t, ini + 0.35 + i * 0.012, ini + 0.55 + i * 0.012)
            if a <= 0: continue
            rad = 17 * sal(a); wob = math.sin(t * 5 + i) * 4
            g.ellipse((px - rad * 2 + wob, py - rad * 2, px + rad * 2 + wob, py + rad * 2), fill=mez(CIAN, 0.55))
            d.ellipse((px - rad + wob, py - rad, px + rad + wob, py + rad), fill=mez(CIAN, 1.0), outline=BLANCO, width=2)
    glow = glow.filter(ImageFilter.GaussianBlur(26))
    from PIL import ImageChops
    img = ImageChops.add(img, glow); d = ImageDraw.Draw(img)
    # barras de energia
    for (bx, bw, n, ini) in ((90, 36, 5, 0.9), (1840, 56, 36, 1.0)):
        k = sal(tramo(t, ini, ini + 1.2)); alt = int(14 * n * k) + 10; base = 1030
        d.rounded_rectangle((bx - bw, base - alt, bx + bw, base), 8, fill=mez(CIAN, 0.9), outline=BLANCO, width=3)
    d.text((160, 120), "More surface", font=fu(FT, 96, "SemiBold"), fill=BLANCO)
    d.text((160, 235), "more energy", font=fu(FT, 96, "SemiBold"), fill=mez(CIAN, 1))
    d.text((150, 735), "Small: few ions", font=fu(FS, 52, "Medium"), fill=GRIS)
    d.text((820, 890), "Large sheet: many ions", font=fu(FS, 52, "Medium"), fill=GRIS)
    return img

def mp4(salida, dur=DUR, fps=24):
    """1920x1080, 24 fps, h264 yuv420p (igual que g01-g13)."""
    import subprocess
    salida = Path(salida); salida.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(dur * fps))
    ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", "1920x1080", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "16",
                           "-pix_fmt", "yuv420p", "-an", str(salida)], stdin=subprocess.PIPE)
    for i in range(n):
        ff.stdin.write(cuadro(i / fps).tobytes())
    ff.stdin.close(); ff.wait()
    print(f"{salida.name}: {dur}s ({n} cuadros)")

if __name__ == "__main__" and sys.argv[1:2] == ["--mp4"]:
    mp4(sys.argv[2])
elif __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    ts = [float(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else [0.2, 1.5, 2.9]
    for i, t in enumerate(ts):
        cuadro(t).resize((640, 360), Image.LANCZOS).save(out / f"f_{i:04d}.png")
