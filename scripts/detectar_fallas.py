"""Busca cuadros fallados sueltos en un video: 1 o 2 cuadros que no se parecen a sus vecinos
mientras los vecinos de antes y de después sí se parecen entre sí (un corte de cámara no cumple eso).

    python3 scripts/detectar_fallas.py VIDEO.mp4 [PRIMER_CUADRO]

Imprime los números de cuadro fallados (contando desde PRIMER_CUADRO, 1 por defecto), uno por línea.
En Modal (T4) salieron al azar algunos cuadros con el fondo en vez del camión en rayos X.
"""
import subprocess
import sys

import numpy as np

ANCHO, ALTO = 160, 90


def cuadros(video):
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", f"scale={ANCHO}:{ALTO},format=gray",
                            "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(crudo, np.uint8).reshape(-1, ALTO, ANCHO).astype(np.float32)


def fallas(f, umbral_lejos=18.0, umbral_cerca=0.45):
    """Cuadro(s) i..i+k-1 fallan si d(i-1, i+k) es mucho menor que d(i-1, i) y d(i+k-1, i+k)."""
    d = lambda a, b: float(np.abs(f[a] - f[b]).mean())  # noqa: E731
    malos = set()
    for k in (1, 2):
        for i in range(1, len(f) - k):
            antes, despues = i - 1, i + k
            puente = d(antes, despues)
            entrada, salida = d(antes, i), d(i + k - 1, despues)
            if min(entrada, salida) > umbral_lejos and puente < umbral_cerca * min(entrada, salida):
                malos.update(range(i, i + k))
    return sorted(malos)


if __name__ == "__main__":
    primero = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    for n in fallas(cuadros(sys.argv[1])):
        print(n + primero)
