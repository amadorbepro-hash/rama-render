"""Insertos 2D nuevos del video 03 en paleta D (fondo casi negro, azul hielo = carga/frio, ambar = calor).
g10 litio metalico (t17), g11 corriente de la noche (t20), g12 celda de laboratorio (t45), g13 bucle de calor (t54).
Tambien la hoja de contacto de TODOS los graficos (g01-g13): un cuadro del final de cada uno.

Uso:
  python graficos_2d_video03_d.py                 -> g10..g13 en videos/03_bateria_telefono/graficos/
  python graficos_2d_video03_d.py g11             -> solo ese
  python graficos_2d_video03_d.py --png g10 2.5 X -> un cuadro suelto en X.png
  python graficos_2d_video03_d.py --hoja SALIDA   -> hoja_2d.jpg (g01-g13, cuadro final)
Duraciones: render/escenas/fichas/video03_bateria.json (solo lectura). Cifras: datos.md (90/110/130/200 °C).
"""
import json
import math
import random
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

RAIZ = Path(__file__).resolve().parents[2]
VIDEO = RAIZ / "videos" / "03_bateria_telefono"
FICHA = RAIZ / "render" / "escenas" / "fichas" / "video03_bateria.json"
FT = str(RAIZ / "identidad" / "fuentes" / "Merriweather.ttf")
FS = str(RAIZ / "identidad" / "fuentes" / "Roboto.ttf")
W, H, FPS, S = 1920, 1080, 24, 2
FONDO, REJ = (9, 11, 15), (16, 19, 25)
CIAN, AMBAR = (110, 170, 245), (255, 150, 50)
BLANCO, GRIS, PLATA = (240, 242, 245), (130, 138, 150), (226, 232, 242)

NOMBRES = {"g10": ("g10_litio_metalico", "t17"), "g11": ("g11_noche_carga", "t20"),
           "g12": ("g12_celda_laboratorio", "t45"), "g13": ("g13_bucle_calor", "t54")}


@lru_cache(maxsize=None)
def fu(r, t, p):
    f = ImageFont.truetype(r, int(t))
    f.set_variation_by_name(p)
    return f


def tramo(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def sal(x):
    return 1 - (1 - x) ** 3


def suave(x):
    return x * x * (3 - 2 * x)


def mez(c, k, base=FONDO):
    k = max(0.0, min(1.0, k))
    return tuple(int(f + (a - f) * k) for f, a in zip(base, c))


def mix(c1, c2, k):
    return mez(c2, k, base=c1)


class Lienzo:
    """Dibuja a 2x y con una capa de resplandor a 1x; todo en coordenadas de 1920x1080."""

    def __init__(self, rejilla=True):
        self.img = Image.new("RGB", (W * S, H * S), FONDO)
        self.d = ImageDraw.Draw(self.img)
        self.gl = Image.new("RGB", (W, H), (0, 0, 0))
        self.g = ImageDraw.Draw(self.gl)
        if rejilla:
            for x in range(0, W, 60):
                self.d.line(((x * S, 0), (x * S, H * S)), fill=REJ, width=S)
            for y in range(0, H, 60):
                self.d.line(((0, y * S), (W * S, y * S)), fill=REJ, width=S)

    def linea(self, pts, col, w=6, glow=0.0, k=1.0):
        if k <= 0 or len(pts) < 2:
            return
        if k < 1:  # recorta la polilinea a la fraccion k
            tot = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
            lim, acc, out = tot * k, 0.0, [pts[0]]
            for a, b in zip(pts, pts[1:]):
                L = math.dist(a, b)
                if acc + L >= lim:
                    u = (lim - acc) / L if L else 0
                    out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
                    break
                out.append(b)
                acc += L
            pts = out
        q = [(x * S, y * S) for x, y in pts]
        self.d.line(q, fill=col, width=int(w * S), joint="curve")
        r = w * S / 2
        for x, y in (q[0], q[-1]):
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=col)
        if glow:
            self.g.line(pts, fill=mez(col, glow), width=int(w * 2.2), joint="curve")

    def elipse(self, cx, cy, rx, ry, fill=None, out=None, w=4, glow=0.0):
        self.d.ellipse(((cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S), fill=fill, outline=out,
                       width=int(w * S))
        if glow:
            self.g.ellipse((cx - rx * 1.5, cy - ry * 1.5, cx + rx * 1.5, cy + ry * 1.5), fill=mez(out or fill, glow))

    def caja(self, x0, y0, x1, y1, fill=None, out=None, w=4, r=0, glow=0.0):
        self.d.rounded_rectangle((x0 * S, y0 * S, x1 * S, y1 * S), radius=r * S, fill=fill, outline=out,
                                 width=int(w * S))
        if glow:
            self.g.rounded_rectangle((x0, y0, x1, y1), radius=r, outline=mez(out or fill, glow), width=int(w * 2))

    def poli(self, pts, fill=None, out=None, w=4, glow=0.0):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=fill, outline=out, width=int(w * S))
        if glow and out:
            self.g.line(pts + [pts[0]], fill=mez(out, glow), width=int(w * 2))

    def texto(self, xy, s, r, tam, peso, col, ancla="lm", glow=0.0):
        self.d.text((xy[0] * S, xy[1] * S), s, font=fu(r, tam * S, peso), fill=col, anchor=ancla)
        if glow:
            self.g.text(xy, s, font=fu(r, tam, peso), fill=mez(col, glow), anchor=ancla)

    def ancho(self, s, r, tam, peso):
        return self.d.textlength(s, font=fu(r, tam * S, peso)) / S

    def salida(self):
        base = self.img.resize((W, H), Image.LANCZOS)
        a = self.gl.filter(ImageFilter.GaussianBlur(22))
        b = self.gl.filter(ImageFilter.GaussianBlur(7))
        return ImageChops.add(ImageChops.add(base, a), Image.eval(b, lambda v: int(v * 0.6)))


