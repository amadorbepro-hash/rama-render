"""Miniaturas a partir de las fotos de render/escenas/render_miniaturas.py: fondo diseñado + letras.

Tres plantillas para "Probar y comparar" de YouTube (decidido 2026-12-07: en los primeros 10 videos
una va con la plantilla A y las otras dos con plantillas distintas):

  A  ficha técnica (tipo The Efficient Engineer): fondo oscuro con manchas de color, rótulo chico amarillo
     de la serie, tema enorme en blanco, el objeto en rayos X, una flecha al personaje.
  B  corte gigante: degradado de color, el objeto grande en rayos X; la frase en escalera en lo oscuro,
     último renglón en naranja, y un círculo naranja al personaje.
  C  la máquina en su lugar: foto de la calle con el camión y el personaje; frase en escalera o en un
     renglón, el número en amarillo.

Reglas del usuario (2026-12-07):
  - Letra: la de A (Roboto Black blanca con sombra + rótulo chico amarillo). Nada de barras ni letras "baratas".
  - Las letras van SOLO en el espacio vacío (cielo, fondo liso, zona oscura) y lo llenan lo más grande
    posible; nunca tapan la máquina ni al personaje, ni una orilla.
  - La miniatura muestra la máquina; una cara sola no sirve.

Cómo se acomoda todo (sin coordenadas a mano):
  1. Cada foto trae su máscara exacta (NOMBRE_mascara.png: camión, pala, bolsas, personaje) y NOMBRE.json
     (dónde caen el foco y, si hay, el personaje). Sin máscara, se adivina por bordes (horizonte()).
  2. Se prueban a la vez varias escalas y posiciones de la foto y, para cada una, el lugar, tamaño y
     acomodo de las letras. Gana la combinación con la letra más grande que cabe en el vacío, sin perder
     el sujeto (que quede entero y con buen tamaño).
  3. La esquina de abajo a la derecha (duración del video en YouTube) está prohibida.
  4. La flecha (A) y el círculo (B) apuntan al foco del video (la cabeza del personaje, las cuchillas
     de una licuadora...); con personaje, el círculo lo rodea entero.
  5. Si la letra más grande que cabe queda chica, avisa: hace falta otro ángulo de cámara.

Uso: python miniaturas.py FOTOS_DIR SALIDA_DIR VIDEO.json
     VIDEO.json = {"serie": "HOW LONG WOULD YOU LAST", "tema": ["INSIDE A", "GARBAGE TRUCK?"],
                   "etiqueta_b": "INSIDE A GARBAGE TRUCK", "frase_b": ["NO", "WAY", "OUT?"],
                   "etiqueta_c": "HOW LONG WOULD YOU LAST", "frase_c": ["15", "SECONDS?"],
                   "A": {"foto": "A1.png"}, "B": {"foto": "B1.png"}, "C": {"foto": "C5.png"}}
     Opcional en cada plantilla: "escala" y "desplazo" [x, y] fijan la foto (no se busca).

Las miniaturas del video 01 (videos/01_camion_basura/miniaturas_v3) se hicieron con la versión anterior
de este script (commit 6e9e2c4, coordenadas a mano) y se quedan así.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ANCHO, ALTO = 1280, 720
NARANJA = (255, 138, 36)
AMARILLO = (255, 204, 51)
BLANCO = (255, 255, 255)
TINTA = (8, 10, 18)
FUENTES = Path(__file__).resolve().parents[2] / "identidad" / "fuentes"

MARGEN = 36                       # nada pegado a la orilla
HOLGURA = 22                      # aire entre letras y sujeto
RELOJ = (1090, 630, ANCHO, ALTO)  # YouTube pone la duración aquí
LETRA_MINIMA = 100                # debajo de esto la foto no tiene espacio: avisar
PESO_LADO = 45                    # px de letra que vale estar del lado preferido
ESCALA_BUSQUEDA = 4               # la búsqueda se hace a 1/4 (320x180) y luego se afina


# ---------------------------------------------------------------- letra
def fuente(tam, peso="Black", nombre="Roboto.ttf"):
    f = ImageFont.truetype(str(FUENTES / nombre), tam)
    f.set_variation_by_name(peso)
    return f


def texto(d, xy, cadena, tam, color, peso="Black", sombra=True, anchor="ls"):
    f = fuente(tam, peso)
    if sombra:
        d.text((xy[0] + 4, xy[1] + 6), cadena, font=f, fill=(0, 0, 0, 150), anchor=anchor)
    d.text(xy, cadena, font=f, fill=color, anchor=anchor)


class Bloque:
    """Rótulo chico amarillo + renglones grandes (en escalera si paso > 0). Mide y dibuja igual."""

    def __init__(self, etiqueta, renglones, tam, paso, colores=None, primera_palabra=None):
        self.etiqueta, self.renglones, self.tam, self.paso = etiqueta, renglones, tam, paso
        self.colores, self.primera_palabra = colores or {}, primera_palabra
        self.tam_etiqueta = max(28, min(42, round(tam * 0.27)))

    def _renglones(self, x, y):
        """(x, y_base, cadena, tam, es_etiqueta) de cada renglón."""
        out = []
        if self.etiqueta:
            out.append((x, y, self.etiqueta, self.tam_etiqueta, True))
            y += round(self.tam_etiqueta * 0.45)
        for i, r in enumerate(self.renglones):
            y += int(self.tam * 0.9)
            out.append((x + i * self.paso, y, r, self.tam, False))
        return out

    def cajas(self, x=0, y=0):
        res = []
        for rx, ry, cad, tam, _ in self._renglones(x, y):
            b = fuente(tam).getbbox(cad, anchor="ls")
            res.append((rx + b[0], ry + b[1], rx + b[2] + 6, ry + b[3] + 8))  # + la sombra
        return res

    def dibujar(self, d, x, y):
        i = 0
        for rx, ry, cad, tam, es_etiqueta in self._renglones(x, y):
            if es_etiqueta:
                texto(d, (rx, ry), cad, tam, AMARILLO)
                continue
            if self.primera_palabra and " " in cad:
                uno, cad = cad.split(" ", 1)
                texto(d, (rx, ry), uno, tam, self.primera_palabra)
                rx += fuente(tam).getlength(uno + " ")
            texto(d, (rx, ry), cad, tam, self.colores.get(i, BLANCO))
            i += 1


# ---------------------------------------------------------------- fondos
def ruido(semilla, escalas=((6, 1.0), (14, 0.5), (40, 0.25))):
    """Ruido suave 0..1 (suma de ruido blanco agrandado a varias escalas)."""
    rng = np.random.default_rng(semilla)
    total = np.zeros((ALTO, ANCHO), np.float32)
    for celdas, peso in escalas:
        chico = rng.random((max(2, celdas * ALTO // ANCHO), celdas)).astype(np.float32)
        img = Image.fromarray((chico * 255).astype(np.uint8)).resize((ANCHO, ALTO), Image.BICUBIC)
        total += np.asarray(img, np.float32) / 255 * peso
    total -= total.min()
    return total / max(total.max(), 1e-6)


def fondo_manchas(semilla=7):
    """Azul marino con manchas rojizas y violetas y grano fino (como las de The Efficient Engineer)."""
    base = np.array([16, 22, 48], np.float32)
    rojo = np.array([150, 28, 60], np.float32)
    violeta = np.array([70, 30, 110], np.float32)
    a = ruido(semilla)[..., None]
    b = ruido(semilla + 1)[..., None]
    img = base + (rojo - base) * np.clip((a - 0.45) * 2.2, 0, 1) * 0.85
    img = img + (violeta - img) * np.clip((b - 0.5) * 2.0, 0, 1) * 0.6
    grano = np.random.default_rng(semilla + 2).normal(0, 7, (ALTO, ANCHO, 1)).astype(np.float32)
    img = np.clip(img + grano, 0, 255).astype(np.uint8)
    return Image.fromarray(img).filter(ImageFilter.GaussianBlur(0.6)).convert("RGBA")


def fondo_degradado(arriba=(0, 96, 120), abajo=(4, 12, 30), brillo=(0.7, 0.5)):
    y = np.linspace(0, 1, ALTO)[:, None, None]
    img = np.array(arriba, np.float32) * (1 - y) + np.array(abajo, np.float32) * y
    xx, yy = np.meshgrid(np.linspace(0, 1, ANCHO), np.linspace(0, 1, ALTO))
    d = np.sqrt(((xx - brillo[0]) * 1.6) ** 2 + (yy - brillo[1]) ** 2)
    img = img + (np.clip(1 - d * 1.6, 0, 1) ** 2 * 70)[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")


# ---------------------------------------------------------------- foto, máscara y datos
class Foto:
    def __init__(self, carpeta, nombre):
        ruta = Path(carpeta) / nombre
        self.img = Image.open(ruta).convert("RGBA")
        self.opaca = np.asarray(self.img.split()[-1]).min() > 250
        m = ruta.with_name(ruta.stem + "_mascara.png")
        if m.exists():
            self.mascara = Image.open(m).convert("RGBA").split()[-1].resize(self.img.size, Image.BILINEAR)
            self.mascara = self.mascara.point(lambda v: 255 if v > 100 else 0)
        else:  # fotos viejas sin máscara: se adivina por bordes
            print(f"aviso: {nombre} no trae máscara; se adivina el sujeto por bordes")
            lienzo = self.img.resize((ANCHO, ALTO))
            h = horizonte(lienzo)
            yy = np.arange(ALTO)[:, None]
            self.mascara = Image.fromarray(((yy >= h[None, :]) * 255).astype(np.uint8)).resize(self.img.size)
        j = ruta.with_suffix(".json")
        self.datos = json.loads(j.read_text(encoding="utf-8")) if j.exists() else None

    def colocar(self, k, dx, dy, ancho=ANCHO, alto=ALTO):
        """Foto y máscara puestas en un lienzo de ancho x alto (k = 1 llena el ancho)."""
        w, h = round(ancho * k), round(alto * k)
        x0, y0 = round((ancho - w) / 2 + dx * ancho / ANCHO), round((alto - h) / 2 + dy * alto / ALTO)
        capa = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
        capa.alpha_composite(self.img.resize((w, h), Image.LANCZOS if ancho == ANCHO else Image.BILINEAR), (x0, y0))
        masc = Image.new("L", (ancho, alto), 0)
        masc.paste(self.mascara.resize((w, h), Image.NEAREST), (x0, y0))
        punto = lambda u, v: (x0 + u * w, y0 + v * h)  # (0..1 en la foto) -> lienzo
        return capa, masc, punto, (x0, y0, x0 + w, y0 + h)


def horizonte(lienzo):
    """Respaldo sin máscara: primera fila de cada columna donde empieza algo (el cielo es liso)."""
    g = np.asarray(lienzo.convert("L").filter(ImageFilter.GaussianBlur(2)), np.float32)
    e = np.abs(np.diff(g, axis=1, prepend=g[:, :1])) + np.abs(np.diff(g, axis=0, prepend=g[:1]))
    m = Image.fromarray(((e > 4) * 255).astype(np.uint8))
    m = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(15)).filter(ImageFilter.MaxFilter(21))
    ocupado = np.asarray(m) > 0
    filas = np.where(ocupado.any(axis=0), ocupado.argmax(axis=0), lienzo.height)
    vecinas = np.lib.stride_tricks.sliding_window_view(np.pad(filas, 20, mode="edge"), 41)
    return vecinas.min(axis=1)


# ---------------------------------------------------------------- búsqueda del espacio vacío
def _integral(ocupado):
    return np.pad(ocupado.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))


def buscar_letras(ocupado, bloques, preferencia=(0.0, 0.0), paso_xy=4, s=1):
    """Primer bloque (de mayor a menor letra) que cabe sin tocar nada ocupado.
    ocupado: bool (alto, ancho) a escala 1/s; las cajas se miden a tamaño real y se dividen entre s.
    Devuelve (bloque, x, y) a tamaño real, o None."""
    H, W = ocupado.shape
    I = _integral(ocupado)
    for b in bloques:
        cajas = [tuple(v / s for v in c) for c in b.cajas()]
        x_min = -min(c[0] for c in cajas)
        x_max = W - max(c[2] for c in cajas)
        y_min = -min(c[1] for c in cajas)
        y_max = H - max(c[3] for c in cajas)
        if x_max <= x_min or y_max <= y_min:
            continue
        X, Y = np.meshgrid(np.arange(int(np.ceil(x_min)), int(x_max), paso_xy),
                           np.arange(int(np.ceil(y_min)), int(y_max), paso_xy))
        libre = np.ones(X.shape, bool)
        for c in cajas:
            a0, a1 = np.clip((X + c[0]).astype(int), 0, W), np.clip(np.ceil(X + c[2]).astype(int), 0, W)
            b0, b1 = np.clip((Y + c[1]).astype(int), 0, H), np.clip(np.ceil(Y + c[3]).astype(int), 0, H)
            libre &= (I[b1, a1] - I[b0, a1] - I[b1, a0] + I[b0, a0]) == 0
        if libre.any():
            # entre los lugares libres, el más cercano a la esquina preferida
            px, py = preferencia
            dist = (X / W - px) ** 2 + (Y / H - py) ** 2
            dist[~libre] = np.inf
            i = np.unravel_index(np.argmin(dist), dist.shape)
            return b, X[i] * s, Y[i] * s
    return None


def zona_ocupada(masc, s=1):
    """Máscara del sujeto engordada con la holgura, más la orilla y la esquina del reloj."""
    w, h = ANCHO // s, ALTO // s
    m = masc if masc.size == (w, h) else masc.resize((w, h), Image.NEAREST)
    tam_filtro = max(3, (2 * HOLGURA // s) | 1)
    m = m.filter(ImageFilter.MaxFilter(tam_filtro))
    ocupado = np.asarray(m) > 0
    borde = MARGEN // s
    ocupado[:borde], ocupado[-borde:], ocupado[:, :borde], ocupado[:, -borde:] = True, True, True, True
    rx0, ry0, rx1, ry1 = (v // s for v in RELOJ)
    ocupado[ry0:ry1, rx0:rx1] = True
    return ocupado


def acomodar(foto, hacer_bloques, cfg, area_minima, escalas, preferencia):
    """Busca a la vez dónde va la foto y dónde van las letras. Gana la letra más grande;
    a igual letra, el sujeto más grande."""
    s = ESCALA_BUSQUEDA
    total = np.asarray(foto.mascara).astype(bool).sum() or 1
    if "escala" in cfg:
        candidatos = [(cfg["escala"], *cfg.get("desplazo", (0, 0)))]
    else:
        candidatos = [(k, dx, dy) for k in escalas for dx in range(-360, 361, 60) for dy in range(-180, 181, 45)]
    bloques = hacer_bloques()
    mejor = None
    for k, dx, dy in candidatos:
        capa, masc, punto, caja = foto.colocar(k, dx, dy, ANCHO // s, ALTO // s)
        if foto.opaca and (caja[0] > 0 or caja[1] > 0 or caja[2] < ANCHO // s or caja[3] < ALTO // s):
            continue  # una foto con fondo no puede dejar huecos
        w, h = (ANCHO // s) * k, (ALTO // s) * k
        esperado = total * (w * h) / (foto.img.width * foto.img.height)  # píxeles del sujeto si cupiera entero
        dentro = np.asarray(masc).astype(bool).sum() / max(esperado, 1)
        if dentro < 0.97:
            continue  # el sujeto se sale del cuadro
        area = np.asarray(masc).astype(bool).mean()
        if area < area_minima:
            continue
        if foco_de(foto):
            cx, cy = punto(*foco_de(foto))
            if not (MARGEN / s <= cx <= (ANCHO - MARGEN) / s and MARGEN / s <= cy <= (ALTO - MARGEN) / s):
                continue
            if RELOJ[0] / s <= cx and RELOJ[1] / s <= cy:
                continue
        # sólo vale la pena probar bloques más grandes que el mejor hasta ahora
        pendientes = [b for b in bloques if mejor is None or b.tam >= mejor["clave"][0]]
        hallado = buscar_letras(zona_ocupada(masc, s), pendientes, preferencia, paso_xy=2, s=s)
        if not hallado:
            continue
        b, x, y = hallado
        # la letra más grande, pero cerca del lado preferido de la plantilla (B: a la izquierda, en lo oscuro)
        lejos = ((x / ANCHO - preferencia[0]) ** 2 + (y / ALTO - preferencia[1]) ** 2) ** 0.5
        clave = (b.tam - PESO_LADO * lejos, area)
        if mejor is None or clave > mejor["clave"]:
            mejor = dict(clave=clave, tam=b.tam, area=area, k=k, dx=dx, dy=dy, bloque=b)
    if mejor is None and area_minima > 0.06:
        # objetos altos o delgados (una licuadora) no llenan tanto cuadro como un camión: se pide menos
        print(f"  aviso: el sujeto no llega a {area_minima:.0%} del cuadro con letras al lado; pruebo con menos")
        return acomodar(foto, hacer_bloques, cfg, area_minima * 0.6, escalas, preferencia)
    if mejor is None:
        raise SystemExit("No hay ninguna posición donde quepan las letras sin tapar el sujeto: prueba otra toma.")
    # afinar a tamaño real con la foto ya elegida
    capa, masc, punto, _ = foto.colocar(mejor["k"], mejor["dx"], mejor["dy"])
    afinar = [b for b in bloques if b.tam <= mejor["tam"] + 6]
    b, x, y = buscar_letras(zona_ocupada(masc), afinar, preferencia, paso_xy=4) or (mejor["bloque"], 0, 0)
    if b.tam < LETRA_MINIMA:
        print(f"aviso: la letra más grande que cabe es de {b.tam} px; conviene otro ángulo con más espacio vacío")
    print(f"  foto escala {mejor['k']} desplazo ({mejor['dx']}, {mejor['dy']}) · sujeto {mejor['area']:.0%} "
          f"del cuadro · letra {b.tam} px en ({x:.0f}, {y:.0f})")
    return capa, masc, punto, b, x, y


def variantes(etiqueta, frases, pasos, colores=None, primera_palabra=None):
    """Todos los bloques a probar, de letra grande a chica."""
    def hacer():
        out = []
        for tam in range(210, 60, -6):
            for renglones in frases:
                for paso in (pasos if len(renglones) > 1 else (0,)):
                    out.append(Bloque(etiqueta, renglones, tam, paso, colores, primera_palabra))
        return out
    return hacer


# ---------------------------------------------------------------- adornos
def sombra_suave(capa, desplazo=(0, 18), desenfoque=26, fuerza=150):
    """Sombra del objeto (su silueta, oscurecida y borrosa) para que no flote."""
    alfa = capa.split()[-1].point(lambda v: min(fuerza, v))
    sombra = Image.new("RGBA", capa.size, (0, 0, 0, 0))
    sombra.putalpha(alfa.filter(ImageFilter.GaussianBlur(desenfoque)))
    lienzo = Image.new("RGBA", capa.size, (0, 0, 0, 0))
    lienzo.alpha_composite(sombra, desplazo)
    return lienzo


def sombra_detras_letras(im, cajas, fuerza=0.55, radio=70):
    """Oscurece suave detrás del texto (no un recuadro): se lee sobre cielo claro sin tapar nada."""
    m = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(m)
    for c in cajas:
        d.rectangle((c[0] - 20, c[1] - 14, c[2] + 20, c[3] + 10), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(radio))
    k = np.asarray(m, np.float32)[..., None] / 255 * fuerza
    arr = np.asarray(im.convert("RGB"), np.float32) * (1 - k)
    return Image.fromarray(arr.astype(np.uint8)).convert("RGBA")


def flecha(d, x0, y0, x1, y1, color=BLANCO, grosor=9, curva=0.25):
    """Flecha curva a mano alzada (una sola, como acento)."""
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    cx, cy = mx - (y1 - y0) * curva, my + (x1 - x0) * curva
    pts = [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t ** 2 * x1,
            (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t ** 2 * y1) for t in np.linspace(0, 1, 40)]
    d.line(pts, fill=color, width=grosor, joint="curve")
    (ax, ay), (bx, by) = pts[-4], pts[-1]
    v = np.array([bx - ax, by - ay])
    v = v / (np.linalg.norm(v) + 1e-6)
    n = np.array([-v[1], v[0]])
    punta = np.array([bx, by]) + v * 10
    d.polygon([tuple(punta), tuple(punta - v * 34 + n * 20), tuple(punta - v * 34 - n * 20)], fill=color)


def foco_de(foto):
    """(u, v) del punto al que apuntan flecha y círculo, o None. Sirve con o sin personaje."""
    d = foto.datos or {}
    if d.get("foco_visible", d.get("cabeza_visible")):
        return d.get("foco") or d.get("cabeza")
    return None


def flecha_a_cabeza(d, cajas, cabeza):
    """De la esquina del texto más cercana a la cabeza, hasta un poco antes de la cabeza."""
    x0 = min(c[0] for c in cajas); x1 = max(c[2] for c in cajas)
    y0 = min(c[1] for c in cajas); y1 = max(c[3] for c in cajas)
    ox = x1 + 18 if cabeza[0] > x1 else (x0 - 18 if cabeza[0] < x0 else (x0 + x1) / 2)
    oy = y1 + 18 if cabeza[1] > y1 else (y0 - 18 if cabeza[1] < y0 else (y0 + y1) / 2)
    v = np.array([cabeza[0] - ox, cabeza[1] - oy])
    largo = np.linalg.norm(v)
    if largo < 140:
        return  # muy cerca: la flecha estorba
    fin = np.array([ox, oy]) + v * (1 - 70 / largo)
    flecha(d, ox, oy, *fin, curva=0.22 if v[0] > 0 else -0.22)


def revisar(ruta):
    """Lo que pide YouTube: 1280x720 (16:9) y menos de 2 MB."""
    im = Image.open(ruta)
    peso = ruta.stat().st_size / 1e6
    ok = im.size == (ANCHO, ALTO) and peso < 2
    print(f"  {ruta.name}: {im.size[0]}x{im.size[1]}, {peso:.2f} MB {'(bien)' if ok else '(REVISAR)'}")


# ---------------------------------------------------------------- plantillas
def plantilla_a(fotos, v):
    foto = Foto(fotos, v["A"]["foto"])
    hacer = variantes(v["serie"], [v["tema"]], (0,))
    capa, masc, punto, b, x, y = acomodar(foto, hacer, v["A"], area_minima=0.18,
                                          escalas=(0.9, 1.0, 1.1, 1.2), preferencia=(0.0, 0.0))
    im = fondo_manchas()
    im.alpha_composite(sombra_suave(capa))
    im.alpha_composite(capa)
    d = ImageDraw.Draw(im)
    b.dibujar(d, x, y)
    if foco_de(foto):
        flecha_a_cabeza(d, b.cajas(x, y), punto(*foco_de(foto)))
    return im.convert("RGB")


def plantilla_b(fotos, v):
    foto = Foto(fotos, v["B"]["foto"])
    frase = v["frase_b"]
    hacer = variantes(v.get("etiqueta_b", ""), [frase], (40, 60, 90), colores={len(frase) - 1: NARANJA})
    capa, masc, punto, b, x, y = acomodar(foto, hacer, v["B"], area_minima=0.35,
                                          escalas=(1.0, 1.15, 1.3, 1.45), preferencia=(0.0, 0.2))
    im = fondo_degradado()
    im.alpha_composite(sombra_suave(capa, (0, 24), 30, 170))
    im.alpha_composite(capa)
    im = sombra_detras_letras(im, b.cajas(x, y), 0.45)
    d = ImageDraw.Draw(im)
    if foco_de(foto):
        if "personaje" in foto.datos:  # círculo alrededor del personaje entero
            u0, v0, u1, v1 = foto.datos["personaje"]
            (ax, ay), (bx, by) = punto(u0, v0), punto(u1, v1)
            cx, cy = (ax + bx) / 2, (ay + by) / 2
            r = float(np.clip(max(bx - ax, by - ay) * 0.62 + 12, 60, 170))
        else:  # sin personaje: círculo al foco (la pieza que importa)
            (cx, cy), r = punto(*foco_de(foto)), 95.0
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=NARANJA, width=9)
    b.dibujar(d, x, y)
    return im.convert("RGB")


def plantilla_c(fotos, v):
    foto = Foto(fotos, v["C"]["foto"])
    frase = v["frase_c"]
    hacer = variantes(v.get("etiqueta_c", ""), [frase, [" ".join(frase)]], (40, 60, 120, 200),
                      colores={0: AMARILLO}, primera_palabra=AMARILLO)
    capa, masc, punto, b, x, y = acomodar(foto, hacer, v["C"], area_minima=0.3,
                                          escalas=(1.0, 1.15, 1.3, 1.45), preferencia=(0.0, 0.0))
    im = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 255))
    im.alpha_composite(capa)
    im = sombra_detras_letras(im, b.cajas(x, y), 0.5)
    d = ImageDraw.Draw(im)
    if len(b.renglones) > 1:  # en escalera el número va solo en su renglón: color por renglón
        b.primera_palabra = None
    else:  # en un renglón: solo el número en amarillo
        b.colores = {}
    b.dibujar(d, x, y)
    return im.convert("RGB")


def vista_telefono(rutas, salida):
    h = Image.new("RGB", (len(rutas) * 346 + 10, 209), (15, 15, 15))
    for i, r in enumerate(rutas):
        h.paste(Image.open(r).resize((336, 189), Image.LANCZOS), (10 + i * 346, 10))
    h.save(salida, quality=90)


def main():
    fotos, salida, cfg = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    v = json.loads(cfg.read_text(encoding="utf-8"))
    salida.mkdir(parents=True, exist_ok=True)
    hechas = []
    for letra, hacer in (("A", plantilla_a), ("B", plantilla_b), ("C", plantilla_c)):
        if letra in v:
            print(f"plantilla {letra}")
            ruta = salida / f"miniatura_{letra}.jpg"
            hacer(fotos, v).save(ruta, quality=93)
            revisar(ruta)
            hechas.append(ruta)
    if hechas:
        vista_telefono(hechas, salida / "comparacion_tamano_telefono.jpg")
        print("listo:", ", ".join(r.name for r in hechas), "+ comparacion_tamano_telefono.jpg")


if __name__ == "__main__":
    main()
