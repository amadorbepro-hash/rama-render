"""Turbofán de avión comercial de alto bypass (genérico, tipo GE9X, sin marcas), visto en corte.

Eje del motor a lo largo de X (entrada en x = -2.7, escape en x = +3.0), centro a 2.15 m del piso;
la cámara de las fichas mira desde -Y, así que el aire va de izquierda a derecha.
El corte abre las carcasas por el lado de la cámara (-Y). Parámetros de giro en CONFIG.
Lista de partes, anclas y acciones: videos/02_motor_reaccion/maquina_notas.md
"""
import bisect
import math
import random

import bmesh
import bpy

CONFIG = {
    "rps_ventilador": 0.4,      # vueltas por segundo del ventilador (y del compresor de baja y turbina de baja)
    "relacion_nucleo": 4.4,     # el núcleo gira 4.4 veces más rápido que el ventilador
    "aspas_ventilador": 18,
    "cunas": 24,                # carcasas partidas en cuñas de 15 grados; el corte esconde las del lado de la cámara
    "flechas_bypass": 40,       # 10 de aire por fuera por cada 1 por dentro
    "flechas_nucleo": 4,
}
ZC = 2.15  # altura del eje

# ---- geometría del recorrido (x, radio) -------------------------------------------------------
R_NUC = [(-3.5, .80), (-1.3, .80), (-0.6, .74), (-0.45, .64), (0.55, .48), (0.65, .64), (1.45, .62),
         (1.5, .66), (2.1, .78), (2.3, .70), (2.5, .58), (4.4, .30)]      # techo del flujo del núcleo
H_NUC = [(-3.5, .30), (-1.3, .30), (-0.6, .36), (-0.45, .40), (0.55, .42), (0.65, .38), (1.45, .38),
         (1.5, .36), (2.1, .34), (2.5, .24), (3.0, 0.0), (4.4, 0.0)]       # piso del flujo del núcleo
L_BYP = [(-3.5, 1.73), (-2.7, 1.73), (-2.0, 1.70), (-1.0, 1.64), (0.5, 1.55), (1.5, 1.47), (2.3, 1.42),
         (4.4, .95)]                                                      # pared exterior del bypass
PIEL = [(-2.7, 1.76), (-2.62, 1.84), (-2.4, 1.93), (-1.9, 1.99), (-1.0, 1.96), (0, 1.80), (1.0, 1.62),
        (1.8, 1.50), (2.3, 1.44)]                                         # piel exterior de la góndola


def _tab(t, x):
    xs = [p[0] for p in t]
    i = min(max(bisect.bisect_right(xs, x) - 1, 0), len(t) - 2)
    (x0, y0), (x1, y1) = t[i], t[i + 1]
    u = min(max((x - x0) / (x1 - x0), 0), 1)
    return y0 + (y1 - y0) * u


def _muestras(t, x0, x1, paso=0.15):
    xs = sorted({x0, x1, *[p[0] for p in t if x0 < p[0] < x1], *[x0 + paso * k for k in range(1, int((x1 - x0) / paso))]})
    return [(x, _tab(t, x)) for x in xs]


def _techo(x):  # radio de la carcasa del núcleo
    return _tab(R_NUC, x) + 0.06 if x >= -1.35 else 0.86


# ---- materiales ------------------------------------------------------------------------------
def _mat(nombre, color, metal=0.25, rug=0.45, brillo=True):
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rug
    if brillo:  # propiedad de objeto "brillo" (0..1): resalta la zona con un resplandor cálido
        salida = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_type, attr.attribute_name = "OBJECT", "brillo"
        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Color"].default_value = (1.0, 0.62, 0.2, 1)
        mult = nt.nodes.new("ShaderNodeMath")
        mult.operation = "MULTIPLY"
        mult.inputs[1].default_value = 0.9
        nt.links.new(attr.outputs["Fac"], mult.inputs[0])
        nt.links.new(mult.outputs[0], emi.inputs["Strength"])
        suma = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(bsdf.outputs[0], suma.inputs[0])
        nt.links.new(emi.outputs[0], suma.inputs[1])
        nt.links.new(suma.outputs[0], salida.inputs["Surface"])
    return m