def titulo(c, k, s, col=BLANCO, y=115):
    c.texto((150, y + (1 - k) * 16), s, FT, 92, "SemiBold", mez(col, k), "lm")


# ================================================================ g10 litio metalico (t17, 3.76 s)
SL = (150, 300, 900, 820)  # el grafito: x0, y0, x1, y1


def _agujas():
    rnd = random.Random(17)
    lista = []

    def aguja(x, y, ang, L, ret, prof):
        pts, px, py = [(x, y)], x, y
        n = 7
        for i in range(n):
            ang_i = ang + rnd.uniform(-0.28, 0.28)
            px += math.cos(ang_i) * L / n
            py += math.sin(ang_i) * L / n
            pts.append((px, py))
        lista.append((pts, ret, prof))
        if prof < 1:
            for _ in range(2):
                j = rnd.randint(3, 5)
                aguja(pts[j][0], pts[j][1], ang + rnd.choice((-1, 1)) * rnd.uniform(0.5, 0.9), L * rnd.uniform(0.3, 0.45),
                      ret + 0.1 + j * 0.08, prof + 1)

    ys = [SL[1] + 40 + i * (SL[3] - SL[1] - 80) / 8 for i in range(9)]
    for i, y in enumerate(ys):
        aguja(SL[2] + 4, y, rnd.uniform(-0.4, 0.4), rnd.uniform(380, 640), 0.05 + (i * 5 % 9) * 0.05, 0)
    return lista


