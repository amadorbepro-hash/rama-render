"""Toma de prueba: teléfono abierto (t06) con cámara baja, lente larga y fondo borroso.
blender -b -P toma_prueba.py -- ESCENAS SALIDA [muestras] [porcentaje]"""
import math
import os
import sys
import traceback

import bpy
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1:]
ESC, OUT = args[0], args[1]
MUESTRAS = int(args[2]) if len(args) > 2 else 32
PCT = int(args[3]) if len(args) > 3 else 50
sys.path.append(ESC)
os.makedirs(OUT, exist_ok=True)
log = open(os.path.join(OUT, "log.txt"), "w", encoding="utf-8")
try:
    import addon_utils
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    import desde_ficha
    ficha = desde_ficha.leer(os.path.join(ESC, "fichas", "video03_bateria.json"))
    desde_ficha.FPS = ficha.get("fps", 24)
    sc = desde_ficha.armar(os.path.join(ESC, "..", "assets"), ficha)
    f0, f1 = next((a, b) for t, a, b in desde_ficha.cuadros_de_tomas(ficha, desde_ficha.FPS) if t["id"] == "t06")
    sc.frame_set((f0 + f1) // 2)
    g = getattr(sc, "compositing_node_group", None)
    print("compositor:", g.name if g else None, [x.bl_idname for x in g.nodes] if g else "", file=log, flush=True)
    camaras = {m.name: (m.camera, m.frame) for m in sc.timeline_markers if m.camera}
    tramos = {t["id"]: (a, b) for t, a, b in desde_ficha.cuadros_de_tomas(ficha, desde_ficha.FPS)}
    for m in list(sc.timeline_markers):   # las marcas cambian de cámara al renderizar
        sc.timeline_markers.remove(m)
    sc.eevee.taa_render_samples = MUESTRAS
    sc.render.resolution_percentage = PCT
    for tid in ("t05", "t92", "t27", "t55"):
        a_, b_ = tramos[tid]
        sc.frame_set((a_ + b_) // 2)
        sc.camera = camaras[tid][0]
        sc.render.filepath = os.path.join(OUT, f"toma_{tid}.png")
        bpy.ops.render.render(write_still=True)
        print("lista", tid, file=log, flush=True)
    sc.frame_set((f0 + f1) // 2)
    R = bpy.data.objects["telefono"]
    M = R.matrix_world
    for nombre, cam_l, mira_l, lente in (("a", (-0.06, -0.30, 0.14), (0.0, 0.0, 0.003), 70),
                                         ("b", (0.24, -0.25, 0.13), (0.03, 0.0, 0.003), 85)):
        cd = bpy.data.cameras.new("cam_" + nombre)
        cam = bpy.data.objects.new("cam_" + nombre, cd)
        sc.collection.objects.link(cam)
        cam.location = M @ Vector(cam_l)
        foco = M @ Vector(mira_l)
        cam.rotation_euler = (foco - cam.location).to_track_quat("-Z", "Y").to_euler()
        cd.lens = lente
        cd.clip_start = 0.005
        cd.dof.use_dof = True
        cd.dof.focus_distance = (foco - cam.location).length
        cd.dof.aperture_fstop = 5.6
        sc.camera = cam
        sc.eevee.taa_render_samples = MUESTRAS
        sc.render.resolution_percentage = PCT
        sc.render.filepath = os.path.join(OUT, f"prueba_{nombre}.png")
        bpy.ops.render.render(write_still=True)
        print("lista", nombre, file=log, flush=True)
    print("FIN OK", file=log, flush=True)
except Exception:
    print(traceback.format_exc(), file=log, flush=True)
