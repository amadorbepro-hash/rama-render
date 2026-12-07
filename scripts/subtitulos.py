"""Subtítulos .srt para YouTube a partir de los tiempos de la voz.

Uso: python subtitulos.py TIEMPOS.json SALIDA.srt [GANCHO.json]
GANCHO.json (opcional) = audio/lineas_30s.json, para las frases de 0-30 s que no están en TIEMPOS.
Frases largas se parten en bloques de máximo 2 renglones de 42 caracteres, repartiendo el tiempo
según el largo del texto.
"""
import json
import sys
import textwrap


def hms(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def bloques(texto):
    renglones = textwrap.wrap(texto, 42)
    return [" \n".join(renglones[i:i + 2]).replace(" \n", "\n") for i in range(0, len(renglones), 2)]


lineas = json.load(open(sys.argv[1], encoding="utf-8"))["lineas"]
if len(sys.argv) > 3:
    lineas = json.load(open(sys.argv[3], encoding="utf-8"))["lineas"] + lineas
lineas = sorted(lineas, key=lambda x: x["t"])
n, salida = 0, []
for ln in lineas:
    partes = bloques(ln["texto"])
    total = sum(len(p) for p in partes)
    t = ln["t"]
    for p in partes:
        dur = (ln["fin"] - ln["t"]) * len(p) / total
        n += 1
        salida.append(f"{n}\n{hms(t)} --> {hms(t + dur)}\n{p}\n")
        t += dur
open(sys.argv[2], "w", encoding="utf-8").write("\n".join(salida))
print(sys.argv[2], n, "bloques")
