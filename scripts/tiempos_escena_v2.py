"""Escribe render/escenas/tiempos_v2.json: tiempos de la voz v2 para la escena 3D (que corre en Modal y no
ve la carpeta del video) y los pares (segundo del borrador -> segundo de la v2) para recorrer lo del borrador.

Uso: python tiempos_escena_v2.py CARPETA_VIDEO
"""
import json
import sys
from pathlib import Path

base = Path(sys.argv[1])
nuevas = json.loads((base / "audio_v2" / "tiempos_en.json").read_text(encoding="utf-8"))["lineas"]
viejas = json.loads((base / "tiempos_7min.json").read_text(encoding="utf-8"))["lineas"]
pares = [(0.0, 0.0), (30.4, 30.4)]
for x in nuevas:
    v = next((y for y in viejas if y["texto"][:30] == x["texto"][:30]), None)
    if v and v["t"] > 30.3:
        pares += [(v["t"], x["t"]), (v["fin"], x["fin"])]
pares = sorted(set((round(a, 3), round(b, 3)) for a, b in pares))
for (a0, b0), (a1, b1) in zip(pares, pares[1:]):
    assert a1 > a0 and b1 > b0, ((a0, b0), (a1, b1))
lineas = [{"t": x["t"], "fin": x["fin"], "texto": x["texto"][:60]} for x in nuevas]
salida = Path(__file__).parents[1] / "escenas" / "tiempos_v2.json"
salida.write_text(json.dumps({"pares": pares, "lineas": lineas}, ensure_ascii=False, indent=0), encoding="utf-8")
print(salida, len(pares), "pares", len(lineas), "lineas")
