"""Ambiente del video 01 (v3): calle 3D, luz de tres partes, neblina, sombras y color final.

Todo lo de terceros es CC0 de Poly Haven y se lee de ASSETS/polyhaven/<id>/ (ver
scripts/descargar_polyhaven.py). El camión va a lo largo del eje Y (cabina hacia -Y,
tolva hacia +Y) centrado en x=0; la banqueta con objetos queda del lado -X, que es el
fondo de los planos de lado.
"""
import math
import os
import random

import bpy
from mathutils import Vector

TEXTURAS = ["asphalt_02", "concrete_pavers", "brushed_concrete"]
MODELOS = ["street_lamp_01", "metal_trash_can", "fire_hydrant", "tree_small_02", "trashbag",
           "cardboard_box_01"]
PEDIDO_DESCARGA = ([f"tex:{t}:2k" for t in TEXTURAS[:2]] + [f"tex:{TEXTURAS[2]}:1k"]
                   + [f"model:{m}:1k" for m in MODELOS])

BORDE_IZQ = -4.6   # bordillo del lado de los objetos
BORDE_DER = 8.8    # bordillo de enfrente (detrás de las cámaras de lado)
ALTO_BANQUETA = 0.15


def _col(nombre):
    c = bpy.data.collections.get(nombre) or bpy.data.collections.new(nombre)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


