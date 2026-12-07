"""Base común de los insertos 2D del video 01 v2 (estilo plano técnico, motor motion2d).

Todos los insertos se sienten iguales porque comparten:
  - entrada y salida que TRANSFORMAN el 3D (el cuadro de antes se acerca, pierde color, sus bordes se
    vuelven líneas cian y se desvanece; al salir, lo mismo al revés con el cuadro de después);
  - un rótulo chico en la esquina (sección o contexto), por máscara;
  - viñeta, rejilla, cámara 2D lenta, entradas de 0.7-1.0 s (el ritmo del 3D).
Un inserto hereda de Inserto y define camara(r) y dibujar(c, acento, r) (r = segundos desde su inicio).

Cuadros de la transición: CARPETA/graficos_v2/insertos/NOMBRE_antes.png y NOMBRE_despues.png
(los saca montar_v2.py de las tomas vecinas; si faltan, entra desde negro azulado).
Uso de cada inserto: python inserto_X.py CARPETA_VIDEO [SALIDA.mov] [segundos sueltos para PNG de prueba]
"""
import json
import re
import subprocess
import sys
import wave
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
import edl_v2  # noqa: E402
from motion2d import CIAN, FONDO, H, NARANJA, W, Cuadro, entra_sale, rgba, sale_expo, tramo  # noqa: E402

FPS = 30


# ---------------------------------------------------------------- tiempos de palabra (aproximados)
@lru_cache(None)
def _energia(base):
    with wave.open(str(Path(base) / "audio_v2" / "narracion_en.wav")) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    n = sr // 100
    return np.sqrt(np.convolve(x * x, np.ones(n) / n, "same")[::n])  # 1 valor cada 10 ms


def palabras(base, linea):
    """[(palabra, segundo)] de una línea: reparte las letras sobre el tiempo con voz (sin silencios)."""
    e = _energia(str(base))
    i0, i1 = int(linea["t"] * 100), int(linea["fin"] * 100) + 30
    voz = [i for i in range(i0, min(i1, len(e))) if e[i] > 120]
    ws = linea["texto"].split()
    pesos = np.cumsum([0] + [len(re.sub(r"\W", "", w)) + 1 for w in ws])
    return [(w, voz[min(len(voz) - 1, int(pesos[k] / pesos[-1] * len(voz)))] / 100) for k, w in enumerate(ws)]


# ---------------------------------------------------------------- 3D de antes / después
@lru_cache(None)
def foto(ruta):
    ruta = Path(ruta)
    if ruta.exists():
        im = Image.open(ruta).convert("RGB").resize((W, H), Image.LANCZOS)
    else:
        im = Image.new("RGB", (W, H), (12, 18, 30))
    gris = ImageOps.grayscale(im)
    oscuro = ImageOps.colorize(gris, rgba(FONDO)[:3], (95, 135, 175)).convert("RGBA")
    b = gris.filter(ImageFilter.GaussianBlur(2.2)).filter(ImageFilter.FIND_EDGES)
    b = b.point(lambda v: 0 if v < 6 else min(255, (v - 6) * 22))
    bordes = Image.new("RGBA", (W, H), rgba(CIAN))
    bordes.putalpha(b)
    return im.convert("RGBA"), oscuro, bordes


def capa_3d(ruta, centro, z, kd, kp, ke):
    """El 3D acercado `z` hacia `centro`; kd = cuánto pierde color, kp = opacidad, ke = bordes cian."""
    im, oscuro, bordes = foto(str(ruta))
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if kp > 0:
        out = Image.blend(im, oscuro, kd)
        out.putalpha(int(255 * kp))
    if ke > 0:
        b = bordes.copy()
        b.putalpha(b.getchannel("A").point(lambda v: int(v * ke)))
        out = Image.alpha_composite(out, b)
    if abs(z - 1) > 1e-4:
        x, y = centro
        out = out.transform((W, H), Image.AFFINE, (1 / z, 0, x - x / z, 0, 1 / z, y - y / z), Image.BICUBIC)
    return out


@lru_cache(None)
def vineta():
    m = Image.radial_gradient("L").resize((W, H)).point(lambda v: int(max(0, v - 128) * 0.9))
    v = Image.new("RGBA", (W, H), (4, 8, 16, 0))
    v.putalpha(m)
    return v


