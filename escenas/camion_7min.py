"""Video 01 completo (borrador de 7 min) · "How Long Would You Last Inside a Garbage Truck?"

Reusa la escena del gancho (camion_30s.armar: camión, pala, personaje, luz, cámaras de 0-30 s) y le
agrega las etapas nuevas en SEGUNDOS DEL VIDEO FINAL, cuadradas con la voz
(videos/01_camion_basura/tiempos_7min.json). Se renderiza con el perfil "estudio".

Tramos 3D (lo demás es 2D o el gancho ya renderizado):
  30.4-118.65   tolva y ciclo de empaque (rayos X)
  144.45-155.1  el piso de la tolva (rayos X)
  192.15-242.93 dentro del cuerpo (oscuro, luz fría; rayos X para ver el eyector)
  242.93-259.58 la descarga (compuerta arriba, el eyector saca la masa)

El personaje se reusa con "poses sostenidas": se copia todo su estado (huesos, IK, cara) de un
segundo del gancho y se deja quieto en el tramo nuevo (con respiración, temblor y parpadeo).
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import camion_30s as C  # noqa: E402
import planos as P  # noqa: E402
import actuacion as A  # noqa: E402

FPS = 24
FIN_3D = 259.58

TRAMOS_3D = [(30.4, 118.65), (144.45, 155.1), (192.15, 259.58)]

# Rayos X nuevos (además de los del gancho)
RAYOS_NUEVOS = [(53.0, 63.97), (79.68, 108.83), (144.45, 155.1), (192.15, 195.48), (205.89, 223.75)]

# Personaje: (desde, hasta, segundo del gancho que se copia, en_el_cuerpo)
POSES = [
    (30.4, 63.97, 11.0, False),    # abrazado a las rodillas, miedo
    (63.97, 69.25, 12.2, False),   # mira a cámara, cara seca ("You are now one of those things")
    (69.25, 79.68, 15.2, False),   # parado frente a la salida, esperanza
    (79.68, 85.48, 11.0, False),
    (85.48, 89.33, 21.9, False),   # se cubre la cabeza: la pala pasa encima
    (89.33, 108.83, 11.0, False),  # (oculto)
    (108.83, 115.23, 11.0, False),
    (115.23, 118.65, 13.3, False),  # miedo contenido ("If anyone could see you")
    (144.45, 155.1, 11.0, False),  # (oculto)
    (192.15, 238.59, 11.0, True),  # dentro del cuerpo
    (238.59, 242.93, 12.2, True),  # mira a cámara: "The machine isn't angry"
]
OCULTO = [(89.33, 108.83), (144.45, 155.1), (242.93, 400.0)]
DENTRO = (192.15, 242.93)
ABAJO_PERSONAJE = -3.0  # metros hacia el frente del camión cuando está dentro del cuerpo


def s(t):
    return int(round(t * FPS)) + 1


def _constantes(obj, ruta=None):
    ad = obj.animation_data
    if ad and ad.action:
        for fc in C._curvas(ad.action):
            if ruta is None or fc.data_path == ruta:
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"


def _llaves(obj, prop, claves, constante=False):
    for t, v in claves:
        setattr(obj, prop, v)
        obj.keyframe_insert(prop, frame=s(t))
    if constante:
        _constantes(obj, prop)


# ---------------------------------------------------------------- personaje
def _acciones_personaje(rig):
    ids = [rig, bpy.data.objects["tipo_cadera"], bpy.data.objects["mano_obj_L"], bpy.data.objects["mano_obj_R"]]
    acciones = [i.animation_data.action for i in ids if i.animation_data and i.animation_data.action]
    for m in rig.children:
        if m.type == "MESH" and m.data.shape_keys and m.data.shape_keys.animation_data:
            acciones.append(m.data.shape_keys.animation_data.action)
    return acciones


def poses_sostenidas(rig):
    curvas = [fc for a in _acciones_personaje(rig) for fc in C._curvas(a)]
    # valores de origen antes de meter llaves nuevas
    valores = {}
    for _, _, src, _ in POSES:
        valores[src] = [fc.evaluate(s(src)) for fc in curvas]
    for t0, t1, src, _ in POSES:
        for fc, v in zip(curvas, valores[src]):
            a = fc.keyframe_points.insert(s(t0), v, options={"FAST"})
            b = fc.keyframe_points.insert(s(t1) - 1, v, options={"FAST"})
            a.interpolation = "BEZIER"
            b.interpolation = "CONSTANT"
    for fc in curvas:
        fc.update()
    # el final del gancho (30 s) no debe deslizarse hacia la primera pose nueva
    for fc in curvas:
        for k in fc.keyframe_points:
            if s(29.9) <= k.co.x < s(30.4):
                k.interpolation = "CONSTANT"


def traslado_al_cuerpo(rig):
    """Un padre común mueve al personaje (raíz y objetivos de las manos) dentro del cuerpo."""
    tr = bpy.data.objects.new("tipo_traslado", None)
    bpy.context.scene.collection.objects.link(tr)
    for n in ("tipo_cadera", "mano_obj_L", "mano_obj_R"):
        o = bpy.data.objects[n]
        o.parent = tr
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    y_tolva, y_cuerpo = 2.6, 2.6 + ABAJO_PERSONAJE
    piso_tolva = A.piso(0.13, y_tolva)
    hit = sc.ray_cast(dg, Vector((0.13, y_cuerpo, 3.9)), Vector((0, 0, -1)))
    piso_cuerpo = hit[1].z if hit[0] else 1.9
    dz = piso_cuerpo - piso_tolva
    print(f"cuerpo: piso tolva {piso_tolva:.2f}, piso cuerpo {piso_cuerpo:.2f}", flush=True)
    _llaves(tr, "location", [(0.0, Vector()), (DENTRO[0], Vector((0, ABAJO_PERSONAJE, dz))),
                             (DENTRO[1], Vector())], constante=True)
    return Vector((0.13, y_cuerpo, piso_cuerpo))


def ocultar_personaje(rig):
    mallas = [o for o in rig.children_recursive if o.type == "MESH"]
    for o in mallas:
        claves = [(0.0, False)]
        for a, b in OCULTO:
            claves += [(a, True), (b, False)]
        _llaves(o, "hide_render", claves, constante=True)


def vida(rig):
    """Respiración y parpadeo en los tramos nuevos."""
    ruta = 'pose.bones["spine02"].rotation_euler'
    fc = next(f for f in C._curvas(rig.animation_data.action) if f.data_path == ruta and f.array_index == 0)
    for t0, t1, rpm, amp in ((30.4, 118.65, 24, 1.6), (192.15, 242.93, 30, 1.8)):
        g = fc.modifiers.new("FNGENERATOR")
        g.function_type = "SIN"
        g.amplitude = math.radians(amp)
        g.phase_multiplier = 2 * math.pi * rpm / 60 / FPS
        g.use_additive = True
        g.use_restricted_range = True
        g.frame_start, g.frame_end = s(t0), s(t1)
        g.blend_in = g.blend_out = 6
    m = next(o for o in rig.children if o.type == "MESH" and o.data.shape_keys)
    claves = m.data.shape_keys.key_blocks
    random.seed(7)
    tiempos = []
    for t0, t1 in ((30.4, 118.65), (192.15, 242.93)):
        t = t0 + 1.2
        while t < t1 - 0.5:
            tiempos.append(t)
            t += random.uniform(2.2, 4.5)
    accion = m.data.shape_keys.animation_data.action
    curvas = {fc.data_path: fc for fc in C._curvas(accion)}
    for nombre in ("x_eye-left-closure", "x_eye-right-closure"):
        if nombre not in claves:
            continue
        f_c = curvas.get(f'key_blocks["{nombre}"].value')
        base = (lambda f: f_c.evaluate(f)) if f_c else (lambda f: 0.0)
        puntos = []
        for t in tiempos:
            f = s(t)
            puntos += [(f - 1, base(f - 1)), (f + 1, 1.0), (f + 4, base(f + 4))]
        for f, v in puntos:
            claves[nombre].value = v
            claves[nombre].keyframe_insert("value", frame=f)


# ---------------------------------------------------------------- pala: un ciclo completo
def ciclo_pala():
    piv = bpy.data.objects["pala_pivote"]
    base = piv.location.copy()
    r = lambda g: (math.radians(g), 0, 0)  # noqa: E731
    rot = [(30.4, -95), (85.48, -95), (88.9, -300),            # 1: sube, atrás y por encima
           (89.33, -300), (93.4, -345),                         # 2: baja detrás de la pila y aprieta
           (93.87, -345), (98.7, -420),                         # 3: barre hacia el frente
           (99.14, -420), (103.4, -455),                        # 4: empuja hacia el cuerpo
           (400.0, -455)]
    _llaves(piv, "rotation_euler", [(t, r(g)) for t, g in rot])
    loc = [(30.4, base), (89.33, base), (93.4, base + Vector((0, 0.15, -0.6))),
           (93.87, base + Vector((0, 0.15, -0.6))), (98.7, base + Vector((0, -0.25, -0.45))),
           (99.14, base + Vector((0, -0.25, -0.45))), (103.4, base + Vector((0, -0.75, 0.3))),
           (104.13, base + Vector((0, -0.75, 0.3))), (108.38, base), (400.0, base)]
    _llaves(piv, "location", loc)
    # el gancho termina en -310: que no se deslice hacia -95
    for fc in C._curvas(piv.animation_data.action):
        for k in fc.keyframe_points:
            if s(29.9) <= k.co.x < s(30.4):
                k.interpolation = "CONSTANT"


# ---------------------------------------------------------------- bloques de basura
def _bloque(nombre, x0, x1, y0, y1, z0, z1, semilla):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.object
    o.name = nombre
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    bpy.ops.object.transform_apply(location=True, scale=True)  # origen en 0: la ubicación es el desplazamiento
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = sub.render_levels = 4
    tex = bpy.data.textures.new(nombre + "_bultos", "CLOUDS")
    tex.noise_scale = 0.35
    d = o.modifiers.new("bultos", "DISPLACE")
    d.texture = tex
    d.strength = 0.18
    d.mid_level = 0.5
    o.data.materials.append(_material_basura())
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def _material_basura():
    """Basura compactada: manchas de colores apagados (bolsas, cartón, plástico) y relieve."""
    m = bpy.data.materials.get("basura_compacta")
    if m:
        return m
    m = bpy.data.materials.new("basura_compacta")
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 4.5
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    marron = nt.nodes.new("ShaderNodeMix")
    marron.data_type = "RGBA"
    marron.inputs["Factor"].default_value = 0.78
    nt.links.new(vor.outputs["Color"], marron.inputs["A"])
    marron.inputs["B"].default_value = (0.09, 0.07, 0.05, 1)
    oscuro = nt.nodes.new("ShaderNodeMix")
    oscuro.data_type = "RGBA"
    oscuro.blend_type = "MULTIPLY"
    oscuro.inputs["Factor"].default_value = 1.0
    nt.links.new(marron.outputs["Result"], oscuro.inputs["A"])
    oscuro.inputs["B"].default_value = (0.45, 0.45, 0.45, 1)
    nt.links.new(oscuro.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.75
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 18
    nt.links.new(tc.outputs["Object"], ruido.inputs["Vector"])
    relieve = nt.nodes.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 0.6
    nt.links.new(vor.outputs["Distance"], relieve.inputs["Height"])
    nt.links.new(relieve.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def forro_cuerpo():
    """Por dentro, las paredes del modelo muestran el letrero al revés: se forra el cuerpo con acero
    oscuro (caras hacia adentro). Solo en los planos dentro del cuerpo; en rayos X no estorba."""
    import bmesh
    bm = bmesh.new()
    x0, x1, y0, y1, z0, z1 = -1.34, 1.34, -4.0, 1.62, 1.84, 3.95
    v = [bm.verts.new(p) for p in [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                   (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    for cara in [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (3, 2, 6, 7), (0, 3, 7, 4)]:
        bm.faces.new([v[i] for i in cara])
    # se quita la cara de atrás (y1): ahí está el muro de basura que llega
    atras = [f for f in bm.faces if all(abs(vv.co.y - y1) < 1e-4 for vv in f.verts)]
    bmesh.ops.delete(bm, geom=atras, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    me = bpy.data.meshes.new("forro_cuerpo")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("forro_cuerpo", me)
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new("acero_interior")
    C._mugre(m, (0.16, 0.16, 0.15, 1), 0.6, 0.55)
    me.materials.append(m)
    _vis(o, [(195.48, 205.89), (223.75, 242.93)])
    return o


def pala_rayos():
    """En rayos X la pala brilla (amarilla) para que se lea el ciclo; los cilindros siguen naranjas."""
    piv = bpy.data.objects["pala_pivote"]
    for m in {s.material for o in piv.children for s in o.material_slots if s.material}:
        nt = m.node_tree
        salida = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        original = salida.inputs["Surface"].links[0].from_socket
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_type = "OBJECT"
        attr.attribute_name = "rayos"
        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Color"].default_value = (1.0, 0.78, 0.25, 1)
        emi.inputs["Strength"].default_value = 3.0
        mez = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(attr.outputs["Fac"], mez.inputs[0])
        nt.links.new(original, mez.inputs[1])
        nt.links.new(emi.outputs[0], mez.inputs[2])
        nt.links.new(mez.outputs[0], salida.inputs["Surface"])
    for o in piv.children:
        o["rayos"] = 0.0
        o.keyframe_insert('["rayos"]', frame=1)
        for a, b in RAYOS_NUEVOS:
            for cuadro, valor in ((s(a) - 1, 0.0), (s(a), 1.0), (s(b) - 1, 1.0), (s(b), 0.0)):
                o["rayos"] = valor
                o.keyframe_insert('["rayos"]', frame=cuadro)
        _constantes(o)


def _vis(o, ventanas):
    claves = [(0.0, True)]
    for a, b in ventanas:
        claves += [(a, False), (b, True)]
    _llaves(o, "hide_render", claves, constante=True)
    o.hide_viewport = False


def basura_cuerpo():
    """Muro de basura compactada que llega por atrás (desde la tolva) en cada ciclo."""
    muro = _bloque("muro_basura", -1.45, 1.45, 0.0, 2.0, 1.95, 3.95, 1)
    # el bloque se arma con el frente en y=0; se mueve con su ubicación
    _llaves(muro, "location", [(192.15, Vector((0, 1.3, 0))), (200.28, Vector((0, 1.3, 0))),
                               (205.4, Vector((0, 0.85, 0))), (218.81, Vector((0, 0.85, 0))),
                               (223.05, Vector((0, 0.5, 0)))])
    _vis(muro, [DENTRO])
    return muro


def masa_descarga():
    masa = _bloque("masa_basura", -1.42, 1.42, -2.35, 1.6, 1.95, 3.9, 2)
    _vis(masa, [(242.93, 400.0)])
    return masa


# ---------------------------------------------------------------- compuerta y eyector
def _raiz_camion(nombre):
    return next(o for o in bpy.data.objects if o.name.startswith(nombre))


def descarga(masa):
    sc = bpy.context.scene
    bisagra = bpy.data.objects.new("bisagra_compuerta", None)
    sc.collection.objects.link(bisagra)
    bisagra.location = (0, 1.6, 4.15)
    bpy.context.view_layer.update()
    partes = ["DESCARGA _7", "centro bk_2", "cilindro h_11", "barra c_10", "Cylinder001_62",
              "Object078_63", "Object050_12", "Object056_14", "Object057_15", "Object059_16",
              "Object060_17", "Object061_18", "punto de carga _8", "LIBRO BASURA _64"]
    sueltos = [_raiz_camion(n) for n in partes]
    sueltos.append(bpy.data.objects["pala_pivote"])
    bolsas = bpy.data.collections.get("bolsas")
    if bolsas:
        sueltos += [o for o in bolsas.objects if not o.hide_render]
    for o in sueltos:
        mw = o.matrix_world.copy()
        o.parent = bisagra
        o.matrix_parent_inverse = bisagra.matrix_world.inverted()
        o.matrix_world = mw
    _llaves(bisagra, "rotation_euler", [(0.0, (0, 0, 0)), (248.0, (0, 0, 0)),
                                        (251.6, (math.radians(80), 0, 0))])
    # eyector: atrás del personaje dentro del cuerpo, cede hacia el frente; en la descarga empuja todo
    ey = _raiz_camion("descarga _3")
    base = ey.location.copy()
    # el eyector cuelga de la raíz del glTF (girada y escalada): el desplazamiento del mundo se pasa a local
    M = (ey.parent.matrix_world @ ey.matrix_parent_inverse).to_3x3().inverted() if ey.parent else None
    L = (lambda d: base + (M @ Vector(d) if M else Vector(d)))  # noqa: E731
    _llaves(ey, "location", [(0.0, L((0, 0, 0))), (192.0, L((0, 1.0, 0))),
                             (214.84, L((0, 1.0, 0))), (218.36, L((0, 0, 0))),
                             (242.9, L((0, 0, 0))), (250.47, L((0, 0, 0))), (256.0, L((0, 4.6, 0)))])
    m0 = masa.location.copy()
    _llaves(masa, "location", [(250.47, m0), (256.0, m0 + Vector((0, 4.6, 0))),
                               (256.6, m0 + Vector((0, 5.0, -0.1))), (257.6, m0 + Vector((0, 5.6, -1.95)))])
    _llaves(masa, "rotation_euler", [(256.0, (0, 0, 0)), (257.6, (math.radians(-9), 0, 0))])
    for o in (masa,):  # cae con gravedad (sin rebote)
        for fc in C._curvas(o.animation_data.action):
            for k in fc.keyframe_points:
                if abs(k.co.x - s(256.6)) < 1:
                    k.interpolation = "QUAD"
                    k.easing = "EASE_IN"


# ---------------------------------------------------------------- luz dentro del cuerpo
def luz_cuerpo():
    for nombre, pos, w, color in (("luz_cuerpo", (0.7, 0.9, 3.75), 22, (0.7, 0.82, 1.0)),
                                  ("luz_cuerpo_rebote", (-0.9, -1.8, 2.4), 6, (1.0, 0.75, 0.5))):
        d = bpy.data.lights.new(nombre, "POINT")
        d.shadow_soft_size = 0.15
        d.color = color
        o = bpy.data.objects.new(nombre, d)
        bpy.context.scene.collection.objects.link(o)
        o.location = pos
        _llaves(d, "energy", [(0.0, 0.0), (DENTRO[0], w), (DENTRO[1], 0.0)], constante=False)
        if d.animation_data and d.animation_data.action:
            for fc in C._curvas(d.animation_data.action):
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"


# ---------------------------------------------------------------- cámaras
def _cam(nombre, t0, t1, desde, hasta, objetivo, lente, f=8.0, enfocar=False):
    if not isinstance(objetivo, bpy.types.Object):
        objetivo = P._empty("obj_" + nombre, Vector(objetivo))
    return (t0, P._camara(nombre, t0, t1, desde, hasta, objetivo, lente, f, enfocar))


def _cabeza_en(t):
    sc = bpy.context.scene
    sc.frame_set(s(t))
    return bpy.data.objects["obj_cabeza"].matrix_world.translation.copy()


def camaras():
    sc = bpy.context.scene
    cab = bpy.data.objects["obj_cabeza"]
    V = Vector
    tolva, salida = (0.13, 3.0, 1.45), (0.13, 3.84, 1.8)
    cil = P._cilindro()
    lista = [
        # 1. la tolva (estudio)
        _cam("e_orbita", 30.4, 36.44, (8.5, 10.5, 3.9), (5.0, 12.5, 3.5), (0, -1.2, 2.0), 28),
        _cam("e_lado", 36.44, 42.63, (10.0, -8.0, 2.7), (10.0, -3.5, 2.9), (0, -3.0, 2.4), 30),
        _cam("e_caja", 42.63, 48.09, (8.0, -1.8, 7.6), (7.4, -0.8, 7.2), (0, -1.3, 2.8), 26),
        _cam("e_tolva", 48.09, 53.0, (1.7, 6.0, 4.5), (1.3, 5.6, 4.3), tolva, 30, 5.6, True),
        _cam("e_rx_packer", 53.0, 57.72, (9.2, 0.8, 3.7), (8.8, 2.6, 3.5), (0, 2.4, 2.8), 30),
        _cam("e_rx_cil", 57.72, 63.97, cil + V((6.6, -2.2, 1.0)), cil + V((6.1, 1.2, 0.8)), cil, 32),
        _cam("e_seco", 63.97, 69.25, (0.22, 3.98, 1.86), (0.19, 3.86, 1.82), cab, 50, 2.8, True),
        _cam("e_boca", 69.25, 73.8, (0.9, 8.6, 2.3), (0.6, 6.8, 2.1), salida, 35),
        _cam("e_boca2", 73.8, 76.37, (0.75, 5.4, 2.45), (0.6, 5.1, 2.4), cab, 40, 4, True),
        _cam("e_tiempo", 76.37, 79.68, (0.35, 4.25, 2.6), (0.3, 4.1, 2.55), cab, 55, 2.8, True),
        # 2. el ciclo (rayos X)
        _cam("c_rx_orbita", 79.68, 85.48, (7.0, 6.5, 3.7), (5.4, 8.5, 3.4), (0, 2.6, 2.2), 30),
        _cam("c_rx_encima", 85.48, 89.33, (6.6, 3.3, 3.1), (6.3, 2.9, 3.0), (0, 2.6, 2.6), 30),
        _cam("c_rx_baja", 89.33, 93.87, (9.6, 2.3, 3.0), (9.4, 2.7, 3.0), (0, 2.6, 2.5), 30),
        _cam("c_rx_barre", 93.87, 99.14, (7.4, 7.6, 4.1), (8.0, 6.6, 4.0), (0, 2.3, 2.5), 28),
        _cam("c_rx_empuja", 99.14, 104.13, (9.6, 1.3, 3.3), (9.4, 2.0, 3.3), (0, 1.8, 2.8), 30),
        _cam("c_rx_vuelve", 104.13, 108.83, (7.6, 5.6, 5.6), (7.1, 5.0, 5.4), (0, 2.4, 2.8), 30),
        _cam("c_controles", 108.83, 115.23, (2.9, 6.0, 1.7), (2.5, 5.6, 1.75), (1.4, 3.6, 1.6), 32),
        _cam("c_nadie", 115.23, 118.65, (0.22, 3.98, 1.86), (0.19, 3.88, 1.83), cab, 45, 2.8, True),
        _cam("c_rx_piso", 144.45, 150.05, (7.6, 1.8, 1.7), (7.6, 2.4, 1.7), (0, 2.1, 1.5), 32),
        _cam("c_rx_piso2", 150.05, 155.1, (5.0, 6.0, 2.3), (4.6, 5.5, 2.1), (0, 2.6, 1.3), 30),
    ]
    # 3. dentro del cuerpo: posiciones relativas a la cabeza ya movida
    h = _cabeza_en(200.0)
    h2 = _cabeza_en(240.0)
    lista += [
        _cam("b_rx_entra", 192.15, 195.48, (6.6, -0.6, 3.1), (6.3, -0.1, 3.0), h, 32),
        _cam("b_dentro", 195.48, 200.28, (-1.1, h.y + 0.95, 3.15), (-1.0, h.y + 0.8, 3.1), cab, 22, 2.8, True),
        _cam("b_ola", 200.28, 205.89, (1.1, h.y - 1.9, 3.5), (1.0, h.y - 1.7, 3.4), (0.13, h.y + 0.9, 2.6), 20),
        _cam("b_rx_eyector", 205.89, 214.84, (8.2, -1.6, 3.3), (8.0, -1.0, 3.3), (0, -1.4, 2.8), 28),
        _cam("b_rx_cede", 214.84, 223.75, (6.2, -4.8, 6.2), (5.6, -3.6, 5.9), (0, -1.0, 2.6), 30),
        _cam("b_cara", 223.75, 229.75, h + V((0.15, 0.8, 0.05)), h + V((0.12, 0.66, 0.04)), cab, 45, 2.8, True),
        _cam("b_medio", 229.75, 238.59, h + V((1.05, 0.85, 0.75)), h + V((0.95, 0.65, 0.6)), cab, 24, 4, True),
        _cam("b_final", 238.59, 242.93, h2 + V((0.05, 0.95, 0.0)), h2 + V((0.05, 0.8, 0.0)), cab, 50, 2.8, True),
        # 4. la descarga
        _cam("d_lejos", 242.93, 250.47, (10.5, 13.5, 6.0), (9.5, 12.5, 5.6), (0, 1.0, 2.2), 30),
        _cam("d_lado", 250.47, 256.32, (12.5, 3.5, 3.3), (12.5, 5.5, 3.1), (0, 4.0, 2.0), 28),
        _cam("d_masa", 256.32, FIN_3D + 0.5, (3.6, 11.8, 1.5), (3.1, 10.8, 1.7), (0, 6.2, 1.2), 28),
    ]
    for t, cam in lista:
        m = sc.timeline_markers.new(cam.name[4:] + f"_{t}", frame=s(t))
        m.camera = cam
    sc.frame_set(1)


# ---------------------------------------------------------------- todo
def armar(assets):
    C.FPS = FPS
    C.RAYOS = list(C.RAYOS) + RAYOS_NUEVOS
    sc = C.armar(assets)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    poses_sostenidas(rig)
    traslado_al_cuerpo(rig)
    ocultar_personaje(rig)
    vida(rig)
    ciclo_pala()
    basura_cuerpo()
    masa = masa_descarga()
    descarga(masa)
    luz_cuerpo()
    forro_cuerpo()
    pala_rayos()
    camaras()
    sc.frame_start, sc.frame_end = 1, s(FIN_3D)
    return sc


if __name__ == "__main__" and "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    armar(args[0])
    if len(args) > 1:
        bpy.ops.wm.save_as_mainfile(filepath=args[1])
