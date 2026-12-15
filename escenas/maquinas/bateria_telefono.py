"""Batería de teléfono (video 03): tres lugares reales, separados en el espacio, en la misma escena.

  cuarto  (origen 0, 0, 0)       cama, almohada, mesa de noche, lámpara, ventana de luna, teléfono cargando
  celda   (origen 12, 0, 0.1)    celda de bolsa AMPLIADA que se abre en capas, con el pelo a escala
  cabina  (origen -16, 0, 0)     cabina de avión low poly con puerta a la manga y un teléfono que echa humo

Unidades en metros; la cámara de las fichas mira desde -Y; el personaje mide ~1.75 m.
Lista de anclas y acciones: videos/03_bateria_telefono/maquina_notas.md
Sin números en 3D: el calor se ve con color (azul -> rojo -> blanco-naranja), hinchazón y humo.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

CONFIG = {
    "humo_planos": 12,     # planos de humo por emisor
    "chispas": 20,         # chispas de la fuga térmica
    "iones": 14,           # iones que cruzan el separador
    "pulsos": 6,           # pulsos de corriente que suben por el cable
    "telefono_heroe": False,   # True = solo las 3 escenas del teléfono héroe (miniaturas); no toca el video
    "aire_calor": False,   # lámina de aire que ondula sobre el teléfono caliente (refracción; suma ~35 % al tiempo de esas tomas)
    "manana": False,       # True = cuarto de día (sol por la ventana, sábanas claras); solo la ficha de miniaturas
    "luz_cine": True,      # apaga el estudio plano de las fichas y alumbra con llave + contraluz (vista previa del 2026-12-14: "muy gris, muy plana")
}
ORG_CUARTO = Vector((0, 0, 0))
ORG_CELDA = Vector((12, 0, 0.1))     # z = parte de arriba de la tarima
ORG_CABINA = Vector((-16, 0, 0))

_ST = {}   # último valor puesto en cada propiedad animada: así las acciones se encadenan sin leer la escena


# ---- animación ------------------------------------------------------------------------------
def _curvas(accion):
    from planos import _curvas as c
    return c(accion)


def _curvas_de(idb):
    """Solo las curvas de ESTE datablock (en Blender 5 varios comparten acción, cada uno con su slot)."""
    ad = idb.animation_data
    act, slot = ad.action, getattr(ad, "action_slot", None)
    if slot is None or not hasattr(act, "layers"):
        return _curvas(act)
    res = []
    for capa in act.layers:
        for tira in capa.strips:
            cb = tira.channelbag(slot)
            if cb:
                res.extend(cb.fcurves)
    return res


def _leer(idb, prop):
    if prop[0] == "@":
        return float(idb[prop[1:]])
    v = idb.path_resolve(prop) if "." in prop else getattr(idb, prop)
    return tuple(v) if hasattr(v, "__len__") else v


def _escribir(idb, prop, v):
    if prop[0] == "@":
        idb[prop[1:]] = v
    elif "." in prop:
        base, _, att = prop.rpartition(".")
        setattr(idb.path_resolve(base), att, v)
    else:
        setattr(idb, prop, v)


def _ruta(prop):
    return '["%s"]' % prop[1:] if prop[0] == "@" else prop


def _clave(idb, prop, f, v):
    _escribir(idb, prop, v)
    idb.keyframe_insert(_ruta(prop), frame=int(round(f)))


def _llave_est(idb, prop):
    return (idb.bl_rna.identifier, idb.name, prop)


def _interp(idb, prop, fa, fb, modo):
    ad = idb.animation_data
    if not ad or not ad.action:
        return
    ruta = _ruta(prop)
    for fc in _curvas_de(idb):
        if fc.data_path == ruta:
            for k in fc.keyframe_points:
                if fa <= k.co.x <= fb:
                    k.interpolation = modo


def anim(idb, prop, f0, f1, v1, modo="BEZIER"):
    """Va del valor actual a v1 entre los cuadros f0 y f1 y lo deja ahí."""
    f0, f1 = int(round(f0)), int(round(f1))
    k = _llave_est(idb, prop)
    v0 = _ST.get(k, None)
    if v0 is None:
        v0 = _leer(idb, prop)
    _clave(idb, prop, f0, v0)
    if f1 > f0:
        _clave(idb, prop, f1, v1)
        _interp(idb, prop, f0, f1, modo)
    else:
        _clave(idb, prop, f0, v1)
    _ST[k] = v1


def salto(idb, prop, f, v):
    """Cambio de golpe en el cuadro f (para abrir o cerrar entre tomas)."""
    f = int(round(f))
    k = _llave_est(idb, prop)
    v0 = _ST.get(k, None)
    if v0 is None:
        v0 = _leer(idb, prop)
    if f > 1:
        _clave(idb, prop, f - 1, v0)
    _clave(idb, prop, f, v)
    _interp(idb, prop, f - 1, f, "CONSTANT")
    _ST[k] = v


def _ciclar(o, f0, f1, ph0, largo, us, valor, final=None):
    """Partícula en ciclos: valor(u) -> {propiedad: valor} con u en 0..1; claves lineales en las posiciones `us`.
    ph0: fase al empezar (negativa = espera). Devuelve la fase al terminar. `final(fase)` pone un último cuadro."""
    f0, f1 = int(round(f0)), int(round(f1))
    props = list(valor(0.0).keys())

    def poner(f, d):
        for p, v in d.items():
            _clave(o, p, f, v)

    def en(fase):
        return valor(max(fase, 0.0) - math.floor(max(fase, 0.0)) if fase < 0 or fase % 1 else 0.0)

    poner(f0, valor(0.0) if ph0 < 0 else en(ph0))
    ph1 = ph0 + (f1 - f0) / largo
    eventos = {}
    for k in range(math.floor(ph0) - 1, math.ceil(ph1) + 1):
        for u in us:
            p = k + u
            if p < 0:
                continue
            t = f0 + (p - ph0) * largo + (1 if u == 0 else 0)
            t = int(round(t))
            if f0 < t < f1:
                eventos[t] = valor(u)
    for t, d in sorted(eventos.items()):
        poner(t, d)
    poner(f1, valor(0.0) if ph1 < 0 else en(ph1))
    for p in props:
        _interp(o, p, f0, f1, "LINEAR")
    est = final(ph1) if final else None
    if est:
        for p, v in est.items():
            _clave(o, p, f1 + 1, v)
        _interp(o, props[0], f1, f1 + 1, "CONSTANT")
    fin = dict(valor(0.0) if ph1 < 0 else en(ph1))
    fin.update(est or {})
    for p in props:
        _ST[_llave_est(o, p)] = fin[p]
    _ST[(o.name, "fase")] = ph1
    return ph1


# ---- mallas -----------------------------------------------------------------------------------
def _bm_caja(bm, c, d, mi=0, bisel=0.0, rotz=0.0):
    r = bmesh.ops.create_cube(bm, size=1.0)
    rz = Matrix.Rotation(math.radians(rotz), 3, "Z")
    for v in r["verts"]:
        p = rz @ Vector((v.co.x * d[0], v.co.y * d[1], v.co.z * d[2]))
        v.co = p + Vector(c)
    for f in {f for v in r["verts"] for f in v.link_faces}:
        f.material_index = mi
    if bisel > 0:
        es = list({e for v in r["verts"] for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=es, offset=bisel, segments=2, affect="EDGES")


def _bm_quad(bm, pts, normal, mi=0, uv=False):
    vs = [bm.verts.new(p) for p in pts]
    n = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[2]) - Vector(pts[0]))
    if n.dot(Vector(normal)) < 0:
        vs = vs[::-1]
    f = bm.faces.new(vs)
    f.material_index = mi
    if uv:
        capa = bm.loops.layers.uv.verify()
        for lp in f.loops:
            i = pts.index(tuple(lp.vert.co)) if tuple(lp.vert.co) in pts else 0
            lp[capa].uv = ((0, 0), (1, 0), (1, 1), (0, 1))[i]
    return f


def _bm_cil(bm, c, r, h, eje="Z", lados=16, mi=0, r2=None):
    rot = {"Z": Matrix.Identity(4), "X": Matrix.Rotation(math.pi / 2, 4, "Y"),
           "Y": Matrix.Rotation(-math.pi / 2, 4, "X")}[eje]
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=lados, radius1=r,
                                radius2=(r if r2 is None else r2), depth=h, matrix=Matrix.Translation(c) @ rot)
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mi


def _bm_esfera(bm, c, r, mi=0, seg=(12, 7), escala=(1, 1, 1)):
    m = Matrix.Translation(c) @ Matrix.Diagonal((escala[0], escala[1], escala[2], 1.0))
    res = bmesh.ops.create_uvsphere(bm, u_segments=seg[0], v_segments=seg[1], radius=r, matrix=m)
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mi


def _bm_tubo(bm, pts, r, lados=6, mi=0):
    pts = [Vector(p) for p in pts]
    anillos = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(a).normalized()
        v = t.cross(u).normalized()
        anillos.append([bm.verts.new(p + (u * math.cos(math.tau * k / lados) + v * math.sin(math.tau * k / lados)) * r)
                        for k in range(lados)])
    for i in range(len(pts) - 1):
        for k in range(lados):
            k2 = (k + 1) % lados
            f = bm.faces.new((anillos[i][k], anillos[i][k2], anillos[i + 1][k2], anillos[i + 1][k]))
            f.material_index = mi


def _objeto(nombre, col, bm, mats, padre=None, suave=False, pos=(0, 0, 0)):
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if suave:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(nombre, me)
    col.objects.link(o)
    o.location = pos
    if padre is not None:
        o.parent = padre
    return o


def _cajas(nombre, col, mats, lista, padre=None, suave=False, pos=(0, 0, 0)):
    """lista de (centro, dimensiones, índice de material, bisel[, giro en z])."""
    bm = bmesh.new()
    for it in lista:
        _bm_caja(bm, it[0], it[1], it[2] if len(it) > 2 else 0, it[3] if len(it) > 3 else 0.0,
                 it[4] if len(it) > 4 else 0.0)
    return _objeto(nombre, col, bm, mats, padre, suave, pos)


def _empty(nombre, col, pos=(0, 0, 0), padre=None):
    o = bpy.data.objects.new(nombre, None)
    col.objects.link(o)
    o.location = pos
    if padre is not None:
        o.parent = padre
    return o


def _luz(col, nombre, tipo, pos, energia, color, apunta=None, tam=None, corte=None, forma=None):
    ld = bpy.data.lights.new(nombre, tipo)
    ld.energy, ld.color = energia, color
    if tipo == "AREA":
        ld.size = tam[0]
        if forma:
            ld.shape, ld.size_y = "RECTANGLE", tam[1]
    if tipo == "POINT":
        ld.shadow_soft_size = 0.06
    if corte:
        for att, val in (("use_custom_distance", True), ("cutoff_distance", corte)):
            try:
                setattr(ld, att, val)
            except (AttributeError, TypeError):
                pass
    o = bpy.data.objects.new(nombre, ld)
    col.objects.link(o)
    o.location = pos
    if apunta is not None:
        o.rotation_euler = (Vector(apunta) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    return o


def _props(o, **kw):
    for k, v in kw.items():
        o[k] = float(v)


def _sin_sombra(o):
    for att in ("visible_shadow",):
        if hasattr(o, att):
            setattr(o, att, False)


# ---- materiales -------------------------------------------------------------------------------
def _blend(m, modo):
    for att, val in (("surface_render_method", modo), ("blend_method", "BLEND" if modo == "BLENDED" else "HASHED")):
        try:
            setattr(m, att, val)
        except (TypeError, AttributeError):
            pass


def _mat(nombre, color, metal=0.0, rug=0.5, emi=None, emi_f=0.0, culling=False, alfa=None, modo="DITHERED"):
    m = bpy.data.materials.new(nombre)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rug
    if emi is not None:
        b.inputs["Emission Color"].default_value = (*emi, 1)
        b.inputs["Emission Strength"].default_value = emi_f
    if alfa is not None:
        b.inputs["Alpha"].default_value = alfa
        _blend(m, modo)
    if culling:
        m.use_backface_culling = True
    return m


def _veta(m, oscuro, claro, rug):
    """Veta de madera procedimental (ruido estirado a lo largo) en el color base del material."""
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.5, 60.0, 1.5)     # ruido muy estirado a lo largo de x = vetas rectas
    w = nt.nodes.new("ShaderNodeTexNoise")
    w.inputs["Scale"].default_value = 2.0
    w.inputs["Detail"].default_value = 8.0
    w.inputs["Roughness"].default_value = 0.6
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (*oscuro, 1)
    r.color_ramp.elements[1].color = (*claro, 1)
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.35, 0.68   # el ruido vive cerca de 0,5
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], w.inputs["Vector"])
    nt.links.new(w.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rug


def _vidrio_reflejo(m, fuerza=0.45):
    """Cristal negro que se lee como vidrio aunque el cuarto esté oscuro: barniz brillante, un brillo en los bordes
    (fresnel) y una franja diagonal suave de reflejo pintada como emisión tenue (2026-12-14: la pantalla levantada
    se veía como una tabla negra mate)."""
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.03
    for nombre_in, v in (("Coat Weight", 1.0), ("Coat Roughness", 0.02), ("Specular IOR Level", 0.7)):
        if nombre_in in b.inputs:
            b.inputs[nombre_in].default_value = v
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    diag = _math(nt, "ADD", sep.outputs["X"], _math(nt, "MULTIPLY", sep.outputs["Y"], 0.55).outputs[0])
    banda = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", diag.outputs[0], 0.62).outputs[0])
    banda = _math(nt, "SUBTRACT", 1.0, _math(nt, "DIVIDE", banda.outputs[0], 0.22).outputs[0], clamp=True)
    banda2 = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", diag.outputs[0], 0.95).outputs[0])
    banda2 = _math(nt, "SUBTRACT", 1.0, _math(nt, "DIVIDE", banda2.outputs[0], 0.05).outputs[0], clamp=True)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    total = _math(nt, "ADD", _math(nt, "POWER", banda.outputs[0], 2.0).outputs[0],
                  _math(nt, "MULTIPLY", banda2.outputs[0], 0.6).outputs[0])
    total = _math(nt, "ADD", total.outputs[0], _math(nt, "MULTIPLY", lw.outputs["Facing"], 0.5).outputs[0])
    b.inputs["Emission Color"].default_value = (0.55, 0.66, 0.90, 1)
    nt.links.new(_math(nt, "MULTIPLY", total.outputs[0], fuerza).outputs[0], b.inputs["Emission Strength"])
    return m


def _emisivo(nombre, color, fuerza):
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = fuerza
    nt.links.new(e.outputs[0], sal.inputs["Surface"])
    return m


def _nodo(nt, tipo, **kw):
    n = nt.nodes.new(tipo)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def _attr(nt, nombre):
    return _nodo(nt, "ShaderNodeAttribute", attribute_type="OBJECT", attribute_name=nombre)


def _math(nt, op, a=None, b=None, clamp=False):
    n = _nodo(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n


# calor 0..1: azul frío -> rojo -> naranja -> blanco-naranja
CALOR = [(0.0, (0.08, 0.30, 1.0)), (0.18, (0.45, 0.10, 0.65)), (0.34, (1.0, 0.07, 0.03)), (0.62, (1.0, 0.30, 0.03)),
         (0.84, (1.0, 0.60, 0.18)), (1.0, (1.0, 0.90, 0.70))]


def calor_color(t):
    t = min(max(t, 0.0), 1.0)
    for (a, ca), (b, cb) in zip(CALOR, CALOR[1:]):
        if t <= b:
            u = (t - a) / (b - a)
            return tuple(ca[i] + (cb[i] - ca[i]) * u for i in range(3))
    return CALOR[-1][1]


def _rampa_calor(nt, entrada):
    r = nt.nodes.new("ShaderNodeValToRGB")
    el = r.color_ramp.elements
    for pos, _ in CALOR[1:-1]:
        el.new(pos)
    for e, (pos, c) in zip(el, CALOR):
        e.position, e.color = pos, (*c, 1)
    nt.links.new(entrada, r.inputs["Fac"])
    return r


def _mat_capa(nombre, color, metal, rug, alfa=1.0, huecos=False, fuerza=1.6, rug_var=0.0, arruga=0.0):
    """Material que responde a las propiedades de objeto 'calor' (brillo azul->rojo->blanco), 'hollin' (se
    ennegrece) y, con huecos=True, 'derrite' (se perfora)."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rug
    if rug_var > 0:   # rugosidad que varía un poco de punto a punto: el metal no se ve de plástico
        rz = _nodo(nt, "ShaderNodeTexNoise")
        rz.inputs["Scale"].default_value, rz.inputs["Detail"].default_value = 700.0, 3.0
        cz = _nodo(nt, "ShaderNodeTexCoord")
        nt.links.new(cz.outputs["Object"], rz.inputs["Vector"])
        mz = _nodo(nt, "ShaderNodeMapRange")
        mz.inputs["From Min"].default_value, mz.inputs["From Max"].default_value = 0.3, 0.7
        mz.inputs["To Min"].default_value, mz.inputs["To Max"].default_value = max(rug - rug_var, 0.03), rug + rug_var
        nt.links.new(rz.outputs["Fac"], mz.inputs["Value"])
        nt.links.new(mz.outputs["Result"], b.inputs["Roughness"])
    if arruga > 0:   # arruga fina de lámina: capta reflejos (aluminio laminado de la bolsa)
        tc = _nodo(nt, "ShaderNodeTexCoord")
        n1 = _nodo(nt, "ShaderNodeTexNoise")
        n1.inputs["Scale"].default_value, n1.inputs["Detail"].default_value = 45.0, 5.0
        n1.inputs["Roughness"].default_value = 0.65
        nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
        bu = _nodo(nt, "ShaderNodeBump")
        bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = arruga, 0.003
        nt.links.new(n1.outputs["Fac"], bu.inputs["Height"])
        nt.links.new(bu.outputs["Normal"], b.inputs["Normal"])
    hol = _attr(nt, "hollin")
    mix = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
    nt.links.new(hol.outputs["Fac"], mix.inputs[0])
    mix.inputs[6].default_value = (*color, 1)
    mix.inputs[7].default_value = (0.008, 0.008, 0.008, 1)
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    cal = _attr(nt, "calor")
    rampa = _rampa_calor(nt, cal.outputs["Fac"])
    nt.links.new(rampa.outputs["Color"], b.inputs["Emission Color"])
    fu = _math(nt, "MULTIPLY", cal.outputs["Fac"], fuerza)
    apaga = _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", hol.outputs["Fac"], 0.65).outputs[0])
    fu2 = _math(nt, "MULTIPLY", fu.outputs[0], apaga.outputs[0])
    nt.links.new(fu2.outputs[0], b.inputs["Emission Strength"])
    if huecos or alfa < 1.0:
        _blend(m, "DITHERED")
    if huecos:
        der = _attr(nt, "derrite")
        ruido = _nodo(nt, "ShaderNodeTexNoise")
        ruido.inputs["Scale"].default_value, ruido.inputs["Detail"].default_value = 5.0, 4.0
        umbral = _math(nt, "MULTIPLY", der.outputs["Fac"], 0.66)
        hueco = _math(nt, "LESS_THAN", ruido.outputs["Fac"], umbral.outputs[0])
        resto = _math(nt, "SUBTRACT", 1.0, hueco.outputs[0])
        a = _math(nt, "MULTIPLY", resto.outputs[0], alfa)
        nt.links.new(a.outputs[0], b.inputs["Alpha"])
    else:
        b.inputs["Alpha"].default_value = alfa
    return m


