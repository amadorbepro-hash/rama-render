"""Autos reales de Sketchfab (CC BY) para el video 04: importa un glTF y lo deja en el marco del auto.

Marco del auto: morro hacia -Y, centro del largo en y = 0 (luego se desplaza con `nariz`), suelo en z = 0, ancho en X.
Las mallas quedan con la transformación aplicada (vértices en el marco del auto, sin padres), listas para shape keys.
Créditos: render/assets/sketchfab/<uid>/creditos.txt
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

RAIZ_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "sketchfab")
UID = {
    "toyama": "a161542c38ac44fca3b1c283f6d986bb",
    "biscayne": "8757da46c69b471b8199ba9caa966bc5",
    "malibu": "a7ec5eb43b6b4c1f9458e749ac92d354",
    "sedan": "58c33766470d46e7b2aed542650494e5",
}
CREDITOS = {
    "toyama": '"Generic Toyama XR Sedan" by mk2design (CC BY 4.0)',
    "biscayne": '"1959 Chevrolet Biscayne" by hans1240 (CC BY 4.0)',
    "malibu": '"Chevrolet Malibu LT 2009" by teenlin3 (CC BY 4.0)',
    "sedan": '"Generic Sedan Car" by MMC Works (CC BY 4.0)',
}


def existe(clave):
    return os.path.isfile(os.path.join(RAIZ_ASSETS, UID[clave], "scene.gltf"))


def _limites(mallas, M=None):
    pts = [(o.matrix_world @ Vector(c)) for o in mallas for c in o.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def importar(clave, col, largo, nariz=None, girar=False, decimar=None, prefijo=None, quitar=()):
    """Devuelve la lista de objetos MESH en `col`, ya en el marco del auto.

    largo: largo final en metros; nariz: y del morro (por defecto -largo/2); girar: media vuelta en Z si el morro
    venía hacia +Y; decimar: dict {nombre_parcial: ratio} o un número; quitar: nombres parciales a borrar."""
    prefijo = prefijo or clave
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(RAIZ_ASSETS, UID[clave], "scene.gltf"))
    nuevos = [o for o in bpy.data.objects if o not in antes]
    mallas = [o for o in nuevos if o.type == "MESH"]
    for o in list(mallas):
        if any(q in o.name for q in quitar):
            mallas.remove(o)
            nuevos.remove(o)
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    lo, hi = _limites(mallas)
    tam = hi - lo
    R = Matrix.Rotation(math.radians(90), 4, "Z") if tam.x > tam.y else Matrix.Identity(4)
    if girar:
        R = Matrix.Rotation(math.pi, 4, "Z") @ R
    esc = largo / max(tam.x, tam.y)
    S = Matrix.Scale(esc, 4)
    # centro en X, morro en `nariz`, suelo en z=0: se calcula con la transformación ya compuesta
    pts = [(R @ (o.matrix_world @ Vector(c))) for o in mallas for c in o.bound_box]
    ymin = min(p.y for p in pts) * esc
    zmin = min(p.z for p in pts) * esc
    cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2 * esc
    ny = (-largo / 2) if nariz is None else nariz
    T = Matrix.Translation((-cx, ny - ymin, -zmin))
    MT = T @ S @ R
    salida = []
    for o in mallas:
        me = o.data
        # un mismo datablock puede estar compartido: copia propia antes de aplicar
        if me.users > 1:
            me = me.copy()
            o.data = me
        me.transform(MT @ o.matrix_world)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        o.name = f"{prefijo}_{o.name}"[:60]
        me.calc_normals_split() if hasattr(me, "calc_normals_split") else None
        salida.append(o)
    for o in nuevos:
        if o.type != "MESH" and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    if decimar is not None:
        for o in salida:
            r = decimar if not isinstance(decimar, dict) else next((v for k, v in decimar.items() if k in o.name), 1.0)
            if r < 0.999:
                _decimar(o, r)
    return salida


def _decimar(o, ratio):
    dg = bpy.context.evaluated_depsgraph_get()
    m = o.modifiers.new("dec", "DECIMATE")
    m.ratio = ratio
    m.use_collapse_triangulate = False
    bpy.context.view_layer.update()
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    nuevo = bpy.data.meshes.new_from_object(ev)
    o.modifiers.remove(m)
    viejo = o.data
    o.data = nuevo
    if viejo.users == 0:
        bpy.data.meshes.remove(viejo)
    nuevo.shade_smooth()


def principled(mat):
    return next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)


def repintar(nombre, color=None, metal=None, rug=None, coat=None, alfa=None, emite=None, fuerza_emite=2.0, quitar_textura=True):
    """Repinta (en sitio) todos los materiales cuyo nombre coincide exactamente con `nombre` o empieza con `nombre`+'.'"""
    n = 0
    for mat in bpy.data.materials:
        if not mat.node_tree or not (mat.name == nombre or mat.name.startswith(nombre + ".")):
            continue
        b = principled(mat)
        if b is None:
            continue
        if quitar_textura and color is not None:
            for l in list(b.inputs["Base Color"].links):
                mat.node_tree.links.remove(l)
        if color is not None:
            b.inputs["Base Color"].default_value = color
        if metal is not None:
            b.inputs["Metallic"].default_value = metal
            for l in list(b.inputs["Metallic"].links):
                mat.node_tree.links.remove(l)
        if rug is not None:
            b.inputs["Roughness"].default_value = rug
            for l in list(b.inputs["Roughness"].links):
                mat.node_tree.links.remove(l)
        if coat is not None:
            b.inputs["Coat Weight"].default_value = coat
            b.inputs["Coat Roughness"].default_value = 0.03
        if alfa is not None:
            b.inputs["Alpha"].default_value = alfa
        if emite is not None:
            b.inputs["Emission Color"].default_value = emite
            b.inputs["Emission Strength"].default_value = fuerza_emite
        n += 1
    return n


def material_nuevo(nombre, color, metal=0.0, rug=0.3, coat=0.0):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = principled(m)
    b.inputs["Base Color"].default_value = color
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rug
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.03
    return m


def asignar_caras(o, material, criterio, slot_de=None):
    """Asigna `material` a las caras de `o` cuyo centro (en el marco del auto) cumple criterio(centro)->bool."""
    me = o.data
    if material.name not in [m.name for m in me.materials if m]:
        me.materials.append(material)
    idx = [m.name if m else None for m in me.materials].index(material.name)
    n = 0
    for p in me.polygons:
        if criterio(p.center):
            p.material_index = idx
            n += 1
    return n


def materiales_de(objs):
    return sorted({m.name for o in objs for m in o.data.materials if m})


# ================================================================================================ pintura por auto
TURQ = (0.045, 0.40, 0.38, 1)
BLANCO_B = (0.80, 0.79, 0.74, 1)
CROMO = (0.90, 0.90, 0.92, 1)
VINO = (0.09, 0.004, 0.012, 1)


def pintar_toyama(objs):
    """Azul de fábrica, rines plateados, cromo limpio."""
    repintar("Body_Alloy", (0.74, 0.75, 0.78, 1), metal=1.0, rug=0.22)
    repintar("Body_Chrome", (0.8, 0.82, 0.85, 1), metal=1.0, rug=0.12)
    repintar("Perfect_Black", (0.009, 0.0095, 0.011, 1), metal=0.0, rug=0.6)   # negro puro = agujero en la cabina
    repintar("Body_Glass", (0.012, 0.018, 0.022, 1), metal=0.0, rug=0.12, alfa=0.30)   # vidrio oscuro: no tapa con reflejos blancos
    for o in objs:
        if "Shadow" in o.name:
            o.hide_render = o.hide_viewport = True


def pintar_biscayne(objs):
    """Turquesa en toda la carrocería, techo blanco, llantas negras con banda blanca solo en el costado."""
    repintar("primary", TURQ, 0.35, 0.28, 1.0)
    repintar("secondary", TURQ, 0.35, 0.28, 1.0)       # puertas y salpicaderas que el modelo trae en el segundo color
    repintar("bonnet_ok.2", TURQ, 0.35, 0.28, 1.0)
    blanco = material_nuevo("bel_techo_blanco", BLANCO_B, 0.1, 0.25, 1.0)
    alto = max(max(v.co.z for v in o.data.vertices) for o in objs)
    for o in objs:
        nombres = [m.name if m else "" for m in o.data.materials]
        if any(n.startswith(("bonnet_ok.2", "secondary", "primary")) for n in nombres):
            asignar_caras(o, blanco, lambda c: c.z > alto * 0.835)
    for n in ("chassis.9", "chassis.10", "boot_ok.1", "bump_front_ok.1", "bump_front_ok.2", "bump_front_ok.3",
              "bonnet_ok.1", "extra1.0"):
        repintar(n, CROMO, 1.0, 0.07)
    repintar("glass", (0.03, 0.045, 0.05, 1), 0.0, 0.02, alfa=0.55)
    repintar("glass.005", (0.03, 0.045, 0.05, 1), 0.0, 0.02, alfa=0.45)
    repintar("glass.003", (1, 0.95, 0.85, 1), 0, 0.1, emite=(1, 0.9, 0.7, 1))
    repintar("glass.004", (0.6, 0.02, 0.02, 1), 0, 0.2)
    repintar("glass.002", (0.9, 0.5, 0.05, 1), 0, 0.2)
    repintar("glass.001", CROMO, 1.0, 0.07)
    repintar("wheel.0", (0.025, 0.025, 0.027, 1), 0, 0.75)
    repintar("wheel.1", CROMO, 1.0, 0.1)
    repintar("wheel.2", (0.025, 0.025, 0.027, 1), 0, 0.75)
    repintar("wing_rf_ok.1", (0.02, 0.02, 0.02, 1), 0, 0.6)
    banda = material_nuevo("bel_banda", (0.82, 0.81, 0.76, 1), 0.0, 0.5)
    for o in objs:
        if any(m and m.name.startswith("wheel.2") for m in o.data.materials):
            vs = [v.co for v in o.data.vertices]
            cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
            cz = (min(v.z for v in vs) + max(v.z for v in vs)) / 2
            xs = [v.x for v in vs]
            xe = max(xs, key=abs)           # cara externa
            lado = 1 if xe > 0 else -1
            asignar_caras(o, banda, lambda c: 0.205 < math.hypot(c.y - cy, c.z - cz) < 0.285 and (c.x * lado) > (sum(xs) / len(xs)) * lado + 0.015)


def _tri_mask(mask, a, b, c):
    import numpy as np
    H, W = mask.shape
    x0, x1 = int(max(min(a[0], b[0], c[0]) - 1, 0)), int(min(max(a[0], b[0], c[0]) + 2, W))
    y0, y1 = int(max(min(a[1], b[1], c[1]) - 1, 0)), int(min(max(a[1], b[1], c[1]) + 2, H))
    if x1 <= x0 or y1 <= y0:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1]
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-9:
        return
    l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
    l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
    m = (l1 >= -0.05) & (l2 >= -0.05) & (1 - l1 - l2 >= -0.05)
    mask[y0:y1, x0:x1] |= m


def _borrar_en_textura(objs, cajas):
    """Rellena en la textura base los texels de las caras dentro de cada caja (x0,x1,y0,y1,z0,z1) con el color de su
    entorno (borra placas con texto y logos sin tocar la malla). Devuelve cuántos parches se hicieron."""
    import numpy as np
    mat = next(m for m in bpy.data.materials if m.name.startswith("Material.001"))
    nodo = next(n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.label != "x" and
                any(l.to_socket.name == "Base Color" for l in n.outputs["Color"].links))
    img = nodo.image
    W, H = img.size
    px = np.empty(W * H * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(H, W, 4)
    nrm = next((n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and "normal" in n.image.name.lower()), None)
    if nrm is not None and tuple(nrm.size) == (W, H):
        pn = np.empty(W * H * 4, dtype=np.float32)
        nrm.pixels.foreach_get(pn)
        pn = pn.reshape(H, W, 4)
    else:
        pn = None
    hechos = 0
    for (x0, x1, y0, y1, z0, z1) in cajas:
        mask = np.zeros((H, W), dtype=bool)
        vv = []
        for o in objs:
            me = o.data
            uv = me.uv_layers.active.data
            for p in me.polygons:
                c = p.center
                if x0 <= c.x <= x1 and y0 <= c.y <= y1 and z0 <= c.z <= z1:
                    pts = [(uv[li].uv.x * W, uv[li].uv.y * H) for li in p.loop_indices]
                    for k in range(1, len(pts) - 1):
                        _tri_mask(mask, pts[0], pts[k], pts[k + 1])
            # aplana el relieve (placa, moño) contra su plano medio
            sel = [v for v in me.vertices if x0 <= v.co.x <= x1 and y0 <= v.co.y <= y1 and z0 <= v.co.z <= z1]
            vv.append((me, sel))
        if not mask.any():
            continue
        from itertools import product
        anillo = mask.copy()
        for _ in range(14):
            n = anillo.copy()
            n[1:] |= anillo[:-1]; n[:-1] |= anillo[1:]; n[:, 1:] |= anillo[:, :-1]; n[:, :-1] |= anillo[:, 1:]
            anillo = n
        borde = anillo & ~mask
        if borde.any():
            px[mask] = np.median(px[borde], axis=0)
            if pn is not None:
                pn[mask] = (0.5, 0.5, 1.0, 1.0)
            hechos += 1
        for me, sel in vv:
            if sel:
                ym = sum(v.co.y for v in sel) / len(sel)
                for v in sel:
                    v.co.y = ym
            me.update()
    img.pixels.foreach_set(px.reshape(-1))
    img.update()
    if pn is not None:
        nrm.pixels.foreach_set(pn.reshape(-1))
        nrm.update()
    return hechos


CAJAS_MALIBU = [(-0.28, 0.28, -2.7, -2.25, 0.27, 0.48, "placa"), (-0.30, 0.30, 2.2, 2.7, 0.52, 0.80, "placa"),
                (-0.12, 0.12, -2.7, -2.3, 0.60, 0.72, "mono")]


def tapas_malibu(objs, col):
    """Cubre con piezas lisas la placa (con texto) y el moño del Malibu: la malla es un escaneo y el relieve viene
    horneado, así que se tapa en vez de editarlo. Devuelve los objetos nuevos."""
    placa = material_nuevo("malibu_placa_lisa", (0.80, 0.80, 0.76, 1), 0.0, 0.45)
    mono = material_nuevo("malibu_mono_liso", (0.55, 0.56, 0.58, 1), 1.0, 0.25)
    nuevos = []
    for k, (x0, x1, y0, y1, z0, z1, tipo) in enumerate(CAJAS_MALIBU):
        vs = [v.co for o in objs for v in o.data.vertices if x0 <= v.co.x <= x1 and y0 <= v.co.y <= y1 and z0 <= v.co.z <= z1]
        if not vs:
            continue
        ext = 1 if sum(v.y for v in vs) > 0 else -1
        ys = [v.y for v in vs]
        ysup = max(ys) if ext > 0 else min(ys)
        cx, cz = (min(v.x for v in vs) + max(v.x for v in vs)) / 2, (min(v.z for v in vs) + max(v.z for v in vs)) / 2
        dx, dz = max(v.x for v in vs) - min(v.x for v in vs), max(v.z for v in vs) - min(v.z for v in vs)
        if tipo == "placa":
            dx, dz = 0.40, 0.20
            cx, cz = 0.0, (0.36 if ext < 0 else 0.62)
        else:
            dx, dz, cx, cz = 0.17, 0.055, 0.0, 0.665
        me = bpy.data.meshes.new(f"tapa_{k}")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= dx
            v.co.z *= dz
            v.co.y *= 0.02
        if tipo == "mono":
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(dx, dz) * 0.35, segments=3)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(placa if tipo == "placa" else mono)
        me.shade_smooth()
        o = bpy.data.objects.new(f"malibu_tapa_{k}", me)
        col.objects.link(o)
        # se hornea la posición en la malla (como las demás piezas)
        import mathutils
        me.transform(mathutils.Matrix.Translation((cx, ysup + ext * 0.012, cz)))
        nuevos.append(o)
    return nuevos


def pintar_malibu(objs, cajas_borrar=None):
    """Blanco de la textura -> vino metálico (conserva la mugre y los reflejos de la textura)."""
    mat = next(m for m in bpy.data.materials if m.name.startswith("Material.001"))
    nt = mat.node_tree
    b = principled(mat)
    enlace = next(l for l in b.inputs["Base Color"].links)
    tex = enlace.from_node
    sal = enlace.from_socket
    hsv = nt.nodes.new("ShaderNodeSeparateColor")
    hsv.mode = "HSV"
    nt.links.new(sal, hsv.inputs["Color"])
    # máscara: poco saturado y claro
    m1 = nt.nodes.new("ShaderNodeMapRange")
    m1.inputs["From Min"].default_value, m1.inputs["From Max"].default_value = 0.16, 0.45
    m1.inputs["To Min"].default_value, m1.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(hsv.outputs["Green"], m1.inputs["Value"])
    m2 = nt.nodes.new("ShaderNodeMapRange")
    m2.inputs["From Min"].default_value, m2.inputs["From Max"].default_value = 0.20, 0.38
    nt.links.new(hsv.outputs["Blue"], m2.inputs["Value"])
    mult = nt.nodes.new("ShaderNodeMath")
    mult.operation = "MULTIPLY"
    nt.links.new(m1.outputs[0], mult.inputs[0])
    nt.links.new(m2.outputs[0], mult.inputs[1])
    vino = nt.nodes.new("ShaderNodeMix")
    vino.data_type = "RGBA"
    vino.blend_type = "MULTIPLY"
    vino.inputs["Factor"].default_value = 1.0
    nt.links.new(sal, vino.inputs["A"])
    vino.inputs["B"].default_value = (0.15, 0.006, 0.020, 1)
    mezcla = nt.nodes.new("ShaderNodeMix")
    mezcla.data_type = "RGBA"
    nt.links.new(mult.outputs[0], mezcla.inputs["Factor"])
    nt.links.new(sal, mezcla.inputs["A"])
    nt.links.new(vino.outputs["Result"], mezcla.inputs["B"])
    nt.links.new(mezcla.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Coat Weight"].default_value = 0.6
    b.inputs["Coat Roughness"].default_value = 0.04
