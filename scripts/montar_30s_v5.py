"""Monta la prueba de 30 s, versión v5: video + narración + música + efectos + rótulos.

Uso: python montar_30s_v5.py VIDEO.mp4 NARRACION.wav MUSICA.wav FUENTE_TITULO.ttf FUENTE_SUB.ttf SALIDA.mp4

Rótulos según la muestra aprobada (videos/01_camion_basura/vistas/muestra_letras.png y
planos_v3.md, "Letras estilo Jared Owen"):
- Título en serif gruesa (Merriweather Black), blanca, en tipo título ("Hopper").
- Subtítulo fino sin remate (Roboto Regular), blanco.
- Cada línea en su caja oscura semitransparente, con sombra suave. Sin líneas indicadoras.
- Al lado de la pieza, solo durante su toma, con fundido corto.
- "HOW LONG WOULD YOU LAST?" en la misma serif, sin caja, más grande, con sombra.
Sin cuenta regresiva. Marca del canal abajo a la derecha (Roboto).
El contorno cian en la pieza va en el render, no aquí.
Los efectos de sonido se sintetizan aquí (ruido filtrado, golpes): sin licencias.
"""
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

video, narr, musica, fuente_t, fuente_s, salida = sys.argv[1:7]
SR = 48000
DUR = 30.0
W, H = 1920, 1080
rng = np.random.default_rng(7)
tmp = Path(tempfile.mkdtemp())


def ruido(seg):
    return rng.standard_normal(int(seg * SR)).astype(np.float32)


def env(n, ataque, caida):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(ataque, 1e-4)) * np.exp(-t / caida)


def pasa_bajos(x, alfa):
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += alfa * (v - acc)
        y[i] = acc
    return y


def siseo(seg=0.9):
    x = ruido(seg)
    x = x - pasa_bajos(x, 0.05)  # agudo
    return x * env(len(x), 0.01, seg / 2.5) * 0.35


def golpe(seg=0.8, f=48):
    t = np.arange(int(seg * SR)) / SR
    tono = np.sin(2 * np.pi * f * t * (1 - 0.3 * t)) * env(len(t), 0.002, 0.25)
    return (tono + pasa_bajos(ruido(seg), 0.02) * 2 * env(len(t), 0.001, 0.08)) * 0.9


def chapoteo():
    x = pasa_bajos(ruido(0.5), 0.15)
    return x * env(len(x), 0.005, 0.12) * 1.5


def chirrido(seg=3.0):
    t = np.arange(int(seg * SR)) / SR
    f = 420 + 120 * np.sin(2 * np.pi * 0.7 * t)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.08 + pasa_bajos(ruido(seg), 0.01) * 0.4
    return x * np.minimum(1, t / 0.3) * np.minimum(1, (seg - t) / 0.3)


def motor(seg):
    t = np.arange(int(seg * SR)) / SR
    return (np.sin(2 * np.pi * 38 * t) * 0.05 + pasa_bajos(ruido(seg), 0.004) * 0.6) * 0.5


pista = np.zeros(int(DUR * SR), dtype=np.float32)


def poner(seg, x, vol=1.0):
    i = int(seg * SR)
    f = min(len(pista), i + len(x))
    pista[i:f] += x[: f - i] * vol


poner(0.0, siseo(0.9), 1.0)
poner(0.6, motor(29.4), 1.0)
poner(4.6, golpe(), 1.0)
poner(8.4, siseo(1.4), 0.7)
poner(17.6, chapoteo(), 1.0)
poner(19.5, chirrido(5.0), 1.0)
poner(25.0, golpe(1.2, 40), 1.1)
poner(29.4, golpe(1.0, 36), 1.0)

efx = tmp / "efectos.wav"
with wave.open(str(efx), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(pista, -1, 1) * 32767).astype(np.int16).tobytes())

# ---------- Rótulos (PNG a pantalla completa con transparencia) ----------
def fuente(ruta, tam, peso):
    f = ImageFont.truetype(ruta, tam)
    f.set_variation_by_name(peso)
    return f


# Variante B (propuesta 2026-12-06): barrita naranja de firma, subtítulo más grande y remates secos.
VAR_B = "--variante=b" in sys.argv
NARANJA = (255, 138, 36, 255)
f_titulo = fuente(fuente_t, 72, "Black")
f_sub = fuente(fuente_s, 42 if VAR_B else 34, "Regular")
f_grande = fuente(fuente_t, 104, "Black")
f_marca = fuente(fuente_s, 28, "Bold")
CAJA = (10, 10, 12, 175)


def medir(d, texto, f):
    b = d.textbbox((0, 0), texto, font=f)
    return b, b[2] - b[0], b[3] - b[1]


def con_sombra(img, radio=14, alfa=0.55):
    """Sombra suave debajo de todo lo dibujado."""
    a = img.getchannel("A").filter(ImageFilter.GaussianBlur(radio))
    a = a.point(lambda v: int(v * alfa))
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sombra.putalpha(a)
    base = Image.new("RGBA", img.size, (0, 0, 0, 0))
    base.alpha_composite(sombra, (4, 6))
    base.alpha_composite(img)
    return base