# ---------------------------------------------------------------- materiales
def _material_pbr(nombre, carpeta, escala, extra=None):
    """Textura PBR en coordenadas del mundo (sin UV): `escala` = metros por repetición."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapeo = nt.nodes.new("ShaderNodeMapping")
    mapeo.inputs["Scale"].default_value = (1 / escala,) * 3
    nt.links.new(coord.outputs["Object"], mapeo.inputs["Vector"])

    def tex(archivo, color=True):
        ruta = os.path.join(carpeta, archivo)
        if not os.path.exists(ruta):
            return None
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(ruta, check_existing=True)
        if not color:
            t.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mapeo.outputs[0], t.inputs["Vector"])
        return t

    col, rug, nor, ao = (tex("color.jpg"), tex("rugosidad.jpg", False),
                         tex("normal.jpg", False), tex("ao.jpg", False))
    salida_color = col.outputs[0]
    if ao:  # la oclusión de la textura oscurece las grietas
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.8
        nt.links.new(col.outputs[0], mix.inputs["A"])
        nt.links.new(ao.outputs[0], mix.inputs["B"])
        salida_color = mix.outputs["Result"]
    salida_rug = rug.outputs[0] if rug else None
    if nor:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(nor.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    if extra:
        salida_color, salida_rug = extra(nt, coord, salida_color, salida_rug)
    nt.links.new(salida_color, b.inputs["Base Color"])
    if salida_rug is not None:
        nt.links.new(salida_rug, b.inputs["Roughness"])
    return m


def _charcos(nt, coord, color, rugosidad):
    """Charcos: manchas de ruido donde el asfalto se oscurece y se vuelve espejo."""
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 0.09
    ruido.inputs["Detail"].default_value = 6
    ruido.inputs["Roughness"].default_value = 0.6
    nt.links.new(coord.outputs["Object"], ruido.inputs["Vector"])
    rampa = nt.nodes.new("ShaderNodeMapRange")
    rampa.inputs["From Min"].default_value = 0.56
    rampa.inputs["From Max"].default_value = 0.6
    nt.links.new(ruido.outputs["Fac"], rampa.inputs["Value"])
    oscuro = nt.nodes.new("ShaderNodeMix")
    oscuro.data_type = "RGBA"
    oscuro.inputs["B"].default_value = (0.012, 0.012, 0.014, 1)
    nt.links.new(rampa.outputs[0], oscuro.inputs["Factor"])
    nt.links.new(color, oscuro.inputs["A"])
    rug = nt.nodes.new("ShaderNodeMix")
    rug.data_type = "FLOAT"
    rug.inputs["B"].default_value = 0.03
    nt.links.new(rampa.outputs[0], rug.inputs["Factor"])
    if rugosidad is not None:
        nt.links.new(rugosidad, rug.inputs["A"])
    else:
        rug.inputs["A"].default_value = 0.8
    return oscuro.outputs["Result"], rug.outputs["Result"]


def _plano(nombre, x0, x1, y0, y1, z, mat, col):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(nombre, me)
    me.materials.append(mat)
    col.objects.link(o)
    return o


def _caja(nombre, x0, x1, y0, y1, z0, z1, mat, col):
    import bmesh
    me = bpy.data.meshes.new(nombre)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1,
                       z0 if v.co.z < 0 else z1))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nombre, me)
    me.materials.append(mat)
    col.objects.link(o)
    o.modifiers.new("bisel", "BEVEL").width = 0.02
    return o


# ---------------------------------------------------------------- calle
def _importar(assets, asset_id, col):
    ruta = os.path.join(assets, "polyhaven", asset_id, asset_id + ".gltf")
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=ruta)
    nuevos = [o for o in bpy.data.objects if o not in antes]
    for o in nuevos:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    raiz = [o for o in nuevos if o.parent is None]
    if len(raiz) == 1:
        return raiz[0]
    vacio = bpy.data.objects.new(asset_id, None)
    col.objects.link(vacio)
    for o in raiz:
        o.parent = vacio
    return vacio


def _copia(raiz, col):
    """Copia enlazada (misma malla) de un modelo con todos sus hijos."""
    mapa = {}
    for o in [raiz] + list(raiz.children_recursive):
        c = o.copy()
        col.objects.link(c)
        mapa[o] = c
    for o, c in mapa.items():
        if o.parent in mapa:
            c.parent = mapa[o.parent]
            c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    return mapa[raiz]


def _poner(raiz, x, y, z, giro=0.0, escala=1.0):
    raiz.location = (x, y, z)
    raiz.rotation_mode = "XYZ"
    raiz.rotation_euler = (0, 0, math.radians(giro))
    raiz.scale = (escala,) * 3


def calle(assets):
    """Asfalto con charcos, dos banquetas con bordillo, línea pintada y objetos de calle."""
    col = _col("calle")
    viejo = bpy.data.objects.get("suelo")
    if viejo:
        bpy.data.objects.remove(viejo)
    ph = os.path.join(assets, "polyhaven")
    asfalto = _material_pbr("asfalto_calle", os.path.join(ph, "asphalt_02"), 3.0, _charcos)
    banqueta = _material_pbr("banqueta", os.path.join(ph, "concrete_pavers"), 2.0)
    bordillo = _material_pbr("bordillo", os.path.join(ph, "brushed_concrete"), 1.0)
    L = 400
    suelo = _plano("suelo", -L, L, -L, L, 0.0, asfalto, col)
    # banquetas y bordillos (a lo largo de Y)
    _caja("banqueta_izq", BORDE_IZQ - 3.5, BORDE_IZQ - 0.25, -L / 4, L / 4, -0.1, ALTO_BANQUETA,
          banqueta, col)
    _caja("bordillo_izq", BORDE_IZQ - 0.25, BORDE_IZQ, -L / 4, L / 4, -0.1, ALTO_BANQUETA + 0.01,
          bordillo, col)
    _caja("banqueta_der", BORDE_DER + 0.25, BORDE_DER + 3.75, -L / 4, L / 4, -0.1, ALTO_BANQUETA,
          banqueta, col)
    _caja("bordillo_der", BORDE_DER, BORDE_DER + 0.25, -L / 4, L / 4, -0.1, ALTO_BANQUETA + 0.01,
          bordillo, col)
    # pasto detrás de cada banqueta
    pasto = bpy.data.materials.new("pasto")
    pb = next(n for n in pasto.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    pb.inputs["Roughness"].default_value = 0.95
    pnt = pasto.node_tree
    pr = pnt.nodes.new("ShaderNodeTexNoise")
    pr.inputs["Scale"].default_value = 0.6
    pr.inputs["Detail"].default_value = 8
    pc = pnt.nodes.new("ShaderNodeValToRGB")  # pasto verde con manchas secas
    pc.color_ramp.elements[0].color = (0.035, 0.06, 0.02, 1)
    pc.color_ramp.elements[1].color = (0.11, 0.12, 0.05, 1)
    pnt.links.new(pr.outputs["Fac"], pc.inputs["Fac"])
    pnt.links.new(pc.outputs["Color"], pb.inputs["Base Color"])
    pbump = pnt.nodes.new("ShaderNodeBump")
    pbump.inputs["Strength"].default_value = 0.4
    pr2 = pnt.nodes.new("ShaderNodeTexNoise")
    pr2.inputs["Scale"].default_value = 40
    pnt.links.new(pr2.outputs["Fac"], pbump.inputs["Height"])
    pnt.links.new(pbump.outputs["Normal"], pb.inputs["Normal"])
    _plano("pasto_izq", -60, BORDE_IZQ - 3.5, -L / 4, L / 4, 0.12, pasto, col)
    _plano("pasto_der", BORDE_DER + 3.75, 60, -L / 4, L / 4, 0.12, pasto, col)
    # línea pintada discontinua al centro del carril (x=+2.1), un poco gastada
    pintura = bpy.data.materials.new("pintura_calle")
    pp = next(n for n in pintura.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    pp.inputs["Base Color"].default_value = (0.75, 0.72, 0.6, 1)
    pp.inputs["Roughness"].default_value = 0.6
    for i in range(-30, 30):
        y = i * 6.0
        _plano(f"linea_{i}", 2.0, 2.13, y, y + 3.0, 0.004, pintura, col)
    # objetos de calle (tamaño real)
    random.seed(7)
    modelos = {m: _importar(assets, m, col) for m in MODELOS}
    xb = BORDE_IZQ - 0.7  # sobre la banqueta, cerca del bordillo
    z = ALTO_BANQUETA
    _poner(modelos["street_lamp_01"], xb, -1.5, z, 90)
    _poner(modelos["metal_trash_can"], xb - 0.3, 6.5, z, 20)
    _poner(modelos["trashbag"], xb - 0.1, 7.3, z, 40)
    _poner(modelos["cardboard_box_01"], xb - 0.6, 7.6, z, 15, 1.4)
    _poner(modelos["fire_hydrant"], xb, 11.0, z, 0)
    _poner(modelos["tree_small_02"], BORDE_IZQ - 5.5, -9.0, 0.12, 0)
    seto = _material_seto()
    for x in (BORDE_IZQ - 4.4, BORDE_DER + 4.4):
        for y0 in range(-120, 120, 15):  # tramos de 12 m con entradas de 3 m
            _seto(f"seto_{x:.0f}_{y0}", x, y0, y0 + 12, seto, col)
    for y in (-30, 24):
        _poner(_copia(modelos["tree_small_02"], col), BORDE_IZQ - 6, y, 0.12, random.uniform(0, 360))
    for y in (-22, 22):
        _poner(_copia(modelos["street_lamp_01"], col), xb, y, z, 90)
    _poner(_copia(modelos["street_lamp_01"], col), BORDE_DER + 0.7, 4.0, z, -90)
    _poner(_copia(modelos["tree_small_02"], col), BORDE_DER + 6, 12, 0.12, 40)
    return suelo


def _material_seto():
    m = bpy.data.materials.new("seto")
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    hojas = nt.nodes.new("ShaderNodeTexVoronoi")
    hojas.inputs["Scale"].default_value = 30
    color = nt.nodes.new("ShaderNodeValToRGB")
    color.color_ramp.elements[0].color = (0.012, 0.03, 0.008, 1)
    color.color_ramp.elements[1].color = (0.07, 0.13, 0.03, 1)
    nt.links.new(hojas.outputs["Distance"], color.inputs["Fac"])
    nt.links.new(color.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    relieve = nt.nodes.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 0.8
    nt.links.new(hojas.outputs["Distance"], relieve.inputs["Height"])
    nt.links.new(relieve.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Subsurface Weight"].default_value = 0.15
    return m


def _seto(nombre, x, y0, y1, mat, col):
    """Seto recortado: caja subdividida con un desplazamiento de ruido para el borde irregular."""
    o = _caja(nombre, x - 0.55, x + 0.55, y0, y1, 0.1, 1.35, mat, col)
    o.modifiers.remove(o.modifiers["bisel"])
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 5
    sub.subdivision_type = "SIMPLE"
    tex = bpy.data.textures.get("ruido_seto") or bpy.data.textures.new("ruido_seto", "CLOUDS")
    tex.noise_scale = 0.25
    d = o.modifiers.new("hojas", "DISPLACE")
    d.texture = tex
    d.texture_coords = "GLOBAL"
    d.strength = 0.3
    d.mid_level = 0.5
    o.modifiers.new("suave", "SUBSURF").levels = 1
    return o


# ---------------------------------------------------------------- luz
def luz_tres_puntos(sol):
    """Sol bajo y cálido (principal) y relleno frío del cielo (HDRI). El contorno lo dan el
    mismo sol cuando la cámara mira hacia él y la lámpara de contorno dentro de la tolva."""
    fondo = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == "BACKGROUND")
    fondo.inputs[1].default_value = 0.6  # el cielo rellena las sombras sin aplanarlas
    sol.data.energy = 5.5
    sol.data.color = (1.0, 0.8, 0.6)
    sol.data.angle = math.radians(1.0)  # sombras nítidas
    sol.rotation_euler = (math.radians(64), 0, math.radians(325))  # 26° sobre el horizonte
    for prop, valor in (("shadow_maximum_resolution", 0.002), ("shadow_cascade_max_distance", 80),
                        ("shadow_cascade_count", 4), ("use_shadow_jitter", False)):
        if hasattr(sol.data, prop):
            setattr(sol.data, prop, valor)


def lamparas_tolva(K=1.3):
    """Luz dentro de la tolva, como en un estudio: la lámpara de trabajo de un lado es la
    principal (cálida, de lado y arriba: modela la cara), otra débil del lado contrario
    rellena, y una fría por detrás recorta la cabeza y los hombros del fondo.
    Posiciones en metros de la escena; apuntan a la zona donde se mueve la cabeza."""
    cabeza = Vector((0.13, 2.7, 1.8))
    luces = []
    for nombre, pos, energia, color, tam in (
            # 2026-12-06: principal 90→45 y más grande (0.35→0.7 m), contorno 80→35: el personaje
            # salía quemado (naranja brillante sin cara) en las tomas cercanas a la lámpara (0:20).
            ("lampara_principal", (1.15, 2.75, 2.55), 45, (1.0, 0.84, 0.64), 0.7),
            ("lampara_relleno", (-1.2, 3.9, 2.2), 6, (0.95, 0.9, 0.85), 0.8),
            ("lampara_contorno", (-0.5, 1.6, 2.9), 35, (0.72, 0.84, 1.0), 0.3)):
        d = bpy.data.lights.new(nombre, "AREA")
        d.shape = "DISK"
        d.size = tam
        d.energy = energia
        d.color = color
        o = bpy.data.objects.new(nombre, d)
        bpy.context.scene.collection.objects.link(o)
        o.location = pos
        o.rotation_euler = (cabeza - o.location).to_track_quat("-Z", "Y").to_euler()
        luces.append(o)
    return luces


def neblina(densidad=0.006):
    """Neblina ligera: lo lejano se aclara y el sol hace rayos (EEVEE volumétrico)."""
    w = bpy.context.scene.world
    nt = w.node_tree
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.75, 0.82, 0.95, 1)
    vol.inputs["Density"].default_value = densidad
    vol.inputs["Anisotropy"].default_value = 0.45  # brilla más mirando hacia el sol
    salida = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    nt.links.new(vol.outputs[0], salida.inputs["Volume"])


def eevee_calidad(sc):
    e = sc.eevee
    for prop, valor in (("use_raytracing", True), ("ray_tracing_method", "SCREEN"),
                        ("use_fast_gi", True), ("fast_gi_method", "GLOBAL_ILLUMINATION"),
                        ("fast_gi_distance", 2.0), ("shadow_ray_count", 2),
                        ("shadow_step_count", 10), ("shadow_resolution_scale", 1.0),
                        ("use_shadows", True), ("volumetric_end", 220.0),
                        ("volumetric_tile_size", "8"), ("volumetric_samples", 48),
                        ("use_volumetric_shadows", True), ("volumetric_shadow_samples", 16),
                        ("clamp_surface_indirect", 10.0)):
        try:
            setattr(e, prop, valor)
        except (AttributeError, TypeError) as err:
            print("eevee: no se pudo", prop, err)
    try:
        e.ray_tracing_options.resolution_scale = "1"
        e.ray_tracing_options.use_denoise = True
    except (AttributeError, TypeError):
        pass


def color_final(sc):
    """Contraste suave, brillo en las luces fuertes y viñeteado ligero (compositor)."""
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    sc.view_settings.exposure = -0.1
    bpy.context.view_layer.use_pass_mist = True
    ms = sc.world.mist_settings
    ms.start, ms.depth, ms.falloff = 60.0, 260.0, "QUADRATIC"
    try:
        arbol = bpy.data.node_groups.new("color_final", "CompositorNodeTree")
        sc.compositing_node_group = arbol
        n = arbol.nodes
        entrada = n.new("CompositorNodeRLayers")
        # neblina por distancia (pase Mist): lo lejano se aclara hacia un azul grisáceo
        bruma = n.new("ShaderNodeMapRange")
        bruma.inputs["To Max"].default_value = 0.18
        arbol.links.new(entrada.outputs["Mist"], bruma.inputs["Value"])
        aire = n.new("ShaderNodeMix")
        aire.data_type = "RGBA"
        aire.inputs["B"].default_value = (0.62, 0.68, 0.78, 1)
        arbol.links.new(bruma.outputs["Result"], aire.inputs["Factor"])
        arbol.links.new(entrada.outputs["Image"], aire.inputs["A"])
        brillo = n.new("CompositorNodeGlare")
        _entrada(brillo, "Type", "glare_type", "Bloom")
        _entrada(brillo, "Quality", "quality", "Medium")
        _entrada(brillo, "Threshold", "threshold", 1.2)
        _entrada(brillo, "Strength", "mix", 0.35)
        arbol.links.new(aire.outputs["Result"], brillo.inputs["Image"])
        # viñeteado: elipse borrosa que multiplica las esquinas
        elipse = n.new("CompositorNodeEllipseMask")
        _entrada(elipse, "Size", "width", (0.95, 0.95))
        borroso = n.new("CompositorNodeBlur")
        _entrada(borroso, "Size", "size_x", (300, 300))
        arbol.links.new(elipse.outputs[0], borroso.inputs["Image"])
        rango = n.new("ShaderNodeMapRange")
        rango.inputs["To Min"].default_value = 0.72
        arbol.links.new(borroso.outputs[0], rango.inputs["Value"])
        mezcla = n.new("ShaderNodeMix")
        mezcla.data_type, mezcla.blend_type = "RGBA", "MULTIPLY"
        mezcla.inputs["Factor"].default_value = 1.0
        arbol.links.new(brillo.outputs["Image"], mezcla.inputs["A"])
        arbol.links.new(rango.outputs["Result"], mezcla.inputs["B"])
        arbol.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        salida = n.new("NodeGroupOutput")
        arbol.links.new(mezcla.outputs["Result"], salida.inputs[0])
    except Exception as err:  # el compositor cambió de API varias veces; no frenar el render
        print("compositor: sin brillo/viñeta:", repr(err))


def _entrada(nodo, socket, prop, valor):
    """En Blender 5 las opciones de los nodos del compositor son entradas; antes, propiedades."""
    if socket in nodo.inputs:
        nodo.inputs[socket].default_value = valor
    elif hasattr(nodo, prop):
        setattr(nodo, prop, valor)


def armar(assets, sol, K=1.3):
    sc = bpy.context.scene
    calle(assets)
    luz_tres_puntos(sol)
    lamparas_tolva(K)
    eevee_calidad(sc)
    color_final(sc)
