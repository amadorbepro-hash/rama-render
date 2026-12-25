"""Materiales y piezas comunes del video 05 (elevador del Empire State, 1945).

Materiales "reales" (ficha 3): ladrillo con hollín, concreto, acero pintado con remaches, latón, nogal, cable de acero
trenzado, vidrio. Todo procedural (sin texturas que bajar) para que la nube y la PC salgan iguales.
"""
import math

import bmesh
import bpy
from mathutils import Vector

from maquinas import choque_comun as C

mat = C.mat
objeto = C.objeto
desde_bmesh = C.desde_bmesh
bm_caja = C.bm_caja
bm_cilindro = C.bm_cilindro
unir = C.unir
tubo = C.tubo
clave = C.clave
ocultar = C.ocultar


def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def _coord(nt, tipo="Object"):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    return tc.outputs[tipo]


def _bump(nt, b, alto, fuerza=0.2, dist=0.01):
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = fuerza
    bump.inputs["Distance"].default_value = dist
    nt.links.new(alto, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return bump


def _mix_color(nt, fac, a, b):
    m = nt.nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    nt.links.new(fac, m.inputs["Factor"])
    if isinstance(a, tuple):
        m.inputs["A"].default_value = (*a[:3], 1)
    else:
        nt.links.new(a, m.inputs["A"])
    if isinstance(b, tuple):
        m.inputs["B"].default_value = (*b[:3], 1)
    else:
        nt.links.new(b, m.inputs["B"])
    return m.outputs["Result"]


def _ruido(nt, vec, escala, detalle=5.0, estirar=None):
    if estirar is not None:
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = estirar
        nt.links.new(vec, mp.inputs["Vector"])
        vec = mp.outputs["Vector"]
    r = nt.nodes.new("ShaderNodeTexNoise")
    r.inputs["Scale"].default_value = escala
    r.inputs["Detail"].default_value = detalle
    nt.links.new(vec, r.inputs["Vector"])
    return r.outputs["Fac"]


def _rampa(nt, valor, a, b):
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = a
    mr.inputs["From Max"].default_value = b
    nt.links.new(valor, mr.inputs["Value"])
    return mr.outputs["Result"]


def ladrillo(nombre="e_ladrillo", c1=(0.12, 0.042, 0.028), c2=(0.075, 0.028, 0.02), mortero=(0.15, 0.14, 0.125),
             escala=1.0, hollin=0.8, eje="Y"):
    """Ladrillo rojo oscuro con mortero, relieve y chorreados de hollín verticales (hueco de 1931)."""
    m = mat(nombre, c1, rug=0.88)
    nt, b = m.node_tree, _bsdf(m)
    vec = _coord(nt)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (math.radians(90), 0, math.radians(90) if eje == "X" else 0)  # filas horizontales; eje = normal de la pared
    nt.links.new(vec, mp.inputs["Vector"])
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = (*c1, 1)
    br.inputs["Color2"].default_value = (*c2, 1)
    br.inputs["Mortar"].default_value = (*mortero, 1)
    br.inputs["Scale"].default_value = 2.4 * escala
    br.inputs["Mortar Size"].default_value = 0.03
    br.inputs["Brick Width"].default_value = 0.55
    br.inputs["Row Height"].default_value = 0.2
    br.offset = 0.5
    nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
    # hollín: ruido estirado en vertical, oscurece hacia abajo de cada chorreado
    sucio = _ruido(nt, vec, 1.2, 4.0, estirar=(2.0, 2.0, 0.6))
    f = _rampa(nt, sucio, 0.5, 0.8)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = hollin
    nt.links.new(f, mul.inputs[0])
    col = _mix_color(nt, mul.outputs[0], br.outputs["Color"], (0.015, 0.013, 0.012))
    nt.links.new(col, b.inputs["Base Color"])
    _bump(nt, b, br.outputs["Fac"], 0.35, 0.02)
    return m


def concreto(nombre="e_concreto", color=(0.16, 0.16, 0.165), escala=8.0, manchas=0.5, rug=0.9):
    m = mat(nombre, color, rug=rug)
    nt, b = m.node_tree, _bsdf(m)
    vec = _coord(nt)
    r = _ruido(nt, vec, escala, 8.0)
    f = _rampa(nt, r, 0.35, 0.7)
    oscuro = tuple(c * (1 - manchas) for c in color)
    col = _mix_color(nt, f, oscuro, color)
    nt.links.new(col, b.inputs["Base Color"])
    fino = _ruido(nt, vec, 260.0, 4.0)
    _bump(nt, b, fino, 0.12, 0.004)
    return m


def acero_pintado(nombre, color, rug=0.45, gastado=0.25, coat=0.3):
    """Acero pintado (esmalte) con bordes gastados hacia metal y algo de óxido/grasa en manchas."""
    m = mat(nombre, color, metal=0.0, rug=rug, coat=coat, coat_rug=0.2)
    nt, b = m.node_tree, _bsdf(m)
    vec = _coord(nt)
    r = _ruido(nt, vec, 38.0, 8.0)
    f = _rampa(nt, r, 0.68, 0.76)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = gastado
    nt.links.new(f, mul.inputs[0])
    col = _mix_color(nt, mul.outputs[0], color, (0.16, 0.15, 0.14))
    nt.links.new(col, b.inputs["Base Color"])
    nt.links.new(mul.outputs[0], b.inputs["Metallic"])
    fino = _ruido(nt, vec, 400.0, 3.0)
    _bump(nt, b, fino, 0.05, 0.002)
    return m


def hierro_fundido(nombre="e_hierro_fundido", color=(0.035, 0.034, 0.033), pintura=None, gastado=0.45):
    """Hierro fundido: grano de arena del molde (relieve fino), manchas de aceite brillantes y desgaste a metal.
    `pintura`: color del esmalte viejo encima (None = hierro pelado, pavonado)."""
    base = pintura or color
    m = mat(nombre, base, metal=0.0 if pintura else 0.75, rug=0.6, coat=0.25 if pintura else 0.0, coat_rug=0.3)
    nt, b = m.node_tree, _bsdf(m)
    vec = _coord(nt)
    r = _ruido(nt, vec, 30.0, 8.0)
    gast = _rampa(nt, r, 0.66, 0.78)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = gastado
    nt.links.new(gast, mul.inputs[0])
    col = _mix_color(nt, mul.outputs[0], base, (0.2, 0.19, 0.18))
    # manchas de aceite: más oscuro y más liso
    ac = _rampa(nt, _ruido(nt, vec, 3.0, 4.0), 0.55, 0.7)
    col2 = _mix_color(nt, ac, (1, 1, 1), (0.35, 0.33, 0.3))
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
    mx.inputs["Factor"].default_value = 1.0
    nt.links.new(col, mx.inputs["A"]); nt.links.new(col2, mx.inputs["B"])
    nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = 0.62, 0.22
    nt.links.new(ac, rr.inputs["Value"])
    nt.links.new(rr.outputs[0], b.inputs["Roughness"])
    nt.links.new(mul.outputs[0], b.inputs["Metallic"]) if pintura else None
    grano = _ruido(nt, vec, 260.0, 2.0)
    _bump(nt, b, grano, 0.12, 0.003)
    return m


def acero(nombre="e_acero", color=(0.55, 0.55, 0.56), rug=0.32, aceite=0.4):
    """Acero desnudo (rieles, cables): metálico con vetas de aceite oscuro."""
    m = mat(nombre, color, metal=1.0, rug=rug)
    nt, b = m.node_tree, _bsdf(m)
    vec = _coord(nt)
    r = _ruido(nt, vec, 6.0, 6.0, estirar=(5.0, 5.0, 0.5))
    f = _rampa(nt, r, 0.4, 0.7)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = aceite
    nt.links.new(f, mul.inputs[0])
    col = _mix_color(nt, mul.outputs[0], color, (0.08, 0.07, 0.06))
    nt.links.new(col, b.inputs["Base Color"])
    rr = _mix_color(nt, mul.outputs[0], (rug, rug, rug), (0.6, 0.6, 0.6))
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(rr, sep.inputs[0])
    nt.links.new(sep.outputs[0], b.inputs["Roughness"])
    return m


def cable_acero(nombre="e_cable", color=(0.42, 0.41, 0.40)):
    """Cable de acero trenzado: rayas en hélice con relieve (en coordenadas de objeto: el cable va en Z)."""
    m = mat(nombre, color, metal=1.0, rug=0.38)
    nt, b = m.node_tree, _bsdf(m)
    w = nt.nodes.new("ShaderNodeTexWave")
    w.wave_type = "BANDS"
    w.bands_direction = "DIAGONAL"
    w.inputs["Scale"].default_value = 60.0
    w.inputs["Distortion"].default_value = 0.0
    nt.links.new(_coord(nt, "UV"), w.inputs["Vector"])
    col = _mix_color(nt, w.outputs["Fac"], (0.12, 0.115, 0.11), color)
    nt.links.new(col, b.inputs["Base Color"])
    _bump(nt, b, w.outputs["Fac"], 0.6, 0.003)
    return m


def laton(nombre="e_laton", color=(0.80, 0.56, 0.26), rug=0.22, patina=0.3):
    m = mat(nombre, color, metal=1.0, rug=rug)
    nt, b = m.node_tree, _bsdf(m)
    vec = _coord(nt)
    r = _ruido(nt, vec, 9.0, 6.0)
    f = _rampa(nt, r, 0.5, 0.8)
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = patina
    nt.links.new(f, mul.inputs[0])
    col = _mix_color(nt, mul.outputs[0], color, (0.30, 0.20, 0.09))
    nt.links.new(col, b.inputs["Base Color"])
    return m


def madera(nombre="e_nogal", c1=(0.13, 0.055, 0.025), c2=(0.06, 0.022, 0.01), escala=3.0, brillo=0.6, eje="Z"):
    """Nogal barnizado: vetas largas (ondas distorsionadas) con capa de barniz."""
    m = mat(nombre, c1, rug=0.45, coat=brillo, coat_rug=0.12)
    nt, b = m.node_tree, _bsdf(m)
    vec = _coord(nt)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 0.12) if eje == "Z" else ((0.12, 1.0, 1.0) if eje == "X" else (1.0, 0.12, 1.0))
    nt.links.new(vec, mp.inputs["Vector"])
    w = nt.nodes.new("ShaderNodeTexWave")
    w.wave_type = "RINGS"
    w.inputs["Scale"].default_value = escala
    w.inputs["Distortion"].default_value = 9.0
    w.inputs["Detail"].default_value = 4.0
    nt.links.new(mp.outputs["Vector"], w.inputs["Vector"])
    col = _mix_color(nt, w.outputs["Fac"], c2, c1)
    nt.links.new(col, b.inputs["Base Color"])
    _bump(nt, b, w.outputs["Fac"], 0.05, 0.002)
    return m