def _emisivo(nombre, color, fuerza, objeto=False, alfa=None, degradado=False):
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    nt.nodes.clear()
    salida = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Strength"].default_value = fuerza
    if objeto:
        info = nt.nodes.new("ShaderNodeObjectInfo")
        nt.links.new(info.outputs["Color"], emi.inputs["Color"])
    else:
        emi.inputs["Color"].default_value = (*color, 1)
    sup = emi.outputs[0]
    if alfa is not None:
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        mezcla = nt.nodes.new("ShaderNodeMixShader")
        if degradado:  # se desvanece a lo largo del eje X del objeto
            coord = nt.nodes.new("ShaderNodeTexCoord")
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            inv = nt.nodes.new("ShaderNodeMath")
            inv.operation = "MULTIPLY_ADD"
            inv.inputs[1].default_value = -alfa
            inv.inputs[2].default_value = alfa
            nt.links.new(coord.outputs["Generated"], sep.inputs[0])
            nt.links.new(sep.outputs["X"], inv.inputs[0])
            nt.links.new(inv.outputs[0], mezcla.inputs[0])
        else:
            mezcla.inputs[0].default_value = alfa
        nt.links.new(transp.outputs[0], mezcla.inputs[1])
        nt.links.new(emi.outputs[0], mezcla.inputs[2])
        sup = mezcla.outputs[0]
        for atributo, valor in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, atributo, valor)
            except (TypeError, AttributeError):
                pass
    nt.links.new(sup, salida.inputs["Surface"])
    return m


# ---- mallas ----------------------------------------------------------------------------------
def _cuna(lazo, a0, a1, pasos, mats=None, tapas=True, completo=False):
    """Barre un lazo cerrado (x, r) entre los ángulos a0 y a1 (grados; 0 = hacia la cámara, -Y)."""
    n = len(lazo)
    cols = pasos if completo else pasos + 1
    v, c, idx = [], [], []
    for k in range(cols):
        ph = math.radians(a0 + (a1 - a0) * k / pasos)
        v += [(x, -r * math.cos(ph), r * math.sin(ph)) for x, r in lazo]
    for k in range(pasos):
        k2 = (k + 1) % cols
        for i in range(n):
            j = (i + 1) % n
            c.append((k * n + i, k * n + j, k2 * n + j, k2 * n + i))
            idx.append(mats[i] if mats else 0)
    if tapas and not completo:
        c += [tuple(range(n)), tuple(range((cols - 1) * n, cols * n))[::-1]]
        idx += [0, 0]
    return v, c, idx


def _rueda(x, R, H, n, cuerda, espesor, ang, torsion, comba, r_eje, barrido=0.0, afinar=0.25):
    """Una rueda de aspas (n aspas torcidas, cada vez más delgadas hacia la punta) con su disco."""
    v, c = [], []
    est, pts = 4, 4
    lazo_len = 2 * pts
    for b in range(n):
        th = math.tau * b / n
        base = len(v)
        for j in range(est):
            t = j / (est - 1)
            r = H * 0.97 + (R - H * 0.97) * t
            a = math.radians(ang + torsion * t)
            ca, sa = math.cos(a), math.sin(a)
            ancho = cuerda * (1 - afinar * t)
            lazo = []
            for k in range(pts):
                u = -0.5 + k / (pts - 1)
                lazo.append((u, comba * (0.25 - u * u) * ancho + espesor * (0.15 + 0.85 * (1 - 4 * u * u)) / 2))
            for k in reversed(range(pts)):
                u = -0.5 + k / (pts - 1)
                lazo.append((u, comba * (0.25 - u * u) * ancho - espesor * (0.15 + 0.85 * (1 - 4 * u * u)) / 2))
            for u, nz in lazo:
                axial = x + barrido * t + ca * u * ancho - sa * nz
                tang = sa * u * ancho + ca * nz
                v.append((axial, -(r * math.cos(th) - tang * math.sin(th)), r * math.sin(th) + tang * math.cos(th)))
        for j in range(est - 1):
            for i in range(lazo_len):
                i2 = (i + 1) % lazo_len
                c.append((base + j * lazo_len + i, base + j * lazo_len + i2,
                          base + (j + 1) * lazo_len + i2, base + (j + 1) * lazo_len + i))
        c.append(tuple(range(base, base + lazo_len)))
        c.append(tuple(range(base + (est - 1) * lazo_len, base + est * lazo_len))[::-1])
    dv, dc, _ = _cuna([(x - .012, r_eje), (x - .012, H), (x + .012, H), (x + .012, r_eje)], 0, 360, 24,
                      completo=True, tapas=False)
    off = len(v)
    v += dv
    c += [tuple(i + off for i in f) for f in dc]
    return v, c


