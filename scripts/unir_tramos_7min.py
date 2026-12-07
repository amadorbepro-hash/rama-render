"""Une los pedazos de Modal (modo rangos) en un video por tramo del borrador de 7 min.

Uso: python unir_tramos_7min.py CARPETA_PIEZAS CARPETA_SALIDA
Cada pedazo trae tiempos.json con su primer y último cuadro; se ordenan y se reparten así:
  tramo_A 731-2848, tramo_B 3468-3722, tramo_C 4613-6231 (24 fps, ver escenas/camion_7min.py).
Avisa si falta algún cuadro.
"""
import json
import subprocess
import sys
from pathlib import Path

TRAMOS = {"tramo_A": (731, 2848), "tramo_B": (3468, 3722), "tramo_C": (4613, 6231)}
piezas, salida = Path(sys.argv[1]), Path(sys.argv[2])
salida.mkdir(parents=True, exist_ok=True)
trozos = []
for d in piezas.iterdir():
    t, v = d / "tiempos.json", d / "trozo.mp4"
    if t.exists() and v.exists():
        j = json.loads(t.read_text())
        trozos.append((j["inicio"], j["fin"], v))
trozos.sort()
for nombre, (a, b) in TRAMOS.items():
    mios = [x for x in trozos if a <= x[0] <= b]
    cubiertos = sorted(f for i, f2, _ in mios for f in range(i, f2 + 1))
    faltan = sorted(set(range(a, b + 1)) - set(cubiertos))
    if faltan:
        print(f"{nombre}: FALTAN {len(faltan)} cuadros, p. ej. {faltan[:5]}")
    lista = salida / f"{nombre}.txt"
    lista.write_text("".join(f"file '{v.resolve().as_posix()}'\n" for _, _, v in mios))
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(lista), "-c", "copy", str(salida / f"{nombre}.mp4")], check=True)
    print(f"{nombre}: {len(mios)} pedazos, cuadros {a}-{b}")
