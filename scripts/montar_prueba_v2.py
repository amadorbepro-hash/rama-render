"""Monta la prueba de la versión 2 (30.4-74.3 s del video): 3D + inserto 2D + capa de rótulos y mapa,
voz en inglés (pista 1) y doblaje en español (pista 2), música, efectos y volumen a -14 LUFS.

Uso: python montar_prueba_v2.py CARPETA_VIDEO SALIDA.mp4
CARPETA_VIDEO/render_v2/piezas/*/  pedazos de Modal (tiempos.json + trozo.mp4), cuadros 731-1273 y 1411-1784
CARPETA_VIDEO/graficos_v2/promesa.mp4, capa_prueba.mov
CARPETA_VIDEO/audio_v2/narracion_en.wav, narracion_es.wav, tiempos_en.json
"""
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

base, salida = Path(sys.argv[1]), sys.argv[2]
EXTRA = 4.1  # pausas metidas en la voz: el 3D posterior al inserto se corre (aún sin re-render)
T0, T1 = 30.4, 74.3 + EXTRA
FPS, SR = 30, 48000
DUR = T1 - T0
tmp = Path(tempfile.mkdtemp())
tiempos = json.loads((base / "audio_v2" / "tiempos_en.json").read_text(encoding="utf-8"))


def L(p):
    return next(x["t"] for x in tiempos["lineas"] if x["texto"].startswith(p))


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, a)], check=True)


# ---------------------------------------------------------------- 3D: une los pedazos por tramo
trozos = []
for d in (base / "render_v2" / "piezas").iterdir():
    if (d / "tiempos.json").exists() and (d / "trozo.mp4").exists():
        j = json.loads((d / "tiempos.json").read_text())
        trozos.append((j["inicio"], j["fin"], d / "trozo.mp4"))
trozos.sort()
tramos = {}
for nombre, (a, b) in {"A": (731, 1273), "B": (1411, 1784)}.items():
    mios = [x for x in trozos if a <= x[0] <= b]
    hechos = {f for i, j, _ in mios for f in range(i, j + 1)}
    falta = sorted(set(range(a, b + 1)) - hechos)
    if falta:
        print(f"tramo {nombre}: faltan {len(falta)} cuadros, p. ej. {falta[:5]}")
    lista = tmp / f"{nombre}.txt"
    lista.write_text("".join(f"file '{v.resolve().as_posix()}'\n" for _, _, v in mios))
    ff("-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", tmp / f"{nombre}.mp4")
    tramos[nombre] = (tmp / f"{nombre}.mp4", (a - 1) / 24 + (EXTRA if nombre == "B" else 0))  # segundo donde empieza

# piezas en orden: (archivo, segundo de inicio del archivo en el video, desde, hasta)
ins0, ins1 = L("Stick around"), L("Above you is the packer")
# inserto 2D (RGBA): debajo, el último cuadro del tramo A (se ve en el círculo de entrada) y el primero
# del tramo B (se ve en el círculo de salida)
g = base / "graficos_v2"
ff("-sseof", "-0.2", "-i", tramos["A"][0], "-update", "1", "-q:v", "1", g / "fin_A.png")
ff("-i", tramos["B"][0], "-frames:v", "1", "-q:v", "1", g / "ini_B.png")
# el inserto transforma esos dos cuadros (entrada y salida), así que se dibuja después de sacarlos
subprocess.run([sys.executable, Path(__file__).parent / "inserto_promesa.py", base, g / "promesa_v2.mov"], check=True)
mitad = (ins1 - ins0) / 2
ff("-loop", "1", "-t", f"{mitad:.3f}", "-i", g / "fin_A.png", "-loop", "1", "-t", f"{ins1 - ins0 - mitad + 0.1:.3f}",
   "-i", g / "ini_B.png", "-i", base / "graficos_v2" / "promesa_v2.mov", "-filter_complex",
   "[0:v]scale=1920:1080,fps=30,setsar=1[a];[1:v]scale=1920:1080,fps=30,setsar=1[b];[a][b]concat=n=2:v=1[f];"
   "[f][2:v]overlay=0:0:shortest=1:format=auto,format=yuv420p[v]", "-map", "[v]", "-c:v", "libx264", "-crf", "14",
   "-r", FPS, tmp / "inserto.mp4")
