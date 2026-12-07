"""Inserto 2D "la promesa" (53.0-62.84 s del video 01 v2), hecho con motion2d.

Voz: "Stick around, because at the end I'll tell you about a man who really went through this.
(pausa) Twice. (pausa) And lived. (pausa)"  Las pausas se metieron con alargar_pausas.py.

Regla de los insertos: 8-12 s, máximo 3-4 momentos, y el 2D se mueve al ritmo del 3D (nada de
entradas de 0.3 s ni brincos de cámara). Entra y sale TRANSFORMANDO el 3D, no cortando:
  entrada (1.5-2 s): el último cuadro del 3D se acerca a la tolva, pierde color, sus bordes se vuelven
     líneas cian del plano, se desvanece y queda el dibujo; la ventana a la tolva nace donde estaba la tolva.
  1) cae el personaje ("a man")  2) dos barridos lentos + "2×" ("Twice")
  3) sale volando y cae de pie, "AND LIVED."
  salida (1.6 s): lo mismo al revés sobre el primer cuadro del 3D que sigue (la pala).
"COMING UP / LATER IN THIS VIDEO" va chico en la esquina todo el inserto (no hay pantalla de título).

Necesita CARPETA/graficos_v2/fin_A.png e ini_B.png (los saca montar_prueba_v2.py).
Salida: .mov RGBA (qtrle), opaco.
Uso: python inserto_promesa.py CARPETA_VIDEO SALIDA.mov [segundo_suelto ...]  (con segundos: PNG de prueba)
"""
import json
import math
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from motion2d import (BLANCO, CIAN, FONDO, FONDO_2, GRIS, H, NARANJA, W, Cuadro,  # noqa: E402
                      entra, entra_sale, lerp, lerp2, mezcla, rgba, sale_atras, sale_expo, tramo)

BASE = Path(sys.argv[1])
FPS = 30
T0, T1 = 53.0, 62.84
T_PACKER = 58.74                 # segundo de anclas.json (línea de tiempo del render) del 3D que sigue
DUR = T1 - T0
SALIDA = 1.6                     # duración de la transición de salida
# palabras (relativo a T0)
W_MAN, W_WENT, W_TWICE, W_LIVED = 2.49, 3.08, 5.02, 6.63
W_VUELA, W_CAE = 6.45, 7.05
# barridos de la pala (lentos, como en el 3D)
S1A, S1B, S2A, S2B = W_WENT, 4.3, 4.85, 6.05


# ---------------------------------------------------------------- datos de afuera
@lru_cache(None)
def dibujo(nombre):
    return Image.open(BASE / "graficos_v2" / "sprites" / f"{nombre}_cel.png").convert("RGBA")


@lru_cache(None)
def anclas():
    return json.loads((BASE / "render_v2" / "anclas.json").read_text(encoding="utf-8"))


def ancla(pieza, t):
    a = anclas()
    fila = a["cuadros"][str(int(round(t * a["fps"])) + 1)]
    return fila[pieza][0] * W, fila[pieza][1] * H


@lru_cache(None)
def foto(nombre):
    """(foto, versión oscura en tono plano, bordes cian) de un cuadro del 3D."""
    im = Image.open(BASE / "graficos_v2" / f"{nombre}.png").convert("RGB").resize((W, H), Image.LANCZOS)
    gris = ImageOps.grayscale(im)
    oscuro = ImageOps.colorize(gris, rgba(FONDO)[:3], (95, 135, 175)).convert("RGBA")
    b = gris.filter(ImageFilter.GaussianBlur(2.2)).filter(ImageFilter.FIND_EDGES)
    b = b.point(lambda v: 0 if v < 6 else min(255, (v - 6) * 22))
    bordes = Image.new("RGBA", (W, H), rgba(CIAN))
    bordes.putalpha(b)
    return im.convert("RGBA"), oscuro, bordes


