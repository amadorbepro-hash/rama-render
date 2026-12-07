"""Gráficos de la versión 2 del video 01: capa encima del 3D (rótulos que siguen a la pieza, mapa chico,
contadores) e insertos 2D cortos y más animados, en el estilo "plano técnico" aprobado.

Uso:
  python graficos_v2.py CARPETA_VIDEO capa    T0 T1 SALIDA.mov   (RGBA, para poner encima del 3D)
  python graficos_v2.py CARPETA_VIDEO inserto NOMBRE SALIDA.mp4

CARPETA_VIDEO = videos/01_camion_basura (lee audio_v2/tiempos_en.json y render_v2/anclas.json).
Los tiempos son segundos del video final. Las anclas (de render/escenas/camion_v2.py) dicen dónde cae
cada pieza en pantalla, cuadro por cuadro, para que el rótulo quede junto a ella.
"""
import json
import math
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FPS = 30
W, H = 1920, 1080
FONDO = (16, 27, 44)
REJILLA = (28, 44, 68)
CIAN = (140, 210, 240)
BLANCO = (235, 240, 245)
NARANJA = (255, 138, 36)
GRIS = (120, 140, 165)
CAJA = (10, 10, 12, 175)

BASE = Path(sys.argv[1])
RAIZ = BASE.parents[1]
FUENTES = RAIZ / "identidad" / "fuentes"
TIEMPOS = json.loads((BASE / "audio_v2" / "tiempos_en.json").read_text(encoding="utf-8"))


def L(prefijo):
    return next(x["t"] for x in TIEMPOS["lineas"] if x["texto"].startswith(prefijo))


@lru_cache(None)
def F(nombre, tam, peso):
    f = ImageFont.truetype(str(FUENTES / nombre), int(tam))
    f.set_variation_by_name(peso)
    return f


