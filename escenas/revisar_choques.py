"""Revisión automática de choques: ¿alguna parte del personaje atraviesa el camión o las bolsas?

Para cada cuadro revisado toma una muestra de vértices del cuerpo y la ropa (ya deformados por la
animación) y busca la superficie más cercana del camión/bolsas. Si el vértice está del lado de
adentro de esa superficie (más allá de la tolerancia), cuenta como choque.

    blender -b escena.blend -P revisar_choques.py -- salida.txt [paso]
"""
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOLERANCIA = 0.025  # 2.5 cm: hundirse un poco en la basura blanda se ve natural
MINIMO = 25         # vértices adentro para reportar un cuadro


def _arbol(objetos, dg):
    verts, caras, duenos = [], [], []
    for o in objetos:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        base = len(verts)
        verts += [mw @ v.co for v in me.vertices]
        caras += [[base + i for i in p.vertices] for p in me.polygons]
        duenos += [o.name] * len(me.polygons)
        ev.to_mesh_clear()
    return (BVHTree.FromPolygons(verts, caras, epsilon=0.0) if caras else None), duenos


def _zona(o, v):
    """Hueso que más mueve el vértice (para saber qué parte del cuerpo choca)."""
    if not v.groups:
        return "?"
    g = max(v.groups, key=lambda g: g.weight)
    return o.vertex_groups[g.group].name if g.group < len(o.vertex_groups) else "?"


def revisar(paso=3, cada=7):
    sc = bpy.context.scene
    duros = [o for o in bpy.data.objects if o.type == "MESH" and o.visible_get()
             and any(c.name in ("camion", "bolsas") for c in o.users_collection)
             and o.name not in ("pala",) and not o.name.startswith("pala")]
    cuerpo = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Tipo")
              and not any(k in o.name for k in ("eye", "teeth", "tongue", "lash", "brow", "high-poly"))]
    reporte = []
    for f in range(sc.frame_start, sc.frame_end + 1, paso):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        arbol, duenos = _arbol(duros, dg)
        adentro, donde, contra = 0, {}, {}
        for o in cuerpo:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            mw = ev.matrix_world
            base = bpy.data.objects[o.name]
            for i in range(0, len(me.vertices), cada):
                v = me.vertices[i]
                p = mw @ v.co
                hit = arbol.find_nearest(p, 0.3)
                if hit[0] is None:
                    continue
                pos, normal, idx, dist = hit
                if (p - pos).dot(normal) < -TOLERANCIA:
                    adentro += 1
                    z = _zona(base, base.data.vertices[v.index]) if v.index < len(base.data.vertices) else "?"
                    donde[z] = donde.get(z, 0) + 1
                    contra[duenos[idx]] = contra.get(duenos[idx], 0) + 1
            ev.to_mesh_clear()
        if adentro >= MINIMO:
            seg = (f - 1) / sc.render.fps
            top = lambda d: dict(sorted(d.items(), key=lambda x: -x[1])[:4])  # noqa: E731
            reporte.append(f"cuadro {f} ({seg:.2f} s): {adentro} adentro | cuerpo {top(donde)} | contra {top(contra)}")
    return reporte


if __name__ == "__main__" and "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    paso = int(args[1]) if len(args) > 1 else 3
    r = revisar(paso)
    with open(args[0], "w") as fh:
        fh.write("\n".join(r) if r else "sin choques")