AGUJAS = _agujas()
IONES_IN = [(SL[0] + 60 + (i % 8) * 88, SL[1] + 38 + (i // 8) * 52) for i in range(80)]


def g10(t):
    c = Lienzo()
    titulo(c, sal(tramo(t, 0.05, 0.45)), "FORCED PAST FULL")
    x0, y0, x1, y1 = SL
    ka = sal(tramo(t, 0.1, 0.6))
    # grafito: laminas apiladas (tono acero) con iones azules entre ellas = lleno
    c.caja(x0, y0, x1, y1, fill=mez((30, 36, 48), ka), out=mez((170, 178, 192), ka), w=6, r=10)
    n = 9
    for i in range(n):
        yy = y0 + 28 + i * (y1 - y0 - 56) / (n - 1)
        c.linea([(x0 + 14, yy), (x1 - 14, yy)], mez((90, 100, 118), ka), 6)
    for i in range(n - 1):
        yy = y0 + 28 + (i + 0.5) * (y1 - y0 - 56) / (n - 1)
        for j in range(8):
            u = tramo(t, 0.3 + (i * 8 + j) * 0.006, 0.55 + (i * 8 + j) * 0.006)
            if u > 0:
                px = x0 + 60 + j * (x1 - x0 - 120) / 7 + math.sin(t * 4 + i + j) * 3
                r = 16 * sal(u)
                c.elipse(px, yy, r, r, fill=mez(CIAN, 1), out=mez(BLANCO, 0.5), w=2, glow=0.22)
    kt = sal(tramo(t, 0.7, 1.1))
    c.texto(((x0 + x1) / 2, y1 + 62), "GRAPHITE · FULL", FS, 62, "SemiBold", mez(GRIS, 0.7 + 0.3 * kt) if kt else mez(GRIS, 0.0),
            "mm")
    # iones de mas: llegan por la derecha y no entran
    for i in range(14):
        t0 = 0.9 + i * 0.07
        u = tramo(t, t0, t0 + 0.75)
        if 0 < u < 1:
            yy = y0 + 40 + (i * 37 % 9) * (y1 - y0 - 80) / 8
            px = 1780 - (1780 - x1 - 26) * suave(u)
            r = 16 * (1 - 0.6 * tramo(u, 0.8, 1.0))
            c.elipse(px, yy, r, r, fill=CIAN, out=mez(BLANCO, 0.5), w=2, glow=0.22)
    # agujas de litio metalico
    for pts, ret, prof in AGUJAS:
        k = sal(tramo(t, 1.35 + ret, 1.35 + ret + 1.1))
        if k > 0:
            c.linea(pts, PLATA, 7 - 2.2 * prof, glow=0.3, k=k)
    km = sal(tramo(t, 2.35, 2.75))
    if km > 0:
        c.texto((1330, 975), "METAL LITHIUM", FT, 96, "SemiBold", mez(PLATA, km), "mm", glow=0.35)
    return c.salida()


# ================================================================ g11 corriente de la noche (t20, 3.63 s)
GX0, GX1, GY0, GY1 = 230, 1780, 250, 780  # ejes del grafico


def _corriente(u):
    """u 0..1 de 23:00 a 07:00: meseta, bajada y linea plana."""
    if u < 0.07:
        return 0.88
    if u < 0.16:
        return 0.88 * (1 - suave((u - 0.07) / 0.09)) + 0.03
    return 0.03


def g11(t):
    c = Lienzo()
    titulo(c, sal(tramo(t, 0.05, 0.4)), "CHARGING CURRENT")
    ke = sal(tramo(t, 0.1, 0.5))
    ec = mez(GRIS, ke)
    c.linea([(GX0, GY0 - 30), (GX0, GY1), (GX1 + 20, GY1)], ec, 5)
    for i, h in enumerate(("23:00", "01:00", "03:00", "05:00", "07:00")):
        x = GX0 + (GX1 - GX0) * i / 4
        c.linea([(x, GY1), (x, GY1 + 18)], ec, 4)
        c.texto((x, GY1 + 62), h, FS, 56, "Medium", mez(BLANCO, ke * 0.85), "mm")
    c.texto((GX0 + 24, GY0 - 36), "CURRENT", FS, 54, "Medium", mez(GRIS, ke), "lm")
    # curva
    ku = tramo(t, 0.35, 2.7)
    pts = []
    n = 160
    for i in range(int(n * ku) + 1):
        u = i / n
        pts.append((GX0 + (GX1 - GX0) * u, GY1 - (GY1 - GY0) * _corriente(u)))
    if len(pts) > 1:
        # relleno suave bajo la curva
        c.poli(pts + [(pts[-1][0], GY1), (pts[0][0], GY1)], fill=mez(CIAN, 0.10), w=1)
        c.linea(pts, CIAN, 11, glow=0.8)
        px, py = pts[-1]
        c.elipse(px, py, 15, 15, fill=BLANCO, w=1, glow=0.9)
    # llega al 100 %
    kf = sal(tramo(t, 0.75, 1.15))
    if kf > 0:
        xf = GX0 + (GX1 - GX0) * 0.16
        c.linea([(xf, GY1 - (GY1 - GY0) * 0.33), (xf, GY0 - 10)], mez(GRIS, kf), 3)
        c.texto((xf + 22, GY0 + 24), "100 %", FT, 80, "SemiBold", mez(CIAN, kf), "lm", glow=0.3)
    # el resto de la noche: plano
    kn = sal(tramo(t, 1.75, 2.2))
    if kn > 0:
        xm = GX0 + (GX1 - GX0) * 0.58
        c.texto((xm, GY0 + 215 - (1 - kn) * 14), "NOT CHARGING", FT, 112, "SemiBold", mez(BLANCO, kn), "mm", glow=0.2)
        c.texto((xm, GY0 + 330 - (1 - kn) * 14), "most of the night", FS, 66, "Medium", mez(GRIS, kn), "mm")
    return c.salida()


# ================================================================ g12 celda de laboratorio (t45, 4.93 s)
PELD = [("90", 90), ("110", 110), ("130", 130), ("200", 200)]
PX0, PW, PBASE, PESC = 700, 270, 930, 3.0


def g12(t):
    c = Lienzo()
    titulo(c, sal(tramo(t, 0.05, 0.4)), "ONE CELL · LAB TEST")
    # calorimetro: caja de doble pared, celda de bolsa dentro y sonda
    kc = sal(tramo(t, 0.25, 0.9))
    cx0, cy0, cx1, cy1 = 120, 330, 580, 800
    ce = mez((170, 178, 192), kc)
    c.caja(cx0, cy0, cx1, cy1, out=ce, w=7, r=24)
    c.caja(cx0 + 26, cy0 + 26, cx1 - 26, cy1 - 26, out=mez((90, 100, 118), kc), w=4, r=14)
    c.caja(cx0 + 120, cy0 + 120, cx1 - 120, cy1 - 70, fill=mez((30, 36, 48), kc), out=mez(CIAN, 0.9 * kc), w=6, r=16,
           glow=0.45 * kc)
    for dx in (-50, 50):
        c.caja((cx0 + cx1) / 2 + dx - 20, cy0 + 82, (cx0 + cx1) / 2 + dx + 20, cy0 + 120, fill=mez(PLATA, kc), w=1, r=4)
    c.linea([(cx1 - 26, cy0 + 220), (cx1 + 30, cy0 + 220), (cx1 + 30, cy0 - 20)], mez(GRIS, kc), 5)
    c.elipse(cx1 + 30, cy0 - 34, 14, 14, fill=mez(GRIS, kc), w=1)
    kl = sal(tramo(t, 0.6, 1.0))
    c.texto(((cx0 + cx1) / 2, cy1 + 72), "CALORIMETER", FS, 62, "SemiBold", mez(BLANCO, kl * 0.9), "mm")
    c.texto(((cx0 + cx1) / 2, cy0 + 3 * (cy1 - cy0) / 4 - 10), "CELL", FS, 56, "SemiBold", mez(CIAN, kl), "mm")
    # los cuatro peldanos, todos apagados
    for i, (lab, T) in enumerate(PELD):
        k = sal(tramo(t, 1.5 + i * 0.5, 1.9 + i * 0.5))
        if k <= 0:
            continue
        h = T * PESC * k
        x0 = PX0 + i * PW
        c.caja(x0, PBASE - h, x0 + PW, PBASE, fill=mez((22, 26, 34), k), out=mez((120, 128, 142), k), w=5)
        if k > 0.9:
            c.texto((x0 + PW / 2, PBASE - h + 78), lab, FT, 116, "SemiBold", mez(BLANCO, 0.85), "mm")
            c.texto((x0 + PW / 2, PBASE - h + 150), "°C", FS, 56, "Medium", mez(GRIS, 1), "mm")
    return c.salida()


# ================================================================ g13 bucle de calor (t54, 4.58 s)
RC, RR = (960, 585), 330
NODOS = [("REACTION", -90), ("HEAT", 30), ("FASTER", 150)]


def _pt(ang_deg, r=RR):
    a = math.radians(ang_deg)
    return (RC[0] + r * math.cos(a), RC[1] + r * math.sin(a))


def g13(t):
    c = Lienzo()
    cal = suave(tramo(t, 0.6, 4.4))  # el bucle se calienta
    col = mix(CIAN, AMBAR, cal)
    # centro: brasa que crece
    kz = sal(tramo(t, 0.2, 0.9))
    rc = (40 + 90 * cal) * kz
    c.elipse(RC[0], RC[1], rc, rc, fill=mez(AMBAR, 0.10 + 0.45 * cal), w=1, glow=0.12 + 0.28 * cal)
    # arcos con flecha entre nodos
    for i in range(3):
        a0 = NODOS[i][1] + 27
        a1 = NODOS[(i + 1) % 3][1] + (360 if i == 2 else 0) - 27
        k = sal(tramo(t, 0.3 + i * 0.28, 0.75 + i * 0.28))
        pts = [_pt(a0 + (a1 - a0) * j / 30) for j in range(31)]
        c.linea(pts, mez(col, 0.85), 12, glow=0.22 + 0.2 * cal, k=k)
        if k >= 1:
            p, q = pts[-1], pts[-3]
            ang = math.atan2(p[1] - q[1], p[0] - q[0])
            ph = [(p[0] + 34 * math.cos(ang), p[1] + 34 * math.sin(ang)),
                  (p[0] + 30 * math.cos(ang + 2.4), p[1] + 30 * math.sin(ang + 2.4)),
                  (p[0] + 30 * math.cos(ang - 2.4), p[1] + 30 * math.sin(ang - 2.4))]
            c.poli(ph, fill=mez(col, 0.95), w=1)
    # puntos que corren y aceleran
    if t > 1.0:
        tt = t - 1.0
        th = -90 + math.degrees(0.9 * tt + 1.25 * tt * tt)
        for i in range(3):
            x, y = _pt(th + i * 120)
            c.elipse(x, y, 17, 17, fill=BLANCO, w=1, glow=0.4)
    # nodos
    for i, (lab, ang) in enumerate(NODOS):
        k = sal(tramo(t, 0.15 + i * 0.18, 0.55 + i * 0.18))
        x, y = _pt(ang)
        caliente = lab != "REACTION"
        cc = AMBAR if caliente and cal > 0.15 else BLANCO
        if lab == "FASTER":
            tam = 64 + 8 * cal
        else:
            tam = 64
        w = 470 if lab == "REACTION" else 380
        c.caja(x - w / 2, y - 62, x + w / 2, y + 62, fill=mez((22, 26, 34), k), out=mez(mix(CIAN, cc, 1), k), w=6, r=62,
               glow=0.3 * k)
        c.texto((x, y), lab, FT, tam, "SemiBold", mez(cc if caliente else BLANCO, k), "mm", glow=0.2 * k)
    return c.salida()


CLIPS = {"g10": g10, "g11": g11, "g12": g12, "g13": g13}


def _cuadro(arg):
    return CLIPS[arg[0]](arg[1]).tobytes()


def hacer(clave, dur, salida):
    n = int(round(dur * FPS))
    salida.parent.mkdir(parents=True, exist_ok=True)
    ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", "1920x1080", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16",
                           "-pix_fmt", "yuv420p", "-an", str(salida)], stdin=subprocess.PIPE)
    with Pool() as pool:
        for b in pool.imap(_cuadro, [(clave, i / FPS) for i in range(n)], chunksize=4):
            ff.stdin.write(b)
    ff.stdin.close()
    ff.wait()
    print(f"{salida.name}: {dur}s ({n} cuadros)", flush=True)


def hoja(salida):
    """Hoja 4x4: un cuadro del final (0.1 s antes) de cada g01-g13."""
    carpeta = VIDEO / "graficos"
    archivos = sorted(p for p in carpeta.glob("g[0-9][0-9]_*.mp4") if "_v1" not in p.stem and "_marino" not in p.stem)
    hj = Image.new("RGB", (640 * 4 + 50, 390 * 4 + 10), (0, 0, 0))
    dd = ImageDraw.Draw(hj)
    for i, p in enumerate(archivos):
        tmp = Path(salida).parent / "_c.png"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-sseof", "-0.15", "-i", str(p),
                        "-update", "1", "-frames:v", "1", "-vf", "scale=640:360", str(tmp)], check=True)
        im = Image.open(tmp).convert("RGB")
        im.load()
        tmp.unlink()
        x, y = 10 + (i % 4) * 650, 10 + (i // 4) * 390
        hj.paste(im, (x, y + 24))
        dd.text((x, y + 4), p.stem, fill=(255, 255, 255))
    hj.save(salida, quality=90)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--hoja":
        hoja(args[1])
        sys.exit()
    if args and args[0] == "--png":
        CLIPS[args[1][:3]](float(args[2])).save(args[3])
        sys.exit()
    ficha = {x["id"]: x["dur"] for x in json.loads(FICHA.read_text(encoding="utf-8"))["tomas"]}
    for clave in sorted(NOMBRES):
        if args and not any(clave.startswith(a[:3]) for a in args):
            continue
        nombre, toma = NOMBRES[clave]
        hacer(clave, ficha[toma], VIDEO / "graficos" / f"{nombre}.mp4")
