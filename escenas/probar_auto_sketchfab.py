"""Foto de prueba de un auto de Sketchfab con la luz del video 4 (atardecer, asfalto).

    blender-launcher -b -P probar_auto_sketchfab.py -- CARPETA_GLTF SALIDA.png [largo_m]
"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "maquinas"))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

a = sys.argv[sys.argv.index("--") + 1:]
carpeta, salida = a[0], a[1]
largo = float(a[2]) if len(a) > 2 else 4.8
log = open(salida + ".log", "w", encoding="utf-8")
try:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=os.path.join(carpeta, "scene.gltf"))
    mallas = [o for o in sc.objects if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in mallas for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    tam = hi - lo
    raiz = bpy.data.objects.new("raiz", None); sc.collection.objects.link(raiz)
    for o in sc.objects:
        if o.parent is None and o is not raiz:
            o.parent = raiz
    # el eje largo del auto queda en Y
    if tam.x > tam.y:
        raiz.rotation_euler.z = math.radians(90)
    esc = largo / max(tam.x, tam.y)
    raiz.scale = (esc,) * 3
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in mallas for c in o.bound_box]
    centro = Vector((sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts), 0))
    zmin = min(p.z for p in pts)
    raiz.location = Vector((-centro.x, -centro.y, -zmin))
    bpy.context.view_layer.update()
    if len(a) > 3 and a[3] == "biscayne":
        def pon(nombre, color=None, metal=None, rug=None, coat=None, alfa=None, emite=None):
            for mat in bpy.data.materials:
                if mat.name == nombre and mat.node_tree:
                    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if not b:
                        continue
                    for l in list(b.inputs["Base Color"].links):
                        mat.node_tree.links.remove(l)
                    if color: b.inputs["Base Color"].default_value = color
                    if metal is not None: b.inputs["Metallic"].default_value = metal
                    if rug is not None: b.inputs["Roughness"].default_value = rug
                    if coat is not None: b.inputs["Coat Weight"].default_value = coat
                    if alfa is not None: b.inputs["Alpha"].default_value = alfa
                    if emite:
                        b.inputs["Emission Color"].default_value = emite
                        b.inputs["Emission Strength"].default_value = 2.0
        TURQ, BLANCO, CROMO = (0.12, 0.5, 0.48, 1), (0.85, 0.84, 0.8, 1), (0.9, 0.9, 0.9, 1)
        for n in ("primary", "bonnet_ok.2"): pon(n, TURQ, 0.3, 0.3, 1.0)
        pon("secondary", BLANCO, 0.0, 0.3, 1.0)
        for n in ("chassis.9", "chassis.10", "boot_ok.1", "bump_front_ok.1", "bump_front_ok.2", "bump_front_ok.3", "bonnet_ok.1", "extra1.0"):
            pon(n, CROMO, 1.0, 0.07)
        pon("glass", (0.05, 0.07, 0.08, 1), 0.0, 0.02, alfa=0.35)
        pon("glass.005", (0.05, 0.07, 0.08, 1), 0.0, 0.02, alfa=0.35)
        pon("glass.003", (1, 0.95, 0.85, 1), 0, 0.1, emite=(1, 0.9, 0.7, 1))
        pon("glass.004", (0.6, 0.02, 0.02, 1), 0, 0.2)
        pon("glass.002", (0.9, 0.5, 0.05, 1), 0, 0.2)
        pon("wheel.0", (0.03, 0.03, 0.03, 1), 0, 0.8)
        pon("wheel.1", CROMO, 1.0, 0.1); pon("wheel.2", BLANCO, 0, 0.6)
        pon("wing_rf_ok.1", (0.02, 0.02, 0.02, 1), 0, 0.6)
    print("tam", tuple(tam), "caras", sum(len(o.data.polygons) for o in mallas), file=log, flush=True)

    # asfalto oscuro
    bpy.ops.mesh.primitive_plane_add(size=80)
    piso = bpy.context.active_object
    m = bpy.data.materials.new("asfalto"); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    ruido = nt.nodes.new("ShaderNodeTexNoise"); ruido.inputs["Scale"].default_value = 60
    rampa = nt.nodes.new("ShaderNodeValToRGB")
    rampa.color_ramp.elements[0].color = (0.035, 0.035, 0.04, 1)
    rampa.color_ramp.elements[1].color = (0.09, 0.085, 0.08, 1)
    nt.links.new(ruido.outputs["Fac"], rampa.inputs["Fac"])
    nt.links.new(rampa.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    piso.data.materials.append(m)

    # cielo de atardecer
    hdr = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "polyhaven",
                       "bambanani_sunset", "bambanani_sunset.hdr")
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(hdr)
    mapa = nt.nodes.new("ShaderNodeMapping"); coord = nt.nodes.new("ShaderNodeTexCoord")
    mapa.inputs["Rotation"].default_value[2] = math.radians(200)
    nt.links.new(coord.outputs["Generated"], mapa.inputs["Vector"])
    nt.links.new(mapa.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN")); sc.collection.objects.link(sol)
    sol.data.energy = 4.0; sol.data.color = (1.0, 0.68, 0.42); sol.data.angle = math.radians(1.5)
    sol.rotation_euler = (math.radians(84), 0, math.radians(-140))

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam)
    sc.camera = cam; cam.data.lens = 45
    cam.location = (-4.6, -5.4, 1.15)
    obj = Vector((0, -0.4, 0.6))
    cam.rotation_euler = (obj - cam.location).to_track_quat("-Z", "Y").to_euler()

    for motor in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = motor
            break
        except TypeError:
            pass
    try:
        sc.eevee.taa_render_samples = 64
        sc.eevee.use_raytracing = True
    except AttributeError:
        pass
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    try:
        import bateria_telefono
        bateria_telefono._etalonaje(sc)
    except Exception as err:
        print("sin etalonaje", repr(err), file=log)
    sc.render.filepath = salida
    bpy.ops.render.render(write_still=True)
    print("ok", file=log)
except Exception:
    import traceback
    traceback.print_exc(file=log)
finally:
    log.close()
