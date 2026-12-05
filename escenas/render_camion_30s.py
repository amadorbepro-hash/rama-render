"""Renderiza un rango de cuadros de la prueba de 30 s en GitHub Actions.

    blender -b --python-exit-code 1 -P escenas/render_camion_30s.py -- \
        --assets assets --inicio 1 --fin 60 --salida out/frames --tiempos out/tiempos.json

Escribe tiempos.json con el mismo formato que escenas/prueba.py, para que
scripts/unir_y_revisar.py una los pedazos.
"""
import argparse
import json
import os
import sys
import time

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--assets", required=True)
    p.add_argument("--inicio", type=int, required=True)
    p.add_argument("--fin", type=int, required=True)
    p.add_argument("--salida", default="out/frames")
    p.add_argument("--tiempos", default="out/tiempos.json")
    p.add_argument("--muestras", type=int, default=16)
    p.add_argument("--porcentaje", type=int, default=100)
    return p.parse_args(argv)


def main():
    a = args()
    t0 = time.perf_counter()
    import addon_utils
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    # Escena vacía.
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    import camion_30s
    sc = camion_30s.armar(os.path.abspath(a.assets))
    r = sc.render
    sc.eevee.taa_render_samples = a.muestras
    r.resolution_percentage = a.porcentaje
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.compression = 15
    r.filepath = os.path.join(os.path.abspath(a.salida), "f_####")
    sc.frame_start, sc.frame_end = a.inicio, a.fin
    # La cámara activa la eligen los marcadores; poner la correcta para el primer cuadro.
    marcas = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    previas = [m for m in marcas if m.frame <= a.inicio]
    if previas:
        sc.camera = previas[-1].camera
    preparacion = time.perf_counter() - t0
    print(f"Escena lista en {preparacion:.1f} s; motor {r.engine}", flush=True)

    tiempos, marca = [], {}
    bpy.app.handlers.render_pre.append(lambda *_: marca.__setitem__("t", time.perf_counter()))

    def escrito(scn, *_):
        dt = time.perf_counter() - marca["t"]
        tiempos.append(dt)
        print(f"Cuadro {scn.frame_current}: {dt:.2f} s", flush=True)

    bpy.app.handlers.render_write.append(escrito)
    t1 = time.perf_counter()
    bpy.ops.render.render(animation=True)
    total = time.perf_counter() - t1
    os.makedirs(os.path.dirname(os.path.abspath(a.tiempos)), exist_ok=True)
    with open(a.tiempos, "w") as fh:
        json.dump(dict(motor="eevee", inicio=a.inicio, fin=a.fin, cuadros=len(tiempos),
                       preparacion_s=preparacion, render_total_s=total, por_cuadro_s=tiempos,
                       version_blender=bpy.app.version_string), fh, indent=1)
    print(f"Render: {len(tiempos)} cuadros en {total:.1f} s", flush=True)
    if len(tiempos) != a.fin - a.inicio + 1:
        raise RuntimeError("Faltan cuadros")


main()