def capa_3d(nombre, centro, z, kd, kp, ke):
    """El 3D acercado `z` hacia `centro`; kd = cuánto pierde color, kp = opacidad de la foto, ke = bordes."""
    im, oscuro, bordes = foto(nombre)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if kp > 0:
        base = Image.blend(im, oscuro, kd)
        base.putalpha(int(255 * kp))
        out = base
    if ke > 0:
        b = bordes.copy()
        b.putalpha(b.getchannel("A").point(lambda v: int(v * ke)))
        out = Image.alpha_composite(out, b)
    if abs(z - 1) > 1e-4:
        x, y = centro
        out = out.transform((W, H), Image.AFFINE, (1 / z, 0, x - x / z, 0, 1 / z, y - y / z), Image.BICUBIC)
    return out


# ---------------------------------------------------------------- geometría de la tolva (mundo)
PIN = (1640.0, 660.0)            # centro de la ventana
VENT_R = 470.0                   # radio de la ventana a la tolva
PIV = (PIN[0] + 40, PIN[1] - 170)  # pivote de la pala
PALA_L = 330.0
PISO_R = 360.0
REPOSO = -60.0                   # ángulo de la pala guardada (grados, pantalla)
FIN_BARRIDO = 198.0


def en_piso(ang, r=PISO_R):
    a = math.radians(ang)
    return PIV[0] + r * math.cos(a), PIV[1] + r * math.sin(a)


def angulo_pala(r):
    if r < S1A:
        return REPOSO
    if r < S1B:
        return lerp(REPOSO, FIN_BARRIDO, entra_sale(tramo(r, S1A, S1B)))
    if r < S2A:
        return lerp(FIN_BARRIDO, REPOSO, entra_sale(tramo(r, S1B, S2A)))
    if r < S2B:
        return lerp(REPOSO, FIN_BARRIDO, entra_sale(tramo(r, S2A, S2B)))
    return lerp(FIN_BARRIDO, REPOSO + 40, entra_sale(tramo(r, W_VUELA, W_VUELA + 1.0)))


def personaje(r):
    """(posición, giro, dibujo, alto, sx, sy, alfa) del personaje dentro de la tolva."""
    ang0 = 52.0
    if r < W_MAN or r >= W_VUELA:   # al salir volando ya no está en la tolva
        return None
    if r < 2.95:  # cae desde arriba estirado y aplasta al tocar el piso
        k = entra(tramo(r, W_MAN - 0.05, 2.95))
        p0 = en_piso(ang0, PISO_R - 95)
        pos = (p0[0] - 30 * (1 - k), lerp(p0[1] - 560, p0[1], k))
        return pos, -12 * (1 - k), "encogido", 190, 0.9, 1.14, 1.0
    if r < S1B:
        ang = max(ang0, angulo_pala(r) + 16)
    elif r < S2A:  # rueda de regreso al fondo de la tolva
        ang = lerp(FIN_BARRIDO - 22, ang0 + 18, entra_sale(tramo(r, S1B, S2A)))
    else:
        ang = max(ang0 + 18, angulo_pala(r) + 16)
    ang = min(ang, FIN_BARRIDO - 22)
    pos = en_piso(ang, PISO_R - 95)
    giro = 90 - ang
    if r >= W_WENT:
        giro -= 1.2 * (ang - ang0)          # rueda mientras lo empujan
    sx = sy = 1.0
    k = tramo(r, 2.95, 3.45)                # rebote del aterrizaje
    if 0 < k < 1:
        s = 1 - 0.18 * math.exp(-5 * k) * math.cos(3 * math.pi * k)
        sx, sy = 2 - s, s
    return pos, giro, "encogido", 190, sx, sy, 1.0


@lru_cache(None)
def camara_inicio():
    """Cámara que pone la ventana justo encima de la tolva del 3D, un poco lejos."""
    hx, hy = ancla("hopper", T0)
    z = 0.7
    return PIN[0] - (hx - W / 2) / z, PIN[1] - (hy - H / 2) / z, z


