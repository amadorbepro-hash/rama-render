"""Motor de animación 2D del canal (estilo plano técnico) para los insertos de la versión 2.

Reglas que sigue (acordadas 2026-12-07):
1. El texto entra desde una máscara: cada palabra sube desde una línea invisible, una tras otra.
2. Movimientos encadenados: un elemento termina y empuja o se convierte en el siguiente.
3. La cámara 2D sigue lo importante: se acerca, acompaña y se aleja.
4. Transformaciones entre escenas (un punto que crece y se vuelve la ventana de la siguiente).
5. Todo cae en la palabra exacta de la voz (tiempos medidos del audio).

Se dibuja con Pillow al doble de tamaño (bordes suaves) en coordenadas de "mundo" de 1920x1080;
la cámara (cx, cy, zoom) decide qué parte del mundo se ve.
"""
import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H, ESC = 1920, 1080, 2
FONDO = (16, 27, 44)
FONDO_2 = (22, 37, 60)        # dentro de ventanas
REJILLA = (26, 42, 66)
REJILLA_2 = (34, 54, 84)
CIAN = (140, 210, 240)
BLANCO = (235, 240, 245)
NARANJA = (255, 138, 36)
GRIS = (120, 140, 165)
TINTA = (8, 14, 24)

FUENTES = Path(__file__).resolve().parents[2] / "identidad" / "fuentes"


# ---------------------------------------------------------------- curvas de movimiento
def tramo(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a))) if b > a else float(t >= a)


def sale_expo(x):
    x = min(1.0, max(0.0, x))
    return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)


def entra_sale(x):
    x = min(1.0, max(0.0, x))
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def entra(x):
    x = min(1.0, max(0.0, x))
    return x ** 3


def sale_atras(x, s=1.9):
    """Llega pasándose un poco y regresa (overshoot)."""
    x = min(1.0, max(0.0, x))
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