piezas = [(*tramos["A"], T0, ins0), (tmp / "inserto.mp4", ins0, ins0, ins1),
          (*tramos["B"], ins1, T1)]
lista = []
for i, (arch, ini_arch, a, b) in enumerate(piezas):
    out = tmp / f"p{i}.mp4"
    desde = max(0.0, a - ini_arch)
    vf = (f"trim=start={desde:.3f},setpts=PTS-STARTPTS,fps={FPS},scale=1920:1080:flags=lanczos,setsar=1,"
          f"tpad=stop_mode=clone:stop_duration=1,trim=duration={b - a:.3f},format=yuv420p")
    ff("-i", arch, "-an", "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-r", FPS, out)
    lista.append(out)
(tmp / "lista.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in lista))
ff("-f", "concat", "-safe", "0", "-i", tmp / "lista.txt", "-c", "copy", tmp / "video.mp4")
# capa encima (rótulos, mapa, marca); se quita durante el inserto 2D, que trae su propio diseño
ff("-i", tmp / "video.mp4", "-i", base / "graficos_v2" / "capa_prueba.mov", "-filter_complex",
   f"[1:v]split[c1][c2];[c2]setpts=PTS+{EXTRA}/TB[c2d];"
   f"[0:v][c1]overlay=0:0:format=auto:enable='lt(t,{ins0 - T0:.3f})'[m];"
   f"[m][c2d]overlay=0:0:format=auto:enable='gte(t,{ins1 - T0:.3f})',format=yuv420p[v]", "-map", "[v]", "-c:v", "libx264", "-preset", "medium",
   "-crf", "16", "-r", FPS, tmp / "video_capa.mp4")

# ---------------------------------------------------------------- efectos (sintetizados; se cambian por CC0)
from scipy.signal import butter, sosfilt  # noqa: E402

rng = np.random.default_rng(5)
pista = np.zeros(int(DUR * SR) + SR, dtype=np.float32)


def filtro(x, tipo, f):
    return sosfilt(butter(4, f, tipo, fs=SR, output="sos"), x).astype(np.float32)


def poner(t, x, vol=1.0):
    i = int((t - T0) * SR)
    j = min(len(pista), i + len(x))
    if j > i >= 0:
        pista[i:j] += x[: j - i] * vol


def whoosh(seg=0.7, subida=True):
    n = int(seg * SR)
    x = rng.standard_normal(n).astype(np.float32)
    t = np.linspace(0, 1, n)
    env = np.sin(np.pi * t) ** 2
    out = np.zeros(n, np.float32)
    for k in range(8):  # barrido de banda que sube (o baja)
        a, b = k * n // 8, (k + 1) * n // 8
        fc = 300 + (2500 if subida else -0) * (k / 8) if subida else 2800 - 2400 * (k / 8)
        out[a:b] = filtro(x, "bandpass", [max(80, fc * 0.6), fc * 1.4])[a:b]
    return out * env * 0.9


def golpe(seg=1.0, f=42):
    t = np.arange(int(seg * SR)) / SR
    tono = np.sin(2 * np.pi * f * t * (1 - 0.25 * t)) * np.exp(-t / 0.3)
    ruido = filtro(rng.standard_normal(len(t)).astype(np.float32), "lowpass", 400) * np.exp(-t / 0.06)
    return (tono + ruido * 1.5) * 0.7


def metal(seg=1.4):
    """Chirrido metálico: parciales inarmónicos que se apagan."""
    t = np.arange(int(seg * SR)) / SR
    x = sum(np.sin(2 * np.pi * f * t + k) * np.exp(-t / (0.3 + 0.1 * k)) for k, f in
            enumerate((311, 523, 877, 1290, 1873)))
    return (x / 5 * np.minimum(1, t / 0.01)).astype(np.float32) * 0.5


def hidraulica(seg):
    t = np.arange(int(seg * SR)) / SR
    ruido = rng.standard_normal(len(t)).astype(np.float32)
    siseo = filtro(ruido, "bandpass", [1800, 6000]) * 0.25
    bomba = (np.sin(2 * np.pi * 58 * t) * 0.35 + np.sin(2 * np.pi * 116 * t) * 0.15) * (1 + 0.2 * np.sin(2 * np.pi * 9 * t))
    grave = filtro(ruido, "lowpass", 180) * 0.6
    env = np.minimum(1, t / 0.5) * np.minimum(1, (seg - t) / 0.6)
    return ((siseo + bomba + grave) * env).astype(np.float32)


def motor(seg):
    """Motor diésel en ralentí, de fondo."""
    t = np.arange(int(seg * SR)) / SR
    ruido = filtro(rng.standard_normal(len(t)).astype(np.float32), "lowpass", 220)
    pulso = 1 + 0.5 * np.sin(2 * np.pi * 13 * t)
    return (ruido * pulso * 0.5 + np.sin(2 * np.pi * 26 * t) * 0.15).astype(np.float32)


poner(T0, motor(DUR), 0.25)
for corte in (32.71, 36.44, 42.63, 48.09, ins1, L("Above you is the packer") + 2.36, L("The pump feeding"),
              L("Every number on this truck")):
    poner(corte - 0.35, whoosh(0.7), 0.35)
# inserto de la promesa: cada sonido cae en su movimiento (ver inserto_promesa.py)
poner(ins0 - 0.2, whoosh(1.8), 0.3)           # el 3D se vuelve plano (suave)
poner(ins0 + 0.9, whoosh(1.2), 0.3)           # nace la ventana
poner(ins0 + 2.95, golpe(0.6, 55), 0.5)       # cae el personaje
poner(ins0 + 3.08, hidraulica(1.25), 0.5)     # primer barrido (lento)
poner(ins0 + 4.2, metal(0.8), 0.3)
poner(ins0 + 4.85, hidraulica(1.25), 0.55)    # segundo barrido
poner(ins0 + 5.02, golpe(0.9, 45), 0.5)       # "2×"
poner(ins0 + 6.45, whoosh(0.6), 0.35)         # sale volando
poner(ins0 + 7.05, golpe(0.4, 90), 0.4)       # cae de pie
poner(ins0 + 7.4, golpe(0.5, 50), 0.3)        # latido
poner(ins1 - 1.5, whoosh(1.6, False), 0.3)    # el plano vuelve a ser 3D (suave)
poner(51.1, metal(1.2), 0.45)                 # respingo: algo cruje arriba
poner(L("The pump feeding"), hidraulica(L("Every number on this truck") - L("The pump feeding")), 0.6)
poner(L("Every number on this truck") + 3.4, golpe(1.1, 38), 0.6)
efx = tmp / "efectos.wav"
with wave.open(str(efx), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(pista, -1, 1) * 32767).astype(np.int16).tobytes())