def marmol(nombre="e_marmol", c1=(0.55, 0.47, 0.36), c2=(0.22, 0.16, 0.10), escala=2.0):
    """Mármol veteado (vestíbulos del Empire State: tonos miel y café). Nubes suaves + vetas finas, sin manchas grandes."""
    m = mat(nombre, c1, rug=0.12, coat=0.4, coat_rug=0.05)
    nt, b = m.node_tree, _bsdf(m)
    vec = _coord(nt)
    nube = _rampa(nt, _ruido(nt, vec, 1.6 * escala, 4.0), 0.35, 0.7)
    base = _mix_color(nt, nube, tuple(c * 0.86 for c in c1), tuple(min(1.0, c * 1.06) for c in c1))
    w = nt.nodes.new("ShaderNodeTexWave")
    w.wave_type = "BANDS"
    w.inputs["Scale"].default_value = escala * 0.7
    w.inputs["Distortion"].default_value = 7.0
    w.inputs["Detail"].default_value = 4.0
    w.inputs["Detail Scale"].default_value = 1.5
    nt.links.new(vec, w.inputs["Vector"])
    veta = _rampa(nt, w.outputs["Fac"], 0.93, 1.0)
    media = nt.nodes.new("ShaderNodeMath")
    media.operation = "MULTIPLY"
    media.inputs[1].default_value = 0.65
    nt.links.new(veta, media.inputs[0])
    col = _mix_color(nt, media.outputs[0], base, c2)
    nt.links.new(col, b.inputs["Base Color"])
    return m


