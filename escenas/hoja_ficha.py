"""Vista previa local de una ficha: arma la escena y saca fotos chicas, con avisos automáticos.

    blender -b -P escenas/hoja_ficha.py -- FICHA.json SALIDA [--porcentaje 25] [--todos]

Sin --todos: una foto del momento medio de cada toma (para la hoja de contacto).
Con --todos: todos los cuadros (animática). Blender de la Store no muestra consola: todo queda en
SALIDA/hoja.log y SALIDA/avisos.json.
"""
import argparse
import json
import os
import sys
import traceback

import bpy
from bpy_extras.object_utils import world_to_camera_view

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("ficha")
    p.add_argument("salida")
    p.add_argument("--porcentaje", type=int, default=25)
    p.add_argument("--muestras", type=int, default=8)
    p.add_argument("--todos", action="store_true")
    p.add_argument("--extremos", action="store_true", help="ademas del medio, el primer y el ultimo cuadro de cada toma (ini_/fin_)")
    p.add_argument("--solo", default="", help="ids de toma separados por coma (prueba rápida)")
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    os.makedirs(a.salida, exist_ok=True)
    log = open(os.path.join(a.salida, "hoja.log"), "w", encoding="utf-8")

    def anota(*texto):
        print(*texto, file=log, flush=True)

    try:
        import addon_utils

        addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        import desde_ficha

        ficha = desde_ficha.leer(a.ficha)
        desde_ficha.FPS = ficha.get("fps", 24)
        if a.solo:   # solo se arma lo que miran esas tomas (como en la nube): menos memoria de video
            pedidas = a.solo.split(",")
            desde_ficha.RANGOS = [(f0, f1) for t, f0, f1 in desde_ficha.cuadros_de_tomas(ficha, desde_ficha.FPS)
                                  if t["id"] in pedidas]
        sc = desde_ficha.armar(os.path.join(AQUI, "..", "assets"), ficha)
        sc.eevee.taa_render_samples = a.muestras
        sc.render.resolution_percentage = a.porcentaje
        sc.render.image_settings.file_format = "PNG"
        marcas = {m.name: m for m in sc.timeline_markers if m.camera}
        avisos = []
        from maquinas import contexto as _ctx
        avisos += list(_ctx.AVISOS)
        CHOQUES = ("choque", "choque_holgura", "choque_bolsa_tarde", "choque_sin_cinturon", "rigido_choque", "lab_choque")
        for toma, f0, f1 in desde_ficha.cuadros_de_tomas(ficha, desde_ficha.FPS):
            if any(x in CHOQUES for x in toma.get("acciones", [])) and "ms" not in toma:
                avisos.append(f"{toma['id']}: lleva una acción de choque pero no el campo 'ms'")
        for toma, f0, f1 in desde_ficha.cuadros_de_tomas(ficha, desde_ficha.FPS):
            if toma["id"] not in marcas or (a.solo and toma["id"] not in a.solo.split(",")):
                continue
            cam = marcas[toma["id"]].camera
            cuadros = range(f0, f1 + 1) if a.todos else [(f0 + f1) // 2]
            # aviso: ¿el objetivo se sale del cuadro al principio, a la mitad o al final?
            objetivo = cam.parent.constraints[0].target
            for f in (f0, (f0 + f1) // 2, f1):
                sc.frame_set(f)
                sc.camera = cam
                x, y, z = world_to_camera_view(sc, cam, objetivo.matrix_world.translation)
                if z <= 0 or not (0.08 <= x <= 0.92 and 0.08 <= y <= 0.92):
                    avisos.append(f"{toma['id']}: el objetivo queda fuera o al borde en el cuadro {f}")
                    break
                if cam.matrix_world.translation.z < 0.05:
                    avisos.append(f"{toma['id']}: la cámara está bajo el piso en el cuadro {f}")
                    break
            extra = [(f0, "ini"), (max(f0, f1 - 1), "fin")] if a.extremos and not a.todos else []
            for f, pref in [(f, None) for f in cuadros] + extra:
                anota("armando", toma["id"], f)
                sc.frame_set(f)
                sc.camera = cam
                nombre = f"f_{f:05d}.png" if a.todos else f"{pref or 'toma'}_{toma['id']}.png"
                sc.render.filepath = os.path.join(os.path.abspath(a.salida), nombre)
                bpy.ops.render.render(write_still=True)
                anota("lista", nombre)
        with open(os.path.join(a.salida, "avisos.json"), "w", encoding="utf-8") as fh:
            json.dump(avisos, fh, ensure_ascii=False, indent=1)
        anota("FIN OK")
    except Exception:  # sin consola: el error tiene que quedar escrito
        anota(traceback.format_exc())
        anota("FIN ERROR")
        sys.exit(1)


main()