def etiqueta(nombre, texto, sub, x, y):
    """Título en su caja y, debajo, el subtítulo en una caja más chica, centrado."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    b1, w1, h1 = medir(d, texto, f_titulo)
    px, py = 22, 16
    caja1 = (x, y, x + w1 + 2 * px, y + h1 + 2 * py)
    d.rectangle(caja1, fill=CAJA)
    if VAR_B:
        d.rectangle((caja1[0], caja1[1], caja1[0] + 7, caja1[3]), fill=NARANJA)
    d.text((x + px - b1[0], y + py - b1[1]), texto, font=f_titulo, fill=(255, 255, 255, 255))
    if sub:
        b2, w2, h2 = medir(d, sub, f_sub)
        cx = (caja1[0] + caja1[2]) // 2
        sx0 = min(max(cx - w2 // 2 - 12, 40), W - 40 - (w2 + 24))
        sy0 = caja1[3] + 6
        d.rectangle((sx0, sy0, sx0 + w2 + 24, sy0 + h2 + 18), fill=CAJA)
        d.text((sx0 + 12 - b2[0], sy0 + 9 - b2[1]), sub, font=f_sub, fill=(255, 255, 255, 255))
    ruta = tmp / f"{nombre}.png"
    con_sombra(img).save(ruta)
    return ruta


def titulo(nombre, texto, y):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    b, w, h = medir(d, texto, f_grande)
    d.text(((W - w) // 2 - b[0], y - b[1]), texto, font=f_grande, fill=(255, 255, 255, 255))
    ruta = tmp / f"{nombre}.png"
    con_sombra(img, radio=18, alfa=0.9).save(ruta)
    return ruta


def marca(nombre, texto):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    b, w, h = medir(d, texto, f_marca)
    x, y = W - w - 60 - b[0], H - h - 50 - b[1]
    d.text((x, y), texto, font=f_marca, fill=(255, 255, 255, 170))
    ruta = tmp / f"{nombre}.png"
    img.save(ruta)
    return ruta


# (ruta png, inicio, fin): cada rótulo solo durante la toma de su pieza.
sub_hopper = "Where the trash goes in. Including you." if VAR_B else "Where the trash goes in"
sub_pala = "It doesn't stop for you." if VAR_B else None
pos_hopper = (1330, 170) if VAR_B else (1190, 250)
capas = [
    (etiqueta("hopper", "Hopper", sub_hopper, *pos_hopper), 2.4, 4.6),
    (etiqueta("cilindros", "Hydraulic Cylinders", "2,750 PSI of pressure", 110, 100), 8.3, 11.2),
    (titulo("titulo", "HOW LONG WOULD YOU LAST?", 820), 11.2, 14.0),
    (etiqueta("salida", "Exit", "80 in ≈ 7 ft", 110, 110), 14.0, 16.0),
    (etiqueta("pala", "Packer Blade", sub_pala, 110, 100), 19.6, 21.9),
    (marca("marca", "INSIDE, UNFORTUNATELY"), 0.0, DUR),
]

if "--muestras" in sys.argv:
    # Cuadros de prueba: rótulo encima del cuadro del render, sin montar el video.
    for ruta, a, b in capas[:-1]:
        t = (a + b) / 2
        cuadro = tmp / f"cuadro_{ruta.stem}.png"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", video,
                        "-frames:v", "1", str(cuadro)], check=True)
        img = Image.open(cuadro).convert("RGBA")
        img.alpha_composite(Image.open(ruta))
        img.convert("RGB").save(Path(salida).with_name(f"muestra_v5{'b' if VAR_B else ''}_{ruta.stem}.jpg"), quality=88)
    print("muestras listas")
    sys.exit(0)

# Música: más baja debajo de la voz (sidechain) y silencio de 12.0 a 13.0 s.
filtros_a = (
    "[2:a]volume=0.55,volume=enable='between(t,12.0,13.0)':volume=0[mus];"
    "[1:a]volume=1.6,asplit=2[voz][voz_sc];"
    "[mus][voz_sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[mus_d];"
    "[3:a]volume=0.9[efx];"
    "[voz][mus_d][efx]amix=inputs=3:normalize=0,alimiter=limit=0.95,afade=t=out:st=29.5:d=0.5[a]"
)

entradas = []
partes = []
prev = "[0:v]"
for i, (ruta, a, b) in enumerate(capas):
    entradas += ["-loop", "1", "-framerate", "30", "-i", str(ruta)]
    k = 4 + i
    dur_fade = 0.25
    partes.append(
        f"[{k}:v]format=rgba,fade=t=in:st={a}:d={dur_fade}:alpha=1,"
        f"fade=t=out:st={b - dur_fade:.2f}:d={dur_fade}:alpha=1[capa{i}]"
    )
    salida_v = f"[v{i}]"
    partes.append(f"{prev}[capa{i}]overlay=0:0:enable='between(t,{a},{b})'{salida_v}")
    prev = salida_v
partes.append(f"{prev}fade=t=out:st=29.5:d=0.5[v]")
filtros_v = ";".join(partes)

cmd = ["ffmpeg", "-hide_banner", "-y", "-i", video, "-i", narr, "-i", musica, "-i", str(efx), *entradas,
       "-filter_complex", f"{filtros_v};{filtros_a}",
       "-map", "[v]", "-map", "[a]", "-t", str(DUR),
       "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", salida]
subprocess.run(cmd, check=True)
print("listo", salida)
