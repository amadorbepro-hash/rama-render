"""Máquina de ejemplo (formas simples): una licuadora gigante, del tamaño de una persona.

Sirve para probar el flujo de fichas y como modelo para escribir máquinas nuevas.
"""
import math

import bpy


def _mat(nombre, color, metal=0.0, rugosidad=0.4):
    m = bpy.data.materials.new(nombre)
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rugosidad
    return m


def _pieza(nombre, col, mat, crear, **kw):
    crear(**kw)
    o = bpy.context.object
    o.name = nombre
    o.data.materials.append(mat)
    for c in o.users_collection:
        c.objects.unlink(o)
    col.objects.link(o)
    return o


def construir(assets, col):
    negro = _mat("plastico", (0.03, 0.03, 0.04))
    acero = _mat("acero", (0.8, 0.8, 0.82), metal=1.0, rugosidad=0.25)
    base = _pieza("base", col, negro, bpy.ops.mesh.primitive_cylinder_add, vertices=48, radius=1.1,
                  depth=1.0, location=(0, 0, 0.5))
    eje = _pieza("eje", col, acero, bpy.ops.mesh.primitive_cylinder_add, vertices=24, radius=0.12,
                 depth=0.35, location=(0, 0, 1.15))
    aspas = []
    for i in range(4):
        a = math.radians(90 * i)
        aspa = _pieza(f"aspa_{i}", col, acero, bpy.ops.mesh.primitive_cube_add, size=1,
                      location=(0.45 * math.cos(a), 0.45 * math.sin(a), 0.0))
        aspa.scale = (0.8, 0.2, 0.04)
        aspa.rotation_euler = (math.radians(18), 0, a)
        aspa.parent = eje
        aspas.append(aspa)

    def girar(f0, f1, vueltas_por_segundo=1.5):
        fps = bpy.context.scene.render.fps
        eje.rotation_euler = (0, 0, 0)
        eje.keyframe_insert("rotation_euler", index=2, frame=f0)
        eje.rotation_euler = (0, 0, math.tau * vueltas_por_segundo * (f1 - f0) / fps)
        eje.keyframe_insert("rotation_euler", index=2, frame=f1)

    return {
        "anclas": {"aspas": eje, "base": base, "dentro": (0.0, 0.0, 1.6)},
        "acciones": {"girar": girar},
        "resaltar": aspas + [eje],
    }
