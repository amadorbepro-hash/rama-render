"""Mete silencios en una narración ya hecha y corre los tiempos de las líneas que siguen.

Sirve para dar aire a un inserto 2D sin volver a generar la voz.
Uso: python alargar_pausas.py VOZ.wav TIEMPOS.json SEG:DUR [SEG:DUR ...]
  SEG = segundo (en la voz original) donde se mete el silencio; DUR = segundos de silencio.
Guarda una copia de los originales como *_sin_pausas.* (solo la primera vez) y reescribe VOZ y TIEMPOS.
"""
import json
import shutil
import sys
import wave
from pathlib import Path

import numpy as np

voz, tiempos = Path(sys.argv[1]), Path(sys.argv[2])
cortes = sorted((float(a), float(b)) for a, b in (x.split(":") for x in sys.argv[3:]))
for p in (voz, tiempos):
    copia = p.with_name(p.stem + "_sin_pausas" + p.suffix)
    if not copia.exists():
        shutil.copy(p, copia)

with wave.open(str(voz)) as w:
    params = w.getparams()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, params.nchannels)
sr = params.framerate
partes, previo = [], 0
for seg, dur in cortes:
    i = int(seg * sr)
    partes += [x[previo:i], np.zeros((int(dur * sr), params.nchannels), np.int16)]
    previo = i
partes.append(x[previo:])
with wave.open(str(voz), "wb") as w:
    w.setparams(params)
    w.writeframes(np.concatenate(partes).tobytes())

datos = json.loads(tiempos.read_text(encoding="utf-8"))
for ln in datos["lineas"]:
    t0, t1 = ln["t"], ln["fin"]
    ln["t"] = round(t0 + sum(d for s, d in cortes if s <= t0), 3)
    ln["fin"] = round(t1 + sum(d for s, d in cortes if s < t1), 3)
if "total" in datos:
    datos["total"] = round(datos["total"] + sum(d for _, d in cortes), 3)
tiempos.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
print("listo", voz, "+", sum(d for _, d in cortes), "s")