# ---------------------------------------------------------------- inserto
class Inserto:
    nombre = ""
    ENTRADA = 1.9          # s que tarda el 3D en volverse plano
    SALIDA = 1.5           # s que tarda el plano en volverse 3D
    centro_entrada = (W / 2, H / 2)   # hacia dónde se acerca el 3D de antes
    centro_salida = (W / 2, H / 2)    # desde dónde se abre el 3D de después
    rotulo = None          # (arriba, abajo): rótulo chico de la esquina

    def __init__(self, base):
        self.base = Path(base)
        d = next(x for x in edl_v2.tramos(self.base) if x.get("nombre") == self.nombre)
        self.T0, self.T1 = d["t0"], d["t1"]
        self.DUR = self.T1 - self.T0
        lineas = json.loads((self.base / "audio_v2" / "tiempos_en.json").read_text(encoding="utf-8"))["lineas"]
        self.lineas = [x for x in lineas if self.T0 <= x["t"] < self.T1]
        self.carpeta = self.base / "graficos_v2" / "insertos"
        self.preparar()

    # --- para los insertos
    def preparar(self):
        pass

    def palabra(self, texto, n=0):
        """Segundo (relativo al inserto) en que se dice la palabra `texto` (la n-ésima vez)."""
        vistas = 0
        for ln in self.lineas:
            for w, t in palabras(str(self.base), ln):
                if re.sub(r"\W", "", w).lower() == texto.lower():
                    if vistas == n:
                        return t - self.T0
                    vistas += 1
        raise KeyError(texto)

    def camara(self, r):
        return (W / 2, H / 2, 1.0)

    def dibujar(self, c, acento, r):
        pass

    def encima(self, f, r):
        """Dibujo fijo en pantalla (Cuadro sin cámara), por encima de todo."""
        if self.rotulo:
            sale = self.DUR - self.SALIDA - 0.1
            arriba, abajo = self.rotulo
            f.texto_mascara((110, 100), arriba, "Roboto.ttf", 26, "Bold", CIAN, r, 0.45, dur=0.8, escalon=0.08,
                            salida=sale)
            ancho = f.texto_mascara((106, 150), abajo, "Merriweather.ttf", 46, "Black", (235, 240, 245), r, 0.6,
                                    dur=0.8, escalon=0.12, salida=sale)
            k = sale_expo(tramo(r, 1.2, 2.2))
            al = 1 - entra_sale(tramo(r, sale, sale + 0.5))
            if k > 0 and al > 0 and ancho:
                f.linea([(110, 192), (110 + ancho * k, 192)], NARANJA, 5, alfa=al)

    # --- composición de cada cuadro
    def cuadro(self, t):
        r = t - self.T0
        c = Cuadro(self.camara(r), FONDO)
        c.rejilla()
        acento = c.capa()
        self.dibujar(c, acento, r)
        img = c.final(brillo=acento)
        img.putalpha(255)
        img = Image.alpha_composite(img, vineta())
        e = self.ENTRADA
        if r < e:
            img = Image.alpha_composite(img, capa_3d(
                self.carpeta / f"{self.nombre}_antes.png", self.centro_entrada,
                1 + 0.12 * entra_sale(tramo(r, 0, e)),
                kd=entra_sale(tramo(r, 0.08 * e, 0.53 * e)), kp=1 - entra_sale(tramo(r, 0.42 * e, 0.84 * e)),
                ke=tramo(r, 0.18 * e, 0.53 * e) * (1 - entra_sale(tramo(r, 0.74 * e, e)))))
        s = self.SALIDA
        u = r - (self.DUR - s)
        if u > 0:
            img = Image.alpha_composite(img, capa_3d(
                self.carpeta / f"{self.nombre}_despues.png", self.centro_salida,
                1.12 - 0.12 * entra_sale(tramo(u, 0, s)),
                kd=1 - entra_sale(tramo(u, 0.47 * s, s - 0.05)), kp=entra_sale(tramo(u, 0.16 * s, 0.62 * s)),
                ke=tramo(u, 0.0, 0.31 * s) * (1 - entra_sale(tramo(u, 0.62 * s, s)))))
        f = Cuadro((W / 2, H / 2, 1.0))
        self.encima(f, r)
        return Image.alpha_composite(img, f.final())

    def _bytes(self, t):
        return self.cuadro(t).tobytes()

    def correr(self, argv):
        salida = Path(argv[0]) if argv and argv[0].endswith(".mov") else self.base / "graficos_v2" / f"inserto_{self.nombre}.mov"
        sueltos = [float(a) for a in argv if not a.endswith(".mov")]
        if sueltos:
            for s in sueltos:
                self.cuadro(self.T0 + s).save(str(salida.with_suffix("")) + f"_{s:.2f}.png")
            return
        ts = [self.T0 + i / FPS for i in range(int(round(self.DUR * FPS)))]
        ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt",
                               "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", str(salida)],
                              stdin=subprocess.PIPE)
        with Pool() as pool:
            for b in pool.imap(self._bytes, ts, chunksize=4):
                ff.stdin.write(b)
        ff.stdin.close()
        ff.wait()
        print("listo", salida, len(ts), "cuadros")


def correr(clase):
    """Para el final de cada inserto_X.py."""
    ins = clase(sys.argv[1])
    ins.correr(sys.argv[2:])


def llaves(ll, r):
    """Cámara por llaves [(seg, (x, y, zoom))], con entra_sale entre una y otra."""
    for (ta, a), (tb, b) in zip(ll, ll[1:]):
        if r <= tb:
            k = entra_sale(tramo(r, ta, tb))
            return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))
    return ll[-1][1]


def punto_en(pts, k):
    """Punto a la fracción k (0-1) del largo de una polilínea."""
    segs = [((p, q), ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5) for p, q in zip(pts, pts[1:])]
    total = sum(l for _, l in segs)
    d = max(0.0, min(1.0, k)) * total
    for (p, q), l in segs:
        if d <= l or l == 0:
            u = d / l if l else 0
            return (p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u)
        d -= l
    return pts[-1]
