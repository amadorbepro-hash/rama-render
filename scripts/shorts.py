"""Shorts verticales (1080x1920) a partir del video largo ya montado, con la letra del canal.

    python render/scripts/shorts.py VIDEO_FINAL.mp4 SUBTITULOS.srt shorts.json SALIDA [solo=1,2]

shorts.json:
    {"zoom": 1.4,
     "shorts": [{"tramos": [[91.02, 132.49]], "centro": 0.6, "titulo": ["HOW A GARBAGE TRUCK", "PACKS YOU IN 4 MOVES"],
                 "resaltar": ["blade", "seconds"],
                 "reemplazos": [["fifteen to seventeen", "15–17"], ["four moves", "4 moves"]]}]}

Qué hace cada Short:
  - la imagen del video acercada (zoom) y encuadrada hacia `centro`, sobre el mismo video difuminado;
  - en los gráficos 2D ("enteros": [[inicio, fin], ...]) se ve el cuadro completo, para no cortar las letras;
  - el título arriba en Roboto Black (como las miniaturas), los números en amarillo;
  - subtítulos grandes de 1 a 3 palabras, sacados del .srt del video largo: cada frase del .srt se reparte
    entre sus palabras según su largo. Números y palabras de "resaltar" van en amarillo;
  - todo lo escrito queda fuera de la franja de abajo y de los botones de la derecha, que YouTube tapa.
Trabaja con ffmpeg en la PC (solo corta y pega, no renderiza 3D).
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from miniaturas import AMARILLO, BLANCO, fuente  # noqa: E402

W, H = 1080, 1920
BANDA_Y = 440           # donde empieza la imagen del video
TITULO_Y = (150, 400)   # caja del título
SUB_Y = 1350            # centro de los subtítulos (justo debajo de la imagen)
ANCHO_UTIL = 900        # deja libre la columna de botones de la derecha


# cómo se escribe lo que la voz dice en palabras (los de cada Short van antes que estos)
REEMPLAZOS = [["P S I", "PSI"], ["psi", "PSI"]]


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, a)], check=True)


def leer_srt(ruta):
    bloques = Path(ruta).read_text(encoding="utf-8-sig").strip().split("\n\n")
    out = []
    for b in bloques:
        lineas = b.strip().splitlines()
        if len(lineas) < 3:
            continue
        a, z = re.findall(r"(\d+):(\d+):(\d+)[,.](\d+)", lineas[1])
        seg = lambda h, m, s, ms: int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000  # noqa: E731
        out.append((seg(*a), seg(*z), " ".join(lineas[2:])))
    return out


def palabras_con_tiempo(srt, reemplazos=None):
    """Reparte cada frase entre sus palabras según su número de letras (la voz va pareja).
    `reemplazos` cambia lo que la voz dice en palabras por cómo se lee mejor ("P S I" -> "PSI",
    "fifteen" -> "15"); se aplica dentro de cada frase del .srt, en orden."""
    out = []
    for a, z, texto in srt:
        for viejo, nuevo in (reemplazos or []):
            texto = re.sub(r"(?<!\w)" + re.escape(viejo) + r"(?!\w)", nuevo, texto, flags=re.I)
        ps = texto.split()
        pesos = [len(re.sub(r"\W", "", p)) + 2 for p in ps]
        total, t = sum(pesos), a
        for p, w in zip(ps, pesos):
            d = (z - a) * w / total
            out.append((t, t + d, p))
            t += d
    return out


def grupos(palabras, max_letras=16, max_palabras=3):
    """Junta palabras de 1 a 3 sin pasar de ~16 letras; corta en puntos y comas."""
    out, actual = [], []
    for w in palabras:
        if actual and (len(actual) >= max_palabras or len(" ".join(x[2] for x in actual + [w])) > max_letras):
            out.append(actual)
            actual = []
        actual.append(w)
        if re.search(r"[.,:;?!]$", w[2]):
            out.append(actual)
            actual = []
    if actual:
        out.append(actual)
    return [(g[0][0], g[-1][1], [x[2] for x in g]) for g in out]


def es_resaltada(p, resaltar):
    limpia = re.sub(r"[^\w,'-]", "", p).lower()
    return bool(re.search(r"\d", p)) or limpia.strip(",") in resaltar


def dibujar_linea(d, y, piezas, tam, borde):
    """piezas = [(texto, color)] centradas en una línea."""
    f = fuente(tam)
    espacio = f.getlength(" ")
    anchos = [f.getlength(t) for t, _ in piezas]
    x = (ANCHO_UTIL - (sum(anchos) + espacio * (len(piezas) - 1))) / 2 + (W - ANCHO_UTIL) / 2 - 40
    x = max(x, 60)
    for (t, color), w in zip(piezas, anchos):
        d.text((x, y), t, font=f, fill=color, anchor="ls", stroke_width=borde, stroke_fill=(8, 10, 18))
        x += w + espacio


def tam_que_cabe(texto, tam_max, ancho):
    tam = tam_max
    while tam > 40 and fuente(tam).getlength(texto) > ancho:
        tam -= 2
    return tam


def png_titulo(renglones, ruta):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tam = min(tam_que_cabe(r, 96, ANCHO_UTIL + 60) for r in renglones)
    alto = tam * 1.08
    y = TITULO_Y[0] + (TITULO_Y[1] - TITULO_Y[0] - alto * len(renglones)) / 2 + tam * 0.9
    for r in renglones:
        piezas = [(p, AMARILLO if re.search(r"\d", p) else BLANCO) for p in r.split()]
        f = fuente(tam)
        ancho = f.getlength(r)
        x = (W - ancho) / 2
        for t, color in piezas:
            d.text((x, y), t, font=f, fill=color, anchor="ls", stroke_width=7, stroke_fill=(8, 10, 18))
            x += f.getlength(t + " ")
        y += alto
    im.save(ruta)


def png_subtitulo(palabras, resaltar, ruta):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    texto = " ".join(palabras).upper()
    tam = tam_que_cabe(texto, 104, ANCHO_UTIL)
    piezas = [(p.upper(), AMARILLO if es_resaltada(p, resaltar) else BLANCO) for p in palabras]
    dibujar_linea(d, SUB_Y + tam * 0.35, piezas, tam, borde=9)
    im.save(ruta)


def hacer_short(n, s, final, srt, zoom, salida, tmp):
    # 1) cortar y pegar los tramos (pista de audio 1 = inglés)
    partes = []
    for j, (a, b) in enumerate(s["tramos"]):
        p = tmp / f"s{n}_{j}.mp4"
        ff("-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", final, "-map", "0:v", "-map", "0:a:0", "-c:v",
           "libx264", "-preset", "fast", "-crf", "14", "-c:a", "aac", "-b:a", "192k", p)
        partes.append(p)
    lista = tmp / f"s{n}.txt"
    lista.write_text("".join(f"file '{p.as_posix()}'\n" for p in partes))
    ff("-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", tmp / f"s{n}.mp4")
    dur = sum(b - a for a, b in s["tramos"])

    # 2) subtítulos: palabras del .srt que caen en cada tramo, pasadas al tiempo del Short
    resaltar = {w.lower() for w in s.get("resaltar", [])}
    pal = palabras_con_tiempo(srt, s.get("reemplazos", []) + REEMPLAZOS)
    locales, base = [], 0.0
    for a, b in s["tramos"]:
        for t0, t1, p in pal:
            if t0 >= a - 0.05 and t1 <= b + 0.3:
                locales.append((base + t0 - a, min(base + t1 - a, base + b - a), p))
        base += b - a
    # cuadros: un PNG por grupo y uno vacío en los huecos (concat de imágenes con duración)
    vacio = tmp / f"vacio{n}.png"
    Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(vacio)
    renglones, t = [], 0.0
    for k, (a, z, ps) in enumerate(grupos(locales)):
        if a > t + 0.02:
            renglones.append((vacio, a - t))
        png = tmp / f"sub{n}_{k}.png"
        png_subtitulo(ps, resaltar, png)
        renglones.append((png, z - max(a, t)))
        t = z
    if dur > t:
        renglones.append((vacio, dur - t))
    lista_sub = tmp / f"sub{n}.txt"
    lista_sub.write_text("".join(f"file '{p.as_posix()}'\nduration {d:.3f}\n" for p, d in renglones)
                         + f"file '{renglones[-1][0].as_posix()}'\n")
    titulo = tmp / f"titulo{n}.png"
    png_titulo(s["titulo"], titulo)

    # 3) montar: fondo difuminado + imagen acercada + título + subtítulos
    # la imagen 16:9 se agranda a `zoom` veces el ancho del Short y se recorta alrededor de `centro`
    # (0 = lado izquierdo del video, 1 = derecho): ahí van la acción y los letreros
    bw = int(W * zoom / 2) * 2
    bh = int(bw * 9 / 16 / 2) * 2
    cx = min(max(s.get("centro", 0.5) * bw - W / 2, 0), bw - W)
    # "enteros" (shorts.json): momentos del video con gráfico 2D; ahí se ve el cuadro completo, sin acercar
    marcas, base = [], 0.0
    for a, z in s["tramos"]:
        for g0, g1 in s.get("enteros", []):
            if min(z, g1) > max(a, g0):
                marcas.append(f"gte(t,{base + max(a, g0) - a - 0.004:.3f})*lt(t,{base + min(z, g1) - a - 0.004:.3f})")
        base += z - a
    enteros = "+".join(marcas) or "0"
    filtro = (f"[0:v]split=3[a][b][g];"
              f"[a]scale=-2:{H},crop={W}:{H},boxblur=28:3,eq=brightness=-0.22[fondo];"
              f"[b]scale={bw}:{bh},crop={W}:{bh}:{cx:.0f}:0[banda];"
              f"[g]scale={W}:-2,pad={W}:{bh}:0:(oh-ih)/2:color=0x090B0F[entero];"
              f"[fondo][banda]overlay=0:{BANDA_Y}[c0];"
              f"[c0][entero]overlay=0:{BANDA_Y}:enable='{enteros}'[c1];"
              f"[c1][1:v]overlay=0:0[c2];"
              f"[2:v]format=rgba,fps=30[subs];[c2][subs]overlay=0:0:shortest=0,format=yuv420p[v]")
    ff("-i", tmp / f"s{n}.mp4", "-i", titulo, "-f", "concat", "-safe", "0", "-i", lista_sub,
       "-filter_complex", filtro, "-map", "[v]", "-map", "0:a", "-t", f"{dur:.3f}", "-r", "30",
       "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-c:a", "copy", "-movflags", "+faststart",
       salida / f"short_{n}.mp4")
    return dur, len(renglones)


def main():
    final, srt_ruta, cfg_ruta, salida = map(Path, sys.argv[1:5])
    solo = {int(x) for x in sys.argv[5].split(",")} if len(sys.argv) > 5 else None
    cfg = json.loads(cfg_ruta.read_text(encoding="utf-8"))
    salida.mkdir(parents=True, exist_ok=True)
    srt = leer_srt(srt_ruta)
    tmp = Path(tempfile.mkdtemp())
    for n, s in enumerate(cfg["shorts"], 1):
        if solo and n not in solo:
            continue
        dur, k = hacer_short(n, s, final, srt, s.get("zoom", cfg.get("zoom", 1.6)), salida, tmp)
        print(f"short_{n}.mp4: {dur:.1f} s, {k} cuadros de subtítulo")


if __name__ == "__main__":
    main()