def emisivo(nombre, color, fuerza):
    return C.emisivo(nombre, color, fuerza)


def vidrio(nombre="e_vidrio", color=(0.8, 0.9, 0.95), alfa=0.25, rug=0.05):
    return mat(nombre, color, rug=rug, alfa=alfa, ior=1.45)


def con_propiedad(m, prop, color, fuerza):
    return C.con_propiedad(m, prop, color, fuerza)


# ---------------------------------------------------------------------------------------- niebla barata
def niebla(m, color, distancia, minimo=0.0):
    """Mezcla el sombreado con un color de niebla según la distancia a la cámara (sin volumen: casi gratis).
    factor = 1 - exp(-d / distancia)."""
    nt = m.node_tree
    sal = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    if not sal.inputs["Surface"].links:
        return m
    original = sal.inputs["Surface"].links[0].from_socket
    cam = nt.nodes.new("ShaderNodeCameraData")
    div = nt.nodes.new("ShaderNodeMath")
    div.operation = "DIVIDE"
    div.inputs[1].default_value = -distancia
    nt.links.new(cam.outputs["View Distance"], div.inputs[0])
    ex = nt.nodes.new("ShaderNodeMath")
    ex.operation = "EXPONENT"
    nt.links.new(div.outputs[0], ex.inputs[0])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(ex.outputs[0], inv.inputs[1])
    mx = nt.nodes.new("ShaderNodeMath")
    mx.operation = "MAXIMUM"
    mx.inputs[1].default_value = minimo
    nt.links.new(inv.outputs[0], mx.inputs[0])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color[:3], 1)
    e.inputs["Strength"].default_value = 1.0
    mz = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mx.outputs[0], mz.inputs[0])
    nt.links.new(original, mz.inputs[1])
    nt.links.new(e.outputs[0], mz.inputs[2])
    nt.links.new(mz.outputs[0], sal.inputs["Surface"])
    return m


