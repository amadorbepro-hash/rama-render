"""Arma una ficha y guarda la escena armada en un .blend (para sacar las fotos de la vista previa en procesos
separados: en la PC de 512 MB de VRAM, un proceso no aguanta varias fotos distintas de la escena completa).

    blender -b -P escenas/guardar_ficha_blend.py -- FICHA.json SALIDA.blend
Deja SALIDA.blend.log con "FIN OK" o el error. Las fotos: escenas/foto_de_blend.py."""
import os
import sys
import time
import traceback

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)


def main():
    ficha_ruta, salida = sys.argv[sys.argv.index("--") + 1:][:2]
    log = open(salida + ".log", "w", encoding="utf-8")
    try:
        t0 = time.time()
        sys.stdout = log   # los tiempos de armado que imprime desde_ficha quedan en el .log
        import addon_utils

        addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        import desde_ficha

        ficha = desde_ficha.leer(ficha_ruta)
        desde_ficha.FPS = ficha.get("fps", 24)
        if os.environ.get("RANGOS"):   # "a-b c-d": arma solo las zonas de esos cuadros (en la PC no cabe todo)
            desde_ficha.RANGOS = [tuple(int(x) for x in r.split("-")) for r in os.environ["RANGOS"].split()]
        desde_ficha.armar(os.path.join(AQUI, "..", "assets"), ficha)
        bpy.ops.wm.save_as_mainfile(filepath=salida, compress=False)
        print(f"armado y guardado en {time.time() - t0:.0f} s", file=log)
        print("FIN OK", file=log, flush=True)
    except Exception:
        print(traceback.format_exc(), file=log)
        print("FIN ERROR", file=log, flush=True)
        sys.exit(1)


main()
