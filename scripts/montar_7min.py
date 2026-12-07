"""Monta el borrador del video 01 completo: gancho + 3D + 2D + voz + música + efectos + rótulos B.

Uso: python montar_7min.py CARPETA_VIDEO FUENTE_TITULO.ttf FUENTE_SUB.ttf SALIDA.mp4

CARPETA_VIDEO es videos/01_camion_basura/ y debe tener:
  prueba_30s_v5b.mp4            gancho montado (0-30 s, con letras y su audio)
  render_30s_v3.mp4             render del gancho sin letras (se reusa un plano en el cierre)
  render_7min/tramo_A.mp4 ...   3D nuevo (24 fps) de render/escenas/camion_7min.py
  graficos_2d/*.mp4             de graficos_2d_7min.py
  audio/narracion_7min.wav, audio/musica_7min_*.wav, tiempos_7min.json
Rótulos: variante B aprobada (título Merriweather Black 72 en caja, barrita naranja, subtítulo Roboto 42).
"""
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

base, fuente_t, fuente_s, salida = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
tiempos = json.loads((base / "tiempos_7min.json").read_text(encoding="utf-8"))
TOTAL = tiempos["total"] + 2.0
W, H, FPS, SR = 1920, 1080, 30, 48000
tmp = Path(tempfile.mkdtemp())


def L(prefijo):
    return next(x["t"] for x in tiempos["lineas"] if x["texto"].startswith(prefijo))


# ---------------------------------------------------------------- línea de tiempo del video
# (archivo, segundo dentro del archivo, inicio en el video final). Cada pieza dura hasta la siguiente.
R = base / "render_7min"
G = base / "graficos_2d"
F3D = lambda t: (round(t * 24) + 1 - 1) / 24  # noqa: E731  segundo del cuadro s(t) en la línea 3D
piezas = [
    (base / "prueba_30s_v5b.mp4", 0.0, 0.0),
    (R / "tramo_A.mp4", 0.0, 30.4),
    (G / "reglas.mp4", 0.0, L("Some safety rules")),
    (R / "tramo_B.mp4", 0.0, L("And notice the floor")),
    (G / "densidad.mp4", 0.0, L("So how hard")),
    (R / "tramo_C.mp4", 0.0, L("Let's say you missed")),
    (G / "vertedero.mp4", 0.0, L("At a landfill")),
    (G / "serio.mp4", 0.0, L("Now, the serious part")),
    (base / "render_30s_v3.mp4", 14.0, L("So. How long")),   # el plano de la salida, otra vez
    (G / "respuesta.mp4", 0.0, L("In the hopper, about")),
    (G / "sobreviviente.mp4", 0.0, L("And yet, in 2015")),
    (G / "cierre.mp4", 0.0, L("I'm going to go wash")),
]
# El 3D empieza en el cuadro s(inicio); su primer cuadro es el segundo (s-1)/24 del video.
desfase_3d = {"tramo_A.mp4": 30.4, "tramo_B.mp4": 144.45, "tramo_C.mp4": 192.15}

lista = []
for i, (arch, desde, ini) in enumerate(piezas):
    fin = piezas[i + 1][2] if i + 1 < len(piezas) else TOTAL
    dur = fin - ini
    if arch.name in desfase_3d:  # que el cuadro coincida con la voz
        desde = max(0.0, ini - F3D(desfase_3d[arch.name]))
    out = tmp / f"p{i:02d}.mp4"
    vf = (f"trim=start={desde:.3f},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H}:flags=lanczos,setsar=1,"
          f"tpad=stop_mode=clone:stop_duration={dur:.3f},trim=duration={dur:.3f},format=yuv420p")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(arch), "-an", "-vf", vf,
                    "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-r", str(FPS), str(out)], check=True)
    lista.append(out)
    print(f"{ini:7.2f}-{fin:7.2f}  {arch.name} (desde {desde:.2f})", flush=True)