def _obj(nombre, col, geo, mats, padre=None, idx=None, suave=False, pos=(0, 0, 0)):
    v, c = geo[0], geo[1]
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(v, [], c)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if idx is not None:  # el orden de las caras se conserva
        me.polygons.foreach_set("material_index", idx)
    for m in mats:
        me.materials.append(m)
    if suave:
        me.shade_smooth()
        try:
            me.set_sharp_from_angle(angle=math.radians(35))
        except Exception:
            pass
    o = bpy.data.objects.new(nombre, me)
    col.objects.link(o)
    o.location = pos
    if padre is not None:
        o.parent = padre
    o["brillo"] = 0.0
    return o


def _lazo_rect(x0, x1, r0, r1):
    return [(x0, r0), (x0, r1), (x1, r1), (x1, r0)]


class _Lineal:
    """Las claves nuevas salen lineales (giro y flechas a velocidad constante)."""

    def __enter__(self):
        ed = bpy.context.preferences.edit
        self.antes = ed.keyframe_new_interpolation_type
        ed.keyframe_new_interpolation_type = "LINEAR"

    def __exit__(self, *a):
        bpy.context.preferences.edit.keyframe_new_interpolation_type = self.antes


def _clave_oculto(objs, f, oculto):
    for o in objs:
        o.hide_render = oculto
        o.hide_viewport = oculto
        o.keyframe_insert("hide_render", frame=f)
        o.keyframe_insert("hide_viewport", frame=f)