def camara(r):
    """(cx, cy, zoom): deslizamientos largos y suaves, como la cámara del 3D."""
    llaves = [
        (0.0, camara_inicio()), (0.9, camara_inicio()),
        (2.9, (PIN[0] + 40, PIN[1] - 20, 1.0)),               # se acomoda en la ventana
        (S1B, (PIN[0] - 20, PIN[1] - 30, 1.06)),              # acompaña el barrido
        (S2A, (PIN[0] + 90, PIN[1] - 45, 1.01)),              # deja lugar al 2×
        (W_VUELA, (PIN[0] + 160, PIN[1] - 55, 1.03)),
        (W_CAE + 0.4, (PIN[0] + 290, PIN[1] + 15, 0.88)),     # se aleja: cae de pie
        (DUR - SALIDA, (PIN[0] + 310, PIN[1] + 10, 0.91)),
        (DUR, (PIV[0] + 60, PIV[1] + 40, 1.45)),              # se acerca a la pala
    ]
    for (ta, a), (tb, b) in zip(llaves, llaves[1:]):
        if r <= tb:
            k = entra_sale(tramo(r, ta, tb))
            return lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)
    return llaves[-1][1]


# ---------------------------------------------------------------- piezas
def rotulo(r):
    """'COMING UP / LATER IN THIS VIDEO' fijo en la esquina, sobre todo."""
    f = Cuadro((W / 2, H / 2, 1.0))
    sale = DUR - SALIDA - 0.1
    f.texto_mascara((110, 100), "COMING UP", "Roboto.ttf", 26, "Bold", CIAN, r, 0.45, dur=0.8, escalon=0.08,
                    salida=sale)
    ancho = f.texto_mascara((106, 150), "LATER IN THIS VIDEO", "Merriweather.ttf", 46, "Black", BLANCO, r, 0.6,
                            dur=0.8, escalon=0.12, salida=sale)
    k = sale_expo(tramo(r, 1.2, 2.2))
    al = 1 - entra_sale(tramo(r, sale, sale + 0.5))
    if k > 0 and al > 0 and ancho:
        f.linea([(110, 192), (110 + ancho * k, 192)], NARANJA, 5, alfa=al)
    return f.final()


def ventana(c, acento, r):
    """La ventana a la tolva nace donde estaba la tolva del 3D; adentro, la escena."""
    k = entra_sale(tramo(r, 0.9, 2.1))
    if k <= 0:
        return
    rad = lerp(30, VENT_R, k)
    adentro = c.capa()
    adentro.circulo(PIN, rad, FONDO_2)
    adentro.rejilla(paso=40, mayor=4, paralaje=0.85, color=(30, 48, 74), color2=(40, 62, 94))
    tolva(adentro, r)
    pala(adentro, r)
    p = personaje(r)
    if p:
        pos, giro, nom, alto, sx, sy, alfa = p
        adentro.dibujo(dibujo(nom), pos, alto, giro, sx, sy, alfa, ancla_y=0.5)
    c.texto_mascara((PIN[0] - 40, PIN[1] + 265), "HOPPER", "Roboto.ttf", 30, "Bold", CIAN, r, 2.3, dur=0.8,
                    ancla="m", salida=W_VUELA - 0.2)
    m = Image.new("L", c.img.size, 0)
    X, Y = c.P(PIN)
    R = c.S(rad)
    ImageDraw.Draw(m).ellipse((X - R, Y - R, X + R, Y + R), fill=255)
    c.pegar(adentro, mascara=m)
    acento.circulo(PIN, rad, None, borde=CIAN, ancho=6)
    for i in range(36):  # marcas de instrumento, giran despacio
        a = math.radians(i * 10 + r * 4)
        l = 22 if i % 3 == 0 else 10
        p1 = (PIN[0] + (rad + 10) * math.cos(a), PIN[1] + (rad + 10) * math.sin(a))
        p2 = (PIN[0] + (rad + 10 + l * k) * math.cos(a), PIN[1] + (rad + 10 + l * k) * math.sin(a))
        c.linea([p1, p2], CIAN if i % 3 else NARANJA, 3, alfa=k)


def tolva(c, r):
    """Corte de la tolva en líneas que se dibujan solas, una tras otra."""
    k = [sale_expo(tramo(r, 1.4 + i * 0.25, 2.4 + i * 0.25)) for i in range(4)]
    piso = [en_piso(a) for a in range(12, 181, 3)]
    c.linea(piso[::-1], CIAN, 5, k[0])
    if k[0] > 0.6:
        for a in range(18, 178, 9):
            c.linea([en_piso(a, PISO_R + 6), en_piso(a - 5, PISO_R + 30)], (70, 110, 150), 2,
                    alfa=tramo(k[0], 0.6, 1))
    c.linea([en_piso(12), (en_piso(12)[0], PIV[1] - 270)], CIAN, 5, k[1])
    c.linea([(PIV[0] - 520, PIV[1] - 270), (en_piso(12)[0], PIV[1] - 270)], CIAN, 4, k[2])
    c.linea([en_piso(180), (PIV[0] - 560, en_piso(180)[1])], CIAN, 5, k[3])


