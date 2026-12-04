"""Une los pedazos de un motor en un solo mp4 y revisa que no haya cortes.

Uso: python3 scripts/unir_y_revisar.py PIEZAS MOTOR SEGUNDOS SALIDA

- PIEZAS/trozo-MOTOR-NN/ trae trozo.mp4, tiempos.json y render.log de cada trabajo.
- Une con el concat de ffmpeg sin recodificar (-c copy).
- Revisa: que el total de cuadros sea el esperado, y que el parecido (SSIM)
  entre el ultimo cuadro de un pedazo y el primero del siguiente sea como el
  de cualquier otro par de cuadros vecinos. Un corte o salto se veria como un
  SSIM mucho mas bajo justo en la union.
- Imprime un resumen en markdown (va al resumen de la corrida) y guarda
  SALIDA/video.mp4, SALIDA/resumen.json y los tiempos de cada pedazo.
"""
import glob
import json
import os
import re
import shutil
import statistics as st
import subprocess
import sys

piezas, motor, segundos, salida = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
FPS = 30
esperado = int(segundos * FPS)
os.makedirs(salida, exist_ok=True)


def correr(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def contar(ruta):
    r = correr(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", ruta])
    return int(r.stdout.strip())


carpetas = sorted(glob.glob(os.path.join(piezas, f"trozo-{motor}-*")))
trozos, faltan = [], []
for c in carpetas:
    mp4, tj = os.path.join(c, "trozo.mp4"), os.path.join(c, "tiempos.json")
    if os.path.exists(mp4) and os.path.exists(tj):
        with open(tj) as fh:
            trozos.append((mp4, json.load(fh)))
    else:
        faltan.append(os.path.basename(c))
trozos.sort(key=lambda x: x[1]["inicio"])

print(f"## Motor: {motor}\n")
if faltan:
    print(f"**Pedazos sin video (fallaron):** {', '.join(faltan)}\n")
if not trozos:
    print("No hay pedazos para unir.")
    sys.exit(1)

# ------------------------------------------------------------------- tiempos
todos = [t for _, j in trozos for t in j["por_cuadro_s"]]
sin_primero = [t for _, j in trozos for t in j["por_cuadro_s"][1:]]
prep = [j["preparacion_s"] for _, j in trozos]
pared = [j["preparacion_s"] + j["render_total_s"] for _, j in trozos]
media = st.mean(sin_primero or todos)
print("| Dato | Valor |\n|---|---|")
print(f"| Blender | {trozos[0][1].get('version_blender')} |")
print(f"| Cuadros renderizados | {len(todos)} de {esperado} |")
print(f"| Segundos por cuadro (mediana) | {st.median(todos):.2f} |")
print(f"| Segundos por cuadro (promedio, sin el 1er cuadro de cada trabajo) | {media:.2f} |")
print(f"| Primer cuadro de cada trabajo (promedio, incluye compilar shaders) | {st.mean(j['por_cuadro_s'][0] for _, j in trozos):.2f} |")
print(f"| Preparar la escena por trabajo (promedio) | {st.mean(prep):.1f} s |")
print(f"| Trabajo mas largo (solo Blender) | {max(pared) / 60:.1f} min |")

# 6 minutos = 10,800 cuadros
horas_6min = 10800 * media / 3600
print(f"| Video de 6 min (10,800 cuadros) en 1 maquina | {horas_6min:.1f} h |")
for n in (10, 20):
    print(f"| ...repartido en {n} trabajos | {horas_6min / n:.2f} h por trabajo |")
print()

# ---------------------------------------------------------------------- unir
lista = os.path.join(salida, "lista.txt")
with open(lista, "w") as fh:
    for mp4, _ in trozos:
        fh.write(f"file '{os.path.abspath(mp4)}'\n")
video = os.path.join(salida, "video.mp4")
correr(["ffmpeg", "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", lista,
        "-c", "copy", "-movflags", "+faststart", video])
os.remove(lista)
total = contar(video)
r = correr(["ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "csv=p=0", video])
dur = float(r.stdout.strip())

# Cuadros repetidos o perdidos en las uniones: los tiempos de presentacion
# deben avanzar exactamente 1/30 s en cada cuadro.
r = correr(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "frame=pts_time", "-of", "csv=p=0", video])
pts = [float(x.strip(",")) for x in r.stdout.split() if x.strip(",")]
saltos = [i for i in range(1, len(pts)) if abs((pts[i] - pts[i - 1]) - 1 / FPS) > 0.25 / FPS]

# SSIM de cada cuadro contra el siguiente
log_ssim = salida.replace("\\", "/") + "/ssim.log"  # "/" para que el filtro de ffmpeg no lo lea como escape
subprocess.run(["ffmpeg", "-hide_banner", "-i", video, "-i", video, "-filter_complex",
                "[1:v]trim=start_frame=1,setpts=PTS-STARTPTS[b];[0:v][b]ssim=stats_file=" + log_ssim,
                "-f", "null", "-"], check=True, capture_output=True)
ssim = {}
with open(log_ssim) as fh:
    for linea in fh:
        m = re.search(r"n:(\d+).*All:([0-9.]+)", linea)
        if m:
            ssim[int(m.group(1))] = float(m.group(2))  # par (n, n+1), n desde 1
os.remove(log_ssim)

uniones = []
for mp4, j in trozos[:-1]:
    n = j["fin"]  # ultimo cuadro del pedazo; el par (n, n+1) cruza la union
    if n in ssim:
        vecinos = [ssim[k] for k in range(n - 10, n + 11) if k != n and k in ssim]
        ref = st.median(vecinos)
        uniones.append(dict(cuadro=n, ssim=ssim[n], mediana_vecinos=ref,
                            caida=ref - ssim[n]))
peor = max(uniones, key=lambda u: u["caida"]) if uniones else None
corte = bool(peor and peor["caida"] > 0.02)

print("| Union | Valor |\n|---|---|")
print(f"| Cuadros en el video unido | {total} (esperados {len(todos)}) |")
print(f"| Duracion | {dur:.2f} s |")
print(f"| Saltos de tiempo entre cuadros | {len(saltos)} |")
if peor:
    print(f"| Peor union (cuadro {peor['cuadro']} a {peor['cuadro'] + 1}) | SSIM {peor['ssim']:.4f} vs {peor['mediana_vecinos']:.4f} de sus vecinos |")
print(f"| SSIM minimo en todo el video | {min(ssim.values()):.4f} |")
veredicto = "SIN cortes" if (total == len(todos) and not saltos and not corte) else "REVISAR: posible corte"
print(f"| Veredicto | **{veredicto}** |\n")

for mp4, j in trozos:
    destino = os.path.join(salida, "tiempos", f"{j['motor']}-{j['inicio']:04d}-{j['fin']:04d}.json")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    shutil.copy(os.path.join(os.path.dirname(mp4), "tiempos.json"), destino)

with open(os.path.join(salida, "resumen.json"), "w") as fh:
    json.dump(dict(motor=motor, esperado=esperado, renderizados=len(todos),
                   en_video=total, duracion_s=dur, s_por_cuadro_mediana=st.median(todos),
                   s_por_cuadro_promedio=media, preparacion_s_promedio=st.mean(prep),
                   trabajo_mas_largo_min=max(pared) / 60, horas_6min_1maquina=horas_6min,
                   saltos=len(saltos), uniones=uniones, veredicto=veredicto,
                   faltan=faltan), fh, indent=1)

if total != len(todos) or faltan:
    sys.exit(1)