# ---- construcción ----------------------------------------------------------------------------
def construir(assets, col):
    sc = bpy.context.scene
    fps = sc.render.fps
    efectos = bpy.data.collections.new("turbofan_efectos")  # fuera de 'col': no se vuelven fantasma en rayos X
    sc.collection.children.link(efectos)
    rnd = random.Random(7)
    for atributo, valor in (("shadow_ray_count", 3), ("shadow_step_count", 12)):  # menos grano en sombras
        try:
            setattr(sc.eevee, atributo, valor)
        except (AttributeError, TypeError):
            pass
    for luz in bpy.data.lights:  # sombras más suaves y limpias con pocas muestras (el interior del corte es oscuro)
        for atributo, valor in (("shadow_softness_factor", 0.1), ("use_shadow_jitter", False)):
            try:
                setattr(luz, atributo, valor)
            except (AttributeError, TypeError):
                pass

    M = {
        "gondola": _mat("tf_gondola", (0.9, 0.92, 0.95), 0.1, 0.35),
        "ventilador": _mat("tf_ventilador", (0.35, 0.62, 0.97), 0.35, 0.3),
        "bypass": _mat("tf_bypass", (0.35, 0.85, 0.82), 0.1, 0.4),
        "comp_baja": _mat("tf_comp_baja", (0.72, 0.9, 0.38), 0.4, 0.3),
        "comp_alta": _mat("tf_comp_alta", (0.3, 0.8, 0.48), 0.4, 0.3),
        "camara": _mat("tf_camara", (0.98, 0.62, 0.25), 0.2, 0.4),
        "turb_alta": _mat("tf_turb_alta", (0.95, 0.42, 0.38), 0.45, 0.3),
        "turb_baja": _mat("tf_turb_baja", (0.98, 0.8, 0.3), 0.45, 0.3),
        "eje_baja": _mat("tf_eje_baja", (0.7, 0.55, 0.95), 0.6, 0.25),
        "eje_alta": _mat("tf_eje_alta", (0.97, 0.6, 0.82), 0.6, 0.25),
        "tobera": _mat("tf_tobera", (0.78, 0.74, 0.7), 0.5, 0.35),
        "tambor": _mat("tf_tambor", (0.42, 0.45, 0.5), 0.3, 0.5),
    }
    zonas = {k: [] for k in ("gondola", "ventilador", "bypass", "compresor_baja", "compresor_alta", "camara",
                             "turbina_alta", "turbina_baja", "ejes", "tobera", "tambor")}
    cunas = [[] for _ in range(CONFIG["cunas"])]
    nc = CONFIG["cunas"]
    paso = 360 / nc

    raiz = bpy.data.objects.new("turbofan", None)
    col.objects.link(raiz)
    raiz.location = (0, 0, ZC)
    rotor_baja = bpy.data.objects.new("rotor_baja", None)   # ventilador + compresor de baja + turbina de baja
    rotor_alta = bpy.data.objects.new("rotor_alta", None)   # compresor de alta + turbina de alta ("núcleo")
    for r in (rotor_baja, rotor_alta):
        col.objects.link(r)
        r.location = (0, 0, ZC)
        r.rotation_mode = "XYZ"

    def reg(nombre, zona, geo, mats, padre=None, idx=None, cuna=None, suave=False):
        o = _obj(nombre, col, geo, mats, padre=padre if padre is not None else raiz, idx=idx, suave=suave)
        o.parent = padre if padre is not None else raiz
        zonas[zona].append(o)
        if cuna is not None:
            cunas[cuna].append(o)
        return o

    def en_cunas(nombre, zona, lazo, mats, mat_idx=None):
        for i in range(nc):
            v, c, idx = _cuna(lazo, i * paso, (i + 1) * paso, 2, mat_idx)
            reg(f"{nombre}_{i:02d}", zona, (v, c), mats, idx=idx, cuna=i, suave=True)

    # 1. góndola: piel blanca por fuera, forro turquesa por dentro (pared exterior del bypass)
    piel = PIEL
    forro = _muestras(L_BYP, -2.7, 2.3)
    lazo = piel + [(x, r) for x, r in reversed(forro)]
    mats_borde = [0] * (len(piel) - 1) + [0] + [1] * (len(forro) - 1) + [0]
    en_cunas("gondola", "gondola", lazo, [M["gondola"], M["bypass"]], mats_borde)
    # 2. carcasa del núcleo (pared interior del bypass), con el tramo final como tobera del núcleo
    ext = _muestras([(x, _techo(x)) for x, _ in R_NUC if x >= -1.35] + [(2.5, _techo(2.5))], -1.35, 2.1, 0.2)
    inte = [(x, r - 0.04) for x, r in ext]
    en_cunas("carcasa_nucleo", "bypass", ext + inte[::-1], [M["bypass"]])
    ext2 = _muestras([(x, _techo(x)) for x in (2.1, 2.3, 2.5)], 2.1, 2.5, 0.2)
    en_cunas("tobera_nucleo", "tobera", ext2 + [(x, r - 0.04) for x, r in ext2][::-1], [M["tobera"]])
    # tambor interior (estático): se abre con el corte y deja ver los ejes
    tam = _muestras([(x, y) for x, y in H_NUC if -1.3 <= x <= 2.1], -1.3, 2.1, 0.2)
    en_cunas("tambor", "tambor", tam + [(x, r - 0.04) for x, r in tam][::-1], [M["tambor"]])
    # 4. cámara de combustión anular (tres paredes)
    en_cunas("camara_ext", "camara", _lazo_rect(0.62, 1.08, 0.585, 0.61), [M["camara"]])
    en_cunas("camara_int", "camara", _lazo_rect(0.62, 1.08, 0.40, 0.425), [M["camara"]])
    en_cunas("camara_domo", "camara", _lazo_rect(0.60, 0.64, 0.40, 0.61), [M["camara"]])
    # cono de escape (completo, no se corta)
    cono = [(2.1, 0.0), (2.1, 0.34), (2.5, 0.24), (3.0, 0.0)]
    reg("tobera_cono", "tobera", _cuna(cono, 0, 360, 28, completo=True, tapas=False)[:2], [M["tobera"]], suave=True)

    # 1. ventilador: cubo con nariz y aspas anchas y curvas
    cubo = [(-2.75, 0.0), (-2.5, .27), (-2.2, .5), (-1.9, .5), (-1.35, .30), (-1.35, 0.0)]
    reg("ventilador_cubo", "ventilador", _cuna(cubo, 0, 360, 32, completo=True, tapas=False)[:2],
        [M["ventilador"]], padre=rotor_baja, suave=True)
    reg("ventilador_aspas", "ventilador",
        _rueda(-2.12, 1.66, .5, CONFIG["aspas_ventilador"], .6, .055, 58, -24, .35, .45, barrido=0.12, afinar=0.0),
        [M["ventilador"]], padre=rotor_baja)

    # 3. compresores
    ruedas_baja, ruedas_alta = [], []
    for i in range(4):
        x = -1.15 + .18 * i
        ruedas_baja.append(reg(f"compresor_baja_{i + 1}", "compresor_baja",
                               _rueda(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 38, .1, .012, 35, -8, .15, .09),
                               [M["comp_baja"]], padre=rotor_baja))
    for i in range(8):
        x = -0.40 + .13 * i
        ruedas_alta.append(reg(f"compresor_alta_{i + 1}", "compresor_alta",
                               _rueda(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 44 + 3 * i, .075 - .004 * i, .01,
                                      35, -8, .12, .17),
                               [M["comp_alta"]], padre=rotor_alta))
    # 5. turbinas
    for i in range(2):
        x = 1.15 + .17 * i
        reg(f"turbina_alta_{i + 1}", "turbina_alta",
            _rueda(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 46, .085, .02, -38, 10, .2, .17), [M["turb_alta"]],
            padre=rotor_alta)
    for i in range(4):
        x = 1.58 + .14 * i
        reg(f"turbina_baja_{i + 1}", "turbina_baja",
            _rueda(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 58, .095, .02, -38, 10, .2, .09), [M["turb_baja"]],
            padre=rotor_baja)
    # ejes concéntricos: el de baja por dentro (hasta el ventilador), el de alta como tubo que lo envuelve
    reg("eje_baja", "ejes", _cuna([(-1.4, 0), (-1.4, .09), (2.15, .09), (2.15, 0)], 0, 360, 10, completo=True,
                                  tapas=False)[:2], [M["eje_baja"]], padre=rotor_baja)
    tubo = [(-0.5, .12), (-0.5, .17), (1.4, .17), (1.4, .12)]
    reg("eje_alta", "ejes", _cuna(tubo, 0, 360, 10, completo=True, tapas=False)[:2], [M["eje_alta"]],
        padre=rotor_alta)

    # ---- llamas (emisivas, en la colección de efectos) ----
    cono_m = bpy.data.meshes.new("llama")
    v = [(0, 0, 0)] + [(0, math.cos(math.tau * k / 8), math.sin(math.tau * k / 8)) for k in range(8)] + [(1, 0, 0)]
    cc = [(0, 1 + k, 1 + (k + 1) % 8) for k in range(8)] + [(9, 1 + (k + 1) % 8, 1 + k) for k in range(8)]
    cono_m.from_pydata(v, [], cc)
    cono_m.shade_smooth()
    m_naranja = _emisivo("tf_llama_naranja", (1.0, 0.28, 0.02), 1.6, alfa=0.7)
    m_azul = _emisivo("tf_llama_azul", (0.1, 0.35, 1.0), 2.5)
    llamas = []
    NL = 18
    for i in range(NL):
        ph = math.tau * i / NL + 0.1
        for k, (long, rad, mat) in enumerate(((0.36, .042, m_naranja), (0.2, .022, m_azul))):
            me = cono_m.copy()
            me.materials.append(mat)
            o = bpy.data.objects.new(f"llama_{i:02d}_{'ab'[k]}", me)
            efectos.objects.link(o)
            o.parent = raiz
            o.location = (0.66, -0.51 * math.cos(ph), 0.51 * math.sin(ph))
            o.scale = (long, rad, rad)
            llamas.append(o)
    from planos import _curvas
    for o in llamas:  # parpadeo: ruido sobre la escala (sin claves por cuadro)
        o.keyframe_insert("scale", frame=1)
        for fc in _curvas(o.animation_data.action):
            if fc.data_path == "scale":
                n = fc.modifiers.new("NOISE")
                n.scale, n.phase = 2.5, rnd.random() * 50
                n.strength = 0.2 * o.scale[fc.array_index]

    # ---- chorros de escape (translúcidos; se muestran con la acción "chorro") ----
    chorros = []
    caliente = [(2.5, 0.0), (2.5, .42), (4.4, .26), (4.4, 0.0)]
    frio = [(2.3, 1.38), (4.4, .9)]
    for nombre, lazo_c, mat, ancho in (
            ("chorro_caliente", caliente, _emisivo("tf_chorro_c", (1.0, 0.3, 0.03), 2.2, alfa=0.9, degradado=True), 28),
            ("chorro_frio", [(2.3, .4)] + frio + [(4.4, .26)], _emisivo("tf_chorro_f", (0.35, 0.7, 1.0), 1.6, alfa=0.45,
                                                                       degradado=True), 28)):
        v, c, _ = _cuna(lazo_c, 0, 360, ancho, completo=True, tapas=False)
        me = bpy.data.meshes.new(nombre)
        me.from_pydata(v, [], c)
        me.materials.append(mat)
        o = bpy.data.objects.new(nombre, me)
        efectos.objects.link(o)
        o.location = (0, 0, ZC)
        chorros.append(o)

    # ---- flechas de aire ----
    flecha = bpy.data.meshes.new("flecha")
    nf = 6
    fv = [(0.0, 0, 0)] + [(-0.14, .045 * math.cos(math.tau * k / nf), .045 * math.sin(math.tau * k / nf))
                          for k in range(nf)] + [(-0.14, 0, 0)]
    fc_ = [(0, 1 + k, 1 + (k + 1) % nf) for k in range(nf)] + [(nf + 1, 1 + (k + 1) % nf, 1 + k) for k in range(nf)]
    flecha.from_pydata(fv, [], fc_)
    m_aire = _emisivo("tf_aire", (1, 1, 1), 2.2, objeto=True)
    flecha.materials.append(m_aire)
    AZUL, NARANJA = (0.25, 0.6, 1.0, 1), (1.0, 0.42, 0.06, 1)

    def hacer_flechas(prefijo, nb, nn):
        lista = []
        for k in range(nb + nn):
            o = bpy.data.objects.new(f"{prefijo}_{k:02d}", flecha)
            efectos.objects.link(o)
            o.parent = raiz
            o["nucleo"] = k >= nb
            o["f"] = rnd.uniform(0.18, 0.85)
            o["fase"] = rnd.random()
            o["ang"] = rnd.uniform(-75, 75) if k < nb else [-55, -18, 18, 55, 0, 36][(k - nb) % 6]
            lista.append(o)
        return lista

    flujo = hacer_flechas("flujo", CONFIG["flechas_bypass"], CONFIG["flechas_nucleo"])
    bocanada = hacer_flechas("bocanada", 20, 2)  # 10 por fuera por 1 por dentro

    def pos_flecha(o, x):
        f, ph = o["f"], math.radians(o["ang"])
        if o["nucleo"]:
            r = _tab(H_NUC, x) + f * (_tab(R_NUC, x) - _tab(H_NUC, x))
        else:
            c = _techo(x) if x >= -1.35 else 0.86
            if x > 2.5:
                c = _tab(R_NUC, x) + 0.06
            r = c + f * (_tab(L_BYP, x) - c)
        return (x, -r * math.cos(ph), r * math.sin(ph))

    def vel(o, x):
        if not o["nucleo"]:
            return 3.2 if x < 2.3 else 4.2
        return 3.0 if x < -1.3 else 2.0 if x < 0.6 else 2.4 if x < 1.1 else 4.6

    def color_nucleo(x):
        u = min(max((x - 0.6) / 0.6, 0), 1)
        return tuple(a + (b - a) * u for a, b in zip(AZUL, NARANJA))

    X0, X1 = -3.4, 4.3
    todas = flujo + bocanada
    _clave_oculto(todas + chorros, 1, True)
    for o in todas:
        o.rotation_euler = (0, 0, 0)

    def animar_flechas(lista, f0, f1, una_vez):
        with _Lineal():
            for o in lista:
                x = X0 - rnd.uniform(0, 0.5) if una_vez else X0 + (X1 - X0) * o["fase"]
                escala = (1.8 if o["nucleo"] else 1.0) * (1.4 if una_vez else 1.0)
                for f in range(f0, f1 + 1):
                    visible = X0 <= x <= X1
                    o.location = pos_flecha(o, min(max(x, X0), X1))
                    o.scale = (escala,) * 3 if visible else (0, 0, 0)
                    o.keyframe_insert("location", frame=f)
                    o.keyframe_insert("scale", frame=f)
                    o.color = (color_nucleo(x) if o["nucleo"] else AZUL)
                    if o["nucleo"]:
                        o.keyframe_insert("color", frame=f)
                    elif f == f0:
                        o.keyframe_insert("color", frame=f)
                    x += vel(o, x) / fps
                    if x > X1 and not una_vez:
                        x = X0
        _clave_oculto(lista, f0, False)
        _clave_oculto(lista, f1 + 1, True)

    # ---- aspa de turbina hueca, sola, para verla de cerca ----
    aspa_objs, aspa_raiz = _aspa_hueca(col, efectos_pos=(0.6, -3.0, 0.75))
    for o in aspa_objs:
        o.hide_render = True
    _clave_oculto(aspa_objs, 1, True)

    for grupo in cunas:  # al principio todo cerrado
        _clave_oculto(grupo, 1, False)

    # ---- estado e interfaces ----
    estado = {"baja": 0.0, "alta": 0.0}

    def girar(f0, f1, factor=1.0):
        rps = CONFIG["rps_ventilador"] * factor
        for clave, rotor, k in (("baja", rotor_baja, 1.0), ("alta", rotor_alta, CONFIG["relacion_nucleo"])):
            with _Lineal():
                rotor.rotation_euler = (estado[clave], 0, 0)
                rotor.keyframe_insert("rotation_euler", index=0, frame=f0)
                estado[clave] += math.tau * rps * k * (f1 - f0) / fps
                rotor.rotation_euler = (estado[clave], 0, 0)
                rotor.keyframe_insert("rotation_euler", index=0, frame=f1)

    def corte(f0, f1, n0, n1):
        """nivel 0 = cerrado, 1 = mitad abierta (el lado que mira a la cámara)."""
        for i, grupo in enumerate(cunas):
            centro = (i + 0.5) * paso
            d = min(centro, 360 - centro)          # distancia angular a la cámara, 0..180
            oculto0, oculto1 = n0 * 90 > d, n1 * 90 > d
            _clave_oculto(grupo, f0, oculto0)
            if oculto0 != oculto1:
                fc = f0 + int(round((d / 90 - n0) / (n1 - n0) * (f1 - f0)))
                _clave_oculto(grupo, min(max(fc, f0 + 1), f1), oculto1)

    def mostrar(objs, f0, f1):
        _clave_oculto(objs, f0, False)
        _clave_oculto(objs, f1 + 1, True)

    def resaltar(zona):
        def hacer(f0, f1):
            for o in zonas[zona]:
                for f, v in ((f0, 0.0), (min(f0 + 8, f1), 1.0), (max(f1 - 8, f0 + 8), 1.0), (f1 + 1, 0.0)):
                    o["brillo"] = v
                    o.keyframe_insert('["brillo"]', frame=f)
        return hacer

    def girar_aspa(f0, f1):
        mostrar(aspa_objs, f0, f1)
        with _Lineal():
            aspa_raiz.rotation_euler = (0, 0, math.radians(-75))
            aspa_raiz.keyframe_insert("rotation_euler", index=2, frame=f0)
            aspa_raiz.rotation_euler = (0, 0, math.radians(25))
            aspa_raiz.keyframe_insert("rotation_euler", index=2, frame=f1)

    acciones = {
        "girar": girar,
        "girar_lento": lambda f0, f1: girar(f0, f1, 0.3),
        "corte_0": lambda f0, f1: corte(f0, f1, 0, 0),
        "corte_50": lambda f0, f1: corte(f0, f1, 0.5, 0.5),
        "corte_100": lambda f0, f1: corte(f0, f1, 1, 1),
        "abrir_corte": lambda f0, f1: corte(f0, f1, 0, 1),
        "cerrar_corte": lambda f0, f1: corte(f0, f1, 1, 0),
        "flujo": lambda f0, f1: animar_flechas(flujo, f0, f1, False),
        "bocanada": lambda f0, f1: animar_flechas(bocanada, f0, f1, True),
        "chorro": lambda f0, f1: mostrar(chorros, f0, f1),
        "mostrar_aspa": lambda f0, f1: mostrar(aspa_objs, f0, f1),
        "girar_aspa": girar_aspa,
    }
    for z in zonas:
        acciones["resaltar_" + z] = resaltar(z)

    def p(x, dz=0.0):
        return (x, 0.0, ZC + dz)

    anclas = {
        "motor": p(0.15), "entrada": p(-2.75), "ventilador": p(-2.12), "gondola": p(-1.0, 1.9),
        "bypass": p(0.4, 1.2), "compresor_baja": p(-0.85), "compresor_alta": p(0.05),
        "camara": p(0.85), "turbina_alta": p(1.25), "turbina_baja": p(1.8), "ejes": p(0.3),
        "tobera": p(2.6), "chorro": p(3.4), "aspa": (0.6, -3.0, 1.2), "aspa_agujeros": (0.6, -3.0, 1.45),
    }
    resaltables = (zonas["ventilador"] + zonas["compresor_baja"] + zonas["compresor_alta"] + zonas["turbina_alta"]
                   + zonas["turbina_baja"] + zonas["ejes"] + zonas["camara"])
    return {"anclas": anclas, "acciones": acciones, "resaltar": resaltables,
            "zonas": zonas, "rotores": (rotor_baja, rotor_alta)}