def _mat_pelicula():
    """Película fina sobre el ánodo; 'grieta' (0..1) avanza grietas brillantes y la desprende."""
    m = bpy.data.materials.new("bt_pelicula")
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.85, 0.5, 0.2, 1)
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Metallic"].default_value = 0.3
    _blend(m, "DITHERED")
    gr = _attr(nt, "grieta")
    vor = _nodo(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    vor.inputs["Scale"].default_value = 6.0
    ruido = _nodo(nt, "ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 2.5
    zona = _math(nt, "LESS_THAN", ruido.outputs["Fac"], _math(nt, "MULTIPLY", gr.outputs["Fac"], 0.85).outputs[0])
    linea = _math(nt, "LESS_THAN", vor.outputs["Distance"], 0.07)
    grieta = _math(nt, "MULTIPLY", zona.outputs[0], linea.outputs[0])
    cae = _math(nt, "LESS_THAN", ruido.outputs["Fac"], _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", gr.outputs["Fac"], 0.5).outputs[0], 0.9).outputs[0])
    b.inputs["Emission Color"].default_value = (1.0, 0.4, 0.05, 1)
    fu = _math(nt, "MULTIPLY", grieta.outputs[0], 7.0)
    nt.links.new(fu.outputs[0], b.inputs["Emission Strength"])
    a = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, cae.outputs[0]).outputs[0], 0.7)
    nt.links.new(a.outputs[0], b.inputs["Alpha"])
    return m


def _mat_humo(nombre, tono=0.35):
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (tono, tono, tono * 1.02, 1)
    b.inputs["Roughness"].default_value = 1.0
    b.inputs["Emission Color"].default_value = (tono, tono * 0.97, tono * 0.95, 1)
    b.inputs["Emission Strength"].default_value = 0.18
    _blend(m, "BLENDED")
    m.use_backface_culling = False
    coord = _nodo(nt, "ShaderNodeTexCoord")
    dist = _nodo(nt, "ShaderNodeVectorMath", operation="DISTANCE")
    dist.inputs[1].default_value = (0.5, 0.5, 0.0)
    nt.links.new(coord.outputs["UV"], dist.inputs[0])
    rad = _nodo(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    rad.inputs["From Min"].default_value, rad.inputs["From Max"].default_value = 0.12, 0.5
    rad.inputs["To Min"].default_value, rad.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(dist.outputs["Value"], rad.inputs["Value"])
    info = _nodo(nt, "ShaderNodeObjectInfo")
    despl = _math(nt, "MULTIPLY", info.outputs["Random"], 17.0)
    comb = _nodo(nt, "ShaderNodeCombineXYZ")
    nt.links.new(despl.outputs[0], comb.inputs["X"])
    nt.links.new(despl.outputs[0], comb.inputs["Y"])
    suma = _nodo(nt, "ShaderNodeVectorMath", operation="ADD")
    nt.links.new(coord.outputs["UV"], suma.inputs[0])
    nt.links.new(comb.outputs[0], suma.inputs[1])
    ruido = _nodo(nt, "ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value, ruido.inputs["Detail"].default_value = 4.0, 5.0
    nt.links.new(suma.outputs[0], ruido.inputs["Vector"])
    mp = _nodo(nt, "ShaderNodeMapRange")
    mp.inputs["From Min"].default_value, mp.inputs["From Max"].default_value = 0.2, 0.5
    nt.links.new(ruido.outputs["Fac"], mp.inputs["Value"])
    al = _attr(nt, "alfa")
    a1 = _math(nt, "MULTIPLY", rad.outputs["Result"], mp.outputs["Result"])
    a2 = _math(nt, "MULTIPLY", a1.outputs[0], al.outputs["Fac"], clamp=True)
    nt.links.new(a2.outputs[0], b.inputs["Alpha"])
    return m


# ---- humo y chispas (planos con ruido y esferas emisivas; nada de fluidos) --------------------
def _humo(nombre, ef, padre, origen, n, ancho, alto, deriva, mat, rnd, ciclo_s=1.7):
    """n planos verticales cruzados que suben y se ensanchan; deja la lista de dicts para animar."""
    lista = []
    for i in range(n):
        bm = bmesh.new()
        _bm_quad(bm, [(-0.5, 0, -0.5), (0.5, 0, -0.5), (0.5, 0, 0.5), (-0.5, 0, 0.5)], (0, -1, 0), uv=True)
        o = _objeto(f"{nombre}_{i:02d}", ef, bm, [mat], padre)
        o.location = Vector(origen)
        o.rotation_euler = (0, 0, math.pi * i / n + rnd.uniform(-0.2, 0.2))
        o.scale = (0.001, 0.001, 0.001)
        o["alfa"] = 0.0
        _sin_sombra(o)
        lista.append({"o": o, "stag": i / n, "dx": rnd.uniform(-1, 1) * deriva, "dy": rnd.uniform(-1, 1) * deriva,
                      "t": rnd.uniform(0.8, 1.2), "ancho": ancho})
    return lista


def _animar_humo(lista, origen, alto, f0, f1, fps, a_max=0.55, ciclo_s=1.7, s0=0.35):
    largo = ciclo_s * fps
    for d in lista:
        o = d["o"]
        s_fin = d["ancho"] * d["t"]

        def valor(u, d=d, s_fin=s_fin):
            s = d["ancho"] * s0 + (s_fin - d["ancho"] * s0) * u
            al = 0.0 if u <= 0 or u >= 1 else (a_max * u / 0.18 if u < 0.18 else a_max * (1 - u) / 0.82)
            return {"location": (origen[0] + d["dx"] * u, origen[1] + d["dy"] * u, origen[2] + alto * u),
                    "scale": (s, s, s * 1.15), "@alfa": al}

        ph0 = _ST.get((o.name, "fase"), -d["stag"])
        _ciclar(o, f0, f1, ph0, largo, [0.0, 0.18, 1.0], valor)


def _chispas(nombre, ef, padre, n, mat, r):
    lista = []
    for i in range(n):
        bm = bmesh.new()
        _bm_esfera(bm, (0, 0, 0), r, seg=(6, 4))
        o = _objeto(f"{nombre}_{i:02d}", ef, bm, [mat], padre)
        o.scale = (0.001, 0.001, 0.001)
        _sin_sombra(o)
        lista.append(o)
    return lista


def _animar_chispas(chispas, origen, f0, f1, fps, rnd, vel=1.6, g=3.2, ciclo_s=0.8):
    largo = ciclo_s * fps
    for i, o in enumerate(chispas):
        a = rnd.uniform(0, math.tau)
        el = rnd.uniform(0.35, 1.15)
        v = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))) * vel * rnd.uniform(0.6, 1.3)
        T = ciclo_s

        def valor(u, v=v, T=T):
            t = u * T
            p = Vector(origen) + v * t + Vector((0, 0, -0.5 * g * t * t))
            s = 0.0 if u <= 0 or u >= 1 else min(1.0, u / 0.05)
            return {"location": tuple(p), "scale": (s, s, s)}

        ph0 = _ST.get((o.name, "fase"), -(i / len(chispas)) * 1.2)
        _ciclar(o, f0, f1, ph0, largo, [0.0, 0.05, 0.25, 0.5, 0.75, 1.0], valor,
                final=lambda ph: {"scale": (0.001, 0.001, 0.001), "location": tuple(origen)})


