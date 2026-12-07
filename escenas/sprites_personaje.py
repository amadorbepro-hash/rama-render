"""Dibujos 2D del personaje para los insertos (estilo plano técnico), sacados del modelo 3D.

Así el personaje de los insertos ES el mismo del 3D (playera naranja, pelo, proporciones), no uno
parecido. Se renderiza con Workbench (rápido, poca memoria) dos veces por pose:
  - plano: colores lisos por pieza (piel, playera, jeans, pelo, tenis) con contorno;
  - luz:   todo blanco con luz de estudio, para sacar la sombra (cel shading) en graficos_v2.

Uso (una pose por proceso):
  blender-launcher -b -P sprites_personaje.py -- POSE CARPETA_SALIDA
POSE: encogido | parado | asomado
Escribe CARPETA/POSE_plano.png, CARPETA/POSE_luz.png y CARPETA/POSE.log
"""
import math
import os
import sys
import traceback

import addon_utils
import bpy
from mathutils import Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
pose_nombre, carpeta = sys.argv[sys.argv.index("--") + 1:][:2]
os.makedirs(carpeta, exist_ok=True)
log = open(os.path.join(carpeta, pose_nombre + ".log"), "w", encoding="utf-8")


def p(*a):
    print(*a, file=log, flush=True)


# Colores planos (sRGB 0-1); la playera es el naranja de firma del canal
PIEL = (0.93, 0.70, 0.56)
PLAYERA = (1.0, 0.45, 0.10)
JEANS = (0.22, 0.33, 0.52)
PELO = (0.20, 0.13, 0.09)
TENIS = (0.92, 0.92, 0.94)
OJOS = (0.08, 0.06, 0.05)

# Poses en grados por hueso (mismos huesos que actuacion.HUESOS). MPFB mira a -Y.
POSES = {
    # abrazado a las rodillas (la del gancho a los 11 s), con las manos sobre las espinillas
    "encogido": {
        "upperleg01.L": (-112, 0, 8), "upperleg01.R": (-112, 0, -8),
        "lowerleg01.L": (115, 0, 0), "lowerleg01.R": (118, 0, 0),
        "spine03": (18, 0, 0), "spine02": (16, 0, 0), "head": (-12, 0, 0),
        "upperarm01.L": (60, 70, 0), "upperarm01.R": (60, -70, 0),
    },
    # de pie, aliviado: "and lived"
    "parado": {
        "upperarm01.L": (0, 62, 0), "upperarm01.R": (0, -62, 0),
        "lowerarm01.L": (-12, 0, 0), "lowerarm01.R": (-12, 0, 0),
        "head": (-4, 0, 0), "spine02": (-2, 0, 0),
        "upperleg01.L": (0, 0, 3), "upperleg01.R": (0, 0, -3),
    },
    # sentado mirando arriba con miedo (para la tolva)
    "asomado": {
        "upperleg01.L": (-80, 0, 6), "upperleg01.R": (-80, 0, -6),
        "lowerleg01.L": (10, 0, 0), "lowerleg01.R": (18, 0, 0),
        "spine03": (6, 0, 0), "spine02": (-4, 0, 0), "head": (-30, 0, 0), "neck02": (-10, 0, 0),
        "upperarm01.L": (0, 55, 0), "upperarm01.R": (0, -55, 0),
    },
}
CARA = {"encogido": "miedo", "parado": "esperanza", "asomado": "miedo"}
# vista: (ángulo en Z de la cámara alrededor del personaje, grados; 0 = de frente)
VISTA = {"encogido": 70, "parado": 20, "asomado": 55}


def color_attr(obj, fn):
    """Pone un atributo de color por esquina; fn(uv) -> rgb."""
    me = obj.data
    uv = me.uv_layers.active
    if "plano" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["plano"])
    ca = me.color_attributes.new("plano", "BYTE_COLOR", "CORNER")
    for i in range(len(me.loops)):
        c = fn(uv.data[i].uv if uv else None)
        ca.data[i].color_srgb = (*c, 1.0)
    me.color_attributes.active_color = ca