def pala(c, r):
    if r < 1.9:
        return
    k = sale_expo(tramo(r, 1.9, 2.9))
    a = angulo_pala(r)
    for ini, fin in ((S1A, S1B), (S2A, S2B)):  # estela del barrido
        if ini < r < fin + 0.4:
            for j in range(1, 9):
                aj = a - j * 5
                if aj < REPOSO:
                    break
                p = [PIV, en_piso(aj, PALA_L), en_piso(aj - 5, PALA_L)]
                c.poligono(p, NARANJA, alfa=0.16 * (1 - j / 9) * (1 - tramo(r, fin, fin + 0.4)))
    punta = en_piso(a, PALA_L * k)
    d = (punta[0] - PIV[0], punta[1] - PIV[1])
    n = math.hypot(*d) or 1
    nx, ny = -d[1] / n * 22, d[0] / n * 22
    cuerpo = [(PIV[0] + nx, PIV[1] + ny), (punta[0] + nx, punta[1] + ny), (punta[0] - nx, punta[1] - ny),
              (PIV[0] - nx, PIV[1] - ny)]
    c.poligono(cuerpo, mezcla(FONDO_2, CIAN, 0.35), borde=BLANCO, ancho=3)
    fijo = (PIV[0] + 260, PIV[1] - 230)  # pistón hidráulico
    media = en_piso(a, PALA_L * 0.55 * k)
    c.linea([fijo, lerp2(fijo, media, 0.55)], GRIS, 12)
    c.linea([lerp2(fijo, media, 0.5), media], BLANCO, 6)
    c.circulo(PIV, 16, NARANJA, borde=BLANCO, ancho=3)


def ciclos(c, acento, r):
    """El 2× en la palabra 'Twice': entra sin brinco y respira durante la pausa."""
    kb = tramo(r, W_TWICE - 0.1, W_TWICE + 0.7)
    if kb <= 0:
        return
    s = lerp(1.35, 1.0, sale_atras(kb, 1.2)) * (1 + 0.04 * tramo(r, W_TWICE + 0.7, W_VUELA))
    x, y = PIN[0] + 690, PIN[1] - 230
    k = entra_sale(tramo(r, W_VUELA, W_VUELA + 0.8))    # sube para dejar lugar
    x, y = lerp(x, PIN[0] + 640, k), lerp(y, PIN[1] - 330, k)
    acento.texto((x, y), "2×", "Merriweather.ttf", 230 * s, "Black", NARANJA, "mm", alfa=min(1, kb * 2))
    kr = tramo(r, W_TWICE, W_TWICE + 0.9)
    if kr < 1:
        acento.circulo((x, y), 110 + 200 * sale_expo(kr), None, borde=NARANJA, ancho=4, alfa=0.8 * (1 - kr))
    c.texto_mascara((x, y + 150), "COMPACTION", "Roboto.ttf", 40, "Bold", BLANCO, r, W_TWICE + 0.3, dur=0.7,
                    ancla="m")
    c.texto_mascara((x, y + 200), "CYCLES", "Roboto.ttf", 40, "Bold", BLANCO, r, W_TWICE + 0.45, dur=0.7, ancla="m")


