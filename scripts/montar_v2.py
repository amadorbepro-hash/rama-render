"""Monta el video 01 v2 completo a partir de la lista de tomas (edl_v2.py).

Pasos:
  1. cada tramo 3D sale de su fuente (prueba, borrador, o el 3D nuevo de Modal: render_v2/piezas_nuevo)
  2. de los tramos vecinos se sacan los cuadros de entrada/salida de cada inserto 2D
     (graficos_v2/insertos/<nombre>_antes.png / _despues.png) y se renderizan los insertos que falten
  3. encima del 3D va la capa de datos (capa_v2.py)
  4. audio: voz (EN / ES) + música + efectos (sfx_v2.py), -14 LUFS, dos pistas
Lo que todavía no existe sale como tarjeta oscura que dice qué va ahí.

Uso: python montar_v2.py CARPETA_VIDEO SALIDA.mp4 [--insertos] [--capa]
  --insertos  vuelve a renderizar todos los insertos 2D (si no, solo los que faltan)
  --capa      vuelve a renderizar la capa de datos (si no, usa la guardada en render_v2/montaje)
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import edl_v2  # noqa: E402

base, salida = Path(sys.argv[1]), sys.argv[2]
REHACER_INS, REHACER_CAPA = "--insertos" in sys.argv, "--capa" in sys.argv
RAIZ = base.parents[1]
SCRIPTS = Path(__file__).parent
FPS, SR, W, H = 30, 48000, 1920, 1080
tmp = Path(tempfile.mkdtemp())
CACHE = base / "render_v2" / "montaje"
CACHE.mkdir(parents=True, exist_ok=True)
GANCHO = base / "prueba_30s_v5b.mp4"       # el gancho aprobado
T_GANCHO = 30.4
SALIDAS = {"fuerza": 1.2, "sobrevivio": 1.1}


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, a)], check=True)


def fuente(nombre, tam, peso):
    f = ImageFont.truetype(str(RAIZ / "identidad" / "fuentes" / nombre), tam)
    f.set_variation_by_name(peso)
    return f


def tarjeta(ruta, arriba, abajo="", sobria=False):
    img = Image.new("RGB", (W, H), (0, 0, 0) if sobria else (22, 26, 34))
    d = ImageDraw.Draw(img)
    d.text((W / 2, H / 2 - 30 + (30 if sobria else 0)), arriba, font=fuente("Merriweather.ttf", 64, "Black"),
           fill=(235, 240, 245), anchor="ms")
    if abajo:
        import textwrap
        for i, renglon in enumerate(textwrap.wrap(abajo, 64)):
            d.text((W / 2, H / 2 + 40 + i * 50), renglon, font=fuente("Roboto.ttf", 36, "Regular"),
                   fill=(150, 165, 185), anchor="ms")
    img.save(ruta)


def clip_imagen(png, dur, out, fundido=0.0):
    vf = f"fps={FPS},format=yuv420p"
    if fundido:
        vf += f",fade=t=in:d={fundido},fade=t=out:st={dur - fundido:.3f}:d={fundido}"
    ff("-loop", "1", "-t", f"{dur:.3f}", "-i", png, "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "16",
       "-r", FPS, out)


def clip_video(arch, desde, dur, out, estirar_fin=0.0):
    """Corta `dur` s desde `desde`; si la fuente no alcanza, los últimos 2.7 s van más lentos."""
    vf = f"trim=start={desde:.4f},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H}:flags=lanczos,setsar=1"
    if estirar_fin > 0:
        corto = dur - estirar_fin          # lo que sí hay en la fuente
        a = max(0.0, corto - 2.7)
        vf = (f"trim=start={desde:.4f},setpts=PTS-STARTPTS,scale={W}:{H}:flags=lanczos,setsar=1,split[x][y];"
              f"[x]trim=0:{max(a, 0.04):.4f},setpts=PTS-STARTPTS[p];"
              f"[y]trim=start={a:.4f}:end={corto:.4f},setpts=(PTS-STARTPTS)*{(dur - a) / max(0.1, corto - a):.5f}[q];"
              f"[p][q]concat=n=2:v=1,fps={FPS}")
    vf += f",tpad=stop_mode=clone:stop_duration=3,trim=duration={dur:.4f},format=yuv420p"
    ff("-i", arch, "-an", "-filter_complex" if estirar_fin > 0 else "-vf", vf, "-c:v", "libx264",
       "-preset", "fast", "-crf", "14", "-r", FPS, out)


# ---------------------------------------------------------------- fuentes ya renderizadas
def tiras(carpeta, nombre):
    """Las piezas de Modal (tiempos.json + trozo.mp4) juntas en tiras continuas: [(seg0, seg1, mp4)]."""
    trozos = []
    if not carpeta.exists():
        return []
    for d in carpeta.rglob("tiempos.json"):
        if (d.parent / "trozo.mp4").exists():
            j = json.loads(d.read_text())
            trozos.append((j["inicio"], j["fin"], d.parent / "trozo.mp4"))
    trozos.sort()
    grupos = []
    for t in trozos:
        if grupos and t[0] == grupos[-1][-1][1] + 1:
            grupos[-1].append(t)
        else:
            grupos.append([t])
    res = []
    for g in grupos:
        a, b = g[0][0], g[-1][1]
        out = CACHE / f"{nombre}_{a:05d}_{b:05d}.mp4"
        if not out.exists():
            lista = tmp / f"{nombre}_{a}.txt"
            lista.write_text("".join(f"file '{v.resolve().as_posix()}'\n" for _, _, v in g))
            ff("-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", out)
        res.append(((a - 1) / 24, b / 24, out))
    return res


BORRADOR = [((731 - 1) / 24, 118.65, base / "render_7min" / "tramo_A.mp4"),
            ((3468 - 1) / 24, 155.1, base / "render_7min" / "tramo_B.mp4"),
            ((4612 - 1) / 24, 259.6, base / "render_7min" / "tramo_C.mp4")]


def buscar(lista, t):
    return next((x for x in lista if x[0] - 0.05 <= t < x[1]), None)


# ---------------------------------------------------------------- 1. tramos 3D (sin capa)
TR = edl_v2.tramos(base)
prueba = tiras(base / "render_v2" / "piezas", "prueba")
nuevo = tiras(base / "render_v2" / "piezas_nuevo", "nuevo")
crudo, faltan = {}, []
for i, d in enumerate(TR):
    f, dur = d["fuente"], d["t1"] - d["t0"]
    out = tmp / f"crudo{i:02d}.mp4"
    if f in ("prueba", "borrador"):
        ini, fin, arch = buscar(prueba if f == "prueba" else BORRADOR, d["viejo"])
        clip_video(arch, d["viejo"] - ini, dur, out, estirar_fin=max(0.0, d["viejo"] + dur - fin))
        crudo[i] = out
    elif f == "nuevo":
        x = buscar(nuevo, d["t0"])
        if x:
            ini, fin, arch = x
            clip_video(arch, d["t0"] - ini, dur, out, estirar_fin=max(0.0, d["t1"] - fin))
            crudo[i] = out
        else:
            tarjeta(tmp / f"t{i}.png", "3D NUEVO (falta render)", d.get("nota", ""))
            clip_imagen(tmp / f"t{i}.png", dur, out)
            crudo[i] = out
            faltan.append((d["t0"], "3D nuevo", d.get("nota", "")))


# ---------------------------------------------------------------- 2. insertos 2D
def cuadro(mp4, cual, png):
    if cual == "ultimo":
        ff("-sseof", "-0.1", "-i", mp4, "-frames:v", 1, "-update", 1, png)
    else:
        ff("-i", mp4, "-frames:v", 1, png)


carpeta_ins = base / "graficos_v2" / "insertos"
carpeta_ins.mkdir(parents=True, exist_ok=True)
for i, d in enumerate(TR):
    if d["fuente"] != "2d" or d["nombre"] == "promesa":
        continue
    n = d["nombre"]
    if i - 1 in crudo and n != "sobrevivio":          # sobrevivio entra desde el corte a negro
        cuadro(crudo[i - 1], "ultimo", carpeta_ins / f"{n}_antes.png")
    elif n == "sobrevivio":
        Image.new("RGB", (W, H), (0, 0, 0)).save(carpeta_ins / f"{n}_antes.png")
    if i + 1 in crudo:
        cuadro(crudo[i + 1], "primero", carpeta_ins / f"{n}_despues.png")
    mov = base / "graficos_v2" / f"inserto_{n}.mov"
    if REHACER_INS or not mov.exists():
        print("inserto", n, flush=True)
        subprocess.run([sys.executable, str(SCRIPTS / f"inserto_{n}.py"), str(base)], check=True)

# ---------------------------------------------------------------- 3. capa encima del 3D y piezas finales
piezas = []
ff("-i", GANCHO, "-an", "-vf", f"fps={FPS},scale={W}:{H},setsar=1,tpad=stop_mode=clone:stop_duration=1,"
   f"trim=duration={T_GANCHO},format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-r", FPS,
   tmp / "gancho.mp4")
piezas.append(tmp / "gancho.mp4")
t_negro = next(d for d in TR if d.get("nombre") == "sobrevivio")["t0"]
for i, d in enumerate(TR):
    out, dur = tmp / f"t{i:02d}.mp4", d["t1"] - d["t0"]
    f = d["fuente"]
    if i in crudo:
        capa = CACHE / f"capa_{i:02d}_{d['t0']:.2f}.mov"
        if REHACER_CAPA or not capa.exists():
            print("capa", i, f"{d['t0']:.1f}-{d['t1']:.1f}", flush=True)
            subprocess.run([sys.executable, str(SCRIPTS / "capa_v2.py"), str(base), f"{d['t0']:.4f}",
                            f"{d['t1']:.4f}", str(capa)], check=True)
        fx = ""
        if abs(d["t1"] - t_negro) < 0.01:      # "After that, it's not up to you anymore." -> negro
            fx = f",fade=t=out:st={dur - 0.75:.3f}:d=0.6"
        if i == len(TR) - 1:
            fx = f",fade=t=out:st={dur - 1.2:.3f}:d=1.2"
        ff("-i", crudo[i], "-i", capa, "-filter_complex",
           f"[1:v]format=rgba[c];[0:v][c]overlay=eof_action=pass:format=auto{fx},format=yuv420p",
           "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-r", FPS, "-t", f"{dur:.4f}", out)
    elif f == "2d":
        mov = base / "graficos_v2" / (f"inserto_{d['nombre']}.mov" if d["nombre"] != "promesa" else "promesa_v2.mov")
        clip_video(mov, 0, dur, out)
    elif f == "tarjeta":
        tarjeta(tmp / f"t{i}.png", d["texto"], sobria=True)
        clip_imagen(tmp / f"t{i}.png", dur, out, fundido=0.3)
    piezas.append(out)
(tmp / "lista.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in piezas))
ff("-f", "concat", "-safe", "0", "-i", tmp / "lista.txt", "-c", "copy", tmp / "video.mp4")
total = TR[-1]["t1"]

# ---------------------------------------------------------------- 4. audio: voz + música + efectos
L = {x["texto"][:30]: x for x in json.loads((base / "audio_v2" / "tiempos_en.json").read_text(encoding="utf-8"))["lineas"]}
serio0 = next(d for d in TR if d["fuente"] == "tarjeta")["t0"]
serio1 = next(d["t0"] for d in TR if d.get("desde", "").startswith("So. How long"))
musica = [base / "audio" / f"musica_7min_{x}.wav" for x in "abcad"]
entradas, filtro = [], ""
for i, m in enumerate(musica):
    entradas += ["-i", m]
cad = "[0:a]"
for i in range(1, len(musica)):
    filtro += f"{cad}[{i}:a]acrossfade=d=4:c1=tri:c2=tri[m{i}];"
    cad = f"[m{i}]"
# bloque serio: la música baja casi a nada; al volver, sube despacio. Corte a negro: silencio 1.5 s.
def hueco(a, b, nivel, rampa_in, rampa_out):
    """volume de ffmpeg: baja a `nivel` entre a y b, con rampas antes de a y después de b."""
    return (f"volume='1-{1 - nivel:.2f}*min(1,max(0,(t-{a - rampa_in:.2f})/{rampa_in}))"
            f"*min(1,max(0,({b + rampa_out:.2f}-t)/{rampa_out}))':eval=frame")


filtro += (f"{cad}atrim=0:{total:.2f},{hueco(serio0, serio1, 0.12, 1.5, 2.0)},"
           f"{hueco(t_negro - 0.6, t_negro + 0.8, 0.15, 0.4, 1.0)},afade=t=out:st={total - 4:.2f}:d=4[m]")
ff(*entradas, "-filter_complex", filtro, "-map", "[m]", "-ar", SR, "-ac", 2, tmp / "musica.wav")
sfx = CACHE / "sfx.wav"
subprocess.run([sys.executable, str(SCRIPTS / "sfx_v2.py"), str(base), str(sfx), f"{total:.2f}"], check=True)

for idioma in ("en", "es"):
    voz = base / "audio_v2" / f"narracion_{idioma}.wav"
    if idioma == "en":
        voz_f = (f"[0:a]aresample={SR},atrim=start={T_GANCHO}[v1];[3:a]aresample={SR}[g];"
                 f"[v1]adelay={int(T_GANCHO * 1000)}|{int(T_GANCHO * 1000)}[v2];[g][v2]amix=inputs=2:normalize=0[voz];")
    else:
        voz_f = f"[0:a]aresample={SR}[voz];"
    filt = (voz_f + f"[voz]apad=whole_dur={total:.2f},volume=1.5,asplit=2[v][vsc];"
            f"[1:a]volume=0.45[mu];[mu][vsc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[md];"
            f"[4:a]volume=1.0[fx];"
            "[v][md][fx]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    ff("-i", voz, "-i", tmp / "musica.wav", "-f", "lavfi", "-i", "anullsrc", "-i",
       base / "audio" / "narracion_30s.wav", "-i", sfx, "-filter_complex", filt,
       "-map", "[a]", "-ar", SR, "-ac", 2, "-t", f"{total:.2f}", tmp / f"mezcla_{idioma}.wav")

ff("-i", tmp / "video.mp4", "-i", tmp / "mezcla_en.wav", "-i", tmp / "mezcla_es.wav",
   "-map", "0:v", "-map", "1:a", "-map", "2:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
   "-metadata:s:a:0", "language=eng", "-metadata:s:a:0", "title=English",
   "-metadata:s:a:1", "language=spa", "-metadata:s:a:1", "title=Español", "-shortest", salida)
shutil.rmtree(tmp, ignore_errors=True)
print("listo", salida, f"{total:.1f} s")
for t, a, b in faltan:
    print(f"  falta {int(t // 60)}:{t % 60:04.1f} {a} {b[:50]}")
