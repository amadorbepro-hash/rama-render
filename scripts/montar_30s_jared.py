"""Monta la prueba de 30 s, versión v4 (estilo Jared Owen): video + narración + música + efectos + rótulos.

Uso: python montar_30s_jared.py VIDEO.mp4 NARRACION.wav MUSICA.wav FUENTE.ttf SALIDA.mp4

Cambios frente a montar_30s.py (v3):
- Sin cuenta regresiva ni tics del contador (la cuenta regresiva roja se quitó por decisión del usuario).
- Rótulos al estilo Jared Owen: caja oscura redondeada con texto blanco, subtítulo chico en
  el color de acento y una línea fina con punto que apunta al objeto. Aparecen con fundido.
- Marca fija abajo a la derecha durante todo el video.
- Música: la pista nueva (estilo documental limpio, sin caídas dramáticas).
Los efectos de sonido se sintetizan aquí (ruido filtrado, golpes): sin licencias.
La fuente es Anton (OFL), la del canal.
"""
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

video, narr, musica, fuente, salida = sys.argv[1:6]
SR = 48000
DUR = 30.0
W, H = 1920, 1080
ACENTO = (255, 176, 32)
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
f_grande = ImageFont.truetype(fuente, 64)
f_sub = ImageFont.truetype(fuente, 34)
f_titulo = ImageFont.truetype(fuente, 96)
f_marca = ImageFont.truetype(fuente, 30)


def medir(d, texto, f):
    b = d.textbbox((0, 0), texto, font=f)
    return b, b[2] - b[0], b[3] - b[1]


def etiqueta(nombre, texto, sub, x, y, objetivo):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    b1, w1, h1 = medir(d, texto, f_grande)
    pad_x, pad_y = 26, 18
    if sub:
        b2, w2, h2 = medir(d, sub, f_sub)
    else:
        w2 = h2 = 0
    w = max(w1, w2) + 2 * pad_x
    h = h1 + (h2 + 8 if sub else 0) + 2 * pad_y
    x0, y0, x1, y1 = x, y, x + w, y + h
    tx, ty = objetivo
    # línea desde el punto del borde de la caja más cercano al objeto
    sx, sy = min(max(tx, x0), x1), min(max(ty, y0), y1)
    d.line((sx, sy, tx, ty), fill=(255, 255, 255, 235), width=3)
    r = 9
    d.ellipse((tx - r, ty - r, tx + r, ty + r), fill=ACENTO + (255,), outline=(255, 255, 255, 255), width=2)
    d.rounded_rectangle((x0, y0, x1, y1), radius=16, fill=(12, 12, 14, 225))
    d.text((x0 + pad_x - b1[0], y0 + pad_y - b1[1]), texto, font=f_grande, fill=(255, 255, 255, 255))
    if sub:
        d.text((x0 + pad_x - b2[0], y0 + pad_y + h1 + 8 - b2[1]), sub, font=f_sub, fill=ACENTO + (255,))
    ruta = tmp / f"{nombre}.png"
    img.save(ruta)
    return ruta


def titulo(nombre, texto, y):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    b, w, h = medir(d, texto, f_titulo)
    pad_x, pad_y = 40, 22
    x0 = (W - w) // 2 - pad_x
    y0 = y
    d.rounded_rectangle((x0, y0, x0 + w + 2 * pad_x, y0 + h + 2 * pad_y), radius=16, fill=(12, 12, 14, 225))
    d.text((x0 + pad_x - b[0], y0 + pad_y - b[1]), texto, font=f_titulo, fill=(255, 255, 255, 255))
    ruta = tmp / f"{nombre}.png"
    img.save(ruta)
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


# (ruta png, inicio, fin)
capas = [
    (etiqueta("hopper", "HOPPER", None, 1180, 300, (1420, 545)), 3.0, 4.6),
    (etiqueta("psi", "2,750 PSI", "hydraulic pressure", 120, 120, (880, 480)), 8.4, 11.2),
    (titulo("titulo", "HOW LONG WOULD YOU LAST?", 800), 11.2, 14.0),
    (etiqueta("ochenta", "80 IN", "almost seven feet wide", 360, 150, (580, 580)), 14.0, 19.5),
    (marca("marca", "INSIDE, UNFORTUNATELY"), 0.0, DUR),
]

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