def resorte(x, rebotes=2.5, freno=6.0):
    """De 0 a 1 con oscilación amortiguada (para escalas que 'saltan')."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    return 1 - math.exp(-freno * x) * math.cos(rebotes * 2 * math.pi * x)


def lerp(a, b, k):
    return a + (b - a) * k


def lerp2(p, q, k):
    return (lerp(p[0], q[0], k), lerp(p[1], q[1], k))


def mezcla(c1, c2, k):
    k = min(1.0, max(0.0, k))
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def rgba(c, k=1.0):
    return (*c[:3], int(255 * min(1.0, max(0.0, k))))


@lru_cache(None)
def fuente(nombre, tam, peso):
    f = ImageFont.truetype(str(FUENTES / nombre), max(4, int(tam)))
    f.set_variation_by_name(peso)
    return f


# ---------------------------------------------------------------- cuadro con cámara
class Cuadro:
    def __init__(self, cam, fondo=None):
        self.cx, self.cy, self.z = cam
        self.img = Image.new("RGBA", (W * ESC, H * ESC), rgba(fondo) if fondo else (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img, "RGBA")  # "RGBA": lo semitransparente se mezcla

    # mundo -> pixeles del lienzo grande
    def P(self, p):
        return ((p[0] - self.cx) * self.z + W / 2) * ESC, ((p[1] - self.cy) * self.z + H / 2) * ESC

    def S(self, v):
        return v * self.z * ESC

    def capa(self):
        return Cuadro((self.cx, self.cy, self.z))

    def pegar(self, otra, alfa=1.0, mascara=None):
        im = otra.img
        if alfa < 1 or mascara is not None:
            a = im.getchannel("A")
            if alfa < 1:
                a = a.point(lambda v: int(v * alfa))
            if mascara is not None:
                a = ImageChops.multiply(a, mascara)
            im = im.copy()
            im.putalpha(a)
        self.img.alpha_composite(im)

    # ------------------------------------------------------------ fondo
    def rejilla(self, paso=60, mayor=5, paralaje=0.55, color=REJILLA, color2=REJILLA_2):
        """Rejilla de plano que se mueve con la cámara (un poco menos: da profundidad)."""
        z = self.z * paralaje + (1 - paralaje)
        cx, cy = self.cx * paralaje, self.cy * paralaje
        x0 = cx - W / 2 / z
        y0 = cy - H / 2 / z
        i0 = math.floor(x0 / paso)
        i1 = math.ceil((cx + W / 2 / z) / paso)
        for i in range(i0, i1 + 1):
            X = ((i * paso - cx) * z + W / 2) * ESC
            self.d.line(((X, 0), (X, H * ESC)), fill=color2 if i % mayor == 0 else color,
                        width=3 if i % mayor == 0 else 2)
        j0 = math.floor(y0 / paso)
        j1 = math.ceil((cy + H / 2 / z) / paso)
        for j in range(j0, j1 + 1):
            Y = ((j * paso - cy) * z + H / 2) * ESC
            self.d.line(((0, Y), (W * ESC, Y)), fill=color2 if j % mayor == 0 else color,
                        width=3 if j % mayor == 0 else 2)

    # ------------------------------------------------------------ trazos
    def linea(self, pts, color, ancho, k=1.0, alfa=1.0):
        """Polilínea que se dibuja sola; k = qué fracción del recorrido ya se ve."""
        if k <= 0 or len(pts) < 2:
            return
        largos = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
        falta = sum(largos) * min(1.0, k)
        vis = [pts[0]]
        for (a, b), lg in zip(zip(pts, pts[1:]), largos):
            if falta <= 0:
                break
            f = min(1.0, falta / lg) if lg else 1
            vis.append(lerp2(a, b, f))
            falta -= lg
        w = max(1, int(self.S(ancho)))
        c = rgba(color, alfa)
        q = [self.P(p) for p in vis]
        self.d.line(q, fill=c, width=w, joint="curve")
        r = w / 2
        for x, y in (q[0], q[-1]):
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=c)
        return vis[-1]

    def circulo(self, c, r, relleno=None, borde=None, ancho=2, alfa=1.0):
        x, y = self.P(c)
        R = self.S(r)
        if R < 0.5:
            return
        self.d.ellipse((x - R, y - R, x + R, y + R), fill=rgba(relleno, alfa) if relleno else None,
                       outline=rgba(borde, alfa) if borde else None, width=max(1, int(self.S(ancho))))

    def arco(self, c, r, a0, a1, color, ancho, alfa=1.0, pasos=None):
        """Arco en grados (pantalla: 0 = derecha, 90 = abajo)."""
        n = pasos or max(8, int(abs(a1 - a0) / 3))
        pts = [(c[0] + r * math.cos(math.radians(lerp(a0, a1, i / n))),
                c[1] + r * math.sin(math.radians(lerp(a0, a1, i / n)))) for i in range(n + 1)]
        self.linea(pts, color, ancho, 1.0, alfa)
        return pts

    def poligono(self, pts, relleno=None, borde=None, ancho=2, alfa=1.0):
        q = [self.P(p) for p in pts]
        self.d.polygon(q, fill=rgba(relleno, alfa) if relleno else None)
        if borde:
            self.d.line(q + [q[0]], fill=rgba(borde, alfa), width=max(1, int(self.S(ancho))), joint="curve")

    # ------------------------------------------------------------ texto
    def texto(self, xy, s, nombre, tam, peso, color, ancla="ls", alfa=1.0):
        self.d.text(self.P(xy), s, font=fuente(nombre, self.S(tam), peso), fill=rgba(color, alfa), anchor=ancla)

    def texto_mascara(self, xy, s, nombre, tam, peso, color, t, t0, dur=0.45, escalon=0.07, salida=None,
                      ancla="l", espacio=0.28):
        """Cada palabra sube desde detrás de una línea invisible (máscara), una tras otra.
        xy = punto de la línea base (izquierda, centro o derecha según `ancla`).
        salida = segundo en que las palabras se van hacia arriba por la misma máscara."""
        f = fuente(nombre, self.S(tam), peso)
        asc, desc = f.getmetrics()
        alto = asc + desc
        palabras = s.split(" ")
        hueco = f.getlength(" ") + self.S(tam) * (espacio - 0.25)
        anchos = [f.getlength(p) for p in palabras]
        total = sum(anchos) + hueco * (len(palabras) - 1)
        X, Y = self.P(xy)
        X -= {"l": 0, "m": total / 2, "r": total}[ancla]
        for i, (p, aw) in enumerate(zip(palabras, anchos)):
            k = sale_expo(tramo(t, t0 + i * escalon, t0 + i * escalon + dur))
            if k <= 0:
                X += aw + hueco
                continue
            dy = (1 - k) * alto * 1.05
            if salida is not None:
                ks = entra_sale(tramo(t, salida + i * escalon * 0.6, salida + i * escalon * 0.6 + 0.32))
                dy -= ks * alto * 1.1
            if abs(dy) < alto * 1.05:
                caja = Image.new("RGBA", (int(aw) + 8, int(alto) + 4), (0, 0, 0, 0))
                ImageDraw.Draw(caja).text((2, dy), p, font=f, fill=rgba(color))
                self.img.alpha_composite(caja, (int(X), int(Y - asc)))
            X += aw + hueco
        return total / ESC / self.z  # ancho en unidades de mundo

    # ------------------------------------------------------------ dibujos (personaje)
    def dibujo(self, sprite, pie, alto, giro=0.0, sx=1.0, sy=1.0, alfa=1.0, ancla_y=1.0):
        """Pega un dibujo con el punto `pie` (abajo al centro si ancla_y=1, centro si 0.5).
        giro en grados (antihorario); sx, sy = estirar/aplastar."""
        h = self.S(alto) * sy
        if h < 2 or alfa <= 0:
            return
        w = h * sprite.width / sprite.height * sx / sy
        im = sprite.resize((max(1, int(w)), max(1, int(h))), Image.LANCZOS)
        # punto de apoyo dentro del dibujo, relativo a su centro
        ax, ay = 0.0, (ancla_y - 0.5) * im.height
        if giro:
            im = im.rotate(giro, resample=Image.BICUBIC, expand=True)
            a = math.radians(giro)
            ax, ay = ax * math.cos(a) + ay * math.sin(a), -ax * math.sin(a) + ay * math.cos(a)
        if alfa < 1:
            im.putalpha(im.getchannel("A").point(lambda v: int(v * alfa)))
        X, Y = self.P(pie)
        self.img.alpha_composite(im, (int(X - im.width / 2 - ax), int(Y - im.height / 2 - ay)))

    # ------------------------------------------------------------ salida
    def final(self, brillo=None):
        """Reduce a 1920x1080. `brillo`: capa cuyo contenido además se difumina como resplandor."""
        im = self.img
        if brillo is not None:
            g = brillo.img.resize((W // 2, H // 2), Image.BILINEAR).filter(ImageFilter.GaussianBlur(10))
            g = g.resize(im.size, Image.BILINEAR)
            im = Image.alpha_composite(im, g)
            im.alpha_composite(brillo.img)
        return im.resize((W, H), Image.LANCZOS)


# ---------------------------------------------------------------- personaje en 2D
def preparar_dibujo(plano, luz, salida):
    """Del render plano + render de luz del modelo 3D saca el dibujo final del canal:
    colores lisos, una sombra (cel shading) y contorno oscuro con filo cian (plano técnico)."""
    a = Image.open(plano).convert("RGBA")
    l = Image.open(luz).convert("L")
    caja = a.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    pad = 40
    caja = (max(0, caja[0] - pad), max(0, caja[1] - pad), min(a.width, caja[2] + pad), min(a.height, caja[3] + pad))
    a, l = a.crop(caja), l.crop(caja)
    # sombra: donde la luz de estudio es baja, el color se oscurece hacia azul
    sombra = l.point(lambda v: 255 if v < 150 else 0).filter(ImageFilter.GaussianBlur(1.2))
    oscuro = Image.blend(a.convert("RGB"), Image.new("RGB", a.size, (40, 50, 90)), 0.30)
    rgb = Image.composite(oscuro, a.convert("RGB"), sombra)
    # luz de borde: un filo claro arriba a la izquierda
    alfa = a.getchannel("A")
    corrida = ImageChops.offset(alfa, 5, 5)
    filo = ImageChops.subtract(alfa, corrida).point(lambda v: 110 if v > 100 else 0)
    rgb = Image.composite(Image.new("RGB", a.size, (255, 255, 255)), rgb, filo)
    cuerpo = rgb.convert("RGBA")
    cuerpo.putalpha(alfa)
    # contornos: tinta oscura y, por fuera, un filo cian fino
    tinta = alfa.filter(ImageFilter.MaxFilter(11))
    cian = tinta.filter(ImageFilter.MaxFilter(7))
    out = Image.new("RGBA", a.size, (0, 0, 0, 0))
    capa_c = Image.new("RGBA", a.size, rgba(CIAN))
    capa_c.putalpha(cian)
    capa_t = Image.new("RGBA", a.size, rgba(TINTA))
    capa_t.putalpha(tinta)
    out.alpha_composite(capa_c)
    out.alpha_composite(capa_t)
    out.alpha_composite(cuerpo)
    out.save(salida)
    return out