def _aspa_hueca(col, efectos_pos):
    """Aspa de turbina grande, cortada a lo largo: se ve el interior con tres canales de aire de
    enfriamiento (cian) y la hilera de agujeritos de la película de aire en el borde de ataque."""
    raiz = bpy.data.objects.new("aspa_hueca", None)
    col.objects.link(raiz)
    raiz.location = efectos_pos
    raiz.rotation_mode = "XYZ"
    cuerpo_m = _mat("tf_aspa_cuerpo", (0.9, 0.62, 0.42), 0.55, 0.3, brillo=False)
    corte_m = _mat("tf_aspa_corte", (0.5, 0.56, 0.68), 0.0, 0.6, brillo=False)
    canal_m = _emisivo("tf_aspa_canal", (0.2, 0.9, 1.0), 3.5)
    hoyo_m = _mat("tf_aspa_hoyo", (0.01, 0.01, 0.02), 0.0, 0.8, brillo=False)
    ALTO, CUERDA, GRUESO, NS, NU = 0.9, 0.42, 0.15, 7, 9

    def sec(t):  # parámetros de la estación t (0 raíz, 1 punta): ancho, giro, desplazamiento
        return CUERDA * (1 - 0.3 * t), math.radians(32 * t), 0.08 * t

    def punto(t, u, y):
        ch, giro, dx = sec(t)
        X, Y = u * ch, y
        return (X * math.cos(giro) - Y * math.sin(giro) + dx, X * math.sin(giro) + Y * math.cos(giro), ALTO * t)

    def espesor(u):
        return GRUESO * (max(0.0, 1 - (2 * u) ** 2) ** 0.6) + 0.006

    sup = [(-0.5 + k / (NU - 1)) for k in range(NU)]
    lazo = [("t", u) for u in sup] + [("b", u) for u in reversed(sup)]
    n = len(lazo)
    v, c, idx = [], [], []
    for j in range(NS):
        t = j / (NS - 1)
        for tipo, u in lazo:
            v.append(punto(t, u, espesor(u) if tipo == "t" else 0.0))
    for j in range(NS - 1):
        for i in range(n):
            i2 = (i + 1) % n
            c.append((j * n + i, j * n + i2, (j + 1) * n + i2, (j + 1) * n + i))
            idx.append(1 if lazo[i][0] == "b" and lazo[i2][0] == "b" else 0)
    c += [tuple(range(n)), tuple(range((NS - 1) * n, NS * n))[::-1]]
    idx += [0, 0]
    objs = [_obj("aspa_hueca_cuerpo", col, (v, c), [cuerpo_m, corte_m], padre=raiz, idx=idx, pos=(0, 0, 0))]
    objs[0].location = (0, 0, 0)
    # canales internos: tres tubos sobre el plano de corte
    tv, tc = [], []
    for k, u in enumerate((-0.28, 0.0, 0.27)):
        base = len(tv)
        for j in range(NS):
            t = j / (NS - 1)
            cx, cy, cz = punto(t, u, 0.0)
            for q in range(8):
                a = math.tau * q / 8
                tv.append((cx + 0.016 * math.cos(a), cy + 0.016 * math.sin(a), cz))
        for j in range(NS - 1):
            for q in range(8):
                q2 = (q + 1) % 8
                tc.append((base + j * 8 + q, base + j * 8 + q2, base + (j + 1) * 8 + q2, base + (j + 1) * 8 + q))
    objs.append(_obj("aspa_hueca_canales", col, (tv, tc), [canal_m], padre=raiz, pos=(0, 0, 0)))
    # agujeritos de enfriamiento en el borde de ataque (cara superior)
    hv, hc = [], []
    u0 = -0.36
    for k in range(12):
        t = 0.08 + 0.84 * k / 11
        cx, cy, cz = punto(t, u0, espesor(u0) + 0.003)
        base = len(hv)
        for q in range(8):
            a = math.tau * q / 8
            hv.append((cx + 0.016 * math.cos(a), cy, cz + 0.016 * math.sin(a)))
        hc.append(tuple(range(base, base + 8)))
    objs.append(_obj("aspa_hueca_agujeros", col, (hv, hc), [hoyo_m], padre=raiz, pos=(0, 0, 0)))
    # pie de la aspa
    pv = [(x, y, z) for z in (-0.12, 0.0) for x in (-0.2, 0.2) for y in (-0.05, 0.1)]
    pc = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    objs.append(_obj("aspa_hueca_pie", col, (pv, pc), [corte_m], padre=raiz, pos=(0, 0, 0)))
    return objs, raiz