# ======================================================================================
#  CUARTO
# ======================================================================================
# ======================================================================================
#  CORTE TRANSVERSAL DE LA BOLSA: un bloque de la batería cortado, con las capas finas apiladas de canto
#  (cobre / grafito negro / separador blanco translúcido / cátodo gris oscuro / aluminio), x10, dentro de la bolsa
#  de aluminio laminado. Espesores exagerados ~6 veces. Sobre la mesa de noche; oculto hasta `mostrar_corte`.
# ======================================================================================
def _corte(col, ef, fps, R, rnd, cel, cx=-2.70, cy=2.52, zb=0.585):
    W, D, TB = 0.062, 0.040, 0.0003
    NREP, G1, G2 = 10, 0.0012, 0.0003
    DESL = -0.085
    UNO, CERO = (1.0, 1.0, 1.0), (0.001, 0.001, 0.001)
    raiz = _empty("corte_raiz", col, (cx, cy, zb), R)
    Rc = _empty("corte", col, (cx, cy, zb), R)
    Rc.scale = CERO
    m_al = _mat_capa("bt_corte_bolsa", (0.92, 0.93, 0.97), 0.55, 0.22, fuerza=0.0, rug_var=0.05)
    _nt = m_al.node_tree
    _bp = next(n for n in _nt.nodes if n.type == "BSDF_PRINCIPLED")
    _tc = _nt.nodes.new("ShaderNodeTexCoord")
    _no = _nt.nodes.new("ShaderNodeTexNoise")
    _no.inputs["Scale"].default_value = 260.0
    _no.inputs["Detail"].default_value = 6.0
    _bu = _nt.nodes.new("ShaderNodeBump")
    _bu.inputs["Strength"].default_value = 0.06
    _bu.inputs["Distance"].default_value = 0.0004
    _nt.links.new(_tc.outputs["Object"], _no.inputs["Vector"])
    _nt.links.new(_no.outputs["Fac"], _bu.inputs["Height"])
    _nt.links.new(_bu.outputs["Normal"], _bp.inputs["Normal"])
    m_cu = _mat_capa("bt_corte_cobre", (0.95, 0.42, 0.18), 1.0, 0.20, rug_var=0.03, fuerza=1.6)
    m_alf = _mat_capa("bt_corte_alu", (0.88, 0.90, 0.94), 1.0, 0.14, rug_var=0.03, fuerza=1.4)
    m_gr = _mat_capa("bt_corte_grafito", (0.008, 0.008, 0.010), 0.0, 0.85, fuerza=1.2)
    m_ca = _mat_capa("bt_corte_catodo", (0.040, 0.042, 0.050), 0.1, 0.65, fuerza=1.2)
    for mm in (m_gr, m_ca):
        for nom in ("Specular IOR Level", "Specular"):
            bb = next(n for n in mm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            if nom in bb.inputs:
                bb.inputs[nom].default_value = 0.12
    m_s = _mat_capa("bt_corte_sep", (0.96, 0.97, 1.0), 0.0, 0.35, alfa=0.78, huecos=True, fuerza=1.0)
    _blend(m_s, "BLENDED")
    for att in ("use_transparency_overlap", "show_transparent_back"):
        if hasattr(m_s, att):
            setattr(m_s, att, False)
    m_etq = _mat("bt_corte_etiqueta", (0.50, 0.50, 0.47), 0.0, 0.9)
    m_cod = _mat("bt_corte_codigo", (0.02, 0.02, 0.025), 0.0, 0.5)
    ESPC = (("cu", m_cu, 0.00012, 0.0600, 0.0, 0.00002), ("gr", m_gr, 0.00025, 0.0594, 0.0, 0.00003),
            ("sep", m_s, 0.00010, 0.0608, 0.00003, 0.0), ("ca", m_ca, 0.0002, 0.0594, 0.0, 0.00003),
            ("al", m_alf, 0.00012, 0.0600, 0.0, 0.00002))
    z = TB + 0.0001
    z_rep = {}
    meta = []      # (objeto, z base, repetición, posición en la repetición)
    objs = []
    gr4 = sep4 = None
    for rep in range(NREP):
        for j, (k, m, t, w, dd, bis) in enumerate(ESPC):
            zc = z + t / 2
            Dl = D + dd
            o = _cajas(f"cu_corte_{k}_{rep:02d}", col, [m], [((0, -Dl / 2, 0), (w, Dl, t), 0, bis)], Rc, pos=(0, D / 2, zc))
            _props(o, calor=0, hollin=0, derrite=0)
            meta.append((o, zc, rep, j))
            objs.append(o)
            if rep == 4 and k == "gr":
                gr4, gr4_dl = o, Dl
            if rep == 4 and k == "sep":
                sep4 = o
            z += t
        z_rep[rep] = z
    H = z + 0.0001 + TB
    base = _cajas("cu_corte_base", col, [m_al], [((0, 0, TB / 2), (W, D, TB), 0, 0.00012)], Rc)
    paredes = []
    for sx in (-1, 1):
        paredes.append(_cajas(f"cu_corte_pared_{sx}", col, [m_al], [((0, 0, H / 2), (TB, D, H), 0, 0.00012)], Rc,
                              pos=(sx * (W / 2 - TB / 2), 0, 0)))
    top = _cajas("cu_corte_tapa", col, [m_al], [((0, 0, 0), (W, D, TB), 0, 0.00012)], Rc, pos=(0, 0, H - TB / 2))
    _cajas("cu_corte_etiqueta", col, [m_etq, m_cod], [((0.012, -0.004, TB / 2 + 0.00008), (0.030, 0.020, 0.00016), 0)] +
           [((0.0035 + 0.0018 * k, -0.0105, TB / 2 + 0.00018), (0.0008 + 0.0005 * (k % 3), 0.006, 0.00006), 1) for k in range(9)], top)
    mitad = _cajas("cu_corte_mitad", col, [m_al], [((0, 0, H / 2), (W, D, H), 0, 0.00015)], Rc, pos=(0, -D, 0))
    for o in [base, top, mitad] + paredes:
        _props(o, calor=0, hollin=0)
        objs.append(o)
    mat_b = _mat("bt_corte_gas", (0.62, 0.66, 0.72), 0.0, 0.45)
    burb = []
    for i in range(18):
        bm = bmesh.new()
        _bm_esfera(bm, (0, 0, 0), rnd.uniform(0.0003, 0.0006), seg=(10, 6))
        b = _objeto(f"cu_corte_burbuja_{i:02d}", ef, bm, [mat_b], Rc)
        b.scale = CERO
        burb.append({"o": b, "r": i % (NREP - 1), "x": rnd.uniform(-0.026, 0.026)})
    seps = [o for (o, zc, rep, j) in meta if j == 2]
    # película sobre el grafito (grieta), poro y chispa, iones
    pel = _cajas("cu_corte_pelicula", col, [_mat_pelicula()], [((0, 0, 0), (0.058, 0.0006, 0.00025))], gr4, pos=(0, -gr4_dl + 0.0001, 0))
    _props(pel, grieta=0.0)
    pel.scale = CERO
    poro_m = _emisivo("bt_corte_poro", (1.0, 0.55, 0.12), 14.0)
    bm = bmesh.new()
    _bm_esfera(bm, (0, 0, 0), 0.0005, seg=(10, 6))
    poro = _objeto("cu_corte_poro", ef, bm, [poro_m], gr4, pos=(0.020, -gr4_dl - 0.0004, 0.0))
    poro.scale = CERO
    _sin_sombra(poro)
    luz_poro = _luz(col, "luz_corte_poro", "POINT", (0, 0, 0), 0.0, (1.0, 0.6, 0.25), corte=0.25)
    luz_poro.parent = gr4
    luz_poro.location = (0.020, -gr4_dl - 0.006, 0.0)
    ion_m = _emisivo("bt_corte_ion", (0.7, 1.0, 0.35), 10.0)
    iones = []
    for i in range(CONFIG["iones"]):
        bm = bmesh.new()
        _bm_esfera(bm, (0, 0, 0), 0.00025, seg=(8, 5))
        o = _objeto(f"cu_corte_ion_{i:02d}", ef, bm, [ion_m], gr4)
        o.scale = CERO
        _sin_sombra(o)
        iones.append({"o": o, "x": rnd.uniform(0.010, 0.032), "stag": i / CONFIG["iones"]})
    # luces: foco que no llega al teléfono, y luz de calor propia
    ld = bpy.data.lights.new("luz_corte", "AREA")
    ld.energy, ld.color = 0.0, (1.0, 0.97, 0.92)
    ld.shape, ld.size, ld.size_y = "RECTANGLE", 0.30, 0.14
    for att, val in (("use_custom_distance", True), ("cutoff_distance", 0.7)):
        try:
            setattr(ld, att, val)
        except (AttributeError, TypeError):
            pass
    luz = bpy.data.objects.new("luz_corte", ld)
    col.objects.link(luz)
    luz.location = (cx, cy - 0.30, zb + 0.10)
    luz.rotation_euler = (Vector((cx, cy - D / 2, zb + H * 0.5)) - Vector(luz.location)).to_track_quat("-Z", "Y").to_euler()
    ESPOT = 2.0
    luz_c = _luz(col, "luz_corte_calor", "POINT", (cx, cy - 0.06, zb + 0.02), 0.0, calor_color(0.0), corte=0.30)
    luz_c.data.shadow_soft_size = 0.01
    HP = (cx, cy - 0.02, zb + H * 0.6)
    humo = _humo("cu_humo_corte", ef, R, HP, 24, 0.18, 0.5, 0.03, _mat_humo("bt_humo_corte", 0.16), rnd)
    A = {}
    A["corte"] = _empty("a_corte", col, (-0.020, -D / 2, H * 0.5), raiz)
    A["corte_macro"] = _empty("a_corte_macro", col, (W / 2 - 0.007, -D / 2, 0.0035), Rc)

    E = {"s": 0.0, "cut": False, "fuga": False, "vis": False}

    def abrir_ya(f0):
        if not E["cut"]:
            salto(mitad, "location", f0, (DESL, -D, 0))
            E["cut"] = True

    def mostrar(f0, f1=None, entero=False):
        salto(Rc, "scale", f0, UNO)
        salto(luz.data, "energy", f0, ESPOT)
        E["vis"] = True
        if entero:
            salto(mitad, "location", f0, (0, -D, 0))
            E["cut"] = False
        else:
            abrir_ya(f0)

    def cortar(f0, f1):
        if not E["vis"]:
            mostrar(f0, entero=True)
        elif E["cut"]:
            salto(mitad, "location", f0, (0, -D, 0))
            E["cut"] = False
        anim(mitad, "location", f0, f1, (DESL, -D, 0))
        E["cut"] = True

    def ocultar(f0, f1=None):
        E["vis"] = False
        salto(Rc, "scale", f0, CERO)
        salto(luz.data, "energy", f0, 0.0)

    def volver(f0, f1=None):
        E["vis"] = True
        salto(Rc, "scale", f0, UNO)
        salto(luz.data, "energy", f0, ESPOT)

    def gas(f0, f1, v):
        for o, zc, rep, j in meta:
            anim(o, "location", f0, f1, (0, D / 2, zc + v * (rep * G1 + j * G2)))
        ext = v * (NREP * G1 + 0.003)
        anim(top, "location", f0, f1, (0, 0, H - TB / 2 + ext))
        for w in paredes:
            anim(w, "scale", f0, f1, (1.0, 1.0, 1.0 + ext / H))
        sc = 0.001 if v <= 0 else min(1.0, v * 2.5)
        for bd in burb:
            r = bd["r"]
            zb_ = z_rep[r] + v * ((r + 0.5) * G1) + 0.001
            anim(bd["o"], "location", f0, f1, (bd["x"], -D / 2 - 0.0006, zb_))
            anim(bd["o"], "scale", f0, f1, (sc, sc, sc))
        E["s"] = v

    def calor(f0, f1, nivel):
        mostrar(f0)
        anim(luz_c.data, "energy", f0, f1, {0.0: 0.0, 0.30: 0.03, 0.45: 0.05, 0.65: 0.07, 1.0: 0.08}.get(nivel, nivel))
        nv = min(nivel, 0.55)
        anim(luz_c.data, "color", f0, f1, calor_color(nv))
        for o in objs:
            anim(o, "@calor", f0, f1, nv)
        if nivel >= 0.99 and not E['fuga']:
            _animar_humo(humo, HP, 0.25, f0, f1, fps, a_max=1.0)

    def derrite(f0, f1):
        mostrar(f0)
        for o in seps:
            anim(o, "@derrite", f0, f1, 1.0, "LINEAR")
            anim(o, "scale", f0, f1, (1.0, 0.68, 1.0))

    def rompe(f0, f1):
        mostrar(f0)
        salto(pel, "scale", f0, UNO)
        anim(pel, "@grieta", f0, f1, 1.0, "LINEAR")

    def chispa(f0, f1):
        mostrar(f0)
        salto(poro, "scale", f0, UNO)
        for k, f in enumerate(range(int(f0), int(f1), 3)):
            sc = 0.7 + 0.8 * (rnd.random() if k % 2 else 0.25)
            _clave(poro, "scale", f, (sc, sc, sc))
            _clave(luz_poro.data, "energy", f, 0.02 * sc)
        _interp(poro, "scale", f0, f1, "LINEAR")
        _interp(luz_poro.data, "energy", f0, f1, "LINEAR")
        _clave(poro, "scale", f1, UNO)
        _clave(luz_poro.data, "energy", f1, 0.015)
        _ST[_llave_est(poro, "scale")] = UNO
        _ST[_llave_est(luz_poro.data, "energy")] = 0.015

    def _iones(f0, f1, hacia_anodo):
        mostrar(f0)
        largo = 1.25 * fps
        za, zc_ = 0.0, 0.0004      # del grafito al cátodo
        for d in iones:
            o = d["o"]
            a, b = (zc_, za) if hacia_anodo else (za, zc_)

            def valor(u, d=d, a=a, b=b):
                sc = 0.0 if u <= 0 or u >= 1 else min(1.0, u / 0.12, (1 - u) / 0.12)
                return {"location": (d["x"], -gr4_dl - 0.0008, a + (b - a) * u), "scale": (sc, sc, sc)}

            ph0 = _ST.get((o.name, "fase"), -d["stag"])
            _ciclar(o, f0, f1, ph0, largo, [0.0, 0.12, 0.88, 1.0], valor, final=lambda ph: {"scale": CERO})

    def fuga(f0, f1):
        mostrar(f0)
        E['fuga'] = True
        dur = f1 - f0
        gas(f0, f0 + dur * 0.4, 1.0)
        calor(f0, f0 + dur * 0.3, 1.0)
        calor(f0 + dur * 0.55, f1, 0.36)
        _animar_humo(humo, HP, 0.25, f0, f1, fps, a_max=1.0)
        E['fuga'] = False

    def hinchar(f0, f1):
        gas(f0, f1, 0.55)

    def reset(f0):
        salto(Rc, "scale", f0, CERO)
        salto(luz.data, "energy", f0, 0.0)
        salto(luz_c.data, "energy", f0, 0.0)
        E["vis"] = False
        for o in objs:
            salto(o, "@calor", f0, 0.0)
        for bd in burb:
            salto(bd["o"], "scale", f0, CERO)
        for o, zc, rep, j in meta:
            salto(o, "location", f0, (0, D / 2, zc))
        for o in seps:
            salto(o, "@derrite", f0, 0.0)
            salto(o, "scale", f0, UNO)
        salto(top, "location", f0, (0, 0, H - TB / 2))
        for w in paredes:
            salto(w, "scale", f0, UNO)
        salto(pel, "scale", f0, CERO)
        salto(pel, "@grieta", f0, 0.0)
        salto(poro, "scale", f0, CERO)
        salto(luz_poro.data, "energy", f0, 0.0)
        for d in iones:
            salto(d["o"], "scale", f0, CERO)
        for d in humo:
            salto(d["o"], "@alfa", f0, 0.0)
        E["s"] = 0.0

    return {"A": A, "mostrar": mostrar, "ocultar": ocultar, "volver": volver,"gas": gas, "calor": calor, "derrite": derrite, "rompe": rompe,
            "chispa": chispa, "iones": _iones, "fuga": fuga, "hinchar": hinchar, "cortar": cortar, "reset": reset, "resaltar": objs}


def _cuarto(col, ef, fps):
    R = _empty("cuarto", col, ORG_CUARTO)
    rnd = random.Random(3)
    maderas = [_mat(f"bt_madera{i}", c, 0.0, 0.5) for i, c in enumerate(
        [(0.42, 0.26, 0.15), (0.36, 0.22, 0.12), (0.47, 0.30, 0.18), (0.32, 0.20, 0.11)])]
    dia = bool(CONFIG.get("manana"))
    pared = _mat("bt_pared", (0.92, 0.88, 0.80) if dia else ((0.050, 0.075, 0.16) if CONFIG.get("luz_cine") else (0.62, 0.66, 0.78)),
                 0.0, 0.9, culling=True)   # luz_cine: azul noche profundo, no gris (2026-12-14: "muy grises… se siente barato")
    blanco = _mat("bt_blanco", (0.85, 0.86, 0.9), 0.0, 0.7)
    losa = _mat("bt_losa", (0.10, 0.11, 0.14), 0.0, 0.8)

    # suelo de tablas (dos tramos por tabla, juntas desencontradas)
    bm = bmesh.new()
    n, ancho = 28, 5.0 / 28
    for i in range(n):
        y0 = -2.0 + i * ancho
        j = rnd.uniform(-1.8, 1.8)
        for xa, xb in ((-3.2, j), (j, 3.2)):
            _bm_quad(bm, [(xa + 0.002, y0 + 0.003, 0.01), (xb - 0.002, y0 + 0.003, 0.01),
                          (xb - 0.002, y0 + ancho - 0.003, 0.01), (xa + 0.002, y0 + ancho - 0.003, 0.01)],
                     (0, 0, 1), rnd.randrange(4))
    _objeto("cu_suelo", col, bm, maderas, R)
    _cajas("cu_losa", col, [losa], [((0, 0.5, -0.065), (6.5, 5.1, 0.12), 0)], R)   # tapa 1.5 cm bajo las tablas: a la misma altura parpadeaban

    # paredes (un solo lado: desde fuera no se ven) con hueco de ventana en la pared del fondo
    bm = bmesh.new()
    VX0, VX1, VZ0, VZ1 = 0.4, 2.2, 0.95, 2.15
    for (xa, xb, za, zb) in ((-3.2, VX0, 0, 2.6), (VX1, 3.2, 0, 2.6), (VX0, VX1, 0, VZ0), (VX0, VX1, VZ1, 2.6)):
        _bm_quad(bm, [(xa, 3.0, za), (xb, 3.0, za), (xb, 3.0, zb), (xa, 3.0, zb)], (0, -1, 0))
    _bm_quad(bm, [(-3.2, -2.0, 0), (-3.2, 3.0, 0), (-3.2, 3.0, 2.6), (-3.2, -2.0, 2.6)], (1, 0, 0))
    _bm_quad(bm, [(3.2, -2.0, 0), (3.2, 3.0, 0), (3.2, 3.0, 2.6), (3.2, -2.0, 2.6)], (-1, 0, 0))
    paredes = _objeto("cu_paredes", col, bm, [pared], R)
    _sin_sombra(paredes)
    _sin_sombra(_cajas("cu_zocalo", col, [blanco], [
        ((0, 2.985, 0.05), (6.4, 0.03, 0.1)), ((-3.185, 0.5, 0.05), (0.03, 5.0, 0.1)),
        ((3.185, 0.5, 0.05), (0.03, 5.0, 0.1))], R))

    # ventana con luz de luna, marco y cortinas
    cristal = _emisivo("bt_cristal", (1.0, 0.95, 0.85) if dia else (0.20, 0.30, 0.55), 6.0 if dia else 1.4)
    o = _cajas("cu_cristal", col, [cristal], [((1.3, 3.03, 1.55), (1.8, 0.01, 1.2))], R)
    _sin_sombra(o)
    marco = [((1.3, 2.99, VZ0 - 0.03), (1.9, 0.07, 0.06)), ((1.3, 2.99, VZ1 + 0.03), (1.9, 0.07, 0.06)),
             ((VX0 - 0.03, 2.99, 1.55), (0.06, 0.07, 1.26)), ((VX1 + 0.03, 2.99, 1.55), (0.06, 0.07, 1.26)),
             ((1.3, 2.99, 1.55), (0.03, 0.06, 1.2)), ((1.3, 2.99, 1.55), (1.8, 0.06, 0.03))]
    _cajas("cu_marco", col, [blanco], marco, R)
    cortina = _mat("bt_cortina", (0.93, 0.89, 0.78) if dia else (0.22, 0.28, 0.48), 0.0, 0.95)
    pliegues = []
    for lado, x0 in ((-1, 0.38), (1, 2.22)):
        for k in range(6):
            pliegues.append(((x0 + lado * (0.05 + k * 0.085), 2.9 + (0.03 if k % 2 else -0.02), 1.5),
                             (0.09, 0.06, 2.1), 0))
    _cajas("cu_cortinas", col, [cortina], pliegues, R, suave=False)
    _luz(col, "luz_luna", "AREA", (1.3, 3.5, 1.6), 5500 if dia else 600, (1.0, 0.88, 0.68) if dia else (0.45, 0.62, 1.0),
         apunta=(-1.2, 0.8, 0.5), tam=(1.8, 1.2), corte=10, forma=True)
    if dia:   # relleno de mañana, solo en el cuarto (corte 6 m: no llega a la celda ni a la cabina)
        _luz(col, "luz_manana", "AREA", (-0.5, -1.8, 2.4), 450, (1.0, 0.95, 0.88), apunta=(-2.5, 1.0, 0.5),
             tam=(3.0, 3.0), corte=6)

    # cama (la cabecera contra la pared izquierda), colchón, manta, almohada
    madera_c = _mat("bt_madera_cama", (0.22, 0.13, 0.08), 0.0, 0.5)
    colchon = _mat("bt_colchon", (0.90, 0.88, 0.82) if dia else (0.30, 0.33, 0.42), 0.0, 0.9)
    manta = _mat("bt_manta", (0.88, 0.84, 0.74) if dia else (0.10, 0.17, 0.36), 0.0, 0.95)
    cama = [((-2.15, 1.05, 0.30), (2.1, 1.55, 0.12), 0, 0.01),
            ((-3.14, 1.05, 0.70), (0.1, 1.6, 0.9), 0, 0.01),
            ((-1.08, 1.05, 0.42), (0.08, 1.6, 0.32), 0, 0.01)]
    for sx in (-3.1, -1.1):
        for sy in (0.35, 1.75):
            cama.append(((sx, sy, 0.12), (0.08, 0.08, 0.24), 0))
    _cajas("cu_cama", col, [madera_c], cama, R)
    _cajas("cu_colchon", col, [colchon], [((-2.12, 1.05, 0.5), (2.0, 1.5, 0.24), 0, 0.05)], R, suave=True)
    _cajas("cu_manta", col, [manta], [((-1.55, 1.05, 0.64), (1.1, 1.56, 0.07), 0, 0.03),
                                      ((-1.02, 1.05, 0.5), (0.06, 1.56, 0.34), 0, 0.02)], R, suave=True)
    bm = bmesh.new()
    _bm_esfera(bm, (0, 0, 0), 1.0, seg=(16, 9), escala=(0.19, 0.38, 0.085))
    alm = _objeto("cu_almohada", col, bm, [_mat("bt_almohada", (0.97, 0.96, 0.93) if dia else (0.45, 0.48, 0.58), 0.0, 0.95)], R, suave=True,
                  pos=(-2.82, 1.05, 0.70))

    # mesa de noche con cajón, lámpara apagada
    mesa_m = _mat("bt_mesa", (0.30, 0.19, 0.11), 0.0, 0.5)
    if CONFIG.get("luz_cine"):   # nogal oscuro con veta: el teléfono plateado resalta encima y la mesa ya no es una pared beige
        _veta(mesa_m, (0.075, 0.040, 0.020), (0.16, 0.090, 0.045), 0.68)
    tirador = _mat("bt_tirador", (0.7, 0.7, 0.72), 0.9, 0.3)
    _cajas("cu_mesa", col, [mesa_m, tirador], [
        ((-2.8, 2.3, 0.275), (0.6, 0.55, 0.55), 0, 0.008), ((-2.8, 2.3, 0.57), (0.66, 0.6, 0.03), 0, 0.006),
        ((-2.8, 2.015, 0.37), (0.5, 0.02, 0.2), 0, 0.004), ((-2.8, 1.99, 0.37), (0.14, 0.02, 0.02), 1)], R)
    pant_l = _mat("bt_lampara", (0.85, 0.78, 0.62), 0.0, 0.9)
    bm = bmesh.new()
    _bm_cil(bm, (0, 0, 0.012), 0.062, 0.024, lados=56, mi=1)
    _bm_cil(bm, (0, 0, 0.024 + 0.003), 0.040, 0.006, lados=56, mi=1)
    _bm_cil(bm, (0, 0, 0.14), 0.009, 0.23, lados=24, mi=1)
    _bm_cil(bm, (0, 0, 0.34), 0.12, 0.17, lados=56, mi=0, r2=0.07)
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if all(math.hypot(v.co.x, v.co.y) > 0.035 and e.calc_length() > 0.004 for v in e.verts)],
                    offset=0.0016, segments=2, affect="EDGES")
    if CONFIG.get("luz_cine") and not dia:   # lámpara encendida: charco de luz cálida contra la luna azul
        pb = next(n for n in pant_l.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        pb.inputs["Emission Color"].default_value = (1.0, 0.66, 0.34, 1)
        pb.inputs["Emission Strength"].default_value = 3.0
        _luz(col, "luz_lampara", "POINT", (-3.05, 2.52, 0.585 + 0.30), 30, (1.0, 0.62, 0.30), corte=4.0)
    _objeto("cu_lampara", col, bm, [pant_l, tirador], R, suave=True, pos=(-3.05, 2.52, 0.585))

    # --- teléfono moderno sobre la mesa de noche, con su celda de bolsa dentro (el mismo modelo en la cabina) ---
    TEL = Vector((-2.74, 2.17, 0.585 + 0.0031))
    GIRO = 80.0
    cable_pts = None
    P = _telefono_v("telefono", col, ef, R, tuple(TEL), GIRO, cable=None, lado=-1, celda="completa", fps=fps, semilla=11)
    tel, bis, pantalla, relleno, rayo, cel = P["R"], P["bis"], P["pantalla"], P["relleno"], P["rayo"], P["cel"]
    cristal, t_hora, t_fecha, t_a, t_b = P["cristal"], P["t_hora"], P["t_fecha"], P["t_a"], P["t_b"]
    K_AB = 'key_blocks["abombado"].value'
    UNO, CERO = (1.0, 1.0, 1.0), (0.001, 0.001, 0.001)
    tel_cuerpo, bateria = P["marco"], P["trasera"]
    # cable USB-C: del conector (+x del teléfono) por el borde de la mesa al enchufe de la pared
    rz = Matrix.Rotation(math.radians(GIRO), 3, "Z")
    punta = TEL + rz @ Vector((-HL / 2 - 0.0185, 0, HF / 2))
    cable_pts = _suavizar([tuple(punta), tuple(punta + rz @ Vector((-0.03, 0.0, 0))), (-2.66, 2.00, 0.5895), (-2.55, 2.02, 0.5895),
                           (-2.49, 2.12, 0.5895), (-2.47, 2.30, 0.5895), (-2.465, 2.46, 0.5895),
                           (-2.455, 2.54, 0.55), (-2.44, 2.62, 0.30), (-2.30, 2.78, 0.045), (-2.15, 2.86, 0.030),
                           (-2.03, 2.92, 0.20), (-2.0, 2.95, 0.34)], 4)
    cab_m = _mat("bt_cable", (0.92, 0.93, 0.95), 0.0, 0.45)
    bm = bmesh.new()
    _bm_tubo(bm, cable_pts, 0.0021, 8)
    _objeto("cu_cable", col, bm, [cab_m], R, suave=True)
    _cajas("cu_enchufe", col, [blanco], [((-2.0, 2.985, 0.32), (0.09, 0.03, 0.13), 0, 0.004),
                                         ((-2.0, 2.95, 0.37), (0.05, 0.05, 0.05), 0, 0.004)], R)
    _cajas("cu_alfombra", col, [_mat("bt_alfombra", (0.18, 0.22, 0.34), 0.0, 1.0)],
           [((-0.6, 0.0, 0.016), (1.8, 1.2, 0.012), 0, 0.004)], R)
    # muestra de separador (película casi transparente de 25 micras) y pelo (70 micras) cruzado encima, al mismo factor
    MX, MY = -2.62, 2.34
    film = _mat_film("bt_muestra")
    muestra = _cajas("cu_muestra_separador", col, [film], [((0, 0, 0.0014 + 0.00075), (0.074, 0.094, 0.0015), 0, 0.0004)], R, pos=(MX, MY, 0.585))
    muestra.scale = (0.001, 0.001, 0.001)
    bm = bmesh.new()
    ptsh = []
    for k in range(13):
        t = -0.068 + 0.136 * k / 12
        off = 0.009 * (1 - (t / 0.068) ** 2) + 0.0018 * math.sin(t * 70)
        ptsh.append((off, t, 0.0014 + 0.0015 + 0.0021 * 0.95))
    _bm_tubo(bm, ptsh, 0.0021, 12)
    for e in (ptsh[0], ptsh[-1]):
        _bm_esfera(bm, e, 0.0021, seg=(12, 7))
    pelo = _objeto("cu_pelo", col, bm, [_mat_pelo("bt_pelo")], R, suave=True, pos=(MX, MY, 0.585))
    pelo.rotation_euler = (0, 0, math.radians(-62.0))
    pelo.scale = (0.001, 0.001, 0.001)
    cel["extra"]["muestra"], cel["extra"]["pelo"] = muestra, pelo
    luz_pelo = _luz(col, "luz_pelo", "AREA", (MX - 0.12, MY - 0.06, 0.585 + 0.045), 0.0, (1.0, 0.94, 0.86), apunta=(MX, MY, 0.585 + 0.004),
                    tam=(0.07, 0.03), corte=0.30, forma=True)
    m_tap = _mat("bt_tapete", (0.010, 0.012, 0.016), 0.0, 0.9)
    for nom in ("Specular IOR Level", "Specular"):
        if nom in next(n for n in m_tap.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs:
            next(n for n in m_tap.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs[nom].default_value = 0.0
    m_rej = _mat("bt_tapete_rejilla", (0.30, 0.55, 0.62), 0.0, 0.9)
    rejilla = [((0, 0, 0.0007), (0.115, 0.135, 0.0014), 0, 0.0004)]
    for k in range(-5, 6):
        rejilla.append(((k * 0.010, 0, 0.00145), (0.0007, 0.125, 0.0001), 1))
    for k in range(-6, 7):
        rejilla.append(((0, k * 0.010, 0.00145), (0.105, 0.0007, 0.0001), 1))
    tapete = _cajas("cu_tapete_muestra", col, [m_tap, m_rej], rejilla, R, pos=(MX, MY, 0.585))
    tapete.scale = (0.001, 0.001, 0.001)
    # pulsos de corriente por el cable
    pulso_m = _emisivo("bt_pulso", (0.6, 0.9, 1.0), 9.0)
    pulsos = []
    for i in range(CONFIG["pulsos"]):
        bm = bmesh.new()
        _bm_esfera(bm, (0, 0, 0), 0.0085, seg=(8, 5))
        o = _objeto(f"cu_pulso_{i}", ef, bm, [pulso_m], R)
        o.scale = (0.001, 0.001, 0.001)
        _sin_sombra(o)
        pulsos.append(o)
    luz_pant = _luz(col, "luz_pantalla_tel", "POINT", TEL + Vector((0.0, -0.05, 0.12)), 3.0, (0.65, 0.78, 1.0), corte=3.5)
    # luz de macro: suave y corta, para ver el interior del teléfono abierto (el cuarto no la nota a distancia)
    _luz(col, "luz_macro_tel", "AREA", TEL + Vector((-0.02, -0.16, 0.14)), 4.5, (1.0, 0.96, 0.9), apunta=TEL + Vector((-0.02, 0, 0.0)),
         tam=(0.12, 0.08), corte=0.45, forma=True)
    if CONFIG.get("luz_cine"):
        # llave: luz de lámpara cálida, de lado y arriba, solo para la mesa de noche (corte 1.3 m)
        _luz(col, "luz_llave_mesa", "AREA", TEL + Vector((0.45, -0.40, 0.50)), 7, (1.0, 0.80, 0.60), apunta=TEL,
             tam=(0.45, 0.45), corte=1.3)
        # contraluz frío desde la ventana: dibuja el borde del teléfono, del cable y de las capas
        _luz(col, "luz_contra_mesa", "AREA", TEL + Vector((-0.15, 0.45, 0.45)), 12, (0.55, 0.70, 1.0), apunta=TEL,
             tam=(0.30, 0.30), corte=1.3)

    corte_ = _corte(col, ef, fps, R, random.Random(8), cel)

    # anclas
    A = {}
    A["cuarto"] = _empty("a_cuarto", col, (0.0, 0.6, 1.1), R)
    A["almohada"] = _empty("a_almohada", col, (-2.82, 1.05, 0.72), R)
    A["mesa"] = _empty("a_mesa", col, (-2.8, 2.3, 0.62), R)
    A["telefono"] = _empty("a_telefono", col, (0, 0, 0.004), tel)
    A["pantalla"] = _empty("a_pantalla", col, (0, 0, 0.0), pantalla)
    A["bateria_en_telefono"] = _empty("a_bateria_en_telefono", col, (-0.018, 0, 0.006), tel)
    A["cable"] = _empty("a_cable", col, (-2.48, 2.46, 0.60), R)
    A["ventana"] = _empty("a_ventana", col, (1.3, 3.0, 1.55), R)
    A["pelo"] = _empty("a_pelo", col, (-2.62, 2.34, 0.592), R)
    A.update(cel["A"])
    A.update(corte_["A"])
    A["bolsa_en_chasis"] = _empty("a_bolsa_en_chasis", col, (-0.0185, 0, 0.004), tel)
    A["bolsa_fuera"] = _empty("a_bolsa_fuera", col, (0, -0.012, 0.004), cel["R"])

    def pantalla_cargando(f0, f1):
        anim(relleno, "scale", f0, f1, (1.0, 1.0, 1.0))
        salto(rayo, "scale", f0, (1.0, 1.0, 1.0))
        salto(t_a, "scale", f0 + (f1 - f0) * 0.7, CERO)
        salto(t_b, "scale", f0 + (f1 - f0) * 0.7, UNO)
        anim(pantalla, "@brillo", f0, f0 + 6, 1.4)
        anim(luz_pant.data, "energy", f0, f0 + 6, 4.5)
        largo = 1.5 * fps
        n = len(pulsos)
        N = len(cable_pts) - 1
        for i, o in enumerate(pulsos):
            def valor(u):
                k = u * N
                a = min(int(k), N - 1)
                p = Vector(cable_pts[N - a]).lerp(Vector(cable_pts[N - a - 1]), k - a)
                s = 0.0 if u <= 0 or u >= 1 else min(1.0, u / 0.06, (1 - u) / 0.06)
                return {"location": tuple(p), "scale": (s, s, s)}

            us = [0.0, 0.06] + [j / N for j in range(1, N)] + [0.94, 1.0]
            ph0 = _ST.get((o.name, "fase"), -i / n)
            _ciclar(o, f0, f1, ph0, largo, sorted(set(us)), valor,
                    final=lambda ph: {"scale": (0.001, 0.001, 0.001)})

    rnd_t = random.Random(5)
    orig_t = tuple(TEL + Vector((0, 0, 0.012)))
    orig_g = tuple(TEL + rz @ Vector((0, -HW / 2 + 0.004, HF + 0.002)))     # la rendija entre pantalla y marco
    textos = (t_hora, t_fecha, t_a, t_b, rayo, relleno)
    humo_t = _humo("cu_humo_tel", ef, R, orig_t, 7, 0.16, 0.6, 0.05, _mat_humo("bt_humo_tel", 0.6), rnd_t)
    chispas_t = _chispas("cu_chispa_tel", ef, R, 14, _emisivo("bt_chispa_tel", (1.0, 0.65, 0.2), 16.0), 0.0035)
    calientes = [tel_cuerpo, bateria, pantalla] + P["brillo"]
    _ini_t = [(o_, "@calor", 0.0) for o_ in calientes] + [(o_, "@hollin", 0.0) for o_ in (tel_cuerpo, bateria)] + \
        [(pantalla, "@brillo", 0.9), (luz_pant.data, "color", tuple(luz_pant.data.color)), (luz_pant.data, "energy", 3.0),
         (tel, "scale", (1.0, 1.0, 1.0)), (bis, "location", tuple(bis.location)), (bis, "rotation_euler", (0.0, 0.0, 0.0)),
         (t_hora, "scale", UNO), (t_fecha, "scale", UNO), (t_a, "scale", UNO), (t_b, "scale", CERO), (rayo, "scale", CERO),
         (relleno, "scale", (0.78, 1.0, 1.0)), (muestra, "scale", CERO), (pelo, "scale", CERO), (tapete, "scale", CERO),
         (luz_pelo.data, "energy", 0.0), (cel["R"], "location", tuple(cel["R"].location)), (cel["R"], "rotation_euler", tuple(cel["R"].rotation_euler)), (cristal.data.shape_keys, K_AB, 0.0), (pantalla.data.shape_keys, K_AB, 0.0)]

    def telefono_sano(f0, f1):
        """De golpe en f0: el teléfono vuelve a estar sano, cerrado, sin calor, hollín, humo ni chispas."""
        for o_, pr, v in _ini_t:
            salto(o_, pr, f0, v)
        cel["reset"](f0)
        corte_["reset"](f0)
        for d in humo_t:
            salto(d["o"], "@alfa", f0, 0.0)
        for o_ in chispas_t:
            salto(o_, "scale", f0, (0.001, 0.001, 0.001))

    def abombar(f0, f1, v):
        anim(cristal.data.shape_keys, K_AB, f0, f1, v)
        anim(pantalla.data.shape_keys, K_AB, f0, f1, v)

    def apagar_textos(f0):
        for o_ in textos:
            salto(o_, "scale", f0, CERO)

    def telefono_calor(f0, f1):
        dur = f1 - f0
        # la toma puede traer "calor_nivel": [inicio, fin] (0 frío, 0.42 el valor de siempre); sin ella, queda como antes
        from . import contexto
        niv = contexto.TOMA.get("calor_nivel")
        n0, n1 = (float(niv[0]), float(niv[1])) if niv else (None, 0.42)
        k = min(1.3, max(0.0, n1 / 0.42)) if niv else 1.0
        if n0 is not None:
            for o_ in list(calientes) + list(cel["objs_calor"]):
                salto(o_, "@calor", f0, n0)
            salto(pantalla, "@brillo", f0, 0.45 * n0 / max(n1, 0.01))
        for o_ in calientes:
            anim(o_, "@calor", f0, f1, n1)
        for o_ in cel["objs_calor"]:
            anim(o_, "@calor", f0, f1, n1)
        anim(pantalla, "@brillo", f0, f1, 0.45 * k)
        anim(luz_pant.data, "color", f0, f1, calor_color(n1))
        anim(luz_pant.data, "energy", f0, f1, 1.2 * max(k, 0.3))
        apagar_textos(f0 + dur * 0.2)
        anim(bis, "location", f0, f1, (0, HW / 2 - 0.0005, HF + 0.0020 * k))
        anim(bis, "rotation_euler", f0, f1, (-math.radians(3.0 * k), 0, 0))
        abombar(f0, f1, 0.45 * k)
        cel["hinchar_a"](f0, f1, 0.30 * k)
        _animar_humo(humo_t, orig_g, 0.5, f0 + dur * 0.4, f1, fps, a_max=0.5 * k, ciclo_s=1.8, s0=0.4)

    def telefono_fuga(f0, f1):
        dur = f1 - f0
        for o_ in calientes:
            anim(o_, "@calor", f0, f0 + dur * 0.3, 0.7)
        for o_ in cel["objs_calor"]:
            anim(o_, "@calor", f0, f0 + dur * 0.3, 0.7)
        anim(pantalla, "@brillo", f0, f0 + dur * 0.3, 0.6)
        anim(luz_pant.data, "color", f0, f0 + dur * 0.3, calor_color(0.7))
        anim(luz_pant.data, "energy", f0, f0 + dur * 0.3, 2.5)
        apagar_textos(f0 + 2)
        anim(bis, "location", f0, f0 + dur * 0.3, (0, HW / 2 - 0.0005, HF + 0.0040))
        anim(bis, "rotation_euler", f0, f0 + dur * 0.3, (-math.radians(7.0), 0, math.radians(1.5)))
        abombar(f0, f0 + dur * 0.3, 0.9)
        cel["hinchar_a"](f0, f0 + dur * 0.3, 0.42)
        for o_ in list(calientes) + list(cel["objs_calor"]):
            if "hollin" in o_.keys():
                anim(o_, "@hollin", f0, f1, 0.8)
        for o_ in list(calientes) + list(cel["objs_calor"]):
            anim(o_, "@calor", f0 + dur * 0.55, f1, 0.3)
        anim(luz_pant.data, "energy", f0 + dur * 0.55, f1, 0.8)
        _animar_humo(humo_t, orig_g, 1.2, f0, f1, fps, a_max=0.95, ciclo_s=1.4, s0=0.5)
        _animar_chispas(chispas_t, orig_g, f0, f1, fps, rnd_t, vel=0.7, g=2.5, ciclo_s=0.7)

    def cortar_corriente(f0, f1):
        mitad = f0 + (f1 - f0) * 0.35
        anim(relleno, "scale", f0, f0 + 2, (1.0, 1.0, 1.0))
        salto(rayo, "scale", mitad, (0.001, 0.001, 0.001))
        for o in pulsos:
            salto(o, "scale", f0, (0.001, 0.001, 0.001))
        anim(pantalla, "@brillo", mitad, f1, 0.55)
        anim(luz_pant.data, "energy", mitad, f1, 1.6)

    brillo_tapa = {"v": 0.9}

    def abrir_tapa(f0, f1):
        """La pantalla se abre como un libro y queda boca abajo sobre la mesa: el interior queda a la vista."""
        v_prev = _ST.get(_llave_est(pantalla, "@brillo"))
        if v_prev is None:
            v_prev = _leer(pantalla, "@brillo")
        if v_prev > 0.36:          # guarda el brillo de antes de abrir para devolverlo al cerrar
            brillo_tapa["v"] = v_prev
        anim(bis, "rotation_euler", f0, f1, (-math.radians(178), 0, 0))
        anim(bis, "location", f0, f1, (0, HW / 2 - 0.0005, -0.0021))
        anim(pantalla, "@brillo", f0, f1, 0.35)

    def cerrar_tapa(f0, f1):
        anim(bis, "rotation_euler", f0, f1, (0, 0, 0))
        anim(bis, "location", f0, f1, (0, HW / 2 - 0.0005, HF))
        anim(pantalla, "@brillo", f0, f1, brillo_tapa["v"])    # la pantalla vuelve a su brillo de antes de abrir

    def hinchar_tel(f0, f1):
        """La batería hinchada abomba el centro del teléfono y empuja la pantalla: se separa del marco por un borde
        (rendija) y sale humo por ahí."""
        if cel["E"]["abierta"]:
            cel["abrir"](f0, f0 + 1, False, instant=True)
        dur = f1 - f0
        cel["hinchar_a"](f0, f1, 0.55)
        corte_["hinchar"](f0, f1)
        abombar(f0, f1, 1.0)
        apagar_textos(f0 + dur * 0.15)
        anim(pantalla, "@brillo", f0, f1, 0.5)
        anim(bis, "location", f0, f1, (0, HW / 2 - 0.0005, HF + 0.0030))
        anim(bis, "rotation_euler", f0, f1, (-math.radians(6.5), 0, 0))
        _animar_humo(humo_t, orig_g, 0.6, f0 + dur * 0.4, f1, fps, a_max=0.8, ciclo_s=1.8, s0=0.3)

    acciones = {"pantalla_cargando": pantalla_cargando, "cortar_corriente": cortar_corriente,
                "abrir_tapa": abrir_tapa, "cerrar_tapa": cerrar_tapa,
                "telefono_calor": telefono_calor, "telefono_fuga": telefono_fuga, "telefono_sano": telefono_sano}
    acciones.update(cel["acc"])

    def mostrar_pelo_t(f0, f1):
        anim(tapete, "scale", f0, f0 + 3, UNO)
        anim(luz_pelo.data, "energy", f0, f0 + 6, 2.2)
        cel["acc"]["mostrar_pelo"](f0, f1)

    acciones["mostrar_pelo"] = mostrar_pelo_t
    acciones["hinchar"] = hinchar_tel

    def sacar_bolsa(f0, f1):
        """La bolsa plateada con su etiqueta sale del chasis abierto: sube y se corre hacia el lado libre."""
        o = cel["R"]
        dur = f1 - f0
        anim(o, "location", f0, f0 + dur * 0.4, (-0.0185, 0, 0.030))
        anim(o, "location", f0 + dur * 0.4, f1, (-0.0185, -0.110, 0.052))
        anim(o, "rotation_euler", f0, f1, (0, math.radians(-12), math.radians(-90)))

    def meter_bolsa(f0, f1):
        anim(cel["R"], "location", f0, f1, (-0.0185, 0, 0.0014))
        anim(cel["R"], "rotation_euler", f0, f1, (0, 0, math.radians(-90)))

    acciones["sacar_bolsa"] = sacar_bolsa
    acciones["meter_bolsa"] = meter_bolsa
    acciones["mostrar_corte"] = lambda f0, f1=None: corte_["mostrar"](f0, f1, True)
    acciones["cortar_bolsa"] = corte_["cortar"]
    acciones["ocultar_corte"] = corte_["ocultar"]
    acciones["volver_corte"] = corte_["volver"]   # reaparece tal como quedó (cortado), sin cerrar las mitades
    acciones["separador_derrite"] = corte_["derrite"]
    acciones["pelicula_anodo_rompe"] = corte_["rompe"]
    acciones["poro_chispa"] = corte_["chispa"]
    acciones["iones_carga"] = lambda f0, f1: corte_["iones"](f0, f1, True)
    acciones["iones_uso"] = lambda f0, f1: corte_["iones"](f0, f1, False)
    for n_, v_ in (("90", 0.30), ("110", 0.45), ("130", 0.65), ("200", 1.0)):
        base_ = cel["acc"][f"calor_{n_}"]
        acciones[f"calor_{n_}"] = (lambda f0, f1, b=base_, v=v_: (b(f0, f1), corte_["calor"](f0, f1, v)))
    base_fuga = cel["acc"]["fuga"]
    def fuga_(f0, f1):   # "sin_corte": true en la toma = solo arde el teléfono, sin la celda cortada al fondo
        from maquinas import contexto
        base_fuga(f0, f1)
        if not (getattr(contexto, "TOMA", None) or {}).get("sin_corte"):
            corte_["fuga"](f0, f1)

    acciones["fuga"] = fuga_
    al_toma = _almohada_tel(col, R, TEL, madera_c, cable_pts)
    return {"anclas": A, "resaltar": cel["resaltar"] + corte_["resaltar"], "acciones": acciones, "al_toma": al_toma}



# ======================================================================================
#  TELÉFONO MODERNO Y SU CELDA DE BOLSA (el mismo modelo en el cuarto y en la cabina)
#  Escala real del teléfono (14,7 x 7,1 cm). La celda va DENTRO, bajo la pantalla que se levanta como tapa:
#  bolsa de aluminio laminado con pestañas y sellos; capas de ánodo (cobre + grafito), cátodo (aluminio +
#  recubrimiento negro) y separador blanco translúcido. Los espesores están exagerados ~6 veces para que se vean.
# ======================================================================================
HF = 0.0068     # alto del marco; con la pantalla cerrada el teléfono mide HT = 0.0078
TF = 0.0022     # pared del marco


def _rr(l, w, r, cx=0.0, cy=0.0, n=8):
    """Contorno de rectángulo con esquinas redondeadas (lista de (x, y))."""
    r = max(min(r, l / 2 - 1e-5, w / 2 - 1e-5), 1e-5)
    pts = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ccx, ccy = sx * (l / 2 - r) + cx, sy * (w / 2 - r) + cy
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    return pts


def _anillos(bm, l, w, r, perfil, mi=0, cx=0.0, cy=0.0, cerrado=False, n=8):
    """Barrido de un contorno redondeado por un perfil [(inset, z), ...]: marcos, placas y cristales con bisel."""
    anillos = []
    for d, z in perfil:
        pts = _rr(max(l - 2 * d, 1e-4), max(w - 2 * d, 1e-4), max(r - d, 0.0002), cx, cy, n)
        anillos.append([bm.verts.new((x, y, z)) for x, y in pts])
    m = len(anillos[0])
    pares = list(zip(anillos, anillos[1:]))
    if cerrado:
        pares.append((anillos[-1], anillos[0]))
    fs = []
    for a, b in pares:
        for k in range(m):
            k2 = (k + 1) % m
            fs.append(bm.faces.new((a[k], a[k2], b[k2], b[k])))
    if not cerrado:
        fs.append(bm.faces.new(anillos[0][::-1]))
        fs.append(bm.faces.new(anillos[-1]))
    for f in fs:
        f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def _suavizar(pts, n=5):
    """Curva Catmull-Rom por los puntos (cables que cuelgan sin esquinas)."""
    P = [Vector(p) for p in pts]
    Q = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return [tuple(p) for p in out]


def _losa(bm, l, w, r, cy, z, nx=34, ny=18):
    """Rectángulo redondeado en rejilla (hay vértices en el centro: sirve para abombarlo con una llave de forma)."""
    g = bmesh.ops.create_grid(bm, x_segments=nx, y_segments=ny, size=1.0)
    vs = [v for v in bm.verts]
    x0, x1 = min(v.co.x for v in vs), max(v.co.x for v in vs)
    y0, y1 = min(v.co.y for v in vs), max(v.co.y for v in vs)
    rr = max(min(r, l / 2 - 1e-5, w / 2 - 1e-5), 1e-5)
    for v in vs:
        x = (v.co.x - x0) / (x1 - x0) * l - l / 2
        y = (v.co.y - y0) / (y1 - y0) * w - w / 2
        ax, ay = l / 2 - rr, w / 2 - rr
        if abs(x) > ax and abs(y) > ay:
            ccx, ccy = math.copysign(ax, x), math.copysign(ay, y)
            dx, dy = x - ccx, y - ccy
            d = math.hypot(dx, dy)
            if d > rr:
                x, y = ccx + dx * rr / d, ccy + dy * rr / d
        v.co = Vector((x, y + cy, z))
    return vs


def _llave_domo(o, nombre, l, w, cy, alto, exp=1.0):
    """Llave de forma que abomba el objeto en el centro (cúpula suave)."""
    o.shape_key_add(name="Basis")
    k = o.shape_key_add(name=nombre, from_mix=False)
    k.value = 0.0
    for i, v in enumerate(o.data.vertices):
        u, t = v.co.x / (l / 2), (v.co.y - cy) / (w / 2)
        k.data[i].co.z += alto * max(1 - u * u, 0) ** exp * max(1 - t * t, 0) ** exp
    return k


def _texto(nombre, col, padre, cuerpo, tam, pos, mat, rot_z=-90.0, grueso=0.0001):
    cu = bpy.data.curves.new(nombre, "FONT")
    cu.body = cuerpo
    cu.size = tam
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.extrude = 0.00003
    cu.bevel_depth = grueso
    cu.materials.append(mat)
    o = bpy.data.objects.new(nombre, cu)
    col.objects.link(o)
    o.parent = padre
    o.location = pos
    o.rotation_euler = (0, 0, math.radians(rot_z))
    return o


def _mat_film(nombre):
    """Película casi transparente: opacidad baja que sube en el borde (Fresnel), como un film de cocina."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.30, 0.33, 0.38, 1)
    b.inputs["Roughness"].default_value = 0.06
    fr = nt.nodes.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.45
    f = _math(nt, "MULTIPLY", fr.outputs["Fac"], 7.0)
    f2 = _math(nt, "ADD", f.outputs[0], 0.04, clamp=True)
    nt.links.new(f2.outputs[0], b.inputs["Alpha"])
    _blend(m, "BLENDED")
    for att in ("use_transparency_overlap", "show_transparent_back"):
        if hasattr(m, att):
            setattr(m, att, False)
    return m


def _mat_pelo(nombre):
    """Pelo castaño: cutícula en anillos finos (relieve), variación de tono a lo largo y brillo suave."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    coord = _nodo(nt, "ShaderNodeTexCoord")
    ru = _nodo(nt, "ShaderNodeTexNoise")
    ru.inputs["Scale"].default_value, ru.inputs["Detail"].default_value = 18.0, 4.0
    nt.links.new(coord.outputs["Generated"], ru.inputs["Vector"])
    rp = nt.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color = (0.016, 0.006, 0.002, 1)
    rp.color_ramp.elements[1].color = (0.085, 0.036, 0.012, 1)
    nt.links.new(ru.outputs["Fac"], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
    mp = _nodo(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (30.0, 1.2, 30.0)
    nt.links.new(coord.outputs["Generated"], mp.inputs["Vector"])
    wv = _nodo(nt, "ShaderNodeTexNoise")
    wv.inputs["Scale"].default_value, wv.inputs["Detail"].default_value = 14.0, 3.0
    nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])
    bu = _nodo(nt, "ShaderNodeBump")
    bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 0.10, 0.0006
    nt.links.new(wv.outputs["Fac"], bu.inputs["Height"])
    nt.links.new(bu.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.40
    for nom, val in (("Coat Weight", 0.12), ("Coat Roughness", 0.3)):
        if nom in b.inputs:
            b.inputs[nom].default_value = val
    return m


def _mat_pantalla(nombre, c0, c1):
    """Pantalla emisiva: degradado en Y que respira con 'brillo' y se pone al rojo con 'calor'."""
    pm = bpy.data.materials.new(nombre)
    nt = pm.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    rp = nt.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color = (*c0, 1)
    rp.color_ramp.elements[1].color = (*c1, 1)
    nt.links.new(sep.outputs["X"], rp.inputs["Fac"])
    br = _attr(nt, "brillo")
    mu = _math(nt, "MULTIPLY", br.outputs["Fac"], 1.6)
    cal_t = _attr(nt, "calor")
    ram_t = _rampa_calor(nt, cal_t.outputs["Fac"])
    mez_t = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
    mez_t.inputs[0].default_value = 0.0   # la pantalla no se tiñe de naranja con el calor (solo se apaga con @brillo)
    nt.links.new(rp.outputs["Color"], mez_t.inputs[6])
    nt.links.new(ram_t.outputs["Color"], mez_t.inputs[7])
    nt.links.new(mez_t.outputs[2], em.inputs["Color"])
    nt.links.new(mu.outputs[0], em.inputs["Strength"])
    # vidrio encima de la pantalla: barniz brillante + franja de reflejo tenue sumados a la luz de la pantalla
    vb = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vb.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1)
    _vidrio_reflejo(pm, 0.18)
    suma = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(em.outputs[0], suma.inputs[0])
    nt.links.new(vb.outputs[0], suma.inputs[1])
    nt.links.new(suma.outputs[0], sal.inputs["Surface"])
    return pm


# ---------------- celda de bolsa ----------------
NCAPAS = 21
ESP = {"A": 0.00030, "S": 0.00012, "C": 0.00034}   # espesor de cada capa (m), exagerado ~6x; el separador y el pelo conservan su razón 25:70
PW, PL = 0.062, 0.098          # bolsa con los bordes sellados (ancho, largo)
HYC = 0.043                    # bisagra de las capas (y local de la celda)
Z0 = 0.0006                    # espesor de la base de la bolsa
FAN = 0.6                     # cuánto se abren las capas en abanico (1 = como en la v1)
DIMC = {"S": (0.058, 0.090), "A": (0.052, 0.078), "C": (0.049, 0.066)}


def _tipo(i):
    return "ASCS"[i % 4]


def _z_capa(i, c=0.0):
    f = lambda j: ESP[_tipo(j)] * ((1 - 0.82 * c) if _tipo(j) == "S" else 1.0)
    return Z0 + sum(f(j) for j in range(i)) + f(i) / 2


def _phi(i):
    return FAN * (5.0 * min(i, 8) + (12 if i >= 9 else 0) + (14 if i >= 10 else 0) + 2.0 * max(i - 10, 0))


def _celda_tel(nombre, col, ef, padre, pos, fps, completa=True, semilla=11):
    """Celda de bolsa dentro del teléfono. El eje largo de la bolsa queda a lo largo del teléfono (hacia +x)."""
    R = _empty(nombre, col, pos, padre)
    R.rotation_euler = (0, 0, math.radians(-90))
    rnd = random.Random(semilla)
    HS = Z0 + sum(ESP[_tipo(i)] for i in range(NCAPAS)) + 0.0004   # alto de las paredes de la bolsa
    m_bolsa = _mat_capa(nombre + "_aluminio", (0.95, 0.92, 0.86), 0.93, 0.30, fuerza=0.0, rug_var=0.06, arruga=0.30)   # foil: plata cálida, metálico, con arruga
    m_etiq = _mat(nombre + "_etiqueta", (0.50, 0.50, 0.47), 0.0, 0.9)   # papel mate apagado: el blanco 0.93 brillaba más que todo (2026-12-14)
    m_kap = _mat(nombre + "_kapton", (0.95, 0.62, 0.07), 0.0, 0.35)
    m_cu = _mat_capa(nombre + "_cobre", (0.98, 0.48, 0.22), 1.0, 0.12, rug_var=0.03)
    m_alf = _mat_capa(nombre + "_alu_lamina", (0.80, 0.82, 0.86), 1.0, 0.16, rug_var=0.04)
    m_graf = _mat_capa(nombre + "_grafito", (0.060, 0.064, 0.072), 0.3, 0.50)
    m_negro = _mat_capa(nombre + "_catodo_negro", (0.012, 0.012, 0.014), 0.05, 0.75)
    m_s = _mat_capa(nombre + "_separador", (0.93, 0.96, 1.0), 0.0, 0.2, alfa=0.20, huecos=True)
    _blend(m_s, "BLENDED")
    for att in ("use_transparency_overlap", "show_transparent_back"):
        if hasattr(m_s, att):
            setattr(m_s, att, False)

    objs_calor = []
    capas = []
    if completa:
        for i in range(NCAPAS):
            t = _tipo(i)
            h = _empty(f"{nombre}_bisagra_{i:02d}", col, (0, HYC, _z_capa(i)), R)
            h.rotation_mode = "XYZ"
            d0, d1 = DIMC[t]
            if t == "S":
                lista = [((0, -d1 / 2, 0), (d0, d1, ESP[t]), 0)]
                mats = [m_s]
                nom = "separador"
            else:
                foil = m_cu if t == "A" else m_alf
                cap = m_graf if t == "A" else m_negro
                lista = [((0, -d1 / 2, 0), (d0, d1, 0.00006), 0),                                      # lámina metálica (borde visible)
                         ((0, -(d1 + 0.016) / 2, ESP[t] / 2 - 0.00006), (d0 - 0.022, d1 - 0.034, ESP[t] - 0.00008), 1),   # recubrimiento
                         ((-0.012 if t == "A" else 0.012, 0.007, 0), (0.012, 0.014, 0.00006), 0)]       # pestaña de la lámina
                mats = [foil, cap]
                nom = "anodo" if t == "A" else "catodo"
            o = _cajas(f"{nombre}_{nom}_{i:02d}", col, mats, lista, h)
            _props(o, calor=0, hollin=0, derrite=0)
            capas.append({"i": i, "t": t, "h": h, "o": o})
            objs_calor.append(o)
    seps = [c for c in capas if c["t"] == "S"]

    # bolsa: base con sello, pared de atrás, tapa (se infla), y tres solapas que caen hacia afuera
    base = _cajas(nombre + "_base", col, [m_bolsa], [((0, 0, Z0 / 2), (PW, PL, Z0), 0, 0.0002)], R)
    atras = _cajas(nombre + "_atras", col, [m_bolsa], [((0, PL / 2 - 0.0003, HS / 2), (PW, 0.0006, HS), 0)], R)
    h_tapa = _empty(nombre + "_bisagra_tapa", col, (0, PL / 2 - 0.0006, HS), R)
    bm = bmesh.new()
    _bm_caja(bm, (0, -(PL - 0.001) / 2, 0.0002), (PW, PL - 0.001, 0.0004))
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=9, use_grid_fill=True)
    tapa = _objeto(nombre + "_tapa", col, bm, [m_bolsa], h_tapa)
    tapa.shape_key_add(name="Basis")
    kb = tapa.shape_key_add(name="hinchado", from_mix=False)
    kb.value = 0.0
    for i, v in enumerate(tapa.data.vertices):
        if v.co.z > 0.0002:
            u, w = v.co.x / (PW / 2), (v.co.y + PL / 2) / (PL / 2)
            kb.data[i].co.z += 0.016 * max(1 - u * u, 0) * max(1 - w * w, 0) ** 0.8 + 0.0012 * max(1 - u * u, 0)
    h_fr = _empty(nombre + "_bisagra_frente", col, (0, -PL / 2 + 0.0003, Z0), R)
    frente = _cajas(nombre + "_frente", col, [m_bolsa], [((0, 0, (HS - Z0) / 2), (PW, 0.0006, HS - Z0), 0)], h_fr)
    h_iz = _empty(nombre + "_bisagra_izq", col, (-PW / 2 + 0.0003, 0, Z0), R)
    izq = _cajas(nombre + "_izq", col, [m_bolsa], [((0, 0, (HS - Z0) / 2), (0.0006, PL, HS - Z0), 0)], h_iz)
    h_de = _empty(nombre + "_bisagra_der", col, (PW / 2 - 0.0003, 0, Z0), R)
    der = _cajas(nombre + "_der", col, [m_bolsa], [((0, 0, (HS - Z0) / 2), (0.0006, PL, HS - Z0), 0)], h_de)
    partes = [base, atras, tapa, frente, izq, der]
    for o in partes:
        _props(o, calor=0, hollin=0)
    objs_calor += partes
    # etiqueta sobre la tapa (queda tapada cuando la bolsa se infla mucho)
    m_neg_e = _mat(nombre + "_codigo", (0.02, 0.02, 0.025), 0.0, 0.5)
    m_sello = _mat_capa(nombre + "_sello", (0.62, 0.64, 0.68), 0.5, 0.5)
    # etiqueta más chica (30 x 36 mm en vez de 40 x 50): deja ver más foil plateado
    _cajas(nombre + "_etiqueta_o", col, [m_etiq, m_kap, m_neg_e, m_sello], [((0, -0.048, 0.00042), (0.030, 0.036, 0.00004), 0),
                                                       ((0, -0.034, 0.00046), (0.030, 0.003, 0.00004), 1),
                                                       ((-0.006, -0.045, 0.00046), (0.014, 0.0020, 0.00004), 1)]
           + [((-0.012 + 0.0028 * k, -0.057, 0.00046), (0.0012 + 0.0009 * (k % 3), 0.008, 0.00004), 2) for k in range(9)]
           + [((sx * (PW / 2 - 0.0020), -(PL - 0.001) / 2, 0.00042), (0.0032, PL - 0.008, 0.00006), 3) for sx in (-1, 1)]
           + [((0.0, -0.0050, 0.00042), (PW - 0.002, 0.0040, 0.00006), 3), ((0.0, -(PL - 0.007), 0.00042), (PW - 0.002, 0.0030, 0.00006), 3)], h_tapa)
    # pestañas (aluminio y níquel-cobre) con cinta kapton, salen por el sello del lado de la bisagra
    pest_pos = _cajas(nombre + "_pestana_pos", col, [m_alf, m_kap], [((0.012, PL / 2 + 0.008, 0.0026), (0.009, 0.020, 0.00022), 0, 0.0001),
                                                                 ((0.012, PL / 2 + 0.0015, 0.0026), (0.010, 0.0035, 0.0003), 1)], R)
    pest_neg = _cajas(nombre + "_pestana_neg", col, [m_cu, m_kap], [((-0.012, PL / 2 + 0.008, 0.0026), (0.009, 0.020, 0.00022), 0, 0.0001),
                                                                ((-0.012, PL / 2 + 0.0015, 0.0026), (0.010, 0.0035, 0.0003), 1)], R)

    luz_calor = _luz(col, nombre + "_luz_calor", "POINT", (0, 0, 0.006), 0.0, calor_color(0.0), corte=0.8)
    luz_calor.parent = R
    luz_calor.location = (0, -0.01, 0.010)
    luz_calor.data.shadow_soft_size = 0.01

    A = {}
    A["bolsa"] = _empty("a_bolsa", col, (0, 0, 0.003), R)
    A["pila"] = _empty("a_pila", col, (0, -0.01, 0.006), R)
    A["pila_en_telefono"] = _empty("a_pila_en_telefono", col, (0, -0.012, 0.012), R)
    if completa:
        A["anodo"] = _empty("a_anodo", col, (0, -0.084, 0.0), capas[8]["h"])
        A["separador"] = _empty("a_separador", col, (0, -0.086, 0.0), capas[9]["h"])
        A["catodo"] = _empty("a_catodo", col, (0, -0.082, 0.0), capas[10]["h"])
    A["pestana_pos"] = _empty("a_pestana_pos", col, (0.012, PL / 2 + 0.008, 0.003), R)
    A["pestana_neg"] = _empty("a_pestana_neg", col, (-0.012, PL / 2 + 0.008, 0.003), R)

    E = {"abierta": False, "fan": 0.0, "comp": 0.0}
    ABIERTO = {"front": math.radians(78), "lado": math.radians(72), "tapa": math.radians(100)}
    llave_inf = 'key_blocks["hinchado"].value'

    acc = {}
    extra = {}
    if completa:
        # poro y película (capas 9 y 8), iones, pelo y muestra
        pel = _cajas(nombre + "_pelicula", col, [_mat_pelicula()], [((0, -0.0437, ESP["A"] / 2 + 0.00002), (0.050, 0.080, 0.00005))], capas[8]["h"])
        _props(pel, grieta=0.0)
        pel.scale = (0.001, 0.001, 0.001)
        poro_m = _emisivo(nombre + "_poro_m", (1.0, 0.55, 0.12), 12.0)
        bm = bmesh.new()
        _bm_esfera(bm, (0, 0, 0), 0.0019, seg=(10, 6))
        poro = _objeto(nombre + "_poro", ef, bm, [poro_m], capas[9]["h"], pos=(0.007, -0.074, 0.0004))
        poro.scale = (0.001, 0.001, 0.001)
        _sin_sombra(poro)
        A["poro"] = _empty("a_poro", col, (0, 0, 0), poro)
        luz_poro = _luz(col, nombre + "_luz_poro", "POINT", (0, 0, 0), 0.0, (1.0, 0.6, 0.25), corte=0.5)
        luz_poro.parent = capas[9]["h"]
        luz_poro.location = (0.007, -0.074, 0.006)
        ion_m = _emisivo(nombre + "_ion", (0.7, 1.0, 0.35), 9.0)
        iones = []
        for i in range(CONFIG["iones"]):
            bm = bmesh.new()
            _bm_esfera(bm, (0, 0, 0), 0.0017, seg=(8, 5))
            o = _objeto(f"{nombre}_ion_{i:02d}", ef, bm, [ion_m], capas[9]["h"])
            o.scale = (0.001, 0.001, 0.001)
            _sin_sombra(o)
            iones.append({"o": o, "x": rnd.uniform(-0.024, 0.024), "y": -rnd.uniform(0.032, 0.074), "stag": i / CONFIG["iones"]})

    def _bolsa_angulos(abre):
        a = 1.0 if abre else 0.0
        return [(h_fr, (ABIERTO["front"] * a, 0, 0)), (h_iz, (0, -ABIERTO["lado"] * a, 0)),
                (h_de, (0, ABIERTO["lado"] * a, 0)), (h_tapa, (-ABIERTO["tapa"] * a, 0, 0))]

    def _fan(f0, f1, fan, instant=False):
        for c in capas:
            v = (-math.radians(_phi(c["i"])) * fan, 0, 0)
            (salto(c["h"], "rotation_euler", f0, v) if instant else anim(c["h"], "rotation_euler", f0, f1, v))
        E["fan"] = fan

    def _compresion(f0, f1, comp, instant=False):
        for c in capas:
            v = (0, HYC, _z_capa(c["i"], comp))
            (salto(c["h"], "location", f0, v) if instant else anim(c["h"], "location", f0, f1, v))
        for c in seps:
            v = (1.0, 1.0, 1 - 0.82 * comp)
            (salto(c["o"], "scale", f0, v) if instant else anim(c["o"], "scale", f0, f1, v))
        E["comp"] = comp

    def abrir(f0, f1, abre=True, instant=False):
        dur = max(f1 - f0, 2)
        if instant:
            for h, v in _bolsa_angulos(abre):
                salto(h, "rotation_euler", f0, v)
            _fan(f0, f1, 1.0 if abre else 0.0, True)
        else:
            primero, segundo = (f0, f0 + dur * 0.45), (f0 + dur * 0.3, f1)
            if not abre:
                primero, segundo = (f0 + dur * 0.55, f1), (f0, f0 + dur * 0.7)
            for h, v in _bolsa_angulos(abre):
                anim(h, "rotation_euler", primero[0], primero[1], v)
            _fan(segundo[0], segundo[1], 1.0 if abre else 0.0)
        E["abierta"] = abre

    def asegurar_abierta(f0):
        if not E["abierta"]:
            abrir(f0, f0 + 1, True, instant=True)
            salto(tapa.data.shape_keys, llave_inf, f0, 0.0)

    def hinchar_a(f0, f1, v):
        anim(tapa.data.shape_keys, llave_inf, f0, f1, v)

    NIVEL = {"90": 0.30, "110": 0.45, "130": 0.65, "200": 1.0}
    ENERGIA = {0.0: 0.0, 0.30: 0.012, 0.45: 0.025, 0.65: 0.05, 1.0: 0.10}

    def _calor(f0, f1, nivel):
        for o in objs_calor:
            anim(o, "@calor", f0, f1, nivel)
        anim(luz_calor.data, "energy", f0, f1, ENERGIA.get(nivel, 0.1 * nivel))
        anim(luz_calor.data, "color", f0, f1, calor_color(nivel))

    # humo y chispas de la celda (salen del teléfono hacia arriba)
    humo = _humo(nombre + "_humo", ef, R, (0, -0.01, 0.006), CONFIG["humo_planos"], 0.20, 0.7, 0.05, _mat_humo(nombre + "_humo_m", 0.55), rnd)
    chispas = _chispas(nombre + "_chispa", ef, R, CONFIG["chispas"], _emisivo(nombre + "_chispa_m", (1.0, 0.65, 0.2), 16.0), 0.0016)

    if completa:
        def abrir_capas(f0, f1):
            abrir(f0, f1, True)
            anim(luz_calor.data, "energy", f0, f1, ENERGIA.get(0.0, 0.0))

        def cerrar_capas(f0, f1):
            abrir(f0, f1, False)

        def _iones(f0, f1, hacia_anodo):
            asegurar_abierta(f0)
            largo = 1.25 * fps
            for d in iones:
                o = d["o"]
                dy = -d["y"]
                z_c = 0.00012 + 0.157 * dy
                z_a = -0.00012 - 0.135 * dy
                a, b = (z_c, z_a) if hacia_anodo else (z_a, z_c)

                def valor(u, d=d, a=a, b=b):
                    s = 0.0 if u <= 0 or u >= 1 else min(1.0, u / 0.12, (1 - u) / 0.12)
                    return {"location": (d["x"], d["y"], a + (b - a) * u), "scale": (s, s, s)}

                ph0 = _ST.get((o.name, "fase"), -d["stag"])
                _ciclar(o, f0, f1, ph0, largo, [0.0, 0.12, 0.88, 1.0], valor,
                        final=lambda ph: {"scale": (0.001, 0.001, 0.001)})

        def poro_chispa(f0, f1):
            asegurar_abierta(f0)
            salto(poro, "scale", f0, (1.0, 1.0, 1.0))
            for k, f in enumerate(range(int(f0), int(f1), 3)):
                s = 0.7 + 0.8 * (rnd.random() if k % 2 else 0.25)
                _clave(poro, "scale", f, (s, s, s))
                _clave(luz_poro.data, "energy", f, 0.03 * s)
            _interp(poro, "scale", f0, f1, "LINEAR")
            _interp(luz_poro.data, "energy", f0, f1, "LINEAR")
            _clave(poro, "scale", f1, (1.0, 1.0, 1.0))
            _clave(luz_poro.data, "energy", f1, 0.025)
            _ST[_llave_est(poro, "scale")] = (1.0, 1.0, 1.0)
            _ST[_llave_est(luz_poro.data, "energy")] = 0.025

        def pelicula_anodo_rompe(f0, f1):
            asegurar_abierta(f0)
            salto(pel, "scale", f0, (1.0, 1.0, 1.0))
            anim(pel, "@grieta", f0, f1, 1.0, "LINEAR")

        def separador_derrite(f0, f1):
            asegurar_abierta(f0)
            for c in seps:
                anim(c["o"], "@derrite", f0, f1, 1.0, "LINEAR")
            _compresion(f0, f1, 1.0)
            _fan(f0, f1, 0.12)

        def mostrar_pelo(f0, f1):
            dur = f1 - f0
            m, p = extra["muestra"], extra["pelo"]
            anim(m, "scale", f0, f0 + max(dur * 0.3, 2), (1.0, 1.0, 1.0))
            anim(p, "scale", f0 + dur * 0.35, f0 + dur * 0.7, (1.0, 1.0, 1.0))

        acc.update({"abrir_capas": abrir_capas, "cerrar_capas": cerrar_capas,
                    "iones_carga": lambda f0, f1: _iones(f0, f1, True),
                    "iones_uso": lambda f0, f1: _iones(f0, f1, False),
                    "poro_chispa": poro_chispa, "pelicula_anodo_rompe": pelicula_anodo_rompe,
                    "separador_derrite": separador_derrite, "mostrar_pelo": mostrar_pelo})

    def hinchar(f0, f1):
        if E["abierta"]:
            abrir(f0, f0 + 1, False, instant=True)
        hinchar_a(f0, f1, 1.0)

    def fuga(f0, f1):
        asegurar_abierta(f0)
        dur = f1 - f0
        _calor(f0, f0 + dur * 0.3, 1.0)
        _calor(f0 + dur * 0.55, f1, 0.36)      # al final quedan brasas rojas bajo el hollín
        for o in objs_calor:
            anim(o, "@hollin", f0, f1, 0.9)
        _animar_humo(humo, (0, -0.01, 0.006), 0.7, f0, f1, fps, a_max=0.95)
        _animar_chispas(chispas, (0.0, -0.01, 0.01), f0, f1, fps, rnd, vel=0.7, g=2.6, ciclo_s=0.7)
        anim(luz_calor.data, "energy", f0 + 2, f0 + 3, 0.5)
        anim(luz_calor.data, "energy", f0 + 3, f0 + 10, 0.10)
        anim(tapa.data.shape_keys, llave_inf, f0, f1, 0.0)

    def reset(f0):
        """De golpe en f0: la celda vuelve a estar sana, cerrada, sin calor, hollín ni humo."""
        for o in objs_calor:
            salto(o, "@calor", f0, 0.0)
            salto(o, "@hollin", f0, 0.0)
        salto(tapa.data.shape_keys, llave_inf, f0, 0.0)
        abrir(f0, f0 + 1, False, instant=True)
        if completa:
            for c in seps:
                salto(c["o"], "@derrite", f0, 0.0)
            _compresion(f0, f0 + 1, 0.0, instant=True)
            salto(pel, "scale", f0, (0.001, 0.001, 0.001))
            salto(pel, "@grieta", f0, 0.0)
            salto(poro, "scale", f0, (0.001, 0.001, 0.001))
        salto(luz_calor.data, "energy", f0, 0.0)
        for d in humo:
            salto(d["o"], "@alfa", f0, 0.0)
        for o in chispas:
            salto(o, "scale", f0, (0.001, 0.001, 0.001))

    acc.update({"hinchar": hinchar, "fuga": fuga})
    for n, v in NIVEL.items():
        acc[f"calor_{n}"] = (lambda f0, f1, v=v: _calor(f0, f1, v))
    return {"R": R, "A": A, "acc": acc, "capas": capas, "objs_calor": objs_calor, "tapa": tapa, "extra": extra,
            "hinchar_a": hinchar_a, "reset": reset, "calor": _calor, "humo": humo, "chispas": chispas,
            "luz_calor": luz_calor, "abrir": abrir, "fuga": fuga, "E": E, "rnd": rnd,
            "resaltar": [c["o"] for c in capas] + [tapa]}


def _brillo_calor(nombre, col, R):
    """Calor sin teñir la carcasa: (1) tira emisiva fina en la junta entre tapa y marco, (2) halo naranja suave en la
    mesa que sale por los bordes, (3) lámina de aire que ondula encima (refracción con ruido animado). Todo responde
    a la propiedad 'calor' del objeto (0 = invisible). Devuelve la lista de objetos que hay que animar con @calor."""
    def mat_glow(nom, fuerza, alfa_nodos=None):
        m = bpy.data.materials.new(nom)
        nt = m.node_tree
        nt.nodes.clear()
        sal = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        cal = _attr(nt, "calor")
        # el brillo arranca a partir de calor 0.12 (con 0 no se ve nada) y es naranja desde el principio
        a = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", cal.outputs["Fac"], 0.12).outputs[0], 6.0, clamp=True)
        col_n = _nodo(nt, "ShaderNodeValToRGB")
        col_n.color_ramp.elements[0].color = (1.0, 0.16, 0.02, 1)
        col_n.color_ramp.elements[1].color = (1.0, 0.62, 0.20, 1)
        nt.links.new(cal.outputs["Fac"], col_n.inputs["Fac"])
        nt.links.new(col_n.outputs["Color"], em.inputs["Color"])
        nt.links.new(_math(nt, "MULTIPLY", cal.outputs["Fac"], fuerza).outputs[0], em.inputs["Strength"])
        fac = a
        if alfa_nodos:
            fac = _math(nt, "MULTIPLY", a.outputs[0], alfa_nodos(nt))
        nt.links.new(fac.outputs[0], mx.inputs[0])
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(em.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], sal.inputs["Surface"])
        _blend(m, "BLENDED")
        return m

    # (1) junta: tubo cerrado de 0,6 mm pegado al borde exterior del marco, justo bajo la tapa
    bm = bmesh.new()
    _anillos(bm, HL + 0.0008, HW + 0.0008, 0.0105, [(0, HF - 0.0016), (0, HF + 0.0001), (0.0007, HF + 0.0001), (0.0007, HF - 0.0016)], 0, cerrado=True)
    junta = _objeto(nombre + "_junta_calor", col, bm, [mat_glow(nombre + "_m_junta", 2.2)], R)
    _sin_sombra(junta)
    # (2) halo en la mesa: franja que se apaga con la distancia al borde del teléfono
    def alfa_halo(nt):
        co = _nodo(nt, "ShaderNodeTexCoord")
        sp = _nodo(nt, "ShaderNodeSeparateXYZ")
        nt.links.new(co.outputs["Object"], sp.inputs[0])
        dx = _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", sp.outputs["X"]).outputs[0], HL / 2 - 0.003)
        dy = _math(nt, "SUBTRACT", _math(nt, "ABSOLUTE", sp.outputs["Y"]).outputs[0], HW / 2 - 0.003)
        d = _math(nt, "MAXIMUM", dx.outputs[0], dy.outputs[0])
        d0 = _math(nt, "MAXIMUM", d.outputs[0], 0.0)
        mp = _nodo(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        mp.inputs["From Min"].default_value, mp.inputs["From Max"].default_value = 0.0, 0.032
        mp.inputs["To Min"].default_value, mp.inputs["To Max"].default_value = 1.0, 0.0
        nt.links.new(d0.outputs[0], mp.inputs["Value"])
        return mp.outputs["Result"]
    bm = bmesh.new()
    _bm_quad(bm, [(-HL / 2 - 0.05, -HW / 2 - 0.05, -0.0029), (HL / 2 + 0.05, -HW / 2 - 0.05, -0.0029),
                  (HL / 2 + 0.05, HW / 2 + 0.05, -0.0029), (-HL / 2 - 0.05, HW / 2 + 0.05, -0.0029)], (0, 0, 1))
    halo = _objeto(nombre + "_halo_calor", col, bm, [mat_glow(nombre + "_m_halo", 2.2, alfa_halo)], R)
    _sin_sombra(halo)
    for o_ in (junta, halo):
        _props(o_, calor=0)
    if not CONFIG["aire_calor"]:
        return [junta, halo]
    # (3) aire que ondula: lámina de vidrio casi sin refracción con ruido animado, que solo aparece con calor
    m = bpy.data.materials.new(nombre + "_m_aire")
    nt = m.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    gl = nt.nodes.new("ShaderNodeBsdfRefraction")   # sin reflejo: la lámina no se delata como un cristal
    gl.inputs["Roughness"].default_value, gl.inputs["IOR"].default_value = 0.0, 1.10
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    cal = _attr(nt, "calor")
    co = _nodo(nt, "ShaderNodeTexCoord")
    ru = _nodo(nt, "ShaderNodeTexNoise", noise_dimensions="4D")
    ru.inputs["Scale"].default_value, ru.inputs["Detail"].default_value = 14.0, 0.0
    nt.links.new(co.outputs["Object"], ru.inputs["Vector"])
    dr = ru.inputs["W"].driver_add("default_value")
    dr.driver.type = "SCRIPTED"
    dr.driver.expression = "frame * 0.18"
    bu = _nodo(nt, "ShaderNodeBump")
    bu.inputs["Distance"].default_value = 0.02
    nt.links.new(_math(nt, "MULTIPLY", cal.outputs["Fac"], 4.0).outputs[0], bu.inputs["Strength"])
    nt.links.new(ru.outputs["Fac"], bu.inputs["Height"])
    nt.links.new(bu.outputs["Normal"], gl.inputs["Normal"])
    px = _nodo(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(co.outputs["Object"], px.inputs[0])
    rx = _math(nt, "DIVIDE", px.outputs["X"], 0.10)
    ry = _math(nt, "DIVIDE", px.outputs["Y"], 0.075)
    rr = _nodo(nt, "ShaderNodeVectorMath", operation="LENGTH")
    cv = _nodo(nt, "ShaderNodeCombineXYZ")
    nt.links.new(rx.outputs[0], cv.inputs["X"])
    nt.links.new(ry.outputs[0], cv.inputs["Y"])
    nt.links.new(cv.outputs[0], rr.inputs[0])
    borde = _nodo(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    borde.inputs["From Min"].default_value, borde.inputs["From Max"].default_value = 0.35, 0.95
    borde.inputs["To Min"].default_value, borde.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(rr.outputs["Value"], borde.inputs["Value"])
    fa = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", cal.outputs["Fac"], 0.2, clamp=True).outputs[0], borde.outputs["Result"])
    nt.links.new(fa.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], sal.inputs["Surface"])
    _blend(m, "DITHERED")
    for att in ("use_raytrace_refraction", "use_screen_refraction"):
        if hasattr(m, att):
            setattr(m, att, True)
    bm = bmesh.new()
    _bm_quad(bm, [(-0.10, -0.075, 0.03), (0.10, -0.075, 0.03), (0.10, 0.075, 0.03), (-0.10, 0.075, 0.03)], (0, 0, 1))
    aire = _objeto(nombre + "_aire_calor", col, bm, [m], R)
    _sin_sombra(aire)
    aire.visible_shadow = False
    _props(aire, calor=0)
    return [junta, halo, aire]


def _detalle_placa(bm, rnd):
    """Lo que hace que un interior se lea como teléfono de verdad y no como juguete (vista previa del 2026-12-14):
    blindajes con tapa estampada, decenas de componentes diminutos, tornillos con cruz, conectores de los cables
    planos, el motor de vibración y el altavoz en el extremo de abajo, y la bandeja de grafito con sus tornillos.
    Materiales: 0 placa, 1 chip, 2 escudo, 3 oro, 4 flex, 5 cerámica, 6 grafito."""
    X0, X1, Y0, Y1, ZP = 0.0368, 0.0702, -0.0295, 0.0295, 0.0023   # superficie de la placa
    ocupado = [(0.0420, 0.0530, -0.0240, -0.0130), (0.0550, 0.0700, -0.0280, -0.0120), (0.0380, 0.0460, 0.0230, 0.0310),
               (0.0540, 0.0670, 0.0000, 0.0260), (0.0410, 0.0530, 0.0070, 0.0190)]

    def libre(x, y, m=0.0006):
        return all(not (a - m <= x <= b + m and c - m <= y <= d + m) for a, b, c, d in ocupado)
    # blindajes metálicos con tapa estampada (escalón y hoyuelos)
    for cx_, cy_, lx, ly in ((0.0405, -0.0040, 0.0060, 0.0150), (0.0660, -0.0060, 0.0060, 0.0090)):
        _bm_caja(bm, (cx_, cy_, ZP + 0.0006), (lx, ly, 0.0012), 2, 0.0002)
        _bm_caja(bm, (cx_, cy_, ZP + 0.00125), (lx * 0.7, ly * 0.8, 0.0002), 2, 0.0001)
        ocupado.append((cx_ - lx / 2, cx_ + lx / 2, cy_ - ly / 2, cy_ + ly / 2))
    # componentes diminutos: condensadores (cerámica), resistencias (negro con puntas), bobinas (gris)
    n = 0
    for _ in range(900):
        if n >= 170:
            break
        x, y = rnd.uniform(X0 + 0.001, X1 - 0.001), rnd.uniform(Y0 + 0.001, Y1 - 0.001)
        if not libre(x, y):
            continue
        tipo = rnd.random()
        rot = rnd.choice((0.0, 90.0))
        if tipo < 0.55:
            _bm_caja(bm, (x, y, ZP + 0.00025), (0.0010, 0.0005, 0.0005), 5, 0.0, rot)
        elif tipo < 0.85:
            _bm_caja(bm, (x, y, ZP + 0.0002), (0.0010, 0.0005, 0.0004), 1, 0.0, rot)
            for d in (-0.00045, 0.00045):
                dx, dy = (d, 0) if rot == 0 else (0, d)
                _bm_caja(bm, (x + dx, y + dy, ZP + 0.0002), (0.00012, 0.00052, 0.00042) if rot == 0 else (0.00052, 0.00012, 0.00042), 3)
        else:
            _bm_caja(bm, (x, y, ZP + 0.0005), (0.0020, 0.0020, 0.0010), 2, 0.0001)
        ocupado.append((x - 0.0006, x + 0.0006, y - 0.0006, y + 0.0006))
        n += 1
    # tornillos con cabeza en cruz (placa, bandeja y extremo de abajo)
    for tx, ty in ((0.0385, -0.0285), (0.0690, 0.0285), (0.0690, -0.0285), (0.0300, 0.0300), (0.0300, -0.0300),
                   (-0.0060, 0.0315), (-0.0060, -0.0315), (-0.0420, 0.0315), (-0.0420, -0.0315), (-0.0700, 0.0200), (-0.0700, -0.0200)):
        _bm_cil(bm, (tx, ty, 0.0026), 0.00085, 0.0005, lados=14, mi=2)
        _bm_caja(bm, (tx, ty, 0.00290), (0.0011, 0.00018, 0.00012), 1)
        _bm_caja(bm, (tx, ty, 0.00290), (0.00018, 0.0011, 0.00012), 1)
    # conectores de cable plano sobre la placa y sus cables doblados hacia la batería y la bisagra de la pantalla
    for cx_, cy_ in ((0.0395, 0.0130), (0.0395, -0.0200), (0.0560, 0.0280)):
        _bm_caja(bm, (cx_, cy_, ZP + 0.0006), (0.0030, 0.0055, 0.0012), 2, 0.0002)
    _bm_caja(bm, (0.0345, 0.0130, 0.0034), (0.0080, 0.0045, 0.0003), 4)
    _bm_caja(bm, (0.0345, -0.0200, 0.0034), (0.0080, 0.0040, 0.0003), 4)
    _bm_caja(bm, (0.0560, 0.0322, 0.0030), (0.0060, 0.0028, 0.0003), 4)
    # extremo de abajo: motor de vibración (bloque negro con placa) y caja del altavoz con rejilla
    _bm_caja(bm, (-0.0690, 0.0150, 0.0018), (0.0060, 0.0140, 0.0026), 6, 0.0003)
    _bm_caja(bm, (-0.0690, -0.0140, 0.0018), (0.0060, 0.0170, 0.0024), 1, 0.0003)
    for k in range(6):
        for j in range(2):
            _bm_cil(bm, (-0.0705 + j * 0.0022, -0.0200 + k * 0.0024, 0.0031), 0.00045, 0.0002, lados=8, mi=2)
    # bandeja de grafito bajo la batería que asoma por los costados
    for sy in (-1, 1):
        _bm_caja(bm, (-0.0185, sy * 0.0318, 0.0008), (0.096, 0.0030, 0.0004), 6)


def _telefono_v(nombre, col, ef, padre, pos, giro, cable=None, lado=1, celda="completa", fps=24, semilla=11, conector=True):
    """Teléfono moderno de frente a +Z: marco de titanio con bisel, trasera de cristal con isla de cámara de 3 lentes,
    pantalla encendida (agujero de cámara, ícono de batería), conector USB-C con cable. La pantalla es la tapa: se
    levanta sobre la bisagra del lado +y y deja ver la placa y la celda de bolsa. Con celda=None no lleva celda."""
    R = _empty(nombre, col, pos, padre)
    R.rotation_euler = (0, 0, math.radians(giro))
    M = _mat_capa(nombre + "_marco", (0.74, 0.76, 0.80), 0.9, 0.28, fuerza=0.0, rug_var=0.05)   # el calor no tiñe la carcasa: brilla por la junta
    T = _mat_capa(nombre + "_trasera", (0.10, 0.11, 0.15), 0.35, 0.2, fuerza=0.0)
    V = _vidrio_reflejo(_mat(nombre + "_vidrio", (0.004, 0.004, 0.006), 0.0, 0.05))
    LENTE = _mat(nombre + "_lente", (0.01, 0.015, 0.03), 0.0, 0.02)
    b = 0.0007
    # marco (pared de 2,2 mm con bisel) y botones laterales
    bm = bmesh.new()
    _anillos(bm, HL, HW, 0.0105, [(b, 0), (0, b), (0, HF - b), (b, HF), (TF, HF), (TF, 0)], 0, cerrado=True)
    for x0, ln, sy in ((0.026, 0.014, 1), (0.044, 0.014, 1), (0.034, 0.020, -1)):
        _bm_caja(bm, (x0, sy * (HW / 2 + 0.0003), HF * 0.55), (ln, 0.0013, 0.0024), 0, 0.0004)
    marco = _objeto(nombre + "_marco", col, bm, [M], R)
    _props(marco, calor=0, hollin=0)
    # trasera de cristal + isla de cámara (sobresale por debajo)
    bm = bmesh.new()
    _anillos(bm, HL - 0.0006, HW - 0.0006, 0.0103, [(0.0007, 0), (0, 0.0007), (0, 0.0014)], 0)
    ix, iy = HL / 2 - 0.022, HW / 2 - 0.0195
    _anillos(bm, 0.031, 0.031, 0.009, [(0.0004, -0.0016), (0, -0.0012), (0, 0.0002)], 1, cx=ix, cy=iy)
    lentes = ((ix + 0.0065, iy + 0.0075), (ix + 0.0065, iy - 0.0075), (ix - 0.0072, iy))
    for lx, ly in lentes:
        _bm_cil(bm, (lx, ly, -0.0021), 0.0058, 0.0010, lados=24, mi=1)
        _bm_cil(bm, (lx, ly, -0.0028), 0.0040, 0.0006, lados=24, mi=2)
    _bm_cil(bm, (ix - 0.0062, iy + 0.0090, -0.0018), 0.0019, 0.0008, lados=12, mi=1)
    trasera = _objeto(nombre + "_trasera", col, bm, [T, M, LENTE], R)
    _props(trasera, calor=0, hollin=0)
    # interior: placa, chips, módulos de cámara, tornillos, cable plano
    pcb = _mat(nombre + "_placa", (0.03, 0.30, 0.15), 0.3, 0.45)
    chip = _mat(nombre + "_chip", (0.015, 0.015, 0.018), 0.2, 0.35)
    escudo = _mat(nombre + "_escudo", (0.78, 0.80, 0.84), 1.0, 0.28)
    oro = _mat(nombre + "_oro", (0.90, 0.68, 0.25), 1.0, 0.25)
    flex = _mat(nombre + "_flex", (0.88, 0.46, 0.08), 0.0, 0.4)
    bm = bmesh.new()
    _bm_caja(bm, (0.0535, 0, 0.00185), (0.034, 0.060, 0.0009), 0, 0.0003)
    _bm_caja(bm, (0.0475, -0.0185, 0.0029), (0.011, 0.011, 0.0013), 1, 0.0003)
    _bm_caja(bm, (0.0625, -0.0200, 0.0030), (0.014, 0.016, 0.0016), 2, 0.0003)
    _bm_caja(bm, (0.0420, 0.0270, 0.0028), (0.008, 0.008, 0.0012), 1, 0.0002)
    for cx_, cy_ in ((0.0605, 0.0200), (0.0605, 0.0060), (0.0470, 0.0130)):
        _bm_cil(bm, (cx_, cy_, 0.0033), 0.0053, 0.0030, lados=20, mi=2)
        _bm_cil(bm, (cx_, cy_, 0.0049), 0.0036, 0.0004, lados=20, mi=1)
    for tx, ty in ((0.0360, 0.0270), (0.0360, -0.0270), (-0.0690, 0.0280), (-0.0690, -0.0280), (0.0150, 0.0300)):
        _bm_cil(bm, (tx, ty, 0.0018), 0.0011, 0.0009, lados=10, mi=3)
    _bm_caja(bm, (0.0285, -0.0215, 0.0017), (0.016, 0.0040, 0.0004), 4)
    if CONFIG.get("detalle_interior", True):
        _detalle_placa(bm, random.Random(semilla + 5))
    ceram = _mat(nombre + "_ceramica", (0.42, 0.30, 0.17), 0.0, 0.5)
    grafito_i = _mat(nombre + "_grafito_i", (0.035, 0.037, 0.042), 0.4, 0.55)
    interior = _objeto(nombre + "_interior", col, bm, [pcb, chip, escudo, oro, flex, ceram, grafito_i], R)
    # pantalla-tapa: cristal negro + pantalla encendida (pantalla de bloqueo) sobre una rejilla que se puede abombar
    bis = _empty(nombre + "_bisagra", col, (0, HW / 2 - 0.0005, HF), R)
    cy = -(HW / 2 - 0.0005)
    LL, WW = HL - 0.0004, HW - 0.0004
    bm = bmesh.new()
    _losa(bm, LL, WW, 0.0104, cy, 0.0007)
    cristal = _objeto(nombre + "_cristal", col, bm, [V], bis, suave=True)
    sol = cristal.modifiers.new("espesor", "SOLIDIFY")
    sol.thickness, sol.offset = 0.0007, -1.0
    _llave_domo(cristal, "abombado", LL, WW, cy, 0.0050)
    pm = _mat_pantalla(nombre + "_pantalla_m", (0.02, 0.03, 0.16), (0.42, 0.17, 0.52))
    bm = bmesh.new()
    _losa(bm, HL - 0.0050, HW - 0.0050, 0.0080, cy, 0.00102)
    pantalla = _objeto(nombre + "_pantalla", col, bm, [pm], bis, suave=True)
    _llave_domo(pantalla, "abombado", LL, WW, cy, 0.0050)
    _props(pantalla, brillo=0.9, calor=0)
    blanco_e = _emisivo(nombre + "_icono", (0.92, 0.95, 1.0), 2.6)
    verde_e = _emisivo(nombre + "_icono_carga", (0.35, 1.0, 0.55), 3.2)
    negro = _mat(nombre + "_negro", (0.0, 0.0, 0.0), 0.0, 0.2)
    zi = 0.00112
    _cajas(nombre + "_ico", col, [blanco_e, negro], [
        ((HL / 2 - 0.0095, cy, zi), (0.0042, 0.0042, 0.0002), 1, 0.0012),          # agujero de la cámara frontal
        ((-HL / 2 + 0.0120, cy, zi), (0.0016, 0.020, 0.0002)),                       # barra de inicio
        ((-0.0200, cy + 0.0140, zi), (0.0050, 0.0050, 0.0002), 1, 0.0011),           # atajos de la pantalla de bloqueo
        ((-0.0200, cy - 0.0140, zi), (0.0050, 0.0050, 0.0002), 1, 0.0011),
    ], pantalla)
    # hora grande, fecha pequeña, indicador de carga pequeño (rayo + porcentaje + barra fina)
    t_hora = _texto(nombre + "_hora", col, pantalla, "3:07", 0.0235, (0.0300, cy, zi), blanco_e, grueso=0.00022)
    t_fecha = _texto(nombre + "_fecha", col, pantalla, "Tuesday, December 13", 0.0037, (0.0128, cy, zi), blanco_e, grueso=0.00007)
    XB = -0.0460
    t_a = _texto(nombre + "_pct78", col, pantalla, "78%", 0.0034, (XB, cy - 0.0020, zi), blanco_e, grueso=0.00008)
    t_b = _texto(nombre + "_pct100", col, pantalla, "100%", 0.0034, (XB, cy - 0.0020, zi), blanco_e, grueso=0.00008)
    t_b.scale = (0.001, 0.001, 0.001)
    bm = bmesh.new()
    _bm_caja(bm, (0.0150, 0, 0), (0.0300, 0.0009, 0.0002))
    relleno = _objeto(nombre + "_relleno", col, bm, [verde_e], pantalla, pos=(XB - 0.0050, cy + 0.0150, zi + 0.00003))
    relleno.rotation_euler = (0, 0, math.radians(-90))
    relleno.scale = (0.78, 1, 1)
    bm = bmesh.new()
    pts = [(0.004, 0.012), (-0.0045, -0.001), (-0.0003, -0.001), (-0.004, -0.0125), (0.0045, 0.0015), (0.0003, 0.0015)]
    bm.faces.new([bm.verts.new((x * 0.26, y * 0.26, 0)) for x, y in pts])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    rayo = _objeto(nombre + "_rayo", col, bm, [verde_e], pantalla, pos=(XB, cy + 0.0075, zi + 0.00006))
    rayo.rotation_euler = (0, 0, math.radians(-90))
    rayo.scale = (0.001, 0.001, 0.001)
    # conector USB-C y cable
    xe = lado * HL / 2
    if conector:
      _cajas(nombre + "_conector", col, [_mat(nombre + "_usb", (0.70, 0.72, 0.76), 1.0, 0.22), _mat(nombre + "_goma", (0.03, 0.03, 0.035), 0.0, 0.5)],
           [((xe + lado * 0.0035, 0, HF / 2), (0.009, 0.0085, 0.0034), 0, 0.0012),
            ((xe + lado * 0.0125, 0, HF / 2), (0.012, 0.0105, 0.0052), 1, 0.0018)], R)
    if cable:
        bm = bmesh.new()
        _bm_tubo(bm, cable, 0.0021, 8)
        _objeto(nombre + "_cable", col, bm, [_mat(nombre + "_cable_m", (0.92, 0.93, 0.95), 0.0, 0.45)], padre, suave=True)
    brillo = _brillo_calor(nombre, col, R)
    P = {"R": R, "marco": marco, "trasera": trasera, "brillo": brillo, "pantalla": pantalla, "relleno": relleno, "rayo": rayo,
         "bis": bis, "cy": cy, "interior": interior, "cristal": cristal, "t_hora": t_hora, "t_fecha": t_fecha,
         "t_a": t_a, "t_b": t_b}
    if celda:
        P["cel"] = _celda_tel(nombre + "_c", col, ef, R, (-0.0185, 0, 0.0014), fps, completa=(celda == "completa"), semilla=semilla)
    return P



# ======================================================================================
#  CABINA DE AVIÓN
# ======================================================================================
def _anillo_el(bm, s, y, z, ry, rz, d, n=28, tapa=False, mi=0):
    """Elipse en la pared lateral s (+1/-1) a profundidad d hacia adentro; devuelve la lista de vértices."""
    return [bm.verts.new((s * (CW - d), y + ry * math.cos(math.tau * k / n), z + rz * math.sin(math.tau * k / n)))
            for k in range(n)]


def _banda(bm, a, b, mi=0):
    n = len(a)
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((a[k], a[k2], b[k2], b[k])).material_index = mi


CW = 1.7   # semiancho de la cabina


def _cabina(col, ef, fps):
    R = _empty("cabina", col, ORG_CABINA)
    rnd = random.Random(21)
    LARGO = 6.0
    # --- materiales reales: plástico satinado, tela, moqueta, metal cepillado, pantalla encendida ---
    pared_m = _mat("bt_cab_pared", (0.74, 0.73, 0.70), 0.0, 0.42, culling=True)
    techo_m = _mat("bt_cab_techo", (0.82, 0.82, 0.84), 0.0, 0.40, culling=True)
    moqueta = _mat("bt_cab_suelo", (0.11, 0.14, 0.24), 0.0, 0.95, culling=True)
    pasillo_m = _mat("bt_cab_pasillo", (0.20, 0.23, 0.33), 0.0, 0.95, culling=True)
    tela = _mat("bt_cab_asiento", (0.09, 0.19, 0.42), 0.0, 0.88)
    cuero = _mat("bt_cab_cabecera", (0.50, 0.57, 0.72), 0.0, 0.6)
    carcasa = _mat("bt_cab_carcasa", (0.70, 0.72, 0.76), 0.0, 0.35)
    negro = _mat("bt_cab_negro", (0.015, 0.015, 0.02), 0.2, 0.3)
    base_m = _mat("bt_cab_base", (0.08, 0.08, 0.1), 0.6, 0.4)
    blanco = _mat("bt_cab_blanco", (0.80, 0.80, 0.83), 0.0, 0.38)
    metal = _mat_capa("bt_cab_metal", (0.78, 0.80, 0.84), 1.0, 0.30, rug_var=0.06)

    # --- fuselaje: pared vertical y arco elíptico hasta el techo (perfil x, z) ---
    perfil = [(CW, 0.02), (CW, 1.45)] + [(CW * math.cos(math.radians(a)), 1.45 + 0.9 * math.sin(math.radians(a)))
                                          for a in (15, 30, 45, 60, 75, 90)]
    PU0, PU1 = 4.25, 5.25
    bm = bmesh.new()
    for xa, xb, mi in ((-CW, -0.27, 0), (0.27, CW, 0), (-0.27, 0.27, 1)):
        _bm_quad(bm, [(xa, 0, 0.02), (xb, 0, 0.02), (xb, LARGO, 0.02), (xa, LARGO, 0.02)], (0, 0, 1), mi)
    suelo = _objeto("cb_suelo", col, bm, [moqueta, pasillo_m], R)
    bm = bmesh.new()
    for s in (-1, 1):
        for k in range(len(perfil) - 1):
            (x0, z0), (x1, z1) = perfil[k], perfil[k + 1]
            mid = ((x0 + x1) / 2 * s, (z0 + z1) / 2)
            nrm = (-mid[0], 0, 1.2 - mid[1])
            tramos = [(0, LARGO)] if not (s == -1 and k <= 2) else [(0, PU0), (PU1, LARGO)]
            for ya, yb in tramos:
                _bm_quad(bm, [(s * x0, ya, z0), (s * x0, yb, z0), (s * x1, yb, z1), (s * x1, ya, z1)], nrm, 1 if k >= 3 else 0)
    ex, ez = perfil[-1]
    _bm_quad(bm, [(-CW, LARGO, 0.02), (CW, LARGO, 0.02), (CW, LARGO, 1.45), (-CW, LARGO, 1.45)], (0, -1, 0))
    for k in range(len(perfil) - 1):
        (x0, z0), (x1, z1) = perfil[k + 0], perfil[k + 1]
        if k >= 1:
            _bm_quad(bm, [(-x0, LARGO, z0), (x0, LARGO, z0), (x1, LARGO, z1), (-x1, LARGO, z1)], (0, -1, 0), 1)
    paredes = _objeto("cb_paredes", col, bm, [pared_m, techo_m], R)
    for o in (suelo, paredes):
        _sin_sombra(o)

    # --- asientos con respaldo, cabecera con orejas, carcasa trasera, pantalla y bandeja ---
    FILAS = [0.9 + 0.85 * r for r in range(4)]
    XS = (-1.4, -0.95, -0.5, 0.5, 0.95, 1.4)
    c_tela, c_cuero, c_carc, c_negro, c_base = [], [], [], [], []
    for y in FILAS:
        for x in XS:
            c_base.append(((x, y, 0.17), (0.34, 0.36, 0.30), 0, 0.02))
            c_tela += [((x, y, 0.42), (0.45, 0.47, 0.10), 0, 0.035),
                       ((x, y - 0.19, 0.76), (0.46, 0.11, 0.62), 0, 0.045)]
            c_cuero += [((x, y - 0.20, 1.17), (0.30, 0.09, 0.17), 0, 0.03),
                        ((x - 0.17, y - 0.17, 1.14), (0.07, 0.10, 0.16), 0, 0.025),
                        ((x + 0.17, y - 0.17, 1.14), (0.07, 0.10, 0.16), 0, 0.025)]
            c_carc += [((x, y - 0.262, 0.74), (0.44, 0.03, 0.56), 0, 0.012)]
            c_negro += [((x, y - 0.281, 0.90), (0.29, 0.010, 0.185), 0, 0.006)]
    _cajas("cb_asientos_tela", col, [tela], c_tela, R, suave=True)
    _cajas("cb_asientos_cuero", col, [cuero], c_cuero, R, suave=True)
    _cajas("cb_asientos_base", col, [base_m], c_base, R)
    _cajas("cb_asientos_carcasa", col, [carcasa], c_carc, R, suave=True)
    # pantallas del respaldo (emisivas, con barra de progreso) y bandejas guardadas
    pant_asiento = _mat_degradado("bt_cab_pantalla_asiento", (0.04, 0.12, 0.30), (0.10, 0.42, 0.66), 1.6, eje="Z")
    barra = _emisivo("bt_cab_barra", (0.85, 0.95, 1.0), 2.5)
    pantallas, barras, bandejas = [], [], []
    for y in FILAS:
        for x in XS:
            pantallas.append(((x, y - 0.2875, 0.90), (0.265, 0.004, 0.16), 0))
            barras.append(((x - 0.04, y - 0.2905, 0.835), (0.17, 0.002, 0.007), 0))
            if not (y == FILAS[3] and x == -0.5):
                bandejas.append(((x, y - 0.281, 0.62), (0.31, 0.010, 0.17), 0, 0.006))
    _sin_sombra(_cajas("cb_pantallas_asiento", col, [pant_asiento], pantallas, R))
    _sin_sombra(_cajas("cb_barras_pantalla", col, [barra], barras, R))
    _cajas("cb_bandejas_guardadas", col, [cuero], bandejas, R)
    _cajas("cb_negro_asiento", col, [negro], c_negro, R)

    # --- compartimentos superiores redondeados con tira de servicio, ventanillas ovaladas, luz de techo ---
    bins, serv, luces = [], [], []
    for y in [0.9 + 0.85 * r for r in range(4)] + [4.75, 5.6]:
        for s in (-1, 1):
            if s == -1 and y > 4.2:
                continue
            bins.append(((s * 1.17, y, 1.97), (0.74, 0.80, 0.34), 0, 0.075))
            serv.append(((s * 0.97, y, 1.795), (0.30, 0.55, 0.012), 0, 0.004))
            luces.append(((s * 0.97, y - 0.12, 1.787), (0.03, 0.03, 0.006), 0))
    _cajas("cb_compartimentos", col, [blanco], bins, R, suave=True)
    _cajas("cb_servicio", col, [negro], serv, R)
    _sin_sombra(_cajas("cb_luces_lectura", col, [_emisivo("bt_cab_lectura", (1.0, 0.96, 0.85), 3.0)], luces, R))

    cielo = _mat_degradado("bt_cab_cielo", (0.62, 0.80, 0.97), (0.08, 0.30, 0.82), 1.3, eje="Z")
    pista = _mat_degradado("bt_cab_pista", (0.22, 0.24, 0.26), (0.30, 0.55, 0.92), 1.2, eje="Z")
    marco_v = _mat("bt_cab_marco_v", (0.90, 0.90, 0.92), 0.0, 0.35)
    persiana = _mat("bt_cab_persiana", (0.95, 0.95, 0.96), 0.0, 0.5)
    bm_m, bm_c, bm_p, bm_c2 = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    k_ven = 0
    for y in FILAS + [4.6]:
        for s in (-1, 1):
            if s == -1 and y > 4.2:
                continue
            yc, zc = y - 0.1, 1.12
            A_ = _anillo_el(bm_m, s, yc, zc, 0.205, 0.285, 0.0)
            B_ = _anillo_el(bm_m, s, yc, zc, 0.195, 0.275, 0.026)
            C_ = _anillo_el(bm_m, s, yc, zc, 0.155, 0.235, 0.030)
            D_ = _anillo_el(bm_m, s, yc, zc, 0.148, 0.226, 0.010)
            for a, b in ((A_, B_), (B_, C_), (C_, D_)):
                _banda(bm_m, a, b)
            bmx = bm_c if (k_ven % 3) else bm_c2
            centro = bmx.verts.new((s * (CW - 0.011), yc, zc))
            anillo = [bmx.verts.new((s * (CW - 0.011), yc + 0.148 * math.cos(math.tau * k / 28), zc + 0.226 * math.sin(math.tau * k / 28))) for k in range(28)]
            for k in range(28):
                bmx.faces.new((centro, anillo[(k + 1) % 28], anillo[k]) if s == 1 else (centro, anillo[k], anillo[(k + 1) % 28]))
            # persiana a medias: cubre la parte alta de la ventanilla
            zc2 = zc + 0.05
            pts = [(yc + 0.152 * math.cos(math.radians(a)), zc + 0.231 * math.sin(math.radians(a))) for a in range(0, 181, 12)]
            pts = [(u, v) for u, v in pts if v >= zc2 - zc + zc and v >= zc2]
            if len(pts) >= 3:
                vs = [bm_p.verts.new((s * (CW - 0.020), u, v)) for u, v in pts]
                f = bm_p.faces.new(vs if s == -1 else vs[::-1])
            k_ven += 1
    _objeto("cb_ventanas_marco", col, bm_m, [marco_v], R)
    _sin_sombra(_objeto("cb_ventanas_cielo", col, bm_c, [cielo], R))
    _sin_sombra(_objeto("cb_ventanas_pista", col, bm_c2, [pista], R))
    _objeto("cb_ventanas_persiana", col, bm_p, [persiana], R)

    luz_m = _emisivo("bt_cab_luz", (1.0, 0.95, 0.85), 5.0)
    _sin_sombra(_cajas("cb_tira_techo", col, [luz_m], [((0, 3.0, 2.325), (0.42, 5.6, 0.012), 0)], R))
    _luz(col, "luz_cabina", "AREA", ORG_CABINA + Vector((0, 3.0, 2.2)), 380, (1.0, 0.94, 0.84), apunta=ORG_CABINA + Vector((0, 3.0, 0.4)),
         tam=(1.0, 5.0), corte=9, forma=True)
    _luz(col, "luz_cabina_pasillo", "POINT", ORG_CABINA + Vector((0, 1.6, 1.6)), 90, (1.0, 0.96, 0.9), corte=7)

    # --- puerta principal abierta a la manga ---
    marco_p = [((-CW + 0.03, PU0 - 0.05, 0.98), (0.14, 0.10, 1.92), 0, 0.02), ((-CW + 0.03, PU1 + 0.05, 0.98), (0.14, 0.10, 1.92), 0, 0.02),
               ((-CW + 0.0, (PU0 + PU1) / 2, 1.93), (0.22, 1.20, 0.10), 0, 0.02), ((-CW - 0.02, (PU0 + PU1) / 2, 0.03), (0.2, 1.0, 0.04), 0)]
    _cajas("cb_marco_puerta", col, [metal], marco_p, R)
    bisag = _empty("cb_bisagra_puerta", col, (-CW + 0.12, PU1 + 0.02, 0.0), R)
    bisag.rotation_euler = (0, 0, math.radians(-55))     # hoja abierta hacia adentro, contra el pasillo
    hoja = _cajas("cb_hoja_puerta", col, [_mat("bt_cab_hoja", (0.80, 0.81, 0.84), 0.2, 0.4), negro, metal],
                  [((0.0, 0.46, 0.98), (0.07, 0.90, 1.86), 0, 0.03),
                   ((0.04, 0.50, 1.40), (0.02, 0.26, 0.38), 1, 0.05),
                   ((0.045, 0.78, 0.95), (0.03, 0.20, 0.04), 2, 0.012)], bisag)
    _sin_sombra(_cajas("cb_salida_luz", col, [_emisivo("bt_cab_salida", (0.25, 1.0, 0.40), 4.0)], [((-CW + 0.05, (PU0 + PU1) / 2, 2.0), (0.02, 0.28, 0.08), 0)], R))
    bm = bmesh.new()
    BX = -4.9
    _bm_quad(bm, [(-CW, PU0 - 0.1, 0.02), (BX, PU0 - 0.1, 0.02), (BX, PU1 + 0.1, 0.02), (-CW, PU1 + 0.1, 0.02)], (0, 0, 1))
    _bm_quad(bm, [(-CW, PU0 - 0.1, 2.2), (BX, PU0 - 0.1, 2.2), (BX, PU1 + 0.1, 2.2), (-CW, PU1 + 0.1, 2.2)], (0, 0, -1))
    _bm_quad(bm, [(-CW, PU0 - 0.1, 0.02), (BX, PU0 - 0.1, 0.02), (BX, PU0 - 0.1, 2.2), (-CW, PU0 - 0.1, 2.2)], (0, 1, 0))
    _bm_quad(bm, [(-CW, PU1 + 0.1, 0.02), (BX, PU1 + 0.1, 0.02), (BX, PU1 + 0.1, 2.2), (-CW, PU1 + 0.1, 2.2)], (0, -1, 0))
    manga = _objeto("cb_manga", col, bm, [_mat("bt_cab_manga", (0.62, 0.65, 0.7), 0.0, 0.7, culling=True)], R)
    _sin_sombra(manga)
    costillas = []
    for k in range(9):
        xk = -CW - 0.35 - k * 0.37
        for sy in (PU0 - 0.095, PU1 + 0.095):
            costillas.append(((xk, sy, 1.1), (0.05, 0.02, 2.16), 0))
        costillas.append(((xk, (PU0 + PU1) / 2, 2.19), (0.05, 1.02, 0.02), 0))
    _cajas("cb_manga_costillas", col, [_mat("bt_cab_costilla", (0.5, 0.52, 0.58), 0.4, 0.5)], costillas, R)
    term_m = _emisivo("bt_cab_terminal", (1.0, 0.92, 0.78), 3.2)
    _sin_sombra(_cajas("cb_terminal", col, [term_m], [((BX - 0.02, (PU0 + PU1) / 2, 1.1), (0.04, 1.2, 2.1), 0)], R))
    _sin_sombra(_cajas("cb_manga_luz", col, [luz_m], [((-3.3, (PU0 + PU1) / 2, 2.19), (2.6, 0.3, 0.012), 0)], R))
    _luz(col, "luz_manga", "POINT", ORG_CABINA + Vector((-3.2, (PU0 + PU1) / 2, 1.8)), 140, (1.0, 0.93, 0.8), corte=5)

    # --- bandeja abierta del respaldo de la fila 4 (a la altura del pasajero de la fila 3) con el teléfono que echa humo ---
    xa, yb = -0.5, FILAS[3] - 0.277
    yt, zt = yb - 0.135, 0.752
    _cajas("cb_bandeja_abierta", col, [carcasa, metal], [((xa, yt, zt), (0.34, 0.27, 0.012), 0, 0.008),
                                                       ((xa, yt + 0.0, zt + 0.0075), (0.07, 0.07, 0.003), 1, 0.0015),
                                                       ((xa - 0.11, yb - 0.010, zt - 0.02), (0.02, 0.02, 0.03), 1),
                                                       ((xa + 0.11, yb - 0.010, zt - 0.02), (0.02, 0.02, 0.03), 1)], R)
    TELc = Vector((xa + 0.04, yt - 0.01, zt + 0.006 + 0.0031))
    P = _telefono_v("cb_telefono", col, ef, R, tuple(TELc), 28.0, cable=None, lado=1, celda=None, conector=False, fps=fps)
    tel = P["R"]
    calientes = [P["marco"], P["trasera"], P["pantalla"]] + P["brillo"]
    humo = _humo("cb_humo", ef, R, tuple(TELc + Vector((0, 0, 0.012))), CONFIG["humo_planos"], 0.55, 1.5, 0.18, _mat_humo("bt_humo_cabina", 0.6), rnd)
    luz_tel = _luz(col, "luz_telefono_cabina", "POINT", ORG_CABINA + TELc + Vector((0, 0, 0.10)), 0.0, (1.0, 0.45, 0.12), corte=2.5)
    pantalla_c = P["pantalla"]
    P["rayo"].scale = (0.001, 0.001, 0.001)
    P["relleno"].scale = (0.2, 1, 1)
    chispas_c = _chispas("cb_chispa", ef, R, 14, _emisivo("bt_chispa_cab", (1.0, 0.65, 0.2), 16.0), 0.0035)
    rnd_c = random.Random(8)

    A = {}
    A["cabina"] = _empty("a_cabina", col, (0, 3.0, 1.1), R)
    A["asiento_humo"] = _empty("a_asiento_humo", col, tuple(TELc + Vector((0, 0, 0.02))), R)
    A["puerta_cabina"] = _empty("a_puerta_cabina", col, (-CW, (PU0 + PU1) / 2, 1.0), R)
    A["pasillo"] = _empty("a_pasillo", col, (0, 2.2, 1.0), R)
    A["ventanilla"] = _empty("a_ventanilla", col, (CW - 0.02, FILAS[1] - 0.1, 1.12), R)
    A["asiento"] = _empty("a_asiento", col, (-0.5, FILAS[2], 0.8), R)
    orig_c = tuple(TELc + Vector((0, 0, 0.012)))

    def humo_cabina(f0, f1):
        dur = f1 - f0
        for o_ in calientes:
            anim(o_, "@calor", f0, f0 + dur * 0.5, 0.55)
            if "hollin" in o_.keys():
                anim(o_, "@hollin", f0, f1, 0.7)
        anim(luz_tel.data, "energy", f0, f0 + dur * 0.5, 0.9)
        for k, f in enumerate(range(int(f0 + dur * 0.5), int(f1), 3)):
            _clave(luz_tel.data, "energy", f, 0.4 + 0.5 * rnd.random())
        _interp(luz_tel.data, "energy", f0 + dur * 0.5, f1, "LINEAR")
        _ST[_llave_est(luz_tel.data, "energy")] = luz_tel.data.energy
        _animar_humo(humo, orig_c, 1.5, f0, f1, fps, a_max=0.9, ciclo_s=1.6, s0=0.3)
        _animar_chispas(chispas_c, orig_c, f0, f1, fps, rnd_c, vel=0.6, g=2.4, ciclo_s=0.7)

    return {"anclas": A, "acciones": {"humo_cabina": humo_cabina}, "resaltar": []}



# ======================================================================================
#  TELÉFONO HÉROE (solo miniaturas, CONFIG["telefono_heroe"]): un teléfono moderno reconocible y tres escenas
#  estáticas pequeñas. No toca nada del video: con la opción apagada este código no corre.
#    heroe_a  (-10, 0, 0)  de noche, sobre la almohada, cargando, hinchado, con humo
#    heroe_b  (  0, 0, 0)  de mañana, abierto por la mitad: batería con capas que brillan en naranja
#    heroe_c  ( 10, 0, 0)  cabina: bandeja de un asiento, teléfono humeando
# ======================================================================================
HL, HW, HT = 0.147, 0.071, 0.0078       # largo, ancho y grosor del teléfono (m)


def _mat_degradado(nombre, c0, c1, fuerza=2.0, eje="Y"):
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    rp = nt.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color = (*c0, 1)
    rp.color_ramp.elements[1].color = (*c1, 1)
    nt.links.new(sep.outputs[eje], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = fuerza
    nt.links.new(em.outputs[0], sal.inputs["Surface"])
    return m


def _humo_fijo(ef, padre, origen, n, alto, ancho0, ancho1, deriva, alfa, tono, rnd, nombre):
    """Columna de humo congelada (miniatura): n planos que suben y se ensanchan."""
    lista = _humo(nombre, ef, padre, origen, n, ancho1, alto, deriva, _mat_humo(nombre + "_m", tono), rnd)
    for i, d in enumerate(lista):
        u = (i + 0.5) / n
        o = d["o"]
        s = (ancho0 + (ancho1 - ancho0) * u) * rnd.uniform(0.75, 1.3)
        o.location = Vector(origen) + Vector((d["dx"] * u * 2.2 + rnd.uniform(-1, 1) * ancho0 * 0.6,
                                              d["dy"] * u * 2.2 + rnd.uniform(-1, 1) * ancho0 * 0.6, alto * u))
        o.scale = (s, s, s * rnd.uniform(0.8, 1.2))
        o["alfa"] = alfa * min(1.0, u / 0.08) * (1.0 - 0.35 * u)


def _telefono(nombre, col, ef, padre, pos, giro, modo, levanta=0.0, rnd=None):
    """Teléfono moderno, de frente a +Z. modo: "pantalla" (pantalla encendida), "dorso" (tapa trasera con isla
    de cámara de 3 lentes) o "abierto" (sin tapa: batería con capas fuera). Devuelve la raíz."""
    R = _empty(nombre, col, pos, padre)
    R.rotation_euler = (0, 0, math.radians(giro))
    plata = _mat("th_marco", (0.80, 0.82, 0.86), 1.0, 0.18)
    negro = _mat("th_negro", (0.01, 0.01, 0.012), 0.2, 0.08)
    grafito = _mat("th_grafito", (0.07, 0.08, 0.11), 0.6, 0.22)
    naranja = _emisivo("th_naranja", (1.0, 0.36, 0.04), 14.0)
    cable_m = _mat("th_cable", (0.93, 0.94, 0.96), 0.0, 0.45)
    metal = _mat("th_metal", (0.65, 0.66, 0.70), 1.0, 0.25)

    def rim(alto_extra=0.0):
        t = 0.0021
        return [((0, -HW / 2 + t / 2, HT / 2), (HL, t, HT), 0, 0.0008), ((0, HW / 2 - t / 2, HT / 2), (HL, t, HT), 0, 0.0008),
                ((-HL / 2 + t / 2, 0, HT / 2), (t, HW - 2 * t, HT), 0, 0.0008),
                ((HL / 2 - t / 2, 0, HT / 2), (t, HW - 2 * t, HT), 0, 0.0008)]

    # cable USB-C enchufado en el extremo -X (en todos los modos)
    _cajas(nombre + "_conector", col, [metal, negro], [((-HL / 2 - 0.0035, 0, HT / 2), (0.009, 0.0082, 0.0032), 0, 0.0012),
                                                         ((-HL / 2 - 0.0125, 0, HT / 2), (0.012, 0.0105, 0.0052), 1, 0.0018)], R)
    bm = bmesh.new()
    _bm_tubo(bm, [(-HL / 2 - 0.018, 0, HT / 2), (-HL / 2 - 0.040, 0.004, 0.004), (-HL / 2 - 0.075, 0.020, 0.0025),
                  (-HL / 2 - 0.130, 0.050, 0.0022), (-HL / 2 - 0.230, 0.075, 0.0020), (-HL / 2 - 0.40, 0.09, 0.002)],
             0.0022, 8)
    _objeto(nombre + "_cable", col, bm, [cable_m], R, suave=True)

    if modo in ("pantalla", "dorso"):
        _cajas(nombre + "_marco", col, [plata], [((0, 0, HT / 2 - 0.0008), (HL, HW, HT - 0.0016), 0, 0.0030)], R, suave=True)
        # tapa (frente de cristal o dorso) con bisagra en el extremo -X: se levanta por la batería hinchada
        bis = _empty(nombre + "_bisagra", col, (-HL / 2 + 0.006, 0, HT - 0.0004), R)
        bis.rotation_euler = (0, -levanta, 0)
        cx = HL / 2 - 0.006
        if modo == "pantalla":
            _cajas(nombre + "_bisel", col, [negro], [((cx, 0, 0.0006), (HL - 0.003, HW - 0.003, 0.0013), 0, 0.0028)], bis, suave=True)
            pan = _cajas(nombre + "_pantalla", col, [_mat_degradado("th_pantalla", (0.95, 0.12, 0.05), (0.35, 0.02, 0.10), 1.6, "X")],
                         [((cx, 0, 0.0014), (HL - 0.0085, HW - 0.0085, 0.0003), 0, 0.0)], bis)
            blanco = _emisivo("th_icono", (1.0, 0.97, 0.9), 3.5)
            rojo = _emisivo("th_icono_rojo", (1.0, 0.85, 0.2), 3.5)
            ix = cx - 0.006
            _cajas(nombre + "_bateria_icono", col, [blanco, rojo], [
                ((ix, 0.0125, 0.0018), (0.058, 0.0035, 0.0004)), ((ix, -0.0125, 0.0018), (0.058, 0.0035, 0.0004)),
                ((ix - 0.0275, 0, 0.0018), (0.0035, 0.029, 0.0004)), ((ix + 0.0275, 0, 0.0018), (0.0035, 0.029, 0.0004)),
                ((ix + 0.0325, 0, 0.0018), (0.004, 0.012, 0.0004)),
                ((ix - 0.012, 0, 0.0018), (0.033, 0.019, 0.0004), 1)], bis)
            _cajas(nombre + "_orificio", col, [negro], [((cx + HL / 2 - 0.016, 0, 0.0016), (0.0045, 0.0045, 0.0004), 0, 0.0014)], bis)
        else:
            _cajas(nombre + "_dorso", col, [grafito], [((cx, 0, 0.0006), (HL - 0.003, HW - 0.003, 0.0013), 0, 0.0028)], bis, suave=True)
            # isla de cámara: placa con 3 lentes y flash
            ix, iy = cx + HL / 2 - 0.026, HW / 2 - 0.022
            _cajas(nombre + "_isla", col, [metal], [((ix, iy - 0.0, 0.0023), (0.030, 0.030, 0.0020), 0, 0.0011)], bis, suave=True)
            for k, (dx, dy) in enumerate(((-0.0075, 0.0075), (0.0075, 0.0075), (0.0, -0.0075))):
                bm = bmesh.new()
                _bm_cil(bm, (ix + dx, iy + dy, 0.0037), 0.0058, 0.0016, lados=20, mi=0)
                _bm_cil(bm, (ix + dx, iy + dy, 0.0046), 0.0038, 0.0004, lados=20, mi=1)
                _objeto(f"{nombre}_lente{k}", col, bm, [plata, negro], bis, suave=True)
            bm = bmesh.new()
            _bm_cil(bm, (ix + 0.0105, iy - 0.0075, 0.0034), 0.0020, 0.0008, lados=12, mi=0)
            _objeto(nombre + "_flash", col, bm, [_emisivo("th_flash", (1.0, 0.95, 0.8), 2.0)], bis)
            bm = bmesh.new()
            _bm_cil(bm, (cx - 0.008, 0, 0.0014), 0.0065, 0.0004, lados=24, mi=0)
            _objeto(nombre + "_logo", col, bm, [plata], bis)
        # hueco brillante bajo la tapa levantada: la batería hinchada al rojo
        if levanta > 0:
            inc = _emisivo("th_interior", (1.0, 0.30, 0.04), 4.0)
            _cajas(nombre + "_interior", col, [inc, grafito], [
                ((0.004, 0, HT - 0.0014), (HL - 0.016, HW - 0.012, 0.0004), 0),
                ((0.018, 0, HT + 0.0010), (0.075, 0.050, 0.0042), 1, 0.0015)], R, suave=True)
    else:
        # abierto: cubeta de metal con la batería; sin tapa trasera
        _cajas(nombre + "_base", col, [negro, plata], [((0, 0, 0.0006), (HL, HW, 0.0012), 0, 0.0030)] +
               [(p, d, 1, b) for p, d, _, b in rim()], R, suave=True)
        _cajas(nombre + "_chasis", col, [_mat("th_chasis", (0.10, 0.11, 0.14), 0.7, 0.35)],
               [((0, 0, 0.0017), (HL - 0.006, HW - 0.006, 0.0010), 0, 0.0008)], R)
        _cajas(nombre + "_placa", col, [_mat("th_placa", (0.04, 0.32, 0.16), 0.3, 0.4), metal],
               [((0.052, 0, 0.0030), (0.034, 0.060, 0.0017), 0, 0.0004), ((0.052, 0.014, 0.0042), (0.014, 0.014, 0.0010), 1, 0.0004),
                ((0.058, -0.014, 0.0042), (0.010, 0.016, 0.0010), 1, 0.0004)], R)
        bat = _mat("th_bateria", (0.22, 0.27, 0.36), 0.4, 0.4)
        _cajas(nombre + "_bateria", col, [bat, _mat("th_etiqueta", (0.80, 0.82, 0.86), 0.7, 0.3)],
               [((-0.040, 0, 0.0040), (0.050, 0.052, 0.0048), 0, 0.0014), ((-0.040, 0.0, 0.0066), (0.036, 0.030, 0.0004), 1)], R, suave=True)
        # capas en abanico: ánodo oscuro, separador que brilla en naranja, cátodo gris azulado
        mats = [_mat("th_anodo", (0.05, 0.05, 0.06), 0.1, 0.5), naranja, _mat("th_catodo", (0.40, 0.46, 0.58), 0.5, 0.4)]
        for k in range(12):
            h = _empty(f"{nombre}_capa_h{k}", col, (-0.014, 0, 0.0050 + 0.0004 * k), R)
            h.rotation_euler = (0, -math.radians(3 + 5.5 * k), 0)
            _cajas(f"{nombre}_capa{k}", col, [mats[k % 3]], [((0.0210, 0, 0), (0.042, 0.050, 0.00075 if k % 3 == 1 else 0.0005), 0)], h)
        # tapa trasera quitada, apoyada junto al teléfono, con la isla de cámara hacia arriba
        t = _telefono_tapa(nombre + "_tapa", col, R, (0.013, 0.100, 0.0), 8, grafito, metal, plata, negro)
    return R


def _telefono_tapa(nombre, col, padre, pos, giro, grafito, metal, plata, negro):
    T = _empty(nombre, col, pos, padre)
    T.rotation_euler = (0, 0, math.radians(giro))
    _cajas(nombre + "_placa", col, [grafito], [((0, 0, 0.0007), (HL - 0.004, HW - 0.004, 0.0014), 0, 0.0030)], T, suave=True)
    ix, iy = HL / 2 - 0.030, HW / 2 - 0.022
    _cajas(nombre + "_isla", col, [metal], [((ix, iy, 0.0024), (0.030, 0.030, 0.0020), 0, 0.0011)], T, suave=True)
    for k, (dx, dy) in enumerate(((-0.0075, 0.0075), (0.0075, 0.0075), (0.0, -0.0075))):
        bm = bmesh.new()
        _bm_cil(bm, (ix + dx, iy + dy, 0.0038), 0.0058, 0.0016, lados=20, mi=0)
        _bm_cil(bm, (ix + dx, iy + dy, 0.0047), 0.0038, 0.0004, lados=20, mi=1)
        _objeto(f"{nombre}_lente{k}", col, bm, [plata, negro], T, suave=True)
    return T


def _heroes(col, ef, fps):
    rnd = random.Random(11)
    sc = bpy.context.scene
    # el estudio de las fichas (4 luces y mundo) no entra: cada escena trae su luz
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.name in ("llave", "relleno", "contra", "sol"):
            o.data.energy = 0.0
    if sc.world and sc.world.node_tree:
        for n in sc.world.node_tree.nodes:
            if n.type == "BACKGROUND":
                n.inputs["Strength"].default_value = 0.02
    A = {}

    def suelo(nombre, R, centro, tam, mat, z=0.0):
        return _cajas(nombre, col, [mat], [((centro[0], centro[1], z - 0.01), (tam[0], tam[1], 0.02), 0)], R)

    def pared_y(nombre, R, y, mat, ancho=8.0, alto=3.0, x=0.0):
        return _cajas(nombre, col, [mat], [((x, y, alto / 2), (ancho, 0.04, alto), 0)], R)

    # ---------------- A: de noche, sobre la almohada, cargando, hinchado y con humo
    RA = _empty("heroe_a", col, (-10, 0, 0))
    sabana = _mat("ha_sabana", (0.26, 0.31, 0.44), 0.0, 0.9)
    suelo("ha_cama", RA, (0, 0), (7, 5), sabana, 0.55)
    bm = bmesh.new()
    _bm_esfera(bm, (0, 0, 0), 1.0, seg=(28, 14), escala=(0.34, 0.22, 0.075))
    _objeto("ha_almohada", col, bm, [_mat("ha_alm", (0.55, 0.60, 0.74), 0.0, 0.95)], RA, suave=True, pos=(-0.02, 0.0, 0.60))
    pared_y("ha_pared", RA, 1.1, _mat("ha_pared_m", (0.04, 0.06, 0.12), 0.0, 0.9), 7, 3.2)
    _cajas("ha_luna", col, [_emisivo("ha_luna_m", (0.55, 0.70, 1.0), 2.5)], [((-0.85, 1.07, 1.45), (0.75, 0.01, 0.9), 0)], RA)
    ph = _telefono("ha_tel", col, ef, RA, (0.0, 0.0, 0.676), 18, "pantalla", levanta=0.24)
    ph.rotation_euler = (0, 0, math.radians(18))
    _humo_fijo(ef, RA, (0.04, 0.02, 0.70), 28, 0.55, 0.05, 0.22, 0.05, 0.7, 0.5, rnd, "ha_humo")
    _luz(col, "ha_luna_luz", "AREA", (-10 - 1.2, 0.9, 1.9), 35, (0.55, 0.70, 1.0), apunta=(-10, 0, 0.6), tam=(1.6, 1.0), corte=7, forma=True)
    _luz(col, "ha_calor_luz", "POINT", (-10 + 0.08, 0.0, 0.70), 2.5, (1.0, 0.35, 0.08), corte=2.0)
    _luz(col, "ha_pantalla_luz", "POINT", (-10 - 0.02, -0.12, 0.85), 0.5, (1.0, 0.45, 0.2), corte=1.5)
    A["h_a"] = _empty("a_h_a", col, (0.0, 0.0, 0.68), RA)

    # ---------------- B: de mañana, abierto por la mitad
    RB = _empty("heroe_b", col, (0, 0, 0))
    suelo("hb_cama", RB, (0, 0), (7, 5), _mat("hb_sabana", (0.93, 0.88, 0.78), 0.0, 0.9), 0.55)
    bm = bmesh.new()
    _bm_esfera(bm, (0, 0, 0), 1.0, seg=(28, 14), escala=(0.42, 0.26, 0.09))
    _objeto("hb_almohada", col, bm, [_mat("hb_alm", (0.98, 0.97, 0.95), 0.0, 0.95)], RB, suave=True, pos=(-0.30, 0.34, 0.60))
    pared_y("hb_pared", RB, 1.1, _mat("hb_pared_m", (0.96, 0.92, 0.84), 0.0, 0.9), 7, 3.2)
    _cajas("hb_ventana", col, [_emisivo("hb_cielo", (1.0, 0.95, 0.80), 4.0)], [((0.55, 1.07, 1.45), (0.9, 0.01, 0.9), 0)], RB)
    _telefono("hb_tel", col, ef, RB, (0.0, 0.0, 0.552), 12, "abierto")
    _humo_fijo(ef, RB, (-0.03, 0.0, 0.575), 16, 0.28, 0.03, 0.10, 0.02, 0.4, 0.75, rnd, "hb_humo")
    _luz(col, "hb_sol", "AREA", (1.3, 0.2, 2.3), 420, (1.0, 0.90, 0.72), apunta=(0, 0, 0.55), tam=(2.5, 2.5), corte=8)
    _luz(col, "hb_relleno", "AREA", (-1.0, -1.6, 1.8), 110, (1.0, 0.97, 0.92), apunta=(0, 0, 0.55), tam=(3, 3), corte=8)
    _luz(col, "hb_calor", "POINT", (-0.02, 0.0, 0.62), 3, (1.0, 0.4, 0.08), corte=1.0)
    A["h_b"] = _empty("a_h_b", col, (0.0, 0.0, 0.56), RB)

    # ---------------- C: cabina, bandeja del asiento
    RC = _empty("heroe_c", col, (10, 0, 0))
    crema = _mat("hc_crema", (0.90, 0.88, 0.82), 0.0, 0.6)
    suelo("hc_suelo", RC, (0, 0), (6, 6), _mat("hc_alfombra", (0.30, 0.34, 0.42), 0.0, 0.95), 0.0)
    _cajas("hc_pared", col, [crema], [((-0.95, 0.5, 1.2), (0.04, 6, 2.6), 0)], RC)
    _cajas("hc_techo", col, [crema], [((0, 0.5, 2.4), (6, 6, 0.04), 0)], RC)
    # ventanilla ovalada con cielo
    bm = bmesh.new()
    _bm_cil(bm, (0, 0, 0), 0.215, 0.025, eje="X", lados=40, mi=0)
    marco = _objeto("hc_ventana_marco", col, bm, [_mat("hc_marco", (0.93, 0.92, 0.88), 0.0, 0.5)], RC, suave=True, pos=(-0.925, 0.30, 1.12))
    marco.scale = (1, 0.80, 1.28)
    bm = bmesh.new()
    _bm_cil(bm, (0, 0, 0), 0.165, 0.03, eje="X", lados=40, mi=0)
    cielo = _objeto("hc_ventana_cielo", col, bm, [_mat_degradado("hc_cielo", (0.95, 0.97, 1.0), (0.25, 0.55, 1.0), 1.5, "Z")],
                    RC, suave=True, pos=(-0.915, 0.30, 1.12))
    cielo.scale = (1, 0.80, 1.28)
    # asiento delantero (se ve su respaldo): pantalla, bolsillo y bandeja bajada
    azul = _mat("hc_cuero", (0.10, 0.18, 0.36), 0.0, 0.7)
    for sx in (-0.50, 0.0):
        _cajas(f"hc_respaldo_{sx}", col, [azul, crema], [((sx, 0.10, 0.80), (0.46, 0.10, 0.78), 0, 0.03),
                                                      ((sx, 0.10, 1.28), (0.28, 0.08, 0.22), 1, 0.03)], RC, suave=True)
    sx = 0.0
    _cajas("hc_bisel_pantalla", col, [_mat("hc_bisel", (0.02, 0.02, 0.025), 0.3, 0.3)], [((sx, 0.04, 0.99), (0.31, 0.014, 0.21), 0, 0.006)], RC)
    _cajas("hc_pantalla", col, [_mat_degradado("hc_pantalla_m", (0.10, 0.40, 0.85), (0.04, 0.12, 0.35), 1.8, "Y")],
           [((sx, 0.0305, 0.99), (0.285, 0.002, 0.18), 0)], RC)
    _cajas("hc_bolsillo", col, [_mat("hc_bolsillo_m", (0.07, 0.12, 0.25), 0.0, 0.9)], [((sx, 0.045, 0.64), (0.34, 0.03, 0.12), 0, 0.01)], RC, suave=True)
    gris = _mat("hc_bandeja", (0.80, 0.83, 0.87), 0.1, 0.55)
    _cajas("hc_bandeja_t", col, [gris, _mat("hc_bandeja_borde", (0.62, 0.65, 0.70), 0.2, 0.5)], [
        ((sx, -0.165, 0.735), (0.38, 0.30, 0.014), 0, 0.006),
        ((sx, -0.318, 0.742), (0.38, 0.012, 0.012), 1, 0.003),
        ((sx - 0.185, 0.0, 0.725), (0.012, 0.03, 0.04), 1), ((sx + 0.185, 0.0, 0.725), (0.012, 0.03, 0.04), 1)], RC, suave=True)
    # USB del respaldo y el cable al teléfono
    _cajas("hc_usb", col, [_mat("hc_usb_m", (0.02, 0.02, 0.02), 0.3, 0.3)], [((sx + 0.14, 0.036, 0.78), (0.022, 0.012, 0.010), 0, 0.002)], RC)
    ph = _telefono("hc_tel", col, ef, RC, (sx - 0.02, -0.16, 0.742), -28, "dorso", levanta=0.15)
    ph.rotation_euler = (0, 0, math.radians(-28))
    _humo_fijo(ef, RC, (sx - 0.02, -0.16, 0.76), 28, 0.6, 0.05, 0.22, 0.05, 0.8, 0.55, rnd, "hc_humo")
    _luz(col, "hc_cabina", "AREA", (10.0, 0.0, 2.2), 200, (1.0, 0.96, 0.88), apunta=(10, -0.2, 0.7), tam=(2.5, 2.5), corte=7)
    _luz(col, "hc_cabina2", "AREA", (10.9, -1.2, 1.7), 100, (1.0, 0.97, 0.92), apunta=(10, -0.1, 0.8), tam=(2, 2), corte=7)
    _luz(col, "hc_calor", "POINT", (10 - 0.02, -0.16, 0.80), 2, (1.0, 0.38, 0.08), corte=1.2)
    A["h_c"] = _empty("a_h_c", col, (sx - 0.02, -0.16, 0.75), RC)
    return {"anclas": A, "acciones": {}, "resaltar": []}


def _luz_cine(sc):
    """Sin el estudio de las fichas (4 luces grandes y suaves + mundo gris que lo aplanan todo): cada zona trae su luz."""
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.name in ("llave", "relleno", "contra", "sol"):
            o.data.energy = 0.0
    if sc.world and sc.world.node_tree:
        for n in sc.world.node_tree.nodes:
            if n.type == "BACKGROUND":
                n.inputs["Color"].default_value = (0.03, 0.045, 0.08, 1)
                n.inputs["Strength"].default_value = 0.15
    _etalonaje(sc)
    for nombre in ("AgX - Medium High Contrast", "Medium High Contrast"):   # la lista de looks depende de la transformación
        try:
            sc.view_settings.look = nombre
            break
        except TypeError:
            pass


def _etalonaje(sc):
    """Acabado de cine casi gratis (compositor): sombras hacia azul petróleo, luces hacia ámbar, un poco más de
    saturación, brillo suave en lo que emite luz (pantalla, calor, chispas) y viñeta. Si la API falla, no frena."""
    from ambiente import _entrada
    try:
        arbol = bpy.data.node_groups.new("bt_etalonaje", "CompositorNodeTree")
        sc.compositing_node_group = arbol
        n, L = arbol.nodes, arbol.links
        ent = n.new("CompositorNodeRLayers")
        img = ent.outputs["Image"]
        try:
            cb = n.new("CompositorNodeColorBalance")
            _entrada(cb, "Type", "correction_method", "Lift/Gamma/Gain")
            for sock, prop, val in (("Lift", "lift", (0.93, 0.99, 1.06, 1)), ("Gain", "gain", (1.06, 1.0, 0.93, 1))):
                if sock in cb.inputs:
                    cb.inputs[sock].default_value = val
                elif hasattr(cb, prop):
                    setattr(cb, prop, val[:3])
            L.new(img, cb.inputs["Image"])
            img = cb.outputs["Image"]
        except Exception as err:
            print("etalonaje: sin balance de color:", repr(err))
        try:
            hs = n.new("CompositorNodeHueSat")
            _entrada(hs, "Saturation", "color_saturation", 1.15)
            L.new(img, hs.inputs["Image"])
            img = hs.outputs["Image"]
        except Exception as err:
            print("etalonaje: sin saturación:", repr(err))
        gl = n.new("CompositorNodeGlare")
        _entrada(gl, "Type", "glare_type", "Bloom")
        _entrada(gl, "Quality", "quality", "Medium")
        _entrada(gl, "Threshold", "threshold", 1.0)
        _entrada(gl, "Strength", "mix", 0.30)
        L.new(img, gl.inputs["Image"])
        el = n.new("CompositorNodeEllipseMask")
        _entrada(el, "Size", "width", (0.95, 0.95))
        bl = n.new("CompositorNodeBlur")
        _entrada(bl, "Size", "size_x", (300, 300))
        L.new(el.outputs[0], bl.inputs["Image"])
        rg = n.new("ShaderNodeMapRange")
        rg.inputs["To Min"].default_value = 0.70
        L.new(bl.outputs[0], rg.inputs["Value"])
        mx = n.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = 1.0
        L.new(gl.outputs["Image"], mx.inputs["A"])
        L.new(rg.outputs["Result"], mx.inputs["B"])
        arbol.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        sal = n.new("NodeGroupOutput")
        L.new(mx.outputs["Result"], sal.inputs[0])
    except Exception as err:
        print("etalonaje: sin compositor:", repr(err))


# ======================================================================================
def _almohada_tel(col, R, TEL, madera, cable):
    """Cama y almohada bajo el teléfono (que no se mueve: cable, humo y luces siguen en su sitio). Devuelve al_toma:
    con "sobre": "almohada" en la toma se ve esta cama y se esconden la mesa de noche y la lámpara; sin ella, al revés."""
    from mathutils import noise

    tela = _mat("bt_funda", (0.022, 0.034, 0.075), 0.0, 0.95)   # azul noche: la luz de lámpara es fuerte y una funda clara se quema
    sabana = _mat("bt_sabana_tel", (0.012, 0.018, 0.040), 0.0, 0.95)
    cab2 = [(p[0], p[1]) for p in cable if p[2] > 0.56]
    cx, cy, sx, sy, z0 = -2.70, 2.23, 0.42, 0.34, TEL.z - 0.0031
    nx, ny = 110, 90
    bm = bmesh.new()
    for cara in (1, -1):
        g = []
        for i in range(nx + 1):
            fila = []
            for j in range(ny + 1):
                u, v = 2 * i / nx - 1, 2 * j / ny - 1
                x, y = cx + sx * u * (1 - 0.06 * v * v), cy + sy * v * (1 - 0.06 * u * u)
                borde = max(0.0, (1 - abs(u) ** 5) * (1 - abs(v) ** 5)) ** 0.5
                if cara > 0:
                    d = math.hypot((x - TEL.x) / 0.20, (y - TEL.y) / 0.20)   # hueco donde descansa el teléfono
                    dc = min(math.hypot(x - a, y - b) for a, b in cab2)   # y surco del cable
                    cab = 1 - max(0.0, min(1.0, (dc - 0.010) / 0.07))
                    libre = max(0.0, min(1.0, (d - 0.62) / 0.9)) * (1 - cab)
                    libre = libre * libre * (3 - 2 * libre)
                    pl = noise.noise(Vector((x * 7, y * 5, 1.3))) * 0.026 + abs(noise.noise(Vector((x * 11 + y * 6, y * 3, 4.0)))) * 0.030
                    z = z0 - 0.0006 - 0.075 * (1 - borde) + libre * borde * (0.030 + pl)
                else:
                    z = z0 - 0.075 - 0.045 * borde
                fila.append(bm.verts.new((x, y, z)))
            g.append(fila)
        for i in range(nx):
            for j in range(ny):
                q = (g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1])
                bm.faces.new(q if cara > 0 else q[::-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0004)
    cama = [_objeto("cu_almohada_tel", col, bm, [tela], R, suave=True),
            _cajas("cu_sabana_tel", col, [sabana], [((-2.12, 2.31, 0.39), (2.0, 1.36, 0.18), 0, 0.05)], R, suave=True),
            _cajas("cu_cabecera_tel", col, [_mat("bt_cabecera_tel", (0.020, 0.012, 0.008), 0.0, 0.7)], [((-3.155, 2.31, 0.70), (0.07, 1.36, 0.9), 0, 0.01)], R)]
    mesa = [o for o in col.objects if o.name.split(".")[0] in ("cu_mesa", "cu_lampara")]

    lamp = next((o for o in col.objects if o.name.split(".")[0] == "luz_lampara"), None)
    e_lamp = lamp.data.energy if lamp else 0.0

    def al_toma(toma, f0):
        si = toma.get("sobre") == "almohada"
        if lamp:   # sin la pantalla que la tapa, la bombilla a plena fuerza quemaría la pared y la cabecera
            lamp.data.energy = e_lamp * (0.12 if si else 1.0)
            lamp.data.keyframe_insert("energy", frame=f0)
        for o in cama:
            o.hide_render = not si
            o.keyframe_insert("hide_render", frame=f0)
        for o in mesa:
            o.hide_render = si
            o.keyframe_insert("hide_render", frame=f0)
    return al_toma


def construir(assets, col):
    sc = bpy.context.scene
    fps = sc.render.fps
    _ST.clear()
    ef = bpy.data.collections.new("bateria_efectos")   # fuera de 'col': humo, chispas, iones no se vuelven fantasma en rayos X
    sc.collection.children.link(ef)
    for att, val in (("shadow_ray_count", 2), ("shadow_step_count", 8)):
        try:
            setattr(sc.eevee, att, val)
        except (AttributeError, TypeError):
            pass
    if CONFIG.get("telefono_heroe"):
        return _heroes(col, ef, fps)
    if CONFIG.get("luz_cine"):
        _luz_cine(sc)
    zonas = [_cuarto(col, ef, fps), _cabina(col, ef, fps)]
    anclas, acciones, resaltar = {}, {}, []
    for z in zonas:
        anclas.update(z["anclas"])
        acciones.update(z["acciones"])
        resaltar += z["resaltar"]
    return {"anclas": anclas, "acciones": acciones, "resaltar": resaltar, "al_toma": zonas[0]["al_toma"]}