def cull(m):
    """Cara trasera invisible: la pared más cercana a la cámara desaparece (corte limpio estilo Jared Owen)."""
    for at in ("use_backface_culling",):
        try:
            setattr(m, at, True)
        except AttributeError:
            pass
    return m


# ---------------------------------------------------------------------------------------- rótulos
def texto(nombre, cuerpo, col, tam, pos, rot=(math.radians(90), 0, 0), material=None, extruir=0.0, centro=True):
    cu = bpy.data.curves.new(nombre, "FONT")
    cu.body = cuerpo
    cu.size = tam
    cu.extrude = extruir
    cu.resolution_u = 3
    if centro:
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
    o = bpy.data.objects.new(nombre, cu)
    col.objects.link(o)
    o.location = pos
    o.rotation_euler = rot
    if material is not None:
        cu.materials.append(material)
    return o


# ---------------------------------------------------------------------------------------- luces
def luz(col, nombre, tipo, pos, energia, color=(1, 1, 1), tam=0.5, mira=None, sombra=True, cono=None):
    ld = bpy.data.lights.new(nombre, tipo)
    ld.energy = energia
    ld.color = color
    if tipo == "AREA":
        ld.size = tam
    elif tipo in ("POINT", "SPOT"):
        ld.shadow_soft_size = tam
    elif tipo == "SUN":
        ld.angle = math.radians(tam)
    if tipo == "SPOT":
        ld.spot_size = math.radians(cono or 60)
        ld.spot_blend = 0.5
    try:
        ld.use_shadow = sombra
    except AttributeError:
        pass
    o = bpy.data.objects.new(nombre, ld)
    col.objects.link(o)
    o.location = pos
    if mira is not None:
        o.rotation_euler = (Vector(mira) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    o["energia_base"] = energia
    return o


def kelvin(k):
    """Color aproximado de una temperatura de color (lámparas incandescentes ~2700 K)."""
    t = k / 100.0
    r = 1.0 if t <= 66 else min(1.0, 1.292936 * ((t - 60) ** -0.1332047592))
    g = (0.39008157 * math.log(t) - 0.63184144) if t <= 66 else 1.129890 * ((t - 60) ** -0.0755148492)
    b = 1.0 if t >= 66 else (0.0 if t <= 19 else 0.54320678 * math.log(t - 10) - 1.19625408)
    return (max(0, min(1, r)), max(0, min(1, g)), max(0, min(1, b)))
