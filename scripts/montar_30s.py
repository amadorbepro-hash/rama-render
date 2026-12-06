"""Monta la prueba de 30 s: video renderizado + narración + música + efectos + textos.

Uso: python montar_30s.py VIDEO.mp4 NARRACION.wav MUSICA.wav FUENTE.ttf SALIDA.mp4

- Los efectos de sonido se sintetizan aquí (ruido filtrado, golpes, tic): sin licencias.
- Textos con ffmpeg drawtext (fuente Anton, OFL).
- Música: baja debajo de la voz y hace silencio total de 12.0 a 13.0 s (mapa de retención).
"""
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

video, narr, musica, fuente, salida = sys.argv[1:6]
SR = 48000
DUR = 30.0
rng = np.random.default_rng(7)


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


def tic():
    t = np.arange(int(0.04 * SR)) / SR
    return np.sin(2 * np.pi * 2200 * t) * env(len(t), 0.0005, 0.008) * 0.25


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
for k in range(int((21.0 - 6.0) / 1.0) + 1):  # tic del contador cada segundo
    poner(6.0 + k, tic())
poner(8.4, siseo(1.4), 0.7)
poner(17.6, chapoteo(), 1.0)
poner(19.5, chirrido(5.0), 1.0)
poner(25.0, golpe(1.2, 40), 1.1)
poner(29.4, golpe(1.0, 36), 1.0)

tmp = Path(tempfile.mkdtemp())
efx = tmp / "efectos.wav"
with wave.open(str(efx), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(pista, -1, 1) * 32767).astype(np.int16).tobytes())

f = fuente.replace("\\", "/").replace(":", "\\:")


def texto(t, a, b, x, y, tam, color="white", borde=6):
    return (f"drawtext=fontfile='{f}':text='{t}':x={x}:y={y}:fontsize={tam}:fontcolor={color}:"
            f"borderw={borde}:bordercolor=black:enable='between(t,{a},{b})'")


contador = ("drawtext=fontfile='%s':text='0\\:%%{eif\\:max(0\\,15-floor(t-6))\\:d\\:2}':"
            "x=w-tw-70:y=60:fontsize=110:fontcolor=0xFF2A1A:borderw=7:bordercolor=black:"
            "enable='between(t,6,21.9)'") % f
filtros_v = ",".join([
    texto("HOPPER", 3.0, 4.6, "(w-tw)/2+260", "h*0.30", 120),
    contador,
    texto("2,750 PSI", 8.4, 11.2, "(w-tw)/2", "h*0.12", 150, "0xFFB020"),
    texto("HOW LONG WOULD YOU LAST?", 11.2, 14.0, "(w-tw)/2", "h*0.78", 120),
    texto("80 IN", 14.0, 19.5, "(w-tw)/2", "h*0.85", 100),
    "fade=t=out:st=29.5:d=0.5",
])
# Música: más baja debajo de la voz (sidechain) y silencio de 12.0 a 13.0 s.
filtros_a = (
    "[2:a]volume=0.55,volume=enable='between(t,12.0,13.0)':volume=0[mus];"
    "[1:a]volume=1.6,asplit=2[voz][voz_sc];"
    "[mus][voz_sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[mus_d];"
    "[3:a]volume=0.9[efx];"
    "[voz][mus_d][efx]amix=inputs=3:normalize=0,alimiter=limit=0.95,afade=t=out:st=29.5:d=0.5[a]"
)
cmd = ["ffmpeg", "-hide_banner", "-y", "-i", video, "-i", narr, "-i", musica, "-i", str(efx),
       "-filter_complex", f"[0:v]{filtros_v}[v];{filtros_a}",
       "-map", "[v]", "-map", "[a]", "-t", str(DUR),
       "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", salida]
subprocess.run(cmd, check=True)
print("listo", salida)