def ojos_dibujados(o):
    """Ojo de caricatura: blanco, iris café y pupila, medidos desde el frente de cada globo."""
    me = o.data
    vs = me.vertices
    frentes = {}
    for lado in (-1, 1):
        mios = [v.co for v in vs if v.co.x * lado > 0]
        frentes[lado] = min(mios, key=lambda c: c.y)  # MPFB mira a -Y
    radio = (max(v.co.z for v in vs) - min(v.co.z for v in vs)) / 2
    if "plano" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["plano"])
    ca = me.color_attributes.new("plano", "BYTE_COLOR", "CORNER")
    for lp in me.loops:
        c = vs[lp.vertex_index].co
        d = (c - frentes[1 if c.x > 0 else -1]).length / radio
        col = OJOS if d < 0.22 else (0.45, 0.28, 0.15) if d < 0.45 else (0.97, 0.97, 0.97)
        ca.data[lp.index].color_srgb = (*col, 1.0)
    me.color_attributes.active_color = ca


def main():
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    import personaje
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    rig = personaje.construir("Tipo")
    pb = rig.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"
    for h, (x, y, z) in POSES[pose_nombre].items():
        pb[h].rotation_euler = tuple(math.radians(v) for v in (x, y, z))
    if os.environ.get("BRAZOS"):
        u, l = [tuple(float(x) for x in g.split(",")) for g in os.environ["BRAZOS"].split("/")]
        pb["upperarm01.L"].rotation_euler = tuple(math.radians(v) for v in u)
        pb["upperarm01.R"].rotation_euler = tuple(math.radians(v) * (1 if i == 0 else -1) for i, v in enumerate(u))
        pb["lowerarm01.L"].rotation_euler = tuple(math.radians(v) for v in l)
        pb["lowerarm01.R"].rotation_euler = tuple(math.radians(v) * (1 if i == 0 else -1) for i, v in enumerate(l))
    personaje.cara(rig, CARA[pose_nombre], 1.0)
    bpy.context.view_layer.update()

    for o in rig.children_recursive:
        if o.type != "MESH":
            continue
        n = o.name.lower()
        if "casualsuit" in n:
            color_attr(o, lambda uv: PLAYERA if uv is not None and uv.y > 0.592 else JEANS)
        elif "shoes" in n:
            color_attr(o, lambda uv: TENIS)
        elif "short02" in n or "hair" in n or "eyebrow" in n or "eyelash" in n:
            color_attr(o, lambda uv: PELO)
        elif "high-poly" in n:
            ojos_dibujados(o)
        elif "teeth" in n or "tongue" in n:
            o.hide_render = True
        else:
            color_attr(o, lambda uv: PIEL)
        p("malla", o.name)

    # encuadre: caja del personaje ya posado
    mallas = [o for o in rig.children_recursive if o.type == "MESH" and not o.hide_render]
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in mallas:
        ev = o.evaluated_get(dg)
        m = ev.to_mesh()
        pts += [ev.matrix_world @ v.co for i, v in enumerate(m.vertices) if i % 7 == 0]
        ev.to_mesh_clear()
    lo = Vector((min(q.x for q in pts), min(q.y for q in pts), min(q.z for q in pts)))
    hi = Vector((max(q.x for q in pts), max(q.y for q in pts), max(q.z for q in pts)))
    centro = (lo + hi) / 2
    alto = max(hi.z - lo.z, hi.x - lo.x, hi.y - lo.y)
    p("caja", tuple(lo), tuple(hi))

    sc = bpy.context.scene
    cam_d = bpy.data.cameras.new("cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = alto * 1.12
    cam = bpy.data.objects.new("cam", cam_d)
    sc.collection.objects.link(cam)
    a = math.radians(VISTA[pose_nombre])
    d = 10
    # MPFB mira a -Y: de frente la cámara está en -Y
    cam.location = centro + Vector((math.sin(a) * d, -math.cos(a) * d, 0.6))
    cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam

    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x = sc.render.resolution_y = 1400
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sh = sc.display.shading
    sc.display.render_aa = "16"

    sh.light = "FLAT"
    sh.color_type = "VERTEX"
    sh.show_object_outline = True
    sh.object_outline_color = (0.05, 0.07, 0.11)
    sh.show_cavity = False
    sc.render.filepath = os.path.join(carpeta, os.environ.get("SUFIJO", "") + pose_nombre + "_plano.png")
    bpy.ops.render.render(write_still=True)
    p("plano listo")

    sh.light = "STUDIO"
    sh.color_type = "SINGLE"
    sh.single_color = (1, 1, 1)
    sh.show_object_outline = False
    sh.show_cavity = True
    sh.cavity_type = "WORLD"
    sc.render.filepath = os.path.join(carpeta, pose_nombre + "_luz.png")
    bpy.ops.render.render(write_still=True)
    p("luz listo")


try:
    main()
except Exception:
    p(traceback.format_exc())
log.close()