# ---------------------------------------------------------------- mezcla: dos pistas (EN y ES), -14 LUFS
musica = base / "audio" / "musica_7min_a.wav"
for idioma in ("en", "es"):
    voz = base / "audio_v2" / f"narracion_{idioma}.wav"
    filt = (f"[0:a]aresample={SR},atrim=start={T0}:end={T1},asetpts=PTS-STARTPTS,volume=1.5,asplit=2[v][vsc];"
            f"[1:a]aresample={SR},atrim=0:{DUR:.2f},asetpts=PTS-STARTPTS,volume=0.5,afade=t=in:d=0.6[m];"
            "[m][vsc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[md];"
            f"[2:a]aresample={SR},volume=0.9[e];"
            "[v][md][e]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    ff("-i", voz, "-i", musica, "-i", efx, "-filter_complex", filt, "-map", "[a]", "-ar", SR, "-ac", 2,
       tmp / f"mezcla_{idioma}.wav")

ff("-i", tmp / "video_capa.mp4", "-i", tmp / "mezcla_en.wav", "-i", tmp / "mezcla_es.wav",
   "-map", "0:v", "-map", "1:a", "-map", "2:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
   "-metadata:s:a:0", "language=eng", "-metadata:s:a:0", "title=English",
   "-metadata:s:a:1", "language=spa", "-metadata:s:a:1", "title=Español", "-shortest", salida)
print("listo", salida)