# ---------------------------------------------------------------- curvas
def tramo(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def suave(x):
    return x * x * (3 - 2 * x)


def rebote(x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    c = 1.6
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def mezcla(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def A(color, k):
    return mezcla(FONDO, color, max(0.0, min(1.0, k)))


def con_alfa(color, k):
    return (*color[:3], int(255 * max(0.0, min(1.0, k))))


# ================================================================ CAPA SOBRE EL 3D
@lru_cache(None)
def _anclas():
    ruta = BASE / "render_v2" / "anclas.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


def ancla(pieza, t):
    """(x, y) en pixeles de la pieza en el segundo t, promediado en ±3 cuadros; None si no se ve."""
    a = _anclas()
    if not a:
        return None
    f0 = int(round(t * a["fps"])) + 1
    pts = []
    for f in range(f0 - 3, f0 + 4):
        fila = a["cuadros"].get(str(f))
        if fila and fila[pieza][2] > 0:
            pts.append(fila[pieza])
    if not pts:
        return None
    x = sum(p[0] for p in pts) / len(pts) * W
    y = sum(p[1] for p in pts) / len(pts) * H
    if not (-0.1 * W < x < 1.1 * W and -0.1 * H < y < 1.1 * H):
        return None
    return x, y


def rotulo(capa, t, titulo, sub, t0, t1, pieza=None, lado=(1, -1)):
    """Rótulo B (título en caja con barrita naranja, subtítulo debajo) junto a la pieza.
    Entra deslizándose y la barrita crece; sale con fundido."""
    k = suave(tramo(t, t0, t0 + 0.35)) * (1 - suave(tramo(t, t1 - 0.3, t1)))
    if k <= 0:
        return
    d0 = ImageDraw.Draw(capa)
    ft, fs = F("Merriweather.ttf", 64, "Black"), F("Roboto.ttf", 40, "Regular")
    b1 = d0.textbbox((0, 0), titulo, font=ft)
    w1, h1 = b1[2] - b1[0], b1[3] - b1[1]
    ws = hs = 0
    if sub:
        b2 = d0.textbbox((0, 0), sub, font=fs)
        ws, hs = b2[2] - b2[0], b2[3] - b2[1]
    ancho = max(w1 + 44, ws + 24)
    alto = h1 + 32 + (hs + 24 if sub else 0)
    p = ancla(pieza, t) if pieza else None
    if p:
        x = p[0] + (70 if lado[0] > 0 else -70 - ancho)
        y = p[1] + (-alto - 50 if lado[1] < 0 else 50)
    else:
        x, y = 110, 100
    x = min(max(x, 60), W - 60 - ancho)
    y = min(max(y, 60), H - 170 - alto)
    if x + ancho > W - 430 and y < 250:     # no tapar el mapa chico
        y = 250
    x += (1 - k) * -16
    img = Image.new("RGBA", (int(ancho) + 40, int(alto) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c1 = (0, 0, w1 + 44, h1 + 32)
    d.rectangle(c1, fill=CAJA)
    barra = suave(tramo(t, t0 + 0.1, t0 + 0.45))
    d.rectangle((0, c1[3] * (1 - barra), 7, c1[3]), fill=(*NARANJA, 255))
    d.text((22 - b1[0], 16 - b1[1]), titulo, font=ft, fill=(255, 255, 255, 255))
    if sub:
        ks = suave(tramo(t, t0 + 0.25, t0 + 0.6))
        sy = c1[3] + 6
        d.rectangle((0, sy, ws + 24, sy + hs + 18), fill=(10, 10, 12, int(175 * ks)))
        d.text((12 - b2[0], sy + 9 - b2[1]), sub, font=fs, fill=(255, 255, 255, int(255 * ks)))
    a = img.getchannel("A")
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sombra.putalpha(a.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.5)))
    junta = Image.new("RGBA", img.size, (0, 0, 0, 0))
    junta.alpha_composite(sombra, (3, 5))
    junta.alpha_composite(img)
    junta.putalpha(junta.getchannel("A").point(lambda v: int(v * k)))
    capa.alpha_composite(junta, (int(x), int(y)))


def contador(capa, t, t0, t1, v0, v1, unidad, etiqueta, pieza=None, fmt="{:,.0f}"):
    """Número grande que cuenta, con su etiqueta, junto a la pieza."""
    k = suave(tramo(t, t0, t0 + 0.35)) * (1 - suave(tramo(t, t1 - 0.3, t1)))
    if k <= 0:
        return
    v = v0 + (v1 - v0) * suave(tramo(t, t0 + 0.4, t1 - 1.2))
    p = ancla(pieza, t) if pieza else None
    x, y = (p[0] + 80, p[1] - 260) if p else (1200, 220)
    x, y = min(max(x, 60), W - 560), min(max(y, 60), H - 360)
    if x + 500 > W - 430 and y < 260:       # no tapar el mapa chico
        y = 260
    d = ImageDraw.Draw(capa)
    fn, fu, fe = F("Merriweather.ttf", 120, "Black"), F("Roboto.ttf", 46, "Bold"), F("Roboto.ttf", 34, "Regular")
    d.rectangle((x - 30, y - 24, x + 500, y + 230), fill=(10, 10, 12, int(165 * k)))
    d.rectangle((x - 30, y - 24, x - 23, y + 230), fill=con_alfa(NARANJA, k))
    d.text((x, y), etiqueta, font=fe, fill=con_alfa(BLANCO, k))
    num = fmt.format(v)
    d.text((x, y + 48), num, font=fn, fill=con_alfa(NARANJA, k))
    bn = d.textbbox((x, y + 48), num, font=fn)
    d.text((bn[2] + 16, bn[3] - 52), unidad, font=fu, fill=con_alfa(BLANCO, k))


def manometro(capa, t, t0, t1, cx=1480, cy=650, r=190):
    """Manómetro que sube a 2,750 psi y caudal de 48 gal/min (datos Heil PT1000)."""
    k = suave(tramo(t, t0, t0 + 0.35)) * (1 - suave(tramo(t, t1 - 0.3, t1)))
    if k <= 0:
        return
    d = ImageDraw.Draw(capa)
    d.ellipse((cx - r - 24, cy - r - 24, cx + r + 24, cy + r + 24), fill=(10, 10, 12, int(170 * k)))
    a0, a1 = 135, 405  # grados de PIL (0 = derecha, sentido horario)
    d.arc((cx - r, cy - r, cx + r, cy + r), a0, a1, fill=con_alfa(BLANCO, k * 0.6), width=4)
    maxv = 3000
    v = 2750 * suave(tramo(t, t0 + 0.5, t0 + 2.6))
    v += math.sin(t * 23) * 12 * tramo(t, t0 + 2.6, t0 + 3)  # aguja que vibra al llegar
    av = a0 + (a1 - a0) * v / maxv
    d.arc((cx - r, cy - r, cx + r, cy + r), a0, av, fill=con_alfa(NARANJA, k), width=14)
    fe = F("Roboto.ttf", 26, "Regular")
    for i in range(0, maxv + 1, 500):
        ang = math.radians(a0 + (a1 - a0) * i / maxv)
        p1 = (cx + (r - 24) * math.cos(ang), cy + (r - 24) * math.sin(ang))
        p2 = (cx + (r - 4) * math.cos(ang), cy + (r - 4) * math.sin(ang))
        d.line((p1, p2), fill=con_alfa(BLANCO, k * 0.8), width=3)
    ang = math.radians(av)
    d.line(((cx, cy), (cx + (r - 30) * math.cos(ang), cy + (r - 30) * math.sin(ang))),
           fill=con_alfa(BLANCO, k), width=6)
    d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=con_alfa(BLANCO, k))
    fn, fu = F("Merriweather.ttf", 64, "Black"), F("Roboto.ttf", 34, "Bold")
    d.text((cx, cy + 60), f"{v:,.0f}", font=fn, fill=con_alfa(NARANJA, k), anchor="ma")
    d.text((cx, cy + 140), "PSI", font=fu, fill=con_alfa(BLANCO, k), anchor="ma")
    kq = suave(tramo(t, L("The pump feeding") + 1.0, L("The pump feeding") + 1.6)) * k
    if kq > 0:
        q = 48 * suave(tramo(t, L("The pump feeding") + 1.0, L("The pump feeding") + 2.4))
        d.rounded_rectangle((cx - 210, cy - r - 170, cx + 210, cy - r - 44), 10, fill=(10, 10, 12, int(170 * kq)))
        d.text((cx, cy - r - 150), f"{q:.0f} gal/min", font=F("Merriweather.ttf", 50, "Black"),
               fill=con_alfa(BLANCO, kq), anchor="ma")
        d.text((cx, cy - r - 92), "of oil", font=fe, fill=con_alfa(GRIS, kq), anchor="ma")


# --- mapa chico: dónde estás dentro del camión
MAPA_ZONAS = {"tolva": 0.9, "cuerpo": 0.55, "vertedero": 1.25}


def mapa(capa, t, zona, k=1.0):
    if k <= 0:
        return
    d = ImageDraw.Draw(capa)
    x0, y0, largo = W - 390, 70, 320
    h = largo * 0.36
    piso = y0 + h + 10
    d.rounded_rectangle((x0 - 20, y0 - 22, x0 + largo + 20, piso + 34), 10, fill=(10, 10, 12, int(140 * k)))
    col = con_alfa(BLANCO, 0.85 * k)
    segs = [((0, .25), (0, .75)), ((0, .75), (.06, .85)), ((.06, .85), (.2, .85)), ((.2, .85), (.2, .25)),
            ((.22, .3), (.22, 1)), ((.22, 1), (.8, 1)), ((.8, 1), (1, .82)), ((1, .82), (1, .3)),
            ((1, .3), (.8, .22)), ((0, .25), (1, .25))]
    for (ax, ah), (bx, bh) in segs:
        d.line(((x0 + largo * ax, piso - h * ah), (x0 + largo * bx, piso - h * bh)), fill=col, width=3)
    for rx in (0.12, 0.62, 0.74):
        cx, cy, r = x0 + largo * rx, piso - h * 0.13, h * 0.13
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=2)
    # zonas: caja y tolva
    zona_x = MAPA_ZONAS.get(zona, 0.9)
    px = x0 + largo * min(zona_x, 1.0) - (largo * 0.06 if zona == "tolva" else 0)
    py = piso - h * 0.55
    if zona == "vertedero":
        px, py = x0 + largo + 4, piso + 6
    pulso = 0.5 + 0.5 * math.sin(t * 4.2)
    rr = 9 + 7 * pulso
    d.ellipse((px - rr, py - rr, px + rr, py + rr), outline=con_alfa(NARANJA, k * (1 - pulso) * 0.9), width=3)
    d.ellipse((px - 7, py - 7, px + 7, py + 7), fill=con_alfa(NARANJA, k))
    d.text((px, py - 30), "YOU", font=F("Roboto.ttf", 26, "Bold"), fill=con_alfa(NARANJA, k), anchor="ms")


def marca(capa, k=1.0):
    d = ImageDraw.Draw(capa)
    d.text((W - 60, H - 50), "INSIDE, UNFORTUNATELY", font=F("Roboto.ttf", 28, "Bold"),
           fill=(255, 255, 255, int(170 * k)), anchor="rs")


def capa(t):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # sección "tolva"
    rotulo(img, t, "Rear Loader", "It eats from the back.", L("This is a rear loader") + 0.4,
           L("Up front, the cab") - 0.1, "exit", (-1, -1))
    rotulo(img, t, "Cab", None, L("Up front, the cab"), L("Up front, the cab") + 2.6, "cab", (1, -1))
    rotulo(img, t, "Body", "One big steel box.", L("Up front, the cab") + 2.7, L("Depending on the model") - 0.1,
           "body", (1, -1))
    contador(img, t, L("Depending on the model") + 0.2, L("And back here") - 0.1, 13, 25, "yd³",
             "Body capacity", "body")
    rotulo(img, t, "Hopper", "About 3 yd³. You're here.", L("And back here") + 0.5, L("Stick around") - 0.1,
           "hopper", (1, -1))
    rotulo(img, t, "Packer Panels", "Two steel panels.", L("Above you is the packer") + 0.3,
           L("Above you is the packer") + 2.5, "packer", (1, -1))
    rotulo(img, t, "Hydraulic Cylinders", "They drive the panels.", L("Above you is the packer") + 2.6,
           L("The pump feeding") - 0.1, "cylinders", (1, 1))
    manometro(img, t, L("The pump feeding") + 0.1, L("Every number on this truck") - 0.1)
    # mapa y marca (siempre, menos en el bloque serio)
    k = suave(tramo(t, 30.6, 31.3))
    mapa(img, t, "tolva", k)
    marca(img)
    return img


# ================================================================ INSERTOS 2D
def lienzo(t, t0, dur):
    """Fondo azul con rejilla que se desliza despacio (nunca quieto)."""
    img = Image.new("RGB", (W * 2, H * 2), FONDO)
    d = ImageDraw.Draw(img)
    paso = 120
    dx = int((t - t0) * 14) % paso
    for x in range(-paso, W * 2, paso):
        d.line(((x + dx, 0), (x + dx, H * 2)), fill=REJILLA, width=2)
    for y in range(0, H * 2, paso):
        d.line(((0, y), (W * 2, y)), fill=REJILLA, width=2)
    return img, d


def acabado(img, t, t0, dur, zoom=0.04):
    """Acercamiento lento a todo el cuadro + fundidos cortos de entrada y salida."""
    z = 1 + zoom * suave(tramo(t, t0, t0 + dur))
    w, h = img.size
    cw, ch = w / z, h / z
    img = img.crop(((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2)).resize((W, H), Image.LANCZOS)
    k = suave(tramo(t, t0, t0 + 0.25)) * (1 - suave(tramo(t, t0 + dur - 0.2, t0 + dur)))
    if k < 1:
        img = Image.blend(Image.new("RGB", img.size, FONDO), img, k)
    return img


def e2(v):
    return int(v * 2)


def trazo(d, puntos, k, color, ancho):
    """Polilínea que se dibuja sola (k de 0 a 1 a lo largo de todo el recorrido)."""
    largos = [math.dist(a, b) for a, b in zip(puntos, puntos[1:])]
    total = sum(largos) or 1
    falta = total * max(0.0, min(1.0, k))
    for (a, b), lg in zip(zip(puntos, puntos[1:]), largos):
        if falta <= 0:
            break
        f = min(1.0, falta / lg) if lg else 1
        p = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        d.line(((e2(a[0]), e2(a[1])), (e2(p[0]), e2(p[1]))), fill=color, width=e2(ancho), joint="curve")
        falta -= lg


def silueta(d, cx, piso, alto, k, color, ancho=5):
    """Persona en líneas que se dibuja trazo por trazo."""
    r = alto * 0.11
    cab = (cx, piso - alto + r)
    kc = tramo(k, 0, 0.3)
    if kc > 0:
        d.arc((e2(cab[0] - r), e2(cab[1] - r), e2(cab[0] + r), e2(cab[1] + r)), -90, -90 + 360 * kc,
              fill=color, width=e2(ancho))
    cuello, cadera = piso - alto + 2 * r, piso - alto * 0.45
    hombro = cuello + alto * 0.08
    partes = [[(cx, cuello), (cx, cadera)],
              [(cx, hombro), (cx - alto * 0.18, cadera - alto * 0.02)],
              [(cx, hombro), (cx + alto * 0.18, cadera - alto * 0.02)],
              [(cx, cadera), (cx - alto * 0.12, piso)], [(cx, cadera), (cx + alto * 0.12, piso)]]
    for i, p in enumerate(partes):
        trazo(d, p, tramo(k, 0.25 + i * 0.12, 0.45 + i * 0.12), color, ancho)


def flecha_circular(d, cx, cy, r, a0, a1, k, color, ancho=6):
    if k <= 0:
        return
    af = a0 + (a1 - a0) * k
    d.arc((e2(cx - r), e2(cy - r), e2(cx + r), e2(cy + r)), a0, af, fill=color, width=e2(ancho))
    ang = math.radians(af)
    px, py = cx + r * math.cos(ang), cy + r * math.sin(ang)
    tang = ang + math.pi / 2
    pts = [(px + 22 * math.cos(tang), py + 22 * math.sin(tang)),
           (px + 14 * math.cos(ang), py + 14 * math.sin(ang)),
           (px - 14 * math.cos(ang), py - 14 * math.sin(ang))]
    d.polygon([(e2(x), e2(y)) for x, y in pts], fill=color)


def texto2(d, xy, s, f, color, ancla="la"):
    d.text((e2(xy[0]), e2(xy[1])), s, font=f, fill=color, anchor=ancla)


def promesa(t):
    """53.0-58.74: "...a man who really went through this. Twice. And lived." """
    t0 = L("Stick around")
    dur = L("Above you is the packer") - t0
    img, d = lienzo(t, t0, dur)
    r = t - t0
    # encabezado
    kh = suave(tramo(r, 0.1, 0.5))
    texto2(d, (960, 90 + (1 - kh) * 14), "LATER IN THIS VIDEO", F("Roboto.ttf", 2 * 40, "Bold"), A(CIAN, kh), "ma")
    # silueta dentro de la tolva (trapecio)
    cx, piso = 820, 800
    trazo(d, [(560, 520), (600, 860), (1080, 860), (1120, 520)], suave(tramo(r, 0.4, 1.6)), A(GRIS, 0.9), 5)
    silueta(d, cx, piso + 40, 380, suave(tramo(r, 1.2, 2.8)), A(BLANCO, 1), 6)
    # dos ciclos: flechas circulares una tras otra
    kc1 = suave(tramo(r, 2.9, 3.6))
    kc2 = suave(tramo(r, 3.5, 4.2))
    flecha_circular(d, cx, 650, 290, 200, 470, kc1, A(NARANJA, kc1), 7)
    flecha_circular(d, cx, 650, 330, 20, 290, kc2, A(NARANJA, kc2), 7)
    # "2×" con rebote
    kb = rebote(tramo(r, 3.3, 3.85))
    if kb > 0:
        f = F("Merriweather.ttf", int(2 * 200 * max(kb, 0.05)), "Black")
        texto2(d, (1440, 560), "2×", f, A(NARANJA, min(1, kb)), "mm")
        texto2(d, (1440, 720), "compaction cycles", F("Roboto.ttf", 2 * 46, "Regular"),
               A(BLANCO, tramo(r, 3.6, 4.0)), "mm")
    # "And lived": línea de latido que cruza
    kl = tramo(r, 4.3, 5.4)
    if kl > 0:
        y = 1000
        pts = [(140, y), (700, y), (740, y - 60), (780, y + 50), (820, y - 120), (860, y + 30), (900, y),
               (1780, y)]
        trazo(d, pts, suave(kl), A(CIAN, 1), 6)
        texto2(d, (1440, 860), "and lived", F("Merriweather.ttf", 2 * 64, "Black"), A(BLANCO, tramo(r, 4.6, 5.0)),
               "mm")
    return acabado(img, t, t0, dur)


INSERTOS = {"promesa": (promesa, lambda: (L("Stick around"), L("Above you is the packer")))}


# ================================================================ salida
def _rgba(t):
    return capa(t).tobytes()


def _rgb(args):
    nombre, t = args
    return INSERTOS[nombre][0](t).tobytes()


def main():
    modo = sys.argv[2]
    if modo == "capa":
        t0, t1, salida = float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
        ts = [t0 + i / FPS for i in range(int((t1 - t0) * FPS))]
        ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
                               "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-c:v", "qtrle", salida], stdin=subprocess.PIPE)
        with Pool() as pool:
            for b in pool.imap(_rgba, ts, chunksize=8):
                ff.stdin.write(b)
    else:
        nombre, salida = sys.argv[3], sys.argv[4]
        t0, t1 = INSERTOS[nombre][1]()
        ts = [(nombre, t0 + i / FPS) for i in range(int(round((t1 - t0) * FPS)))]
        ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
                               "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", salida], stdin=subprocess.PIPE)
        with Pool() as pool:
            for b in pool.imap(_rgb, ts, chunksize=4):
                ff.stdin.write(b)
    ff.stdin.close()
    ff.wait()
    print("listo", sys.argv[-1])


if __name__ == "__main__":
    main()
