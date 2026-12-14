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
    "manana": False,       # True = cuarto de día (sol por la ventana, sábanas claras); solo la ficha de miniaturas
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


def _mat_capa(nombre, color, metal, rug, alfa=1.0, huecos=False, fuerza=1.6):
    """Material que responde a las propiedades de objeto 'calor' (brillo azul->rojo->blanco), 'hollin' (se
    ennegrece) y, con huecos=True, 'derrite' (se perfora)."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rug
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
def _cuarto(col, ef, fps):
    R = _empty("cuarto", col, ORG_CUARTO)
    rnd = random.Random(3)
    maderas = [_mat(f"bt_madera{i}", c, 0.0, 0.5) for i, c in enumerate(
        [(0.42, 0.26, 0.15), (0.36, 0.22, 0.12), (0.47, 0.30, 0.18), (0.32, 0.20, 0.11)])]
    dia = bool(CONFIG.get("manana"))
    pared = _mat("bt_pared", (0.92, 0.88, 0.80) if dia else (0.62, 0.66, 0.78), 0.0, 0.9, culling=True)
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
    _cajas("cu_losa", col, [losa], [((0, 0.5, -0.05), (6.5, 5.1, 0.12), 0)], R)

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
    tirador = _mat("bt_tirador", (0.7, 0.7, 0.72), 0.9, 0.3)
    _cajas("cu_mesa", col, [mesa_m, tirador], [
        ((-2.8, 2.3, 0.275), (0.6, 0.55, 0.55), 0, 0.008), ((-2.8, 2.3, 0.57), (0.66, 0.6, 0.03), 0, 0.006),
        ((-2.8, 2.015, 0.37), (0.5, 0.02, 0.2), 0, 0.004), ((-2.8, 1.99, 0.37), (0.14, 0.02, 0.02), 1)], R)
    pant_l = _mat("bt_lampara", (0.85, 0.78, 0.62), 0.0, 0.9)
    bm = bmesh.new()
    _bm_cil(bm, (0, 0, 0.015), 0.08, 0.03, lados=20, mi=1)
    _bm_cil(bm, (0, 0, 0.17), 0.012, 0.28, lados=8, mi=1)
    _bm_cil(bm, (0, 0, 0.42), 0.16, 0.22, lados=24, mi=0, r2=0.09)
    _objeto("cu_lampara", col, bm, [pant_l, tirador], R, suave=True, pos=(-2.8, 2.35, 0.585))

    # enchufe, cargador y cable (la pantalla y el cable son lo que cuenta el mito)
    cable_pts = [(-2.31, 1.05, 0.626), (-2.22, 1.2, 0.63), (-2.05, 1.6, 0.635), (-1.98, 1.84, 0.60),
                 (-1.95, 1.92, 0.40), (-1.94, 2.15, 0.06), (-1.96, 2.7, 0.02), (-2.0, 2.92, 0.24), (-2.0, 2.96, 0.34)]
    cab_m = _mat("bt_cable", (0.90, 0.91, 0.94), 0.0, 0.5)
    bm = bmesh.new()
    _bm_tubo(bm, cable_pts, 0.0035, 6)
    _objeto("cu_cable", col, bm, [cab_m], R, suave=True)
    _cajas("cu_enchufe", col, [blanco], [((-2.0, 2.985, 0.32), (0.09, 0.03, 0.13), 0, 0.004),
                                         ((-2.0, 2.95, 0.37), (0.05, 0.05, 0.05), 0, 0.004)], R)
    _cajas("cu_alfombra", col, [_mat("bt_alfombra", (0.18, 0.22, 0.34), 0.0, 1.0)],
           [((-0.6, 0.0, 0.016), (1.8, 1.2, 0.012), 0, 0.004)], R)

    # teléfono: cuerpo, batería, placa y pantalla que se levanta como tapa (bisagra en el lado largo de atrás)
    TEL = Vector((-2.46, 1.05, 0.62))
    tel = _empty("telefono", col, TEL, R)
    tel.rotation_euler = (0, 0, math.radians(14))
    cuerpo_m = _mat_capa("bt_tel_cuerpo", (0.06, 0.06, 0.08), 0.8, 0.35, fuerza=2.4)
    bat_m = _mat_capa("bt_tel_bateria", (0.12, 0.14, 0.17), 0.3, 0.5, fuerza=3.0)
    placa_m = _mat("bt_tel_placa", (0.05, 0.25, 0.12), 0.2, 0.5)
    plata_m = _mat("bt_tel_etiqueta", (0.75, 0.77, 0.80), 0.8, 0.3)
    tel_cuerpo = _cajas("tel_cuerpo", col, [cuerpo_m, placa_m], [((0, 0, 0.00275), (0.147, 0.071, 0.0055), 0, 0.006),
                                                    ((0.056, 0, 0.0063), (0.034, 0.056, 0.0016), 1)], tel)
    bateria = _cajas("tel_bateria", col, [bat_m, plata_m], [((-0.018, 0, 0.0066), (0.090, 0.056, 0.0022), 0, 0.002),
                                                            ((-0.018, 0, 0.0078), (0.070, 0.036, 0.0003), 1)], tel)
    for o_ in (tel_cuerpo, bateria):
        _props(o_, calor=0, hollin=0)
    bis = _empty("tel_bisagra", col, (0, 0.0355, 0.0085), tel)
    bis.rotation_euler = (0, 0, 0)
    vidrio_m = _mat("bt_tel_vidrio", (0.01, 0.01, 0.015), 0.2, 0.15)
    panel = _cajas("tel_panel", col, [vidrio_m], [((0, -0.0355, 0.0011), (0.147, 0.071, 0.0022), 0, 0.006)], bis)
    # pantalla emisiva: degradado azul-violeta que respira con la propiedad 'brillo'
    pm = bpy.data.materials.new("bt_tel_pantalla")
    nt = pm.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    rp = nt.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color = (0.04, 0.05, 0.22, 1)
    rp.color_ramp.elements[1].color = (0.30, 0.12, 0.45, 1)
    nt.links.new(sep.outputs["Y"], rp.inputs["Fac"])
    br = _attr(nt, "brillo")
    mu = _math(nt, "MULTIPLY", br.outputs["Fac"], 1.6)
    cal_t = _attr(nt, "calor")
    ram_t = _rampa_calor(nt, cal_t.outputs["Fac"])
    mez_t = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
    nt.links.new(_math(nt, "MULTIPLY", cal_t.outputs["Fac"], 4.0, clamp=True).outputs[0], mez_t.inputs[0])
    nt.links.new(rp.outputs["Color"], mez_t.inputs[6])
    nt.links.new(ram_t.outputs["Color"], mez_t.inputs[7])
    nt.links.new(mez_t.outputs[2], em.inputs["Color"])
    nt.links.new(mu.outputs[0], em.inputs["Strength"])
    nt.links.new(em.outputs[0], sal.inputs["Surface"])
    pantalla = _cajas("tel_pantalla", col, [pm], [((0, 0, 0), (0.138, 0.063, 0.0003))], panel,
                      pos=(0, -0.0355, 0.00225))
    _props(pantalla, brillo=0.9, calor=0)
    blanco_e = _emisivo("bt_icono", (0.92, 0.95, 1.0), 4.0)
    verde_e = _emisivo("bt_icono_carga", (0.25, 1.0, 0.45), 4.5)
    ico = _cajas("tel_icono", col, [blanco_e], [
        ((0, 0.0085, 0), (0.032, 0.0013, 0.0004)), ((0, -0.0085, 0), (0.032, 0.0013, 0.0004)),
        ((0.0154, 0, 0), (0.0013, 0.018, 0.0004)), ((-0.0154, 0, 0), (0.0013, 0.018, 0.0004)),
        ((0.0182, 0, 0), (0.0030, 0.007, 0.0004))], pantalla, pos=(0, 0, 0.0003))
    bm = bmesh.new()
    _bm_caja(bm, (0.0125, 0, 0), (0.025, 0.0105, 0.0004))
    relleno = _objeto("tel_relleno", col, bm, [verde_e], pantalla, pos=(-0.0125, 0, 0.0004))
    bm = bmesh.new()
    pts = [(0.004, 0.012), (-0.0045, -0.001), (-0.0003, -0.001), (-0.004, -0.0125), (0.0045, 0.0015), (0.0003, 0.0015)]
    bm.faces.new([bm.verts.new((x, y, 0)) for x, y in pts])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    rayo = _objeto("tel_rayo", col, bm, [blanco_e], pantalla, pos=(0, 0.0, 0.0008))
    rayo.scale = (0.001, 0.001, 0.001)
    relleno.scale = (0.6, 1, 1)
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
    # luces prácticas: pantalla del teléfono y (apagada) la lámpara
    luz_pant = _luz(col, "luz_pantalla_tel", "POINT", TEL + Vector((0.0, -0.05, 0.12)), 3.0, (0.65, 0.78, 1.0), corte=3.5)

    # anclas
    A = {}
    A["cuarto"] = _empty("a_cuarto", col, (0.0, 0.6, 1.1), R)
    A["almohada"] = _empty("a_almohada", col, (-2.82, 1.05, 0.72), R)
    A["mesa"] = _empty("a_mesa", col, (-2.8, 2.3, 0.62), R)
    A["telefono"] = _empty("a_telefono", col, (0, 0, 0.004), tel)
    A["pantalla"] = _empty("a_pantalla", col, (0, 0, 0.0), pantalla)
    A["bateria_en_telefono"] = _empty("a_bateria_en_telefono", col, (-0.018, 0, 0.008), tel)
    A["cable"] = _empty("a_cable", col, (-2.05, 1.6, 0.64), R)
    A["ventana"] = _empty("a_ventana", col, (1.3, 3.0, 1.55), R)

    # acciones
    estado = {"abierta": False}

    def pantalla_cargando(f0, f1):
        anim(relleno, "scale", f0, f1, (1.0, 1.0, 1.0))
        salto(rayo, "scale", f0, (1.0, 1.0, 1.0))
        anim(pantalla, "@brillo", f0, f0 + 6, 1.4)
        anim(luz_pant.data, "energy", f0, f0 + 6, 4.5)
        largo = 1.5 * fps
        n = len(pulsos)
        for i, o in enumerate(pulsos):
            def valor(u):
                k = u * (len(cable_pts) - 1)
                a = min(int(k), len(cable_pts) - 2)
                p = Vector(cable_pts[len(cable_pts) - 1 - a]).lerp(Vector(cable_pts[len(cable_pts) - 2 - a]), k - a)
                s = 0.0 if u <= 0 or u >= 1 else min(1.0, u / 0.06, (1 - u) / 0.06)
                return {"location": tuple(p), "scale": (s, s, s)}

            us = [0.0, 0.06] + [j / (len(cable_pts) - 1) for j in range(1, len(cable_pts) - 1)] + [0.94, 1.0]
            ph0 = _ST.get((o.name, "fase"), -i / n)
            _ciclar(o, f0, f1, ph0, largo, sorted(set(us)), valor,
                    final=lambda ph: {"scale": (0.001, 0.001, 0.001)})

    # humo y chispas del teléfono del cuarto
    rnd_t = random.Random(5)
    humo_t = _humo("cu_humo_tel", ef, R, tuple(TEL + Vector((0, 0, 0.012))), 7, 0.16, 0.6, 0.05,
                   _mat_humo("bt_humo_tel", 0.6), rnd_t)
    chispas_t = _chispas("cu_chispa_tel", ef, R, 14, _emisivo("bt_chispa_tel", (1.0, 0.65, 0.2), 16.0), 0.0035)
    orig_t = tuple(TEL + Vector((0, 0, 0.012)))
    estado_t = {"hinchado": False}

    # valores iniciales (teléfono sano), leídos antes de cualquier animación: los usa telefono_sano
    _ini_t = [(o_, pr, _leer(o_, pr)) for o_, pr in
              [(o_, "@calor") for o_ in (tel_cuerpo, bateria, pantalla)] +
              [(o_, "@hollin") for o_ in (tel_cuerpo, bateria) if "hollin" in o_.keys()] +
              [(pantalla, "@brillo"), (luz_pant.data, "color"), (luz_pant.data, "energy"),
               (bateria, "scale"), (tel, "scale"), (bis, "location")]]

    def telefono_sano(f0, f1):
        """De golpe en f0: el teléfono del cuarto vuelve a estar sano (sin calor, hollín, humo ni chispas)."""
        for o_, pr, v in _ini_t:
            salto(o_, pr, f0, v)
        for d in humo_t:
            salto(d["o"], "@alfa", f0, 0.0)
        for o_ in chispas_t:
            salto(o_, "scale", f0, (0.001, 0.001, 0.001))
        estado_t["hinchado"] = False

    def telefono_calor(f0, f1):
        dur = f1 - f0
        for o_ in (tel_cuerpo, bateria, pantalla):
            anim(o_, "@calor", f0, f1, 0.42)
        anim(pantalla, "@brillo", f0, f1, 0.45)
        anim(luz_pant.data, "color", f0, f1, calor_color(0.42))
        anim(luz_pant.data, "energy", f0, f1, 1.2)
        anim(bateria, "scale", f0, f1, (1.06, 1.1, 2.4))
        anim(tel, "scale", f0, f1, (1.03, 1.03, 1.3))
        anim(bis, "location", f0, f1, (0, 0.0355, 0.0105))
        estado_t["hinchado"] = True
        _animar_humo(humo_t, orig_t, 0.6, f0 + dur * 0.4, f1, fps, a_max=0.5, ciclo_s=1.8, s0=0.4)

    def telefono_fuga(f0, f1):
        dur = f1 - f0
        for o_ in (tel_cuerpo, bateria, pantalla):
            anim(o_, "@calor", f0, f0 + dur * 0.3, 0.7)
        anim(pantalla, "@brillo", f0, f0 + dur * 0.3, 0.6)
        anim(luz_pant.data, "color", f0, f0 + dur * 0.3, calor_color(0.7))
        anim(luz_pant.data, "energy", f0, f0 + dur * 0.3, 2.5)
        anim(bateria, "scale", f0, f0 + dur * 0.3, (1.1, 1.15, 3.0))
        anim(tel, "scale", f0, f0 + dur * 0.3, (1.05, 1.05, 1.6))
        anim(bis, "location", f0, f0 + dur * 0.3, (0, 0.0355, 0.0125))
        for o_ in (tel_cuerpo, bateria):
            anim(o_, "@hollin", f0, f1, 0.8)
        for o_ in (tel_cuerpo, bateria, pantalla):
            anim(o_, "@calor", f0 + dur * 0.55, f1, 0.3)
        anim(luz_pant.data, "energy", f0 + dur * 0.55, f1, 0.8)
        _animar_humo(humo_t, orig_t, 1.2, f0, f1, fps, a_max=0.95, ciclo_s=1.4, s0=0.5)
        _animar_chispas(chispas_t, orig_t, f0, f1, fps, rnd_t, vel=0.7, g=2.5, ciclo_s=0.7)

    def cortar_corriente(f0, f1):
        mitad = f0 + (f1 - f0) * 0.35
        anim(relleno, "scale", f0, f0 + 2, (1.0, 1.0, 1.0))
        salto(rayo, "scale", mitad, (0.001, 0.001, 0.001))
        for o in pulsos:
            salto(o, "scale", f0, (0.001, 0.001, 0.001))
        anim(pantalla, "@brillo", mitad, f1, 0.55)
        anim(luz_pant.data, "energy", mitad, f1, 1.6)

    def abrir_tapa(f0, f1):
        anim(bis, "rotation_euler", f0, f1, (-math.radians(105), 0, 0))
        anim(pantalla, "@brillo", f0, f1, 0.35)

    def cerrar_tapa(f0, f1):
        anim(bis, "rotation_euler", f0, f1, (0, 0, 0))

    return {"anclas": A, "resaltar": [bateria],
            "acciones": {"pantalla_cargando": pantalla_cargando, "cortar_corriente": cortar_corriente,
                         "abrir_tapa": abrir_tapa, "cerrar_tapa": cerrar_tapa,
                         "telefono_calor": telefono_calor, "telefono_fuga": telefono_fuga,
                         "telefono_sano": telefono_sano}}


# ======================================================================================
#  CELDA DE BOLSA AMPLIADA
# ======================================================================================
NCAPAS = 21
ESP = {"A": 0.03, "S": 0.025, "C": 0.04}   # espesor de las capas; el separador (0.025) y el pelo (0.07) llevan el mismo factor
ANCHO, FONDO_C, HY = 0.9, 1.3, 0.67


def _tipo(i):
    return "ASCS"[i % 4]


def _z_capa(i, c=0.0):
    f = lambda j: ESP[_tipo(j)] * ((1 - 0.82 * c) if _tipo(j) == "S" else 1.0)
    return 0.035 + sum(f(j) for j in range(i)) + f(i) / 2


def _phi(i):
    return 3.3 * min(i, 8) + (12 if i >= 9 else 0) + (14 if i >= 10 else 0) + 2.0 * max(i - 10, 0)


def _celda(col, ef, fps):
    R = _empty("celda", col, ORG_CELDA)
    rnd = random.Random(11)
    # tarima y fondo (el cuarto desenfocado detrás)
    tar_m = _mat("bt_tarima", (0.10, 0.12, 0.17), 0.0, 0.55)
    bm = bmesh.new()
    _bm_cil(bm, (0, 0, -0.05), 2.7, 0.1, lados=48)
    _objeto("ce_tarima", col, bm, [tar_m], R)
    fondo = bpy.data.materials.new("bt_fondo_celda")
    nt = fondo.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    rp = nt.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color = (0.006, 0.01, 0.025, 1)
    rp.color_ramp.elements[1].color = (0.05, 0.085, 0.16, 1)
    nt.links.new(sep.outputs["Y"], rp.inputs["Fac"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")      # círculos suaves de luz: el cuarto desenfocado
    vor.inputs["Scale"].default_value = 7.0
    mp = nt.nodes.new("ShaderNodeMapRange")
    mp.inputs["From Min"].default_value, mp.inputs["From Max"].default_value = 0.0, 0.32
    mp.inputs["To Min"].default_value, mp.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(vor.outputs["Distance"], mp.inputs["Value"])
    mz = nt.nodes.new("ShaderNodeMix")
    mz.data_type = "RGBA"
    nt.links.new(mp.outputs["Result"], mz.inputs[0])
    nt.links.new(rp.outputs["Color"], mz.inputs[6])
    mz.inputs[7].default_value = (0.35, 0.28, 0.20, 1)
    nt.links.new(mz.outputs[2], em.inputs["Color"])
    em.inputs["Strength"].default_value = 0.6
    nt.links.new(em.outputs[0], sal.inputs["Surface"])
    bm = bmesh.new()
    _bm_quad(bm, [(-6, 4.2, -0.1), (6, 4.2, -0.1), (6, 4.2, 4.5), (-6, 4.2, 4.5)], (0, -1, 0))
    fo = _objeto("ce_fondo", col, bm, [fondo], R)
    _sin_sombra(fo)

    m_a = _mat_capa("bt_anodo", (0.05, 0.05, 0.06), 0.2, 0.45)
    m_c = _mat_capa("bt_catodo", (0.30, 0.37, 0.50), 0.35, 0.4)
    m_s = _mat_capa("bt_separador", (0.93, 0.94, 0.98), 0.0, 0.55, alfa=1.0, huecos=True)
    m_cu = _mat_capa("bt_pestana_neg", (0.85, 0.45, 0.25), 1.0, 0.3)
    m_al = _mat_capa("bt_pestana_pos", (0.82, 0.84, 0.9), 1.0, 0.3)
    m_bolsa = _mat_capa("bt_bolsa", (0.74, 0.77, 0.82), 0.9, 0.28, fuerza=1.0)

    capas, objs_calor, objs_hollin = [], [], []
    for i in range(NCAPAS):
        t = _tipo(i)
        h = _empty(f"ce_bisagra_{i:02d}", col, (0, HY, _z_capa(i)), R)
        h.rotation_mode = "XYZ"
        d = {"S": (0.94, 1.34), "A": (0.88, 1.26), "C": (0.84, 1.22)}[t]
        lista = [((0, -d[1] / 2, 0), (d[0], d[1], ESP[t]), 0)]
        mats = [{"A": m_a, "S": m_s, "C": m_c}[t]]
        if t in "AC":
            lista.append(((-0.3 if t == "A" else 0.3, 0.08, 0), (0.1, 0.16, ESP[t]), 1))
            mats.append(m_cu if t == "A" else m_al)
        o = _cajas(f"ce_{'anodo' if t == 'A' else 'separador' if t == 'S' else 'catodo'}_{i:02d}", col, mats, lista, h)
        _props(o, calor=0, hollin=0, derrite=0)
        capas.append({"i": i, "t": t, "h": h, "o": o})
        objs_calor.append(o)
    seps = [c for c in capas if c["t"] == "S"]
    # bolsa: base, respaldo, tapa (con la forma 'hinchado'), y tres solapas que caen hacia afuera
    base = _cajas("ce_bolsa_base", col, [m_bolsa], [((0, 0, 0.0175), (1.02, 1.46, 0.035), 0, 0.004)], R)
    atras = _cajas("ce_bolsa_atras", col, [m_bolsa], [((0, 0.74, 0.37), (1.02, 0.02, 0.67), 0, 0.003)], R)
    ZT = 0.035 + 0.6 + 0.03 + 0.012
    h_tapa = _empty("ce_bisagra_tapa", col, (0, 0.73, ZT), R)
    bm = bmesh.new()
    _bm_caja(bm, (0, -0.73, 0.0125), (1.02, 1.46, 0.025))
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=9, use_grid_fill=True)
    tapa = _objeto("ce_bolsa_tapa", col, bm, [m_bolsa], h_tapa)
    tapa.shape_key_add(name="Basis")
    kb = tapa.shape_key_add(name="hinchado", from_mix=False)
    kb.value = 0.0
    for i, v in enumerate(tapa.data.vertices):
        if v.co.z > 0.0125:
            u, w = v.co.x / 0.51, (v.co.y + 0.73) / 0.73
            kb.data[i].co.z += 0.30 * max(1 - u * u, 0) * max(1 - w * w, 0) ** 0.8 + 0.02 * max(1 - u * u, 0)
    for v in tapa.data.vertices:
        pass
    tapa.data.shade_smooth() if hasattr(tapa.data, "shade_smooth") else None
    h_fr = _empty("ce_bisagra_frente", col, (0, -0.74, 0.035), R)
    frente = _cajas("ce_bolsa_frente", col, [m_bolsa], [((0, 0, 0.335), (1.02, 0.02, 0.67), 0, 0.003)], h_fr)
    h_iz = _empty("ce_bisagra_izq", col, (-0.52, 0, 0.035), R)
    izq = _cajas("ce_bolsa_izq", col, [m_bolsa], [((0, 0, 0.335), (0.02, 1.46, 0.67), 0, 0.003)], h_iz)
    h_de = _empty("ce_bisagra_der", col, (0.52, 0, 0.035), R)
    der = _cajas("ce_bolsa_der", col, [m_bolsa], [((0, 0, 0.335), (0.02, 1.46, 0.67), 0, 0.003)], h_de)
    partes_bolsa = [base, atras, tapa, frente, izq, der]
    for o in partes_bolsa:
        _props(o, calor=0, hollin=0)
    objs_calor += partes_bolsa
    objs_hollin = objs_calor

    # película del ánodo (capa 8), poro en el separador central (capa 9)
    pel = _cajas("ce_pelicula", col, [_mat_pelicula()], [((0, -0.63, 0.0165), (0.86, 1.24, 0.003))], capas[8]["h"])
    _props(pel, grieta=0.0)
    pel.scale = (0.001, 0.001, 0.001)
    poro_m = _emisivo("bt_poro", (1.0, 0.55, 0.12), 12.0)
    bm = bmesh.new()
    _bm_esfera(bm, (0, 0, 0), 0.028, seg=(10, 6))
    poro = _objeto("ce_poro", ef, bm, [poro_m], capas[9]["h"], pos=(0.1, -1.1, 0.0125 + 0.012))
    poro.scale = (0.001, 0.001, 0.001)
    _sin_sombra(poro)
    luz_poro = _luz(col, "luz_poro", "POINT", ORG_CELDA + Vector((0.1, 0.0, 0.5)), 0.0, (1.0, 0.6, 0.25), corte=3.0)

    # iones
    ion_m = _emisivo("bt_ion", (0.7, 1.0, 0.35), 9.0)
    iones = []
    for i in range(CONFIG["iones"]):
        bm = bmesh.new()
        _bm_esfera(bm, (0, 0, 0), 0.024, seg=(8, 5))
        o = _objeto(f"ce_ion_{i:02d}", ef, bm, [ion_m], capas[9]["h"])
        o.scale = (0.001, 0.001, 0.001)
        _sin_sombra(o)
        iones.append({"o": o, "x": rnd.uniform(-0.36, 0.36), "y": -rnd.uniform(0.45, 1.05), "stag": i / CONFIG["iones"]})

    # pelo y muestra de separador, a la misma escala (25 y 70 micras con el mismo factor)
    _cajas("ce_mesa_muestra", col, [_mat("bt_mesa_muestra", (0.30, 0.36, 0.46), 0.0, 0.6)],
           [((0, 0, 0.01), (1.7, 1.0, 0.02), 0, 0.004)], R, pos=(1.85, -0.2, 0.0))
    muestra = _cajas("ce_muestra_separador", col, [_mat("bt_muestra", (0.95, 0.95, 0.98), 0.0, 0.5)],
                     [((0, 0, 0.03), (0.6, 0.8, 0.06), 0, 0.004)], R, pos=(1.6, -0.2, 0.02))
    muestra.scale = (0.001, 0.001, 0.001)
    bm = bmesh.new()
    _bm_cil(bm, (0, 0, 0.084), 0.084, 0.8, eje="Y", lados=20)
    pelo = _objeto("ce_pelo", col, bm, [_mat("bt_pelo", (0.30, 0.14, 0.05), 0.0, 0.3)], R, suave=True,
                   pos=(2.2, -0.2, 0.02))
    pelo.scale = (0.001, 0.001, 0.001)

    # humo, chispas, luz de calor
    humo = _humo("ce_humo", ef, R, (0, -0.1, 0.45), CONFIG["humo_planos"], 2.2, 2.2, 0.4, _mat_humo("bt_humo_celda", 0.55), rnd)
    chispa_m = _emisivo("bt_chispa", (1.0, 0.65, 0.2), 16.0)
    chispas = _chispas("ce_chispa", ef, R, CONFIG["chispas"], chispa_m, 0.016)
    _luz(col, "luz_celda_llave", "AREA", ORG_CELDA + Vector((-2.0, -3.5, 3.5)), 500, (0.85, 0.9, 1.0),
         apunta=ORG_CELDA + Vector((0, 0, 0.3)), tam=(2.5, 1), corte=9)
    _luz(col, "luz_celda_contra", "AREA", ORG_CELDA + Vector((2.5, 2.5, 3.0)), 350, (1.0, 0.8, 0.6),
         apunta=ORG_CELDA + Vector((0, 0, 0.3)), tam=(2.0, 1), corte=9)
    luz_calor = _luz(col, "luz_calor", "POINT", ORG_CELDA + Vector((0.0, -0.9, 0.9)), 0.0, calor_color(0.0), corte=5.0)

    A = {}
    A["bolsa"] = _empty("a_bolsa", col, (0, 0, 0.33), R)
    A["pila"] = _empty("a_pila", col, (0, -0.15, 0.36), R)
    A["anodo"] = _empty("a_anodo", col, (0, -1.25, 0.0), capas[8]["h"])
    A["separador"] = _empty("a_separador", col, (0, -1.25, 0.0), capas[9]["h"])
    A["catodo"] = _empty("a_catodo", col, (0, -1.25, 0.0), capas[10]["h"])
    A["poro"] = _empty("a_poro", col, (0.0, 0.0, 0.0), poro)
    A["pelo"] = _empty("a_pelo", col, (1.9, -0.2, 0.1), R)
    A["pestana_pos"] = _empty("a_pestana_pos", col, (0.3, 0.8, 0.35), R)
    A["pestana_neg"] = _empty("a_pestana_neg", col, (-0.3, 0.8, 0.3), R)

    E = {"abierta": False, "fan": 0.0, "comp": 0.0}
    ABIERTO = {"front": math.radians(78), "lado": math.radians(72), "tapa": math.radians(100)}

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
            v = (0, HY, _z_capa(c["i"], comp))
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
            salto(tapa.data.shape_keys, 'key_blocks["hinchado"].value', f0, 0.0)

    def abrir_capas(f0, f1):
        abrir(f0, f1, True)

    def cerrar_capas(f0, f1):
        abrir(f0, f1, False)

    def _iones(f0, f1, hacia_anodo):
        asegurar_abierta(f0)
        largo = 1.25 * fps
        for d in iones:
            o = d["o"]
            dy = -d["y"]
            z_c = 0.0125 + 0.65 * dy * math.sin(math.radians(14))
            z_a = -0.0125 - 0.65 * dy * math.sin(math.radians(12))
            a, b = (z_c, z_a) if hacia_anodo else (z_a, z_c)

            def valor(u, d=d, a=a, b=b):
                s = 0.0 if u <= 0 or u >= 1 else min(1.0, u / 0.12, (1 - u) / 0.12)
                return {"location": (d["x"], d["y"], a + (b - a) * u), "scale": (s, s, s)}

            ph0 = _ST.get((o.name, "fase"), -d["stag"])
            _ciclar(o, f0, f1, ph0, largo, [0.0, 0.12, 0.88, 1.0], valor,
                    final=lambda ph: {"scale": (0.001, 0.001, 0.001)})

    def iones_carga(f0, f1):
        _iones(f0, f1, True)

    def iones_uso(f0, f1):
        _iones(f0, f1, False)

    def mostrar_pelo(f0, f1):
        dur = f1 - f0
        anim(muestra, "scale", f0, f0 + max(dur * 0.3, 2), (1.0, 1.0, 1.0))
        anim(pelo, "scale", f0 + dur * 0.35, f0 + dur * 0.7, (1.0, 1.0, 1.0))

    def poro_chispa(f0, f1):
        asegurar_abierta(f0)
        salto(poro, "scale", f0, (1.0, 1.0, 1.0))
        for k, f in enumerate(range(int(f0), int(f1), 3)):
            s = 0.7 + 0.8 * (rnd.random() if k % 2 else 0.25)
            _clave(poro, "scale", f, (s, s, s))
            _clave(luz_poro.data, "energy", f, 5 * s)
        _interp(poro, "scale", f0, f1, "LINEAR")
        _interp(luz_poro.data, "energy", f0, f1, "LINEAR")
        _clave(poro, "scale", f1, (1.0, 1.0, 1.0))
        _clave(luz_poro.data, "energy", f1, 4.0)
        _ST[_llave_est(poro, "scale")] = (1.0, 1.0, 1.0)
        _ST[_llave_est(luz_poro.data, "energy")] = 4.0

    def pelicula_anodo_rompe(f0, f1):
        asegurar_abierta(f0)
        salto(pel, "scale", f0, (1.0, 1.0, 1.0))
        anim(pel, "@grieta", f0, f1, 1.0, "LINEAR")

    NIVEL = {"90": 0.30, "110": 0.45, "130": 0.65, "200": 1.0}
    ENERGIA = {0.0: 0.0, 0.30: 2.0, 0.45: 4.0, 0.65: 8.0, 1.0: 16.0}

    def _calor(f0, f1, nivel):
        for o in objs_calor:
            anim(o, "@calor", f0, f1, nivel)
        anim(luz_calor.data, "energy", f0, f1, ENERGIA.get(nivel, 100.0 * nivel))
        anim(luz_calor.data, "color", f0, f1, calor_color(nivel))

    def hinchar(f0, f1):
        if E["abierta"]:
            abrir(f0, f0 + 1, False, instant=True)
        anim(tapa.data.shape_keys, 'key_blocks["hinchado"].value', f0, f1, 1.0)

    def separador_derrite(f0, f1):
        asegurar_abierta(f0)
        for c in seps:
            anim(c["o"], "@derrite", f0, f1, 1.0, "LINEAR")
        _compresion(f0, f1, 1.0)
        _fan(f0, f1, 0.12)

    def fuga(f0, f1):
        asegurar_abierta(f0)
        dur = f1 - f0
        _calor(f0, f0 + dur * 0.3, 1.0)
        _calor(f0 + dur * 0.55, f1, 0.36)      # al final quedan brasas rojas bajo el hollín
        for o in objs_hollin:
            anim(o, "@hollin", f0, f1, 0.9)
        _animar_humo(humo, (0, -0.1, 0.45), 2.2, f0, f1, fps, a_max=0.95)
        _animar_chispas(chispas, (0.0, -0.2, 0.5), f0, f1, fps, rnd)
        anim(luz_calor.data, "energy", f0 + 2, f0 + 3, 60.0)
        anim(luz_calor.data, "energy", f0 + 3, f0 + 10, 16.0)
        anim(tapa.data.shape_keys, 'key_blocks["hinchado"].value', f0, f1, 0.0)

    acc = {"abrir_capas": abrir_capas, "cerrar_capas": cerrar_capas, "iones_carga": iones_carga,
           "iones_uso": iones_uso, "mostrar_pelo": mostrar_pelo, "poro_chispa": poro_chispa,
           "pelicula_anodo_rompe": pelicula_anodo_rompe, "hinchar": hinchar,
           "separador_derrite": separador_derrite, "fuga": fuga}
    for n, v in NIVEL.items():
        acc[f"calor_{n}"] = (lambda f0, f1, v=v: _calor(f0, f1, v))
    resaltar = [c["o"] for c in capas]
    return {"anclas": A, "acciones": acc, "resaltar": resaltar}


# ======================================================================================
#  CABINA DE AVIÓN
# ======================================================================================
def _cabina(col, ef, fps):
    R = _empty("cabina", col, ORG_CABINA)
    rnd = random.Random(21)
    HW, LARGO, TECHO = 1.7, 6.0, 2.15
    crema = _mat("bt_cab_pared", (0.82, 0.80, 0.76), 0.0, 0.8, culling=True)
    techo_m = _mat("bt_cab_techo", (0.9, 0.9, 0.92), 0.0, 0.8, culling=True)
    moqueta = _mat("bt_cab_suelo", (0.14, 0.16, 0.24), 0.0, 0.95, culling=True)
    pasillo_m = _mat("bt_cab_pasillo", (0.24, 0.27, 0.36), 0.0, 0.95, culling=True)

    bm = bmesh.new()
    for xa, xb, mi in ((-HW, -0.27, 0), (0.27, HW, 0), (-0.27, 0.27, 1)):
        _bm_quad(bm, [(xa, 0, 0.02), (xb, 0, 0.02), (xb, LARGO, 0.02), (xa, LARGO, 0.02)], (0, 0, 1), mi)
    suelo = _objeto("cb_suelo", col, bm, [moqueta, pasillo_m], R)
    bm = bmesh.new()
    PU0, PU1 = 4.25, 5.25            # puerta en la pared izquierda
    for s in (-1, 1):
        n = (-s, 0, 0)
        tramos = [(0, LARGO)] if s == 1 else [(0, PU0), (PU1, LARGO)]
        for ya, yb in tramos:
            _bm_quad(bm, [(s * HW, ya, 0.02), (s * HW, yb, 0.02), (s * HW, yb, 1.95), (s * HW, ya, 1.95)], n)
        if s == -1:
            _bm_quad(bm, [(-HW, PU0, 1.9), (-HW, PU1, 1.9), (-HW, PU1, 1.95), (-HW, PU0, 1.95)], n)
        _bm_quad(bm, [(s * HW, 0, 1.95), (s * HW, LARGO, 1.95), (s * 1.3, LARGO, TECHO), (s * 1.3, 0, TECHO)],
                 (-s, 0, -1))
    _bm_quad(bm, [(-1.3, 0, TECHO), (1.3, 0, TECHO), (1.3, LARGO, TECHO), (-1.3, LARGO, TECHO)], (0, 0, -1), 1)
    _bm_quad(bm, [(-HW, LARGO, 0.02), (HW, LARGO, 0.02), (HW, LARGO, TECHO), (-HW, LARGO, TECHO)], (0, -1, 0))
    paredes = _objeto("cb_paredes", col, bm, [crema, techo_m], R)
    for o in (suelo, paredes):
        _sin_sombra(o)

    # asientos (una sola malla): 4 filas de 3 + pasillo + 3
    tela = _mat("bt_cab_asiento", (0.10, 0.20, 0.42), 0.0, 0.9)
    cabeza_m = _mat("bt_cab_cabecera", (0.82, 0.84, 0.9), 0.0, 0.9)
    base_m = _mat("bt_cab_base", (0.08, 0.08, 0.1), 0.2, 0.6)
    cajas = []
    FILAS = [0.9 + 0.85 * r for r in range(4)]
    XS = (-1.4, -0.95, -0.5, 0.5, 0.95, 1.4)
    for y in FILAS:
        for x in XS:
            cajas += [((x, y, 0.19), (0.34, 0.34, 0.34), 2), ((x, y, 0.42), (0.43, 0.43, 0.1), 0, 0.02),
                      ((x, y - 0.2, 0.78), (0.43, 0.08, 0.62), 0, 0.025), ((x, y - 0.2, 1.17), (0.3, 0.07, 0.16), 1, 0.02)]
    _cajas("cb_asientos", col, [tela, cabeza_m, base_m], cajas, R)
    # compartimentos superiores, ventanillas, luz de techo
    blanco = _mat("bt_cab_blanco", (0.9, 0.9, 0.92), 0.0, 0.6)
    bins = []
    for y in [0.9 + 0.85 * r for r in range(4)] + [4.75, 5.6]:
        for s in (-1, 1):
            if s == -1 and y > 4.2:
                continue
            bins.append(((s * 1.32, y, 1.86), (0.76, 0.8, 0.4), 0, 0.03))
    _cajas("cb_compartimentos", col, [blanco], bins, R)
    ventana_m = _emisivo("bt_cab_ventana", (0.30, 0.42, 0.68), 1.3)
    marco_m = _mat("bt_cab_marco", (0.68, 0.68, 0.7), 0.0, 0.5)
    vent, marcos = [], []
    for y in FILAS + [4.6]:
        for s in (-1, 1):
            if s == -1 and y > 4.2:
                continue
            vent.append(((s * (HW - 0.012), y - 0.1, 1.08), (0.012, 0.30, 0.40), 0))
            marcos.append(((s * (HW - 0.016), y - 0.1, 1.08), (0.01, 0.37, 0.47), 0))
    _cajas("cb_ventanillas", col, [ventana_m], vent, R)
    _sin_sombra(_cajas("cb_marcos", col, [marco_m], marcos, R))
    luz_m = _emisivo("bt_cab_luz", (1.0, 0.95, 0.85), 5.0)
    _sin_sombra(_cajas("cb_tira_techo", col, [luz_m], [((0, 3.0, TECHO - 0.012), (0.5, 5.6, 0.012), 0)], R))
    _luz(col, "luz_cabina", "AREA", ORG_CABINA + Vector((0, 3.0, 2.05)), 520, (1.0, 0.94, 0.84), apunta=ORG_CABINA + Vector((0, 3.0, 0.4)),
         tam=(1.0, 5.0), corte=9, forma=True)
    _luz(col, "luz_cabina_pasillo", "POINT", ORG_CABINA + Vector((0, 1.6, 1.6)), 90, (1.0, 0.96, 0.9), corte=7)

    # puerta principal abierta a la manga del aeropuerto
    marco_p = [((-HW, PU0 - 0.04, 0.98), (0.1, 0.08, 1.92), 0), ((-HW, PU1 + 0.04, 0.98), (0.1, 0.08, 1.92), 0),
               ((-HW, (PU0 + PU1) / 2, 1.93), (0.1, 1.16, 0.08), 0), ((-HW - 0.02, (PU0 + PU1) / 2, 0.03), (0.2, 1.0, 0.04), 0)]
    _cajas("cb_marco_puerta", col, [marco_m], marco_p, R)
    _cajas("cb_hoja_puerta", col, [_mat("bt_cab_hoja", (0.74, 0.74, 0.78), 0.2, 0.5)],
           [((-HW - 0.52, PU1 + 0.08, 0.98), (1.0, 0.05, 1.86), 0, 0.01)], R)
    bm = bmesh.new()
    BX = -4.9
    for z0, z1, mi in ((0.02, 2.2, 0),):
        _bm_quad(bm, [(-HW, PU0 - 0.1, 0.02), (BX, PU0 - 0.1, 0.02), (BX, PU1 + 0.1, 0.02), (-HW, PU1 + 0.1, 0.02)], (0, 0, 1))
        _bm_quad(bm, [(-HW, PU0 - 0.1, 2.2), (BX, PU0 - 0.1, 2.2), (BX, PU1 + 0.1, 2.2), (-HW, PU1 + 0.1, 2.2)], (0, 0, -1))
        _bm_quad(bm, [(-HW, PU0 - 0.1, 0.02), (BX, PU0 - 0.1, 0.02), (BX, PU0 - 0.1, 2.2), (-HW, PU0 - 0.1, 2.2)], (0, 1, 0))
        _bm_quad(bm, [(-HW, PU1 + 0.1, 0.02), (BX, PU1 + 0.1, 0.02), (BX, PU1 + 0.1, 2.2), (-HW, PU1 + 0.1, 2.2)], (0, -1, 0))
    manga = _objeto("cb_manga", col, bm, [_mat("bt_cab_manga", (0.62, 0.65, 0.7), 0.0, 0.8, culling=True)], R)
    _sin_sombra(manga)
    term_m = _emisivo("bt_cab_terminal", (1.0, 0.92, 0.78), 3.2)
    _sin_sombra(_cajas("cb_terminal", col, [term_m], [((BX - 0.02, (PU0 + PU1) / 2, 1.1), (0.04, 1.2, 2.1), 0)], R))
    _sin_sombra(_cajas("cb_manga_luz", col, [luz_m], [((-3.3, (PU0 + PU1) / 2, 2.19), (2.6, 0.3, 0.012), 0)], R))
    _luz(col, "luz_manga", "POINT", ORG_CABINA + Vector((-3.2, (PU0 + PU1) / 2, 1.8)), 140, (1.0, 0.93, 0.8), corte=5)

    # teléfono sobre el asiento de pasillo de la fila 4 (el que echa humo)
    ya, xa = FILAS[3], -0.5
    tel_m = _mat_capa("bt_cab_tel", (0.03, 0.03, 0.04), 0.6, 0.3, fuerza=3.2)
    tel = _cajas("cb_telefono", col, [tel_m], [((0, 0, 0), (0.15, 0.075, 0.009), 0, 0.006)], R,
                 pos=(xa, ya + 0.02, 0.47 + 0.0045))
    tel.rotation_euler = (math.radians(4), 0, math.radians(35))
    _props(tel, calor=0, hollin=0)
    humo = _humo("cb_humo", ef, R, (xa, ya + 0.02, 0.52), CONFIG["humo_planos"], 0.55, 1.5, 0.18, _mat_humo("bt_humo_cabina", 0.6), rnd)
    luz_tel = _luz(col, "luz_telefono_cabina", "POINT", ORG_CABINA + Vector((xa, ya + 0.02, 0.62)), 0.0, (1.0, 0.45, 0.12), corte=2.5)

    A = {}
    A["cabina"] = _empty("a_cabina", col, (0, 3.0, 1.1), R)
    A["asiento_humo"] = _empty("a_asiento_humo", col, (xa, ya, 0.62), R)
    A["puerta_cabina"] = _empty("a_puerta_cabina", col, (-HW, (PU0 + PU1) / 2, 1.0), R)
    A["pasillo"] = _empty("a_pasillo", col, (0, 2.2, 1.0), R)

    def humo_cabina(f0, f1):
        dur = f1 - f0
        anim(tel, "@calor", f0, f0 + dur * 0.5, 0.55)
        anim(luz_tel.data, "energy", f0, f0 + dur * 0.5, 6.0)
        for k, f in enumerate(range(int(f0 + dur * 0.5), int(f1), 3)):
            _clave(luz_tel.data, "energy", f, 3 + 4 * rnd.random())
        _interp(luz_tel.data, "energy", f0 + dur * 0.5, f1, "LINEAR")
        _ST[_llave_est(luz_tel.data, "energy")] = luz_tel.data.energy
        anim(tel, "@hollin", f0, f1, 0.7)
        _animar_humo(humo, (xa, ya + 0.02, 0.52), 1.5, f0, f1, fps, a_max=0.9, ciclo_s=1.6, s0=0.3)

    return {"anclas": A, "acciones": {"humo_cabina": humo_cabina}, "resaltar": []}


# ======================================================================================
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
    zonas = [_cuarto(col, ef, fps), _celda(col, ef, fps), _cabina(col, ef, fps)]
    anclas, acciones, resaltar = {}, {}, []
    for z in zonas:
        anclas.update(z["anclas"])
        acciones.update(z["acciones"])
        resaltar += z["resaltar"]
    return {"anclas": anclas, "acciones": acciones, "resaltar": resaltar}

