"""Monta el video 01 v2 completo a partir de la lista de tomas (edl_v2.py).

Lo que todavía no existe sale como marcador (tarjeta oscura que dice qué va ahí), así el video completo
se puede ver desde ya y se va llenando: 3D nuevo (render_v2/nuevo/*.mp4 por tramo) e insertos 2D
(graficos_v2/inserto_<nombre>.mov).

Uso: python montar_v2.py CARPETA_VIDEO SALIDA.mp4 [--sin-audio]
Pistas de audio: 1 inglés, 2 español. Voz + música (mezcla provisional), -14 LUFS.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import edl_v2  # noqa: E402

base, salida = Path(sys.argv[1]), sys.argv[2]
RAIZ = base.parents[1]
FPS, SR, W, H = 30, 48000, 1920, 1080
tmp = Path(tempfile.mkdtemp())
GANCHO = base / "prueba_30s_v5b.mp4"       # el gancho aprobado (se re-renderiza al final)
T_GANCHO = 30.4


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, a)], check=True)


def fuente(nombre, tam, peso):
    f = ImageFont.truetype(str(RAIZ / "identidad" / "fuentes" / nombre), tam)
    f.set_variation_by_name(peso)
    return f


def tarjeta(ruta, arriba, abajo="", sobria=False):
    img = Image.new("RGB", (W, H), (0, 0, 0) if sobria else (22, 26, 34))
    d = ImageDraw.Draw(img)
    if not sobria:
        for x in range(0, W, 80):
            d.line(((x, 0), (x, H)), fill=(30, 36, 46), width=1)
        for y in range(0, H, 80):
            d.line(((0, y), (W, y)), fill=(30, 36, 46), width=1)
    d.text((W / 2, H / 2 - 30), arriba, font=fuente("Merriweather.ttf", 64, "Black"),
           fill=(235, 240, 245), anchor="ms")
    if abajo:
        import textwrap
        for i, renglon in enumerate(textwrap.wrap(abajo, 64)):
            d.text((W / 2, H / 2 + 40 + i * 50), renglon, font=fuente("Roboto.ttf", 36, "Regular"),
                   fill=(150, 165, 185), anchor="ms")
    img.save(ruta)


def clip_imagen(png, dur, out):
    ff("-loop", "1", "-t", f"{dur:.3f}", "-i", png, "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264",
       "-preset", "fast", "-crf", "16", "-r", FPS, out)


def clip_video(arch, desde, dur, out, estirar_fin=0.0):
    """Corta `dur` s desde `desde`; si la fuente no alcanza, los últimos 2.7 s van más lentos."""
    vf = f"trim=start={desde:.4f},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H}:flags=lanczos,setsar=1"
    if estirar_fin > 0:
        corto = dur - estirar_fin          # lo que sí hay en la fuente
        a = corto - 2.7
        vf = (f"trim=start={desde:.4f},setpts=PTS-STARTPTS,scale={W}:{H}:flags=lanczos,setsar=1,split[x][y];"
              f"[x]trim=0:{a:.4f},setpts=PTS-STARTPTS[p];"
              f"[y]trim=start={a:.4f}:end={corto:.4f},setpts=(PTS-STARTPTS)*{(dur - a) / (corto - a):.5f}[q];"
              f"[p][q]concat=n=2:v=1,fps={FPS}")
    vf += f",tpad=stop_mode=clone:stop_duration=2,trim=duration={dur:.4f},format=yuv420p"
    ff("-i", arch, "-an", "-filter_complex" if estirar_fin > 0 else "-vf", vf, "-c:v", "libx264",
       "-preset", "fast", "-crf", "14", "-r", FPS, out)


# ---------------------------------------------------------------- fuentes ya renderizadas
def tramos_prueba():
    trozos = []
    for d in (base / "render_v2" / "piezas").iterdir():
        if (d / "tiempos.json").exists() and (d / "trozo.mp4").exists():
            j = json.loads((d / "tiempos.json").read_text())
            trozos.append((j["inicio"], j["fin"], d / "trozo.mp4"))
    trozos.sort()
    res = []
    for n, (a, b) in enumerate(((731, 1273), (1411, 1784))):
        lista = tmp / f"prueba{n}.txt"
        lista.write_text("".join(f"file '{v.resolve().as_posix()}'\n" for i, _, v in trozos if a <= i <= b))
        ff("-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", tmp / f"prueba{n}.mp4")
        res.append(((a - 1) / 24, (b - 1) / 24 + 1 / 24, tmp / f"prueba{n}.mp4"))
    return res


BORRADOR = [((731 - 1) / 24, 118.65, base / "render_7min" / "tramo_A.mp4"),
            ((3468 - 1) / 24, 155.1, base / "render_7min" / "tramo_B.mp4"),
            ((4612 - 1) / 24, 259.6, base / "render_7min" / "tramo_C.mp4")]


def buscar(lista, t):
    return next(x for x in lista if x[0] - 0.05 <= t < x[1])


# ---------------------------------------------------------------- video
piezas = []
ff("-i", GANCHO, "-an", "-vf", f"fps={FPS},scale={W}:{H},setsar=1,tpad=stop_mode=clone:stop_duration=1,"
   f"trim=duration={T_GANCHO},format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-r", FPS,
   tmp / "gancho.mp4")
piezas.append(tmp / "gancho.mp4")
prueba = tramos_prueba()
faltan = []
for i, d in enumerate(edl_v2.tramos(base)):
    out, dur = tmp / f"t{i:02d}.mp4", d["t1"] - d["t0"]
    f = d["fuente"]
    if f in ("prueba", "borrador"):
        ini, fin, arch = buscar(prueba if f == "prueba" else BORRADOR, d["viejo"])
        clip_video(arch, d["viejo"] - ini, dur, out, estirar_fin=max(0.0, d["viejo"] + dur - fin))
    elif f == "2d" and (base / "graficos_v2" / f"inserto_{d['nombre']}.mov").exists():
        clip_video(base / "graficos_v2" / f"inserto_{d['nombre']}.mov", 0, dur, out)
    elif f == "2d" and d["nombre"] == "promesa":
        clip_video(base / "graficos_v2" / "promesa_v2.mov", 0, dur, out)
    elif f == "nuevo" and (base / "render_v2" / "nuevo" / f"{d['desde'][:20]}.mp4").exists():
        clip_video(base / "render_v2" / "nuevo" / f"{d['desde'][:20]}.mp4", 0, dur, out)
    elif f == "tarjeta":
        tarjeta(tmp / f"t{i}.png", d["texto"], sobria=True)
        clip_imagen(tmp / f"t{i}.png", dur, out)
    else:
        titulo = f"INSERTO 2D: {d['nombre'].upper()}" if f == "2d" else "3D NUEVO (falta render)"
        tarjeta(tmp / f"t{i}.png", titulo, d.get("nota", ""))
        clip_imagen(tmp / f"t{i}.png", dur, out)
        faltan.append((d["t0"], titulo, d.get("nombre") or d.get("nota", "")))
    piezas.append(out)
(tmp / "lista.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in piezas))
ff("-f", "concat", "-safe", "0", "-i", tmp / "lista.txt", "-c", "copy", tmp / "video.mp4")
total = edl_v2.tramos(base)[-1]["t1"]

# ---------------------------------------------------------------- audio provisional: voz + música
musica = [base / "audio" / f"musica_7min_{x}.wav" for x in "abcad"]
entradas, filtro = [], ""
for i, m in enumerate(musica):
    entradas += ["-i", m]
cad = "[0:a]"
for i in range(1, len(musica)):
    filtro += f"{cad}[{i}:a]acrossfade=d=4:c1=tri:c2=tri[m{i}];"
    cad = f"[m{i}]"
filtro += f"{cad}atrim=0:{total:.2f},afade=t=out:st={total - 4:.2f}:d=4[m]"
ff(*entradas, "-filter_complex", filtro, "-map", "[m]", "-ar", SR, "-ac", 2, tmp / "musica.wav")

for idioma in ("en", "es"):
    voz = base / "audio_v2" / f"narracion_{idioma}.wav"
    if idioma == "en":
        voz_f = (f"[0:a]aresample={SR},atrim=start={T_GANCHO}[v1];[3:a]aresample={SR}[g];"
                 f"[v1]adelay={int(T_GANCHO * 1000)}|{int(T_GANCHO * 1000)}[v2];[g][v2]amix=inputs=2:normalize=0[voz];")
        extra = ["-i", base / "audio" / "narracion_30s.wav"]
    else:
        voz_f, extra = f"[0:a]aresample={SR}[voz];", ["-i", base / "audio" / "narracion_30s.wav"]
    filt = (voz_f + f"[voz]apad=whole_dur={total:.2f},volume=1.5,asplit=2[v][vsc];"
            f"[1:a]volume=0.45[mu];[mu][vsc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[md];"
            "[v][md]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    ff("-i", voz, "-i", tmp / "musica.wav", "-f", "lavfi", "-i", "anullsrc", *extra, "-filter_complex", filt,
       "-map", "[a]", "-ar", SR, "-ac", 2, "-t", f"{total:.2f}", tmp / f"mezcla_{idioma}.wav")

ff("-i", tmp / "video.mp4", "-i", tmp / "mezcla_en.wav", "-i", tmp / "mezcla_es.wav",
   "-map", "0:v", "-map", "1:a", "-map", "2:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
   "-metadata:s:a:0", "language=eng", "-metadata:s:a:0", "title=English",
   "-metadata:s:a:1", "language=spa", "-metadata:s:a:1", "title=Español", "-shortest", salida)
print("listo", salida, f"{total:.1f} s")
for t, a, b in faltan:
    print(f"  falta {int(t // 60)}:{t % 60:04.1f} {a} {b[:50]}")