(tmp / "lista.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in lista))
video = tmp / "video.mp4"
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i",
                str(tmp / "lista.txt"), "-c", "copy", str(video)], check=True)

# ---------------------------------------------------------------- rótulos (variante B)
def fuente(ruta, tam, peso):
    f = ImageFont.truetype(ruta, tam)
    f.set_variation_by_name(peso)
    return f


NARANJA = (255, 138, 36, 255)
f_titulo, f_sub, f_marca = fuente(fuente_t, 72, "Black"), fuente(fuente_s, 42, "Regular"), fuente(fuente_s, 28, "Bold")
CAJA = (10, 10, 12, 175)


def con_sombra(img, radio=14, alfa=0.55):
    a = img.getchannel("A").filter(ImageFilter.GaussianBlur(radio)).point(lambda v: int(v * alfa))
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sombra.putalpha(a)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(sombra, (4, 6))
    out.alpha_composite(img)
    return out


def etiqueta(n, texto, sub, x=110, y=100):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    b1 = d.textbbox((0, 0), texto, font=f_titulo)
    w1, h1 = b1[2] - b1[0], b1[3] - b1[1]
    caja1 = (x, y, x + w1 + 44, y + h1 + 32)
    d.rectangle(caja1, fill=CAJA)
    d.rectangle((caja1[0], caja1[1], caja1[0] + 7, caja1[3]), fill=NARANJA)
    d.text((x + 22 - b1[0], y + 16 - b1[1]), texto, font=f_titulo, fill=(255, 255, 255, 255))
    if sub:
        b2 = d.textbbox((0, 0), sub, font=f_sub)
        w2, h2 = b2[2] - b2[0], b2[3] - b2[1]
        cx = (caja1[0] + caja1[2]) // 2
        sx0 = min(max(cx - w2 // 2 - 12, 40), W - 40 - (w2 + 24))
        sy0 = caja1[3] + 6
        d.rectangle((sx0, sy0, sx0 + w2 + 24, sy0 + h2 + 18), fill=CAJA)
        d.text((sx0 + 12 - b2[0], sy0 + 9 - b2[1]), sub, font=f_sub, fill=(255, 255, 255, 255))
    ruta = tmp / f"r_{n:02d}.png"
    con_sombra(img).save(ruta)
    return ruta


def marca():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    t = "INSIDE, UNFORTUNATELY"
    b = d.textbbox((0, 0), t, font=f_marca)
    d.text((W - (b[2] - b[0]) - 60 - b[0], H - (b[3] - b[1]) - 50 - b[1]), t, font=f_marca, fill=(255, 255, 255, 170))
    ruta = tmp / "marca.png"
    img.save(ruta)
    return ruta


ROTULOS = [  # (título, subtítulo, inicio, fin)
    ("Rear Loader", "It eats from the back.", L("This is a rear loader"), L("Up front, the cab")),
    ("Cab", None, L("Up front, the cab"), L("Up front, the cab") + 1.8),
    ("Body", "13–25 cubic yards", L("Depending on the model"), L("And back here")),
    ("Hopper", "About 3 cubic yards. And you.", L("And back here"), L("Above you is the packer")),
    ("Packer", "Two steel panels", L("Above you is the packer"), L("The pump feeding them")),
    ("Hydraulic Pump", "48 gal/min · 2,750 psi", L("The pump feeding them"), L("Every number on this truck")),
    ("Exit", "80 × 67 in", L("Behind you, the opening"), L("The problem isn't space")),
    ("Packing Cycle", "15–17 seconds", L("A full packing cycle"), L("Move one")),
    ("1 · Unsweep", "Up, back, and over you", L("Move one"), L("Move two")),
    ("2 · Unpack", "Down behind the pile", L("Move two"), L("Move three")),
    ("3 · Sweep", "Everything goes to the front", L("Move three"), L("Move four")),
    ("4 · Pack", "Into the body, under pressure", L("Move four"), L("Then the panels reset")),
    ("Reset", "6–8 more seconds", L("Then the panels reset"), L("The crew can stop")),
    ("Controls", "On both sides of the truck", L("The crew can stop"), L("Which would be great news")),
    ("Hopper Floor", "Lower than the body floor", L("And notice the floor"), L("That's on purpose")),
    ("Back Edge", "Higher. On purpose.", L("That's on purpose"), L("So how hard") - 0.1),
    ("Body", "A closed steel box", L("Let's say you missed"), L("It's dark")),
    ("Ejector Panel", "The wall that moves", L("Up front, there's a wall"), L("It's pushed by")),
    ("Telescopic Cylinder", "A tube, inside a tube, inside a tube", L("It's pushed by"), L("As the body fills")),
    ("Tailgate", "Unlocks and lifts", L("The tailgate unlocks"), L("Then the ejector panel")),
    ("Ejector Panel", "Pushes everything out", L("Then the ejector panel"), L("The whole load")),
    ("One Large Mass", None, L("The whole load"), L("At a landfill") - 0.1),
]
capas = [(etiqueta(i, *r[:2]), r[2], r[3]) for i, r in enumerate(ROTULOS)]
capas.append((marca(), 0.0, L("I'm going to go wash")))  # el gancho ya trae su marca; se repite igual

entradas, partes, prev = [], [], "[0:v]"
for i, (ruta, a, b) in enumerate(capas):
    entradas += ["-loop", "1", "-framerate", str(FPS), "-t", f"{TOTAL:.2f}", "-i", str(ruta)]
    k = 1 + i
    if i == len(capas) - 1:
        a = 30.0  # la marca del gancho ya está quemada en sus primeros 30 s
    partes.append(f"[{k}:v]format=rgba,fade=t=in:st={a}:d=0.25:alpha=1,"
                  f"fade=t=out:st={b - 0.25:.2f}:d=0.25:alpha=1[c{i}]")
    partes.append(f"{prev}[c{i}]overlay=0:0:enable='between(t,{a},{b})'[v{i}]")
    prev = f"[v{i}]"
partes.append(f"{prev}fade=t=out:st={TOTAL - 1.0:.2f}:d=1.0[v]")
con_rotulos = tmp / "rotulos.mp4"
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), *entradas,
                "-filter_complex", ";".join(partes), "-map", "[v]", "-t", f"{TOTAL:.2f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(con_rotulos)],
               check=True)
