"""Saca la foto del medio de cada toma desde un .blend guardado con guardar_ficha_blend.py.

    blender -b SALIDA.blend -P escenas/foto_de_blend.py -- FICHA.json CARPETA [--porcentaje 33] [--muestras 16] id1,id2,...
Escribe CARPETA/toma_ID.png, CARPETA/fotos.log (con tiempos por foto) y CARPETA/avisos_ID.json."""
import argparse
import json
import os
import sys
import time
import traceback

import bpy
from bpy_extras.object_utils import world_to_camera_view

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("ficha")
    p.add_argument("salida")
    p.add_argument("ids")
    p.add_argument("--porcentaje", type=int, default=33)
    p.add_argument("--muestras", type=int, default=16)
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    os.makedirs(a.salida, exist_ok=True)
    log = open(os.path.join(a.salida, "fotos.log"), "a", encoding="utf-8")
    try:
        import desde_ficha
        from tomas import cuadros_de_tomas

        ficha = desde_ficha.leer(a.ficha)
        sc = bpy.context.scene
        sc.eevee.taa_render_samples = a.muestras
        sc.render.resolution_percentage = a.porcentaje
        sc.render.image_settings.file_format = "PNG"
        marcas = {m.name: m for m in sc.timeline_markers if m.camera}
        ids = a.ids.split(",")
        for toma, f0, f1 in cuadros_de_tomas(ficha, ficha.get("fps", 24)):
            if toma["id"] not in ids or toma["id"] not in marcas:
                continue
            t0 = time.time()
            cam = marcas[toma["id"]].camera
            f = (f0 + f1) // 2
            avisos = []
            objetivo = cam.parent.constraints[0].target
            for g in (f0, f, f1):
                sc.frame_set(g)
                sc.camera = cam
                x, y, z = world_to_camera_view(sc, cam, objetivo.matrix_world.translation)
                if z <= 0 or not (0.08 <= x <= 0.92 and 0.08 <= y <= 0.92):
                    avisos.append(f"{toma['id']}: el objetivo queda fuera o al borde en el cuadro {g}")
                    break
                if cam.matrix_world.translation.z < 0.05:
                    avisos.append(f"{toma['id']}: la cámara está bajo el piso en el cuadro {g}")
                    break
            with open(os.path.join(a.salida, f"avisos_{toma['id']}.json"), "w", encoding="utf-8") as fh:
                json.dump(avisos, fh, ensure_ascii=False)
            sc.frame_set(f)
            sc.camera = cam
            sc.render.filepath = os.path.join(os.path.abspath(a.salida), f"toma_{toma['id']}.png")
            print("armando", toma["id"], f, file=log, flush=True)
            bpy.ops.render.render(write_still=True)
            print(f"lista {toma['id']} {time.time() - t0:.1f} s", file=log, flush=True)
        print("FIN OK", file=log, flush=True)
    except Exception:
        print(traceback.format_exc(), file=log)
        print("FIN ERROR", file=log, flush=True)
        sys.exit(1)


main()