def vivio(c, acento, r):
    """'And lived': sale de la ventana en arco, cae de pie, latido."""
    if r < W_VUELA:
        return
    piso_y = PIN[1] + 380
    dest = (PIN[0] + 760, piso_y)
    sale = en_piso(FIN_BARRIDO - 22, PISO_R - 95)
    k = tramo(r, W_VUELA, W_CAE)
    if k < 1:
        x = lerp(sale[0], dest[0], entra_sale(k))
        y = lerp(sale[1], dest[1] - 140, k) - 420 * 4 * k * (1 - k)
        c.dibujo(dibujo("encogido"), (x, y), 190, -360 * entra_sale(k), 1, 1, ancla_y=0.5)
        return
    ka = tramo(r, W_CAE, W_CAE + 0.5)
    s = 1 - 0.22 * math.exp(-5 * ka) * math.cos(3 * math.pi * ka) if ka < 1 else 1
    c.dibujo(dibujo("parado"), dest, 330, 0, 2 - s, s)
    kl = tramo(r, W_CAE, W_CAE + 1.4)
    x0, x1 = PIN[0] + VENT_R + 40, PIN[0] + 1150
    pts = []
    for i in range(121):
        x = lerp(x0, x1, i / 120)
        u = (x - (dest[0] - 40)) / 40
        y = piso_y + 60
        if -1 < u < 2:
            y -= [0, -18, 70, -40, 0][min(4, int((u + 1) / 0.75))] * math.sin(math.pi * ((u + 1) / 0.75 % 1))
        pts.append((x, y))
    cabeza = acento.linea(pts, NARANJA, 5, sale_expo(kl))
    if cabeza and kl < 1:
        acento.circulo(cabeza, 10, BLANCO)
    c.texto_mascara((dest[0] + 210, piso_y - 150), "AND", "Merriweather.ttf", 64, "Black", BLANCO, r, W_LIVED,
                    dur=0.7)
    c.texto_mascara((dest[0] + 210, piso_y - 70), "LIVED.", "Merriweather.ttf", 84, "Black", NARANJA, r,
                    W_LIVED + 0.25, dur=0.8)


def cuadro(t):
    r = t - T0
    c = Cuadro(camara(r), FONDO)
    c.rejilla()
    acento = c.capa()
    ventana(c, acento, r)
    ciclos(c, acento, r)
    vivio(c, acento, r)
    img = c.final(brillo=acento)
    img.putalpha(255)
    img = Image.alpha_composite(img, vineta())
    # entrada: el 3D se acerca a la tolva, pierde color, se vuelve líneas y se desvanece
    if r < 2.1:
        img = Image.alpha_composite(img, capa_3d(
            "fin_A", ancla("hopper", T0), 1 + 0.12 * entra_sale(tramo(r, 0, 2.1)),
            kd=entra_sale(tramo(r, 0.15, 1.0)), kp=1 - entra_sale(tramo(r, 0.8, 1.6)),
            ke=tramo(r, 0.35, 1.0) * (1 - entra_sale(tramo(r, 1.4, 2.1)))))
    # salida: al revés, sobre el primer cuadro del 3D que sigue
    u = r - (DUR - SALIDA)
    if u > 0:
        img = Image.alpha_composite(img, capa_3d(
            "ini_B", ancla("packer", T_PACKER), 1.12 - 0.12 * entra_sale(tramo(u, 0, SALIDA)),
            kd=1 - entra_sale(tramo(u, 0.75, SALIDA - 0.05)), kp=entra_sale(tramo(u, 0.25, 1.0)),
            ke=tramo(u, 0.0, 0.5) * (1 - entra_sale(tramo(u, 1.0, SALIDA)))))
    return Image.alpha_composite(img, rotulo(r))


@lru_cache(None)
def vineta():
    m = Image.radial_gradient("L").resize((W, H))
    m = m.point(lambda v: int(max(0, v - 128) * 0.9))
    v = Image.new("RGBA", (W, H), (4, 8, 16, 0))
    v.putalpha(m)
    return v


def _rgba(t):
    return cuadro(t).tobytes()


def main():
    salida = sys.argv[2]
    if len(sys.argv) > 3:
        for s in sys.argv[3:]:
            cuadro(float(s)).save(str(Path(salida).with_suffix("")) + f"_{float(s):.2f}.png")
        return
    ts = [T0 + i / FPS for i in range(int(round(DUR * FPS)))]
    ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", salida], stdin=subprocess.PIPE)
    with Pool() as pool:
        for b in pool.imap(_rgba, ts, chunksize=4):
            ff.stdin.write(b)
    ff.stdin.close()
    ff.wait()
    print("listo", salida, len(ts), "cuadros")


if __name__ == "__main__":
    main()
