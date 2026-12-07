"""Prueba de 30 segundos · Video 01 "How Long Would You Last Inside a Garbage Truck?"

Arma la escena completa desde cero (guion aprobado: videos/01_camion_basura/guion_30s.md).
Todo lo de terceros se descarga antes de correr esto y se lee de la carpeta ASSETS:
  ASSETS/sketchfab/<uid>/scene.gltf   (camión y bolsas, CC-BY, ver creditos.txt)
  ASSETS/polyhaven/<id>/<id>.hdr      (HDRI, CC0)
Además necesita la extensión MPFB con los paquetes CC0 (ver personaje.py).

Uso en Blender:
    blender -b --python camion_30s.py -- ASSETS [salida]
o desde el MCP: importar y llamar armar(ASSETS).
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import personaje  # noqa: E402
import ambiente  # noqa: E402
import actuacion  # noqa: E402
import planos  # noqa: E402

FPS = 30
CAMION = "9aee01b569f043b290cd7dc1abf38b71"
BOLSAS = "cd134204748b4e28a9e3494638cc595f"
HDRI = "stuttgart_suburbs"

# Colores del camión (por nombre de material del modelo): color, metálico, rugosidad
COLORES = {
    "berd": ((0.05, 0.2, 0.08, 1), 0.0, 0.5),       # carrocería verde
    "azulino": ((0.34, 0.35, 0.36, 1), 0.7, 0.45),  # interior de la tolva, acero
    "amar": ((0.6, 0.42, 0.04, 1), 0.0, 0.5),       # compuerta
    "cab_color": ((0.78, 0.78, 0.75, 1), 0.0, 0.35),  # cabina blanca
}


# El camión se agranda para que el personaje (cabeza x1.22) se vea atrapado de verdad.
# Todas las posiciones de la escena se escriben en medidas del camión original y pasan por E().
K = 1.3


def E(*v):
    """Coordenada del camión original -> escena agrandada."""
    if len(v) == 1:
        v = v[0]
    return Vector(v) * K


def s(seg):
    """Segundos a cuadro."""
    return int(round(seg * FPS)) + 1


# ---------------------------------------------------------------- importar
def _importar(ruta, coleccion):
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=ruta)
    nuevos = [o for o in bpy.data.objects if o not in antes]
    col = bpy.data.collections.new(coleccion)
    bpy.context.scene.collection.children.link(col)
    for o in nuevos:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    return col, nuevos


def _mugre(mat, color, metal, rugosidad):
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rugosidad
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 5
    ruido.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Generated"], ruido.inputs["Vector"])
    rampa = nt.nodes.new("ShaderNodeValToRGB")
    rampa.color_ramp.elements[0].position = 0.5
    rampa.color_ramp.elements[1].position = 0.85
    nt.links.new(ruido.outputs["Fac"], rampa.inputs["Fac"])
    inv = nt.nodes.new("ShaderNodeInvert")
    nt.links.new(rampa.outputs["Color"], inv.inputs["Color"])
    mezcla = nt.nodes.new("ShaderNodeMix")
    mezcla.data_type = "RGBA"
    mezcla.blend_type = "MULTIPLY"
    mezcla.inputs["A"].default_value = color
    mezcla.inputs["B"].default_value = (0.35, 0.28, 0.2, 1)
    nt.links.new(inv.outputs["Color"], mezcla.inputs["Factor"])
    nt.links.new(mezcla.outputs["Result"], bsdf.inputs["Base Color"])


def camion(assets):
    col, nuevos = _importar(os.path.join(assets, "sketchfab", CAMION, "scene.gltf"), "camion")
    for o in nuevos:
        if o.parent is None:
            o.location = o.location * K
            o.scale = o.scale * K
    bpy.context.view_layer.update()
    # Objetos que no deben salir nunca en imagen (banderas/carteles tirados en el piso).
    for o in [o for o in nuevos if o.name.startswith("PlaneShape")]:
        for c in o.children_recursive:
            bpy.data.objects.remove(c, do_unlink=True)
        bpy.data.objects.remove(o, do_unlink=True)
    # Basura del modelo que cae al piso: se borra lo que quede debajo de 30 cm.
    for o in col.objects:
        if o.type == "MESH" and any(m and m.name == "garbage" for m in o.data.materials):
            bm = bmesh.new()
            bm.from_mesh(o.data)
            mw = o.matrix_world
            borrar = [f for f in bm.faces if max((mw @ v.co).z for v in f.verts) < 0.3 * K]
            bmesh.ops.delete(bm, geom=borrar, context="FACES")
            bm.to_mesh(o.data)
            bm.free()
    # Los libros de esa basura traen portadas reales (Rand, Hayek, Mises, Camus...): se cambian por
    # portadas genéricas sin texto, con el mismo acomodo en la textura (texturas/libros_genericos.png).
    basura = bpy.data.materials.get("garbage")
    if basura and basura.use_nodes:
        libros = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                   "texturas", "libros_genericos.png"))
        for n in basura.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image and "garbage" in n.image.name.lower():
                n.image = libros
    # Los lados de la caja traen "BASURERO" en español y logos de reciclaje (Material_44): verde liso.
    lados = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                              "texturas", "lados_camion_limpio.png"))
    for m in bpy.data.materials:
        if m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image and "material_44" in n.image.name.lower():
                    n.image = lados
    hechos = set()
    for o in col.objects:
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            if m and m.name in COLORES and m.name not in hechos:
                hechos.add(m.name)
                _mugre(m, *COLORES[m.name])
    return col


def bolsas(assets, semilla=3, cuantas=12):
    col, nuevos = _importar(os.path.join(assets, "sketchfab", BOLSAS, "scene.gltf"), "bolsas")
    modelos = [o for o in nuevos if o.type == "MESH" and "Bag" in o.name]
    for o in nuevos:
        if o not in modelos:
            bpy.data.objects.remove(o, do_unlink=True)
    for o in modelos:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
        bpy.context.view_layer.update()
        o.scale = o.scale * (0.6 / max(o.dimensions))
        o.hide_render = True
        o.hide_set(True)
    sc = bpy.context.scene
    random.seed(semilla)
    copias = []
    for i in range(cuantas):
        b = modelos[i % len(modelos)].copy()
        col.objects.link(b)
        b.hide_render = False
        # fuera del camino del personaje: se mide la caja real de la bolsa (su origen no está en el
        # centro), que no toque la franja donde se mueve el cuerpo y que no se salga de las paredes
        for _ in range(300):
            b.location = E(random.uniform(-1.1, 1.1), random.uniform(1.8, 2.6), 0)
            b.rotation_euler = (random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(0, 6.28))
            bpy.context.view_layer.update()
            xs = [(b.matrix_world @ Vector(c)).x for c in b.bound_box]
            libre = min(xs) > TIPO_SENTADO.x + 0.5 or max(xs) < TIPO_SENTADO.x - 0.5
            if libre and min(xs) > -1.32 and max(xs) < 1.32:
                break
        copias.append(b)
    for b in copias:
        b.hide_set(True)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for b in copias:
        hit = sc.ray_cast(dg, Vector((b.location.x, b.location.y, 2.5 * K)), Vector((0, 0, -1)))
        piso = hit[1].z if hit[0] else 0.8 * K
        bpy.context.view_layer.update()
        abajo = min((b.matrix_world @ Vector(c)).z for c in b.bound_box)
        b.location.z += piso - abajo - 0.08
    for b in copias:
        b.hide_set(False)
    return col


# ---------------------------------------------------------------- mundo
def luz(assets):
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    w = bpy.data.worlds.new("amanecer")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(assets, "polyhaven", HDRI, HDRI + ".hdr"))
    fondo = next(n for n in nt.nodes if n.type == "BACKGROUND")
    nt.links.new(env.outputs[0], fondo.inputs[0])
    fondo.inputs[1].default_value = 1.4
    sol = bpy.data.lights.new("sol", "SUN")
    sol.energy = 5
    sol.color = (1.0, 0.82, 0.62)
    sol.angle = math.radians(2)
    o = bpy.data.objects.new("sol", sol)
    sc.collection.objects.link(o)
    o.rotation_euler = (math.radians(55), 0, math.radians(325))
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - High Contrast"
    sc.view_settings.exposure = 0.15
    bpy.ops.mesh.primitive_plane_add(size=80)
    suelo = bpy.context.object
    suelo.name = "suelo"
    m = bpy.data.materials.new("asfalto")
    suelo.data.materials.append(m)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.05, 0.05, 0.055, 1)
    b.inputs["Roughness"].default_value = 0.85


# ---------------------------------------------------------------- pala
def pala():
    """Pala barredora hecha por script: placa curva de acero + brazos, con pivote arriba."""
    pivote = bpy.data.objects.new("pala_pivote", None)
    bpy.context.scene.collection.objects.link(pivote)
    pivote.location = E(0, 1.9, 2.55)
    pivote.scale = E(1, 0.8, 0.8)
    # Placa curva gruesa + costillas de refuerzo atrás + franja de peligro en el filo.
    franja = _material_franjas()
    gastado = bpy.data.materials.new("pala_gastada")
    _mugre(gastado, (0.2, 0.2, 0.21, 1), 0.85, 0.45)
    _placa("pala", -0.95, 0.95, -62, 70, 0.55, 0.09, gastado, pivote)
    _placa("pala_filo", -0.95, 0.95, -70, -62, 0.55, 0.1, franja, pivote)
    for x in (-0.9, -0.45, 0.0, 0.45, 0.9):
        _placa("pala_costilla", x - 0.04, x + 0.04, -70, 70, 0.64, 0.12, gastado, pivote)
    # Brazos (dos barras del pivote a la placa).
    for x in (-0.85, 0.85):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=1.0, location=(0, 0, 0))
        brazo = bpy.context.object
        brazo.name = "pala_brazo"
        brazo.parent = pivote
        brazo.location = (x, 0, -0.5)
        brazo.data.materials.append(gastado)
    return pivote


def _placa(nombre, x0, x1, a0, a1, radio, grosor, mat, padre, pasos=12):
    """Tira curva (parte de un cilindro aplastado) entre los ángulos a0 y a1."""
    bm = bmesh.new()
    filas = []
    for i in range(pasos + 1):
        a = math.radians(a0 + (a1 - a0) * i / pasos)
        y, z = math.sin(a) * radio, -1.25 + math.cos(a) * radio * 0.6
        filas.append((bm.verts.new((x0, y, z)), bm.verts.new((x1, y, z))))
    for (p1, q1), (p2, q2) in zip(filas, filas[1:]):
        bm.faces.new((p1, q1, q2, p2))
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = padre
    o.modifiers.new("grosor", "SOLIDIFY").thickness = grosor
    bis = o.modifiers.new("bisel", "BEVEL")
    bis.width = 0.012
    bis.segments = 2
    me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = True
    return o


def _material_franjas():
    """Rayas amarillas y negras de peligro (en diagonal)."""
    m = bpy.data.materials.new("pala_peligro")
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    onda = nt.nodes.new("ShaderNodeTexWave")
    onda.wave_type = "BANDS"
    onda.bands_direction = "DIAGONAL"
    onda.inputs["Scale"].default_value = 2.2
    nt.links.new(coord.outputs["Object"], onda.inputs["Vector"])
    rampa = nt.nodes.new("ShaderNodeValToRGB")
    rampa.color_ramp.interpolation = "CONSTANT"
    rampa.color_ramp.elements[0].color = (0.02, 0.02, 0.02, 1)
    rampa.color_ramp.elements[1].position = 0.5
    rampa.color_ramp.elements[1].color = (0.9, 0.6, 0.02, 1)
    nt.links.new(onda.outputs["Fac"], rampa.inputs["Fac"])
    nt.links.new(rampa.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    return m


# ---------------------------------------------------------------- animación
def _llave(obj, prop, cuadro, valor):
    setattr(obj, prop, valor)
    obj.keyframe_insert(prop, frame=cuadro)


def animar_pala(pivote):
    # Fase "unsweep": guardada hacia adelante -> gira hacia arriba y pasa por encima
    # del personaje -> queda atrás de él, bajando (lista para barrer).
    _llave(pivote, "rotation_euler", s(0), (math.radians(-95), 0, 0))
    _llave(pivote, "rotation_euler", s(19.5), (math.radians(-95), 0, 0))
    _llave(pivote, "rotation_euler", s(22.5), (math.radians(-200), 0, 0))
    _llave(pivote, "rotation_euler", s(25.0), (math.radians(-300), 0, 0))
    _llave(pivote, "rotation_euler", s(30.0), (math.radians(-310), 0, 0))
    # Un "tic" de la pala a los 6 s: se asoma en sombra (amenaza).
    _llave(pivote, "rotation_euler", s(6.0), (math.radians(-95), 0, 0))
    _llave(pivote, "rotation_euler", s(6.6), (math.radians(-120), 0, 0))
    _llave(pivote, "rotation_euler", s(8.4), (math.radians(-95), 0, 0))


# ---------------------------------------------------------------- rayos X
RAYOS = [  # (segundo de inicio, segundo de fin) — planos 6, 8 y 17 de planos_v3.md
    (6.2, 12.0),  # 6-8: la pala, el cilindro y el camión entero, todo en rayos X (hasta el corte)
    (25.0, 27.5),
]
HIDRAULICO = ("cilindro h", "barra c")


def rayos_x(col):
    """Cada material del camión se mezcla con un 'fantasma' azul según la propiedad
    de objeto 'rayos' (0 normal, 1 rayos X). Los cilindros brillan naranja."""
    hechos = set()
    objetos = [o for o in col.objects if o.type == "MESH"]
    for o in objetos:
        hidraulico = o.parent and any(h in o.parent.name for h in HIDRAULICO)
        for m in o.data.materials:
            if not m:
                continue
            if hidraulico:
                # material propio para que brille solo el hidráulico
                if not m.name.endswith("_hid"):
                    m2 = m.copy()
                    m2.name = m.name + "_hid"
                    o.data.materials[o.data.materials.find(m.name)] = m2
                    m = m2
            if m.name in hechos:
                continue
            hechos.add(m.name)
            nt = m.node_tree
            salida = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            original = salida.inputs["Surface"].links[0].from_socket
            attr = nt.nodes.new("ShaderNodeAttribute")
            attr.attribute_type = "OBJECT"
            attr.attribute_name = "rayos"
            if hidraulico:
                fantasma = nt.nodes.new("ShaderNodeEmission")
                fantasma.inputs["Color"].default_value = (1.0, 0.35, 0.02, 1)
                fantasma.inputs["Strength"].default_value = 6
            else:
                peso = nt.nodes.new("ShaderNodeLayerWeight")
                peso.inputs["Blend"].default_value = 0.25
                emi = nt.nodes.new("ShaderNodeEmission")
                emi.inputs["Color"].default_value = (0.25, 0.7, 1.0, 1)
                emi.inputs["Strength"].default_value = 1.2
                tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                fantasma = nt.nodes.new("ShaderNodeMixShader")
                nt.links.new(peso.outputs["Facing"], fantasma.inputs[0])
                nt.links.new(tr.outputs[0], fantasma.inputs[1])
                nt.links.new(emi.outputs[0], fantasma.inputs[2])
            mezcla = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(attr.outputs["Fac"], mezcla.inputs[0])
            nt.links.new(original, mezcla.inputs[1])
            nt.links.new(fantasma.outputs[0], mezcla.inputs[2])
            nt.links.new(mezcla.outputs[0], salida.inputs["Surface"])
    for o in objetos:
        o["rayos"] = 0.0
        o.keyframe_insert('["rayos"]', frame=1)
        for a, b in RAYOS:
            for cuadro, valor in ((s(a) - 1, 0.0), (s(a), 1.0), (s(b) - 1, 1.0), (s(b), 0.0)):
                o["rayos"] = valor
                o.keyframe_insert('["rayos"]', frame=cuadro)
        if o.animation_data and o.animation_data.action:
            for fc in _curvas(o.animation_data.action):
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"


def _curvas(accion):
    """F-curves de una acción (Blender 5 usa capas y canales)."""
    if hasattr(accion, "fcurves") and len(accion.fcurves):
        return list(accion.fcurves)
    curvas = []
    for capa in getattr(accion, "layers", []):
        for tira in capa.strips:
            for bolsa in tira.channelbags:
                curvas.extend(bolsa.fcurves)
    return curvas


# Posiciones de la cadera, medidas con rayos sobre el piso de la tolva agrandada
# (piso ~1.0-1.2 m entre y=2.5 y y=3.4; borde trasero 1.56 m en y=3.7).
TIPO_ACOSTADO = Vector((0.13, 2.95, 1.2))  # la cabeza queda en y~2.3, libre de la viga azul
TIPO_SENTADO = Vector((0.13, 2.6, 1.15))
TIPO_PARADO = Vector((0.13, 2.95, 1.98))
TIPO_TREPA = Vector((0.13, 3.3, 2.3))
TIPO_RESBALA = Vector((0.13, 3.1, 2.0))


# animar_personaje y camaras de la v2 se reemplazaron por actuacion.py y planos.py (v3).


# ---------------------------------------------------------------- todo
def armar(assets):
    """Espera una escena vacía (en el MCP: read_homefile(use_empty=True) en una llamada aparte)."""
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, s(30) - 1
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    luz(assets)
    col = camion(assets)
    bolsas(assets)
    piv = pala()
    animar_pala(piv)
    rayos_x(col)
    rig = personaje.construir()
    actuacion.FPS = planos.FPS = FPS
    actuacion.actuar(rig)  # v3: manos que agarran, caras del arco, parpadeo, respiración
    planos.planos(rig)     # v3: 18 planos con movimiento, enfoque y sacudidas
    # v3: calle 3D, luz de tres partes, lámparas en la tolva, sombras y color final
    ambiente.armar(assets, bpy.data.objects["sol"], K)
    return sc


if __name__ == "__main__" and "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    armar(args[0])
    if len(args) > 1:
        bpy.ops.wm.save_as_mainfile(filepath=args[1])