print("rótulos listos", flush=True)

# ---------------------------------------------------------------- efectos sintetizados
rng = np.random.default_rng(11)


def ruido(seg):
    return rng.standard_normal(int(seg * SR)).astype(np.float32)


def env(n, ataque, caida):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(ataque, 1e-4)) * np.exp(-t / caida)


def pasa_bajos(x, alfa):
    from scipy.signal import lfilter
    return lfilter([alfa], [1, alfa - 1], x).astype(np.float32)


def siseo(seg=1.2):
    x = ruido(seg)
    x = x - pasa_bajos(x, 0.05)
    return x * env(len(x), 0.02, seg / 2.5) * 0.3


def golpe(seg=0.9, f=44):
    t = np.arange(int(seg * SR)) / SR
    tono = np.sin(2 * np.pi * f * t * (1 - 0.3 * t)) * env(len(t), 0.002, 0.25)
    return (tono + pasa_bajos(ruido(seg), 0.02) * 2 * env(len(t), 0.001, 0.08)) * 0.8


def zumbido(seg, f=60):
    """Bomba hidráulica trabajando."""
    t = np.arange(int(seg * SR)) / SR
    x = (np.sin(2 * np.pi * f * t) * 0.05 + np.sin(2 * np.pi * 2 * f * t) * 0.02
         + pasa_bajos(ruido(seg), 0.01) * 0.35)
    return x * np.minimum(1, t / 0.4) * np.minimum(1, (seg - t) / 0.4)


pista = np.zeros(int(TOTAL * SR), dtype=np.float32)


