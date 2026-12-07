"""Escena de prueba para miniaturas: una licuadora hecha con formas simples, sin personaje ni assets.

Sirve para comprobar que render_miniaturas.py y miniaturas.py funcionan con cualquier objeto: la
licuadora va en la colección "sujeto" (eso es todo lo que el sistema necesita saber del video).
"""
import math

import bpy

FPS = 24


def _mat(nombre, color, metal=0.0, rugosidad=0.4, transmision=0.0, alfa=1.0):
    m = bpy.data.materials.new(nombre)
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rugosidad
    if transmision:
        bsdf.inputs["Transmission Weight"].default_value = transmision
        bsdf.inputs["Alpha"].default_value = alfa
        try:
            m.surface_render_method = "BLENDED"
        except (AttributeError, TypeError):
            pass
    return m


def _pieza(nombre, col, mat, crear, **kw):
    crear(**kw)
    o = bpy.context.object
    o.name = nombre
    o.data.materials.append(mat)
    for c in o.users_collection:
        c.objects.unlink(o)
    col.objects.link(o)
    bpy.ops.object.shade_smooth()
    return o


def armar(assets):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [
        e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, 48

    col = bpy.data.collections.new("sujeto")
    sc.collection.children.link(col)
    negro = _mat("plastico_negro", (0.02, 0.02, 0.025), rugosidad=0.35)
    acero = _mat("acero", (0.8, 0.8, 0.82), metal=1.0, rugosidad=0.2)
    vidrio = _mat("vidrio", (0.85, 0.95, 1.0), rugosidad=0.05, transmision=1.0, alfa=0.35)
    rojo = _mat("boton", (0.9, 0.15, 0.05), rugosidad=0.3)

    _pieza("base", col, negro, bpy.ops.mesh.primitive_cylinder_add, vertices=48, radius=0.1, depth=0.12,
           location=(0, 0, 0.06))
    _pieza("boton", col, rojo, bpy.ops.mesh.primitive_cylinder_add, vertices=24, radius=0.018, depth=0.01,
           location=(0, -0.1, 0.06), rotation=(math.radians(90), 0, 0))
    _pieza("vaso", col, vidrio, bpy.ops.mesh.primitive_cone_add, vertices=48, radius1=0.07, radius2=0.095,
           depth=0.26, location=(0, 0, 0.25))
    _pieza("tapa", col, negro, bpy.ops.mesh.primitive_cylinder_add, vertices=48, radius=0.1, depth=0.025,
           location=(0, 0, 0.392))
    for i in range(4):
        a = math.radians(45 + 90 * i)
        _pieza(f"cuchilla_{i}", col, acero, bpy.ops.mesh.primitive_cube_add, size=1,
               location=(0.03 * math.cos(a), 0.03 * math.sin(a), 0.14), rotation=(math.radians(20), 0, a),
               scale=(0.055, 0.012, 0.002))
    eje = _pieza("cuchillas", col, acero, bpy.ops.mesh.primitive_cylinder_add, vertices=16, radius=0.01,
                 depth=0.03, location=(0, 0, 0.135))
    eje.data.materials[0] = acero

    # luz: mundo gris oscuro + sol + dos áreas (llave y contra)
    mundo = bpy.data.worlds.new("mundo_licuadora")
    sc.world = mundo
    nt = mundo.node_tree
    fondo = next(n for n in nt.nodes if n.type == "BACKGROUND")
    fondo.inputs["Color"].default_value = (0.05, 0.06, 0.08, 1)
    fondo.inputs["Strength"].default_value = 0.6
    sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
    sol.data.energy = 3.0
    sol.rotation_euler = (math.radians(50), 0, math.radians(30))
    sc.collection.objects.link(sol)
    for nombre, pos, energia in (("llave", (0.6, -0.6, 0.7), 60), ("contra", (-0.5, 0.6, 0.6), 40)):
        luz = bpy.data.objects.new(nombre, bpy.data.lights.new(nombre, "AREA"))
        luz.data.energy, luz.data.size = energia, 0.5
        luz.location = pos
        d = -luz.location
        luz.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(luz)

    # piso de cocina para las tomas "base" (el perfil estudio lo tapa con su propio piso)
    calle = bpy.data.collections.new("calle")
    sc.collection.children.link(calle)
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
    piso = bpy.context.object
    piso.name = "mesa"
    piso.data.materials.append(_mat("madera", (0.35, 0.2, 0.1), rugosidad=0.6))
    for c in piso.users_collection:
        c.objects.unlink(piso)
    calle.objects.link(piso)
    return sc