def poner(seg, x, vol=1.0):
    i = int(seg * SR)
    f = min(len(pista), i + len(x))
    pista[i:f] += x[: f - i] * vol


for a, b in ((L("Move one"), L("Move two")), (L("Move two"), L("Move three")),
             (L("Move three"), L("Move four")), (L("Move four"), L("Then the panels reset") + 0.5)):
    poner(a, siseo(1.0), 0.6)
    poner(a, zumbido(b - a), 0.7)
poner(L("Move two") + 3.2, golpe(0.8, 50), 0.5)
poner(L("Move four") + 3.5, golpe(1.0, 40), 0.8)
for t in (L("Every time the crew") + 1.0, L("As the body fills") + 1.0, L("So your space") + 1.5):
    poner(t, golpe(1.2, 34), 0.6)  # otra carga que llega, sordo, desde dentro
poner(248.0, siseo(1.6), 0.7)
poner(248.0, zumbido(3.6, 55), 0.6)
poner(250.47, zumbido(5.6, 48), 0.6)
poner(256.6 + 0.95, golpe(1.3, 32), 1.0)  # la masa cae
efx = tmp / "efectos.wav"
with wave.open(str(efx), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(pista, -1, 1) * 32767).astype(np.int16).tobytes())

# ---------------------------------------------------------------- música por bloques (con cruces)
A_ = base / "audio"
musica = [  # (archivo, inicio en el video, fin, volumen)
    (A_ / "musica_7min_a.wav", 29.6, L("Let's say you missed"), 0.5),
    (A_ / "musica_7min_b.wav", L("Let's say you missed") - 0.5, L("Now, the serious part"), 0.5),
    (A_ / "musica_7min_c.wav", L("Now, the serious part") - 0.5, L("So. How long"), 0.45),
    (A_ / "musica_7min_d.wav", L("So. How long") - 0.5, TOTAL, 0.5),
]
ent_a, filt_a, nombres = [], [], []
for j, (arch, a, b, vol) in enumerate(musica):
    ent_a += ["-stream_loop", "-1", "-i", str(arch)]
    k = 3 + j
    dur = b - a + 0.5
    filt_a.append(f"[{k}:a]aresample={SR},atrim=0:{dur:.2f},asetpts=PTS-STARTPTS,volume={vol},"
                  f"afade=t=in:d=0.8,afade=t=out:st={dur - 1.0:.2f}:d=1.0,adelay={int(a * 1000)}:all=1[m{j}]")
    nombres.append(f"[m{j}]")
filt_a.append(f"{''.join(nombres)}amix=inputs={len(nombres)}:normalize=0[mus]")
# narración nueva desde 30 s (lo anterior ya viene en el audio del gancho)
filt_a.append(f"[1:a]aresample={SR},atrim=start=30.0,asetpts=PTS-STARTPTS,adelay=30000:all=1,volume=1.6,"
              "asplit=2[voz][voz_sc]")
filt_a.append("[mus][voz_sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[mus_d]")
filt_a.append(f"[2:a]aresample={SR},volume=0.9[efx]")
filt_a.append(f"[0:a]aresample={SR},atrim=0:30.0,afade=t=out:st=29.4:d=0.6[gancho]")
filt_a.append(f"[gancho][voz][mus_d][efx]amix=inputs=4:normalize=0,alimiter=limit=0.95,"
              f"afade=t=out:st={TOTAL - 1.2:.2f}:d=1.2[a]")
cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(base / "prueba_30s_v5b.mp4"),
       "-i", str(base / "audio" / "narracion_7min.wav"), "-i", str(efx), *ent_a, "-i", str(con_rotulos),
       "-filter_complex", ";".join(filt_a), "-map", f"{3 + len(musica)}:v", "-map", "[a]", "-t", f"{TOTAL:.2f}",
       "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), salida]
subprocess.run(cmd, check=True)
print("listo", salida, f"{TOTAL:.1f} s")
