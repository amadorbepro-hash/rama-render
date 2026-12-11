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
from mathutils import Vector

CONFIG = {
    "rps_ventilador": 0.4,      # vueltas por segundo del ventilador (y del compresor de baja y turbina de baja)
    "relacion_nucleo": 4.4,     # el núcleo gira 4.4 veces más rápido que el ventilador
    "aspas_ventilador": 18,
    "cunas": 24,                # carcasas partidas en cuñas de 15 grados; el corte esconde las del lado de la cámara
    "flechas_bypass": 40,       # 10 de aire por fuera por cada 1 por dentro
    "flechas_nucleo": 4,
    "estilo": "plano",          # "plano" (colores mate, flechas; el del video 2) o "real" (metal, llama, estelas)
    "estelas_bypass": 56,       # solo estilo "real": estelas de aire por fuera del núcleo
    "estelas_nucleo": 20,       # solo estilo "real": estelas por dentro del núcleo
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


def _rueda_real(x, R, H, n, cuerda, espesor, ang, torsion, comba, r_eje, barrido=0.0, afinar=0.25,
                est=4, pts=5, punta=True, expo_barrido=1.0, esp_raiz=0.0, ts_fino=False):
    """Estilo real: aspas con perfil de ala (borde de ataque redondo, más gruesas al centro), curvas, torcidas y
    con la punta redondeada. Pocos polígonos; se usa con sombreado suave."""
    v, c = [], []
    ts = [j / 11 * 0.8 for j in range(12)] + [0.86, 0.91, 0.95, 0.98, 1.0] if ts_fino else \
        [0.0, 0.25, 0.5, 0.75, 0.88, 0.96, 1.0] if est >= 7 else [0.0, 0.5, 0.9, 1.0] if est == 4 else \
        [j / (est - 1) for j in range(est)]
    est = len(ts)
    ss = [(1 - math.cos(math.pi * k / (pts - 1))) / 2 for k in range(pts)]  # más puntos en los bordes
    lazo_len = 2 * pts - 2
    for b in range(n):
        th = math.tau * b / n
        base = len(v)
        for t in ts:
            r = H * 0.97 + (R - H * 0.97) * t
            a = math.radians(ang + torsion * t)
            ca, sa = math.cos(a), math.sin(a)
            f = 1.0 if (t < 0.82 or not punta) else math.sqrt(max(1 - ((t - 0.82) / 0.18) ** 2 * 0.92, 0.0))
            ancho = cuerda * (1 - afinar * t) * f
            esp = espesor * (0.55 + 0.45 * f) * (1 + esp_raiz * (0.5 - t))
            sup, inf = [], []
            for s_ in ss:
                u = s_ - 0.5
                grueso = esp * math.sin(math.pi * s_ ** 0.8) ** 0.9
                cam = comba * (0.25 - u * u) * ancho
                sup.append((u, cam + grueso / 2))
                inf.append((u, cam - grueso / 2))
            lazo = sup + inf[::-1][1:-1]
            for u, nz in lazo:
                axial = x + barrido * t ** expo_barrido + ca * u * ancho - sa * nz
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
    c += [tuple(i + off for i in f_) for f_ in dc]
    return v, c


def _estator_real(x, R, H, n, cuerda, espesor, ang, comba):
    """Fila de paletas fijas (sin disco): perfil de ala sin torsión entre el cubo y la carcasa."""
    v, c = _rueda_real(x, R, H, n, cuerda, espesor, ang, 0.0, comba, H, est=3, pts=4, punta=False)
    n_disco = len(_cuna([(x - .012, H), (x - .012, H), (x + .012, H), (x + .012, H)], 0, 360, 24,
                        completo=True, tapas=False)[0])
    return v[:-n_disco], [f for f in c if max(f) < len(v) - n_disco]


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


# ---- estilo "real": metal con brillo, color por temperatura, llama y estelas (todo EEVEE, sin volumétricos) ----
def _rampa(nt, puntos):
    """ColorRamp con [(posición 0..1, (r, g, b)), ...]; la primera posición es 0 y la última 1."""
    r = nt.nodes.new("ShaderNodeValToRGB")
    el = r.color_ramp.elements
    for pos, _ in puntos[1:-1]:
        el.new(pos)
    for e, (pos, col) in zip(el, sorted(puntos, key=lambda q: q[0])):
        e.position, e.color = pos, (*col, 1)
    return r


def _mapa(nt, entrada, a, b, c=0.0, d=1.0):
    m = nt.nodes.new("ShaderNodeMapRange")
    m.inputs["From Min"].default_value, m.inputs["From Max"].default_value = a, b
    m.inputs["To Min"].default_value, m.inputs["To Max"].default_value = c, d
    nt.links.new(entrada, m.inputs["Value"])
    return m


# temperatura según la posición del eje del motor: negro hasta la cámara, rojo vivo en la turbina de alta
CALOR = [(0.0, (0.0, 0.0, 0.0)), (0.10, (0.0, 0.0, 0.0)), (0.17, (0.25, 0.02, 0.0)), (0.28, (1.0, 0.35, 0.03)),
         (0.38, (0.95, 0.18, 0.01)), (0.46, (0.7, 0.07, 0.004)), (0.6, (0.35, 0.025, 0.001)),
         (0.8, (0.1, 0.008, 0.0)), (1.0, (0.03, 0.002, 0.0))]


def _metal(nombre, color, rug, calor=0.0, brillo=True):
    """Metal con rugosidad que varía un poco (no se ve de plástico); con calor > 0 se pone al rojo según su x."""
    m = _mat(nombre, color, 1.0, rug, brillo=brillo)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value, ruido.inputs["Detail"].default_value = 150.0, 3.0
    coord = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(coord.outputs["Object"], ruido.inputs["Vector"])
    var = _mapa(nt, ruido.outputs["Fac"], 0.3, 0.7, max(rug - 0.04, 0.05), rug + 0.04)
    nt.links.new(var.outputs["Result"], bsdf.inputs["Roughness"])
    if calor > 0:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Position"], sep.inputs[0])
        t = _mapa(nt, sep.outputs["X"], 0.4, 2.8)
        rampa = _rampa(nt, CALOR)
        nt.links.new(t.outputs["Result"], rampa.inputs["Fac"])
        nt.links.new(rampa.outputs["Color"], bsdf.inputs["Emission Color"])
        # manchas de temperatura: la emisión varía de un punto a otro
        hot = nt.nodes.new("ShaderNodeTexNoise")
        hot.inputs["Scale"].default_value, hot.inputs["Detail"].default_value = 9.0, 3.0
        nt.links.new(coord.outputs["Object"], hot.inputs["Vector"])
        mz = _mapa(nt, hot.outputs["Fac"], 0.3, 0.7, 0.7 * calor, 1.3 * calor)
        nt.links.new(mz.outputs["Result"], bsdf.inputs["Emission Strength"])
    return m


def _materiales_real():
    M = _materiales_real_base()
    for k, met in (("ventilador", 0.8), ("comp_baja", 0.75), ("comp_alta", 0.75)):
        # menos espejo: así las aspas recogen la luz de las tiras y no se ven negras
        next(n for n in M[k].node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Metallic"].default_value = met
    return M


def _materiales_real_base():
    return {
        "gondola": _metal("tf_gondola", (0.80, 0.82, 0.85), 0.30),
        "ventilador": _metal("tf_ventilador", (0.45, 0.46, 0.50), 0.30),        # titanio
        "bypass": _metal("tf_bypass", (0.20, 0.22, 0.25), 0.45),                # forro oscuro del conducto
        "comp_baja": _metal("tf_comp_baja", (0.60, 0.65, 0.74), 0.28),
        "comp_alta": _metal("tf_comp_alta", (0.58, 0.58, 0.60), 0.26, calor=0.8),
        "camara": _metal("tf_camara", (0.16, 0.13, 0.12), 0.40, calor=1.3),
        "turb_alta": _metal("tf_turb_alta", (0.22, 0.18, 0.16), 0.32, calor=1.8),   # níquel que se pone al rojo
        "turb_baja": _metal("tf_turb_baja", (0.24, 0.20, 0.18), 0.32, calor=1.1),
        "eje_baja": _metal("tf_eje_baja", (0.75, 0.76, 0.80), 0.18),
        "eje_alta": _metal("tf_eje_alta", (0.68, 0.68, 0.70), 0.18, calor=1.0),
        "tobera": _metal("tf_tobera", (0.26, 0.21, 0.18), 0.38, calor=1.3),
        "tambor": _metal("tf_tambor", (0.20, 0.21, 0.24), 0.45, calor=0.8),
    }


def _aspa_materiales_real():
    """(cuerpo, cara cortada): emisión de cuerpo negro: rojo oscuro en la raíz, naranja y amarillo hacia la punta
    y el borde de ataque. Metal oscuro debajo, casi sin vetas."""
    cuerpo = _mat("tf_aspa_cuerpo", (0.012, 0.010, 0.010), 0.9, 0.55, brillo=False)
    corte = _mat("tf_aspa_corte", (0.010, 0.010, 0.010), 0.9, 0.6, brillo=False)
    for m, fuerza in ((cuerpo, 1.5), (corte, 1.2)):
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        coord = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(coord.outputs["Generated"], sep.inputs[0])
        # temperatura = 0.55 * altura (raíz 0, punta 1) + 0.45 * cercanía al borde de ataque (x pequeña)
        a = nt.nodes.new("ShaderNodeMath")
        a.operation = "MULTIPLY"
        nt.links.new(sep.outputs["Z"], a.inputs[0])
        a.inputs[1].default_value = 0.75
        b = nt.nodes.new("ShaderNodeMath")
        b.operation = "MULTIPLY_ADD"
        nt.links.new(sep.outputs["X"], b.inputs[0])
        b.inputs[1].default_value, b.inputs[2].default_value = -0.3, 0.3
        c = nt.nodes.new("ShaderNodeMath")
        c.operation, c.use_clamp = "ADD", True
        nt.links.new(a.outputs[0], c.inputs[0])
        nt.links.new(b.outputs[0], c.inputs[1])
        rampa = _rampa(nt, [(0.0, (0.03, 0.0, 0.0)), (0.25, (0.22, 0.008, 0.0)), (0.5, (0.7, 0.07, 0.004)),
                            (0.75, (1.0, 0.3, 0.02)), (1.0, (1.0, 0.7, 0.25))])
        nt.links.new(c.outputs[0], rampa.inputs["Fac"])
        nt.links.new(rampa.outputs["Color"], bsdf.inputs["Emission Color"])
        ruido = nt.nodes.new("ShaderNodeTexNoise")
        ruido.inputs["Scale"].default_value, ruido.inputs["Detail"].default_value = 4.0, 2.0
        nt.links.new(coord.outputs["Generated"], ruido.inputs["Vector"])
        var = _mapa(nt, ruido.outputs["Fac"], 0.3, 0.7, 0.92 * fuerza, 1.08 * fuerza)
        nt.links.new(var.outputs["Result"], bsdf.inputs["Emission Strength"])
    return cuerpo, corte


def _ambiente_real(sc):
    """Fondo casi negro, reflejos de estudio (tiras de luz y un cielo degradado) y brillo (bloom) en el compositor."""
    OSCURO = (0.006, 0.008, 0.012, 1)
    dom = bpy.data.materials.get("domo_estudio")
    if dom:
        for n in dom.node_tree.nodes:
            if n.type == "EMISSION":
                n.inputs["Color"].default_value = OSCURO
    piso = bpy.data.materials.get("piso_estudio")
    if piso:
        for n in piso.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Base Color"].default_value = (0.012, 0.014, 0.018, 1)
                n.inputs["Roughness"].default_value = 0.95
            elif n.type == "EMISSION":
                n.inputs["Color"].default_value = OSCURO
    # mundo: degradado vertical, solo para que el metal tenga algo que reflejar
    nt = sc.world.node_tree
    for n in list(nt.nodes):
        if n.type not in ("OUTPUT_WORLD",):
            nt.nodes.remove(n)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    t = _mapa(nt, sep.outputs["Z"], -1.0, 1.0)
    rampa = _rampa(nt, [(0.0, (0.004, 0.005, 0.008)), (0.42, (0.02, 0.025, 0.035)), (0.58, (0.22, 0.25, 0.32)),
                        (1.0, (0.65, 0.72, 0.85))])
    nt.links.new(t.outputs["Result"], rampa.inputs["Fac"])
    fondo = nt.nodes.new("ShaderNodeBackground")
    fondo.inputs["Strength"].default_value = 1.0
    nt.links.new(rampa.outputs["Color"], fondo.inputs["Color"])
    nt.links.new(fondo.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_WORLD").inputs["Surface"])
    # luces del estudio un poco más bajas y tiras largas que dan reflejos alargados en el metal
    for nombre, k in (("llave", 0.8), ("relleno", 0.5), ("contra", 1.0), ("sol", 0.35)):
        o = bpy.data.objects.get(nombre)
        if o:
            o.data.energy *= k
    for nombre, pos, energia, tam, color in (("tira_alta", (0.5, -2.0, 6.5), 900, (9.0, 0.7), (0.85, 0.92, 1.0)),
                                              ("tira_frente", (-5.0, -5.5, 2.4), 500, (0.7, 6.0), (1.0, 0.95, 0.9)),
                                              ("tira_borde", (6.0, 4.0, 3.5), 700, (0.7, 6.0), (0.6, 0.78, 1.0))):
        luz = bpy.data.objects.new(nombre, bpy.data.lights.new(nombre, "AREA"))
        luz.data.shape, luz.data.size, luz.data.size_y = "RECTANGLE", tam[0], tam[1]
        luz.data.energy, luz.data.color = energia, color
        luz.location = pos
        luz.rotation_euler = (Vector((0.4, 0, ZC)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(luz)
    sc.view_settings.view_transform = CONFIG.get("transformacion", "AgX")
    try:
        sc.view_settings.look = "AgX - Punchy" if CONFIG.get("transformacion", "AgX") == "AgX" else "None"
    except TypeError:
        pass
    sc.view_settings.exposure = CONFIG.get("exposicion", -0.3)
    try:  # brillo (bloom) en el compositor; si la API cambia no se frena el render
        if not CONFIG.get("bloom", True):
            raise RuntimeError("bloom desactivado")
        arbol = bpy.data.node_groups.new("tf_final", "CompositorNodeTree")
        sc.compositing_node_group = arbol
        entrada = arbol.nodes.new("CompositorNodeRLayers")
        brillo = arbol.nodes.new("CompositorNodeGlare")
        for socket, prop, valor in (("Type", "glare_type", "Bloom"), ("Quality", "quality", "Medium"),
                                    ("Threshold", "threshold", 1.2), ("Strength", "mix", 0.3)):
            if socket in brillo.inputs:
                brillo.inputs[socket].default_value = valor
            elif hasattr(brillo, prop):
                setattr(brillo, prop, valor)
        arbol.links.new(entrada.outputs["Image"], brillo.inputs["Image"])
        arbol.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        salida = arbol.nodes.new("NodeGroupOutput")
        arbol.links.new(brillo.outputs["Image"], salida.inputs[0])
    except Exception as err:
        print("turbofan real: sin bloom:", repr(err))


def _malla_llama(nombre, anillos=10, lados=12):
    """Gota de llama a lo largo de +x (base ancha en x = 0, punta en x = 1), de radio máximo ~1."""
    v, c = [], []
    for i in range(anillos + 1):
        u = i / anillos
        r = max(1.5 * (1 - u) ** 0.9 * (0.55 + 1.5 * u * (1 - u) ** 0.3 * 1.0), 0.02)
        for k in range(lados):
            a = math.tau * k / lados
            v.append((u, r * math.cos(a), r * math.sin(a)))
    for i in range(anillos):
        for k in range(lados):
            k2 = (k + 1) % lados
            c.append((i * lados + k, i * lados + k2, (i + 1) * lados + k2, (i + 1) * lados + k))
    c.append(tuple(range(lados))[::-1])
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(v, [], c)
    me.shade_smooth()
    return me


def _mat_llama(nombre, puntos, fuerza, cola):
    """Emisivo: el color cambia a lo largo de la llama (azul en la base, naranja-amarillo en la punta); más
    transparente hacia la punta y en los bordes. 'cola' < 1 acorta lo visible."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    nt.nodes.clear()
    salida = nt.nodes.new("ShaderNodeOutputMaterial")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    rampa = _rampa(nt, puntos)
    nt.links.new(sep.outputs["X"], rampa.inputs["Fac"])
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Strength"].default_value = fuerza
    nt.links.new(rampa.outputs["Color"], emi.inputs["Color"])
    # transparencia: 1 - x^2 a lo largo, por el borde: |normal . incidente|^0.6
    largo = nt.nodes.new("ShaderNodeMath")
    largo.operation, largo.use_clamp = "POWER", True
    nt.links.new(sep.outputs["X"], largo.inputs[0])
    largo.inputs[1].default_value = 2.0
    resta = nt.nodes.new("ShaderNodeMath")
    resta.operation, resta.use_clamp = "SUBTRACT", True
    resta.inputs[0].default_value = cola
    nt.links.new(largo.outputs[0], resta.inputs[1])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    pto = nt.nodes.new("ShaderNodeVectorMath")
    pto.operation = "DOT_PRODUCT"
    nt.links.new(geo.outputs["Normal"], pto.inputs[0])
    nt.links.new(geo.outputs["Incoming"], pto.inputs[1])
    ab = nt.nodes.new("ShaderNodeMath")
    ab.operation = "ABSOLUTE"
    nt.links.new(pto.outputs["Value"], ab.inputs[0])
    borde = nt.nodes.new("ShaderNodeMath")
    borde.operation = "POWER"
    nt.links.new(ab.outputs[0], borde.inputs[0])
    borde.inputs[1].default_value = 0.7
    alfa = nt.nodes.new("ShaderNodeMath")
    alfa.operation = "MULTIPLY"
    nt.links.new(resta.outputs[0], alfa.inputs[0])
    nt.links.new(borde.outputs[0], alfa.inputs[1])
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mezcla = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(alfa.outputs[0], mezcla.inputs[0])
    nt.links.new(transp.outputs[0], mezcla.inputs[1])
    nt.links.new(emi.outputs[0], mezcla.inputs[2])
    nt.links.new(mezcla.outputs[0], salida.inputs["Surface"])
    for atributo, valor in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        try:
            setattr(m, atributo, valor)
        except (TypeError, AttributeError):
            pass
    try:
        m.use_backface_culling = False
    except AttributeError:
        pass
    return m


def _llamas_real(raiz, efectos):
    """Llamas en la cámara de combustión: azul en la base, blanco-amarillo y naranja en la punta, y luces cálidas
    que iluminan el metal de alrededor."""
    from planos import _curvas

    rnd = random.Random(3)
    ext = _mat_llama("tf_llama_ext", [(0.0, (0.03, 0.15, 1.0)), (0.2, (0.1, 0.35, 1.0)), (0.4, (1.0, 0.6, 0.12)),
                                      (0.7, (1.0, 0.28, 0.03)), (1.0, (0.8, 0.1, 0.01))], 2.2, 1.0)
    nuc = _mat_llama("tf_llama_nuc", [(0.0, (0.08, 0.25, 1.0)), (0.5, (0.35, 0.6, 1.0)), (1.0, (0.9, 0.8, 0.6))],
                     2.6, 1.0)
    base = _malla_llama("llama_real")
    llamas = []
    NL = 28
    for i in range(NL):
        ph = math.tau * i / NL + 0.05
        for k, (largo, rad, mat) in enumerate(((0.4, .05, ext), (0.22, .02, nuc))):
            me = base.copy()
            me.materials.append(mat)
            o = bpy.data.objects.new(f"llama_{i:02d}_{'ab'[k]}", me)
            efectos.objects.link(o)
            o.parent = raiz
            r = 0.51
            o.location = (0.67, -r * math.cos(ph), r * math.sin(ph))
            o.rotation_euler = (0, 0, 0)
            o.scale = (largo, rad, rad)
            llamas.append(o)
    for o in llamas:  # parpadeo: ruido sobre la escala (sin claves por cuadro)
        o.keyframe_insert("scale", frame=1)
        for fc in _curvas(o.animation_data.action):
            if fc.data_path == "scale":
                n = fc.modifiers.new("NOISE")
                n.scale, n.phase = 2.2, rnd.random() * 50
                n.strength = (0.28 if fc.array_index == 0 else 0.15) * o.scale[fc.array_index]
    return llamas


def _mat_estela(nombre, nucleo, fps, longitud_onda):
    """Estela de aire: línea fina con trozos brillantes que avanzan (reloj = cuadro actual, sin claves). El color
    sale de la posición x: azul frío al entrar; el del núcleo pasa por blanco y se vuelve naranja al quemarse."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    nt.nodes.clear()
    salida = nt.nodes.new("ShaderNodeOutputMaterial")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    X = sep.outputs["X"]
    t = _mapa(nt, X, -3.4, 4.3)
    if nucleo:
        puntos = [(0.0, (0.15, 0.45, 1.0)), (0.156, (0.2, 0.5, 1.0)), (0.31, (0.45, 0.75, 1.0)),
                  (0.44, (0.8, 0.9, 1.0)), (0.51, (1.0, 1.0, 1.0)), (0.57, (1.0, 0.8, 0.4)),
                  (0.62, (1.0, 0.4, 0.06)), (1.0, (1.0, 0.22, 0.03))]
    else:
        puntos = [(0.0, (0.06, 0.28, 1.0)), (0.5, (0.08, 0.35, 1.0)), (1.0, (0.2, 0.5, 1.0))]
    rampa = _rampa(nt, puntos)
    nt.links.new(t.outputs["Result"], rampa.inputs["Fac"])
    # reloj
    reloj = nt.nodes.new("ShaderNodeValue")
    d = reloj.outputs[0].driver_add("default_value").driver
    d.type, d.expression = "SCRIPTED", f"frame/{fps}"
    vel = 2.4 if nucleo else 3.2
    k = 1.0 / longitud_onda
    obj = nt.nodes.new("ShaderNodeObjectInfo")
    fase = nt.nodes.new("ShaderNodeMath")
    fase.operation = "MULTIPLY"
    nt.links.new(obj.outputs["Random"], fase.inputs[0])
    fase.inputs[1].default_value = 9.7
    xk = nt.nodes.new("ShaderNodeMath")
    xk.operation = "MULTIPLY"
    nt.links.new(X, xk.inputs[0])
    xk.inputs[1].default_value = k
    tk = nt.nodes.new("ShaderNodeMath")
    tk.operation = "MULTIPLY"
    nt.links.new(reloj.outputs[0], tk.inputs[0])
    tk.inputs[1].default_value = k * vel
    r1 = nt.nodes.new("ShaderNodeMath")
    r1.operation = "SUBTRACT"
    nt.links.new(xk.outputs[0], r1.inputs[0])
    nt.links.new(tk.outputs[0], r1.inputs[1])
    r2 = nt.nodes.new("ShaderNodeMath")
    r2.operation = "ADD"
    nt.links.new(r1.outputs[0], r2.inputs[0])
    nt.links.new(fase.outputs[0], r2.inputs[1])
    fr = nt.nodes.new("ShaderNodeMath")
    fr.operation = "FRACT"
    nt.links.new(r2.outputs[0], fr.inputs[0])
    pot = nt.nodes.new("ShaderNodeMath")
    pot.operation = "POWER"
    nt.links.new(fr.outputs[0], pot.inputs[0])
    pot.inputs[1].default_value = 4.0
    base = nt.nodes.new("ShaderNodeMath")
    base.operation, base.use_clamp = "MULTIPLY_ADD", True
    nt.links.new(pot.outputs[0], base.inputs[0])
    base.inputs[1].default_value, base.inputs[2].default_value = 8.0, 0.5
    # se apaga en los extremos
    ent = _mapa(nt, X, -3.4, -2.9)
    sal = _mapa(nt, X, 4.3, 3.8)
    bordes = nt.nodes.new("ShaderNodeMath")
    bordes.operation = "MULTIPLY"
    nt.links.new(ent.outputs["Result"], bordes.inputs[0])
    nt.links.new(sal.outputs["Result"], bordes.inputs[1])
    # opaca: el trozo brillante es más fuerte, no más opaco; solo se recorta (alfa 0/1) en los extremos
    alfa = nt.nodes.new("ShaderNodeMath")
    alfa.operation = "MULTIPLY"
    nt.links.new(base.outputs[0], alfa.inputs[0])
    nt.links.new(bordes.outputs[0], alfa.inputs[1])
    alfa.use_clamp = False
    corte = nt.nodes.new("ShaderNodeMath")
    corte.operation = "GREATER_THAN"
    nt.links.new(bordes.outputs[0], corte.inputs[0])
    corte.inputs[1].default_value = 0.03
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Strength"].default_value = 3.0
    nt.links.new(alfa.outputs[0], emi.inputs["Strength"])
    nt.links.new(rampa.outputs["Color"], emi.inputs["Color"])
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mezcla = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(corte.outputs[0], mezcla.inputs[0])
    nt.links.new(transp.outputs[0], mezcla.inputs[1])
    nt.links.new(emi.outputs[0], mezcla.inputs[2])
    nt.links.new(mezcla.outputs[0], salida.inputs["Surface"])
    for atributo, valor in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED")):
        try:
            setattr(m, atributo, valor)
        except (TypeError, AttributeError):
            pass
    return m


_CUBO = [(-2.75, 0.0), (-2.5, .27), (-2.2, .5), (-1.9, .5), (-1.35, .30)]


def _r_estela(nucleo, f, x):
    """Radio de una estela en la posición x: f (0..1) la coloca entre el piso y el techo de su conducto."""
    if nucleo:
        hub = _tab(_CUBO, x) + 0.05 if x < -1.35 else 0.0
        lo = max(_tab(H_NUC, x), hub, 0.05)
        hi = max(_tab(R_NUC, x) - 0.03, lo + 0.05)
    else:
        lo = 0.9 if x < -1.35 else _techo(x) + 0.05
        if x > 2.5:
            lo = _tab(R_NUC, x) + 0.1
        hi = _tab(L_BYP, x) - 0.05
    return lo + f * (hi - lo)


def _estelas_real(raiz, efectos, fps):
    """Estelas de aire, una por línea de corriente (tubos finos): por fuera 90, por dentro 26 (10 a 1 aprox.)."""
    rnd = random.Random(11)
    mats = {False: _mat_estela("tf_estela_bypass", False, fps, 1.4), True: _mat_estela("tf_estela_nucleo", True, fps, 1.1)}
    xs = sorted({round(-3.4 + 0.1 * i, 3) for i in range(78)} | {-1.35, -2.75, 2.5})
    xs = [x for x in xs if -3.4 <= x <= 4.3]
    lista = []
    for nucleo, n in ((False, CONFIG["estelas_bypass"]), (True, CONFIG["estelas_nucleo"])):
        for k in range(n):
            f = 0.08 + 0.84 * ((k * 0.618034) % 1.0)          # reparto parejo y sin patrón visible
            u = (k * 0.381966 + 0.13) % 1.0
            # por fuera, las estelas evitan el lado de la cámara (no tapan el interior); por dentro, todo el corte
            ang = (-78 + 156 * u if nucleo else (1 if u < 0.5 else -1) * (38 + 44 * ((u * 2) % 1.0))) + rnd.uniform(-3, 3)
            rad = 0.0055 if not nucleo else 0.008
            lados = 5
            v, c = [], []
            for x in xs:
                r = _r_estela(nucleo, f, x)
                ph = math.radians(ang)
                cy, cz = -r * math.cos(ph), r * math.sin(ph)
                for q in range(lados):
                    a = math.tau * q / lados
                    v.append((x, cy + rad * math.cos(a), cz + rad * math.sin(a)))
            for i in range(len(xs) - 1):
                for q in range(lados):
                    q2 = (q + 1) % lados
                    c.append((i * lados + q, i * lados + q2, (i + 1) * lados + q2, (i + 1) * lados + q))
            me = bpy.data.meshes.new(f"estela_{'n' if nucleo else 'b'}{k:02d}")
            me.from_pydata(v, [], c)
            me.materials.append(mats[nucleo])
            o = bpy.data.objects.new(me.name, me)
            efectos.objects.link(o)
            o.parent = raiz
            lista.append(o)
    return lista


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

    real = CONFIG.get("estilo", "plano") == "real"
    if real:
        _ambiente_real(sc)
    M = _materiales_real() if real else {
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

    def en_cunas(nombre, zona, lazo, mats, mat_idx=None, liso=False):
        """liso (solo estilo real): más pasos por cuña y normales de la pieza entera, para que no se vean las cuñas."""
        pasos = 4 if (liso and real) else 2
        nuevas = []
        for i in range(nc):
            v, c, idx = _cuna(lazo, i * paso, (i + 1) * paso, pasos, mat_idx)
            nuevas.append((reg(f"{nombre}_{i:02d}", zona, (v, c), mats, idx=idx, cuna=i, suave=True), v))
        if liso and real:
            vf, cf, _ = _cuna(lazo, 0, 360, nc * pasos, mat_idx, completo=True)
            bm = bmesh.new()
            for p_ in vf:
                bm.verts.new(p_)
            bm.verts.ensure_lookup_table()
            for f_ in cf:
                try:
                    bm.faces.new([bm.verts[i] for i in f_])
                except ValueError:
                    pass
            bm.normal_update()
            llave = lambda q: (round(q[0], 3), round(q[1], 3), round(q[2], 3))
            nor = {llave(vf[k]): bm.verts[k].normal.copy() for k in range(len(vf))}
            bm.free()
            for o, v in nuevas:
                o.data.normals_split_custom_set_from_vertices([tuple(nor.get(llave(q), Vector((0, 0, 1)))) for q in v])

    # 1. góndola: piel blanca por fuera, forro turquesa por dentro (pared exterior del bypass)
    piel = _muestras(PIEL, -2.7, 2.3, 0.25) if real else PIEL
    forro = _muestras(L_BYP, -2.7, 2.3)
    lazo = piel + [(x, r) for x, r in reversed(forro)]
    mats_borde = [0] * (len(piel) - 1) + [0] + [1] * (len(forro) - 1) + [0]
    en_cunas("gondola", "gondola", lazo, [M["gondola"], M["bypass"]], mats_borde, liso=True)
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
    if real:  # aspa ancha, curva y torcida de GE9X, con perfil de ala y punta redonda
        geo_v = _rueda_real(-2.12, 1.66, .5, CONFIG["aspas_ventilador"], .38, .020, 68, -44, .5, .45,
                            barrido=0.7, afinar=0.0, est=7, pts=11, punta=False, expo_barrido=2.4, esp_raiz=0.8, ts_fino=True)
    else:
        geo_v = _rueda(-2.12, 1.66, .5, CONFIG["aspas_ventilador"], .6, .055, 58, -24, .35, .45,
                       barrido=0.12, afinar=0.0)
    reg("ventilador_aspas", "ventilador", geo_v, [M["ventilador"]], padre=rotor_baja, suave=real)

    def rueda(*a, **k):
        return (_rueda_real(*a, est=4, pts=5, **k) if real else _rueda(*a, **k))

    # 3. compresores
    ruedas_baja, ruedas_alta = [], []
    for i in range(4):
        x = -1.15 + .18 * i
        ruedas_baja.append(reg(f"compresor_baja_{i + 1}", "compresor_baja",
                               rueda(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 38, .1, .012, 35, -8, .15, .09),
                               [M["comp_baja"]], padre=rotor_baja, suave=real))
    for i in range(8):
        x = -0.40 + .13 * i
        ruedas_alta.append(reg(f"compresor_alta_{i + 1}", "compresor_alta",
                               rueda(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 44 + 3 * i, .075 - .004 * i, .01,
                                      35, -8, .12, .17),
                               [M["comp_alta"]], padre=rotor_alta, suave=real))
    if real:  # paletas fijas entre las ruedas del compresor de baja y del de alta (no giran)
        for i in range(3):
            x = -1.15 + .18 * i + .09
            reg(f"estator_baja_{i + 1}", "compresor_baja",
                _estator_real(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 30, .06, .012, -35, .12), [M["comp_baja"]],
                suave=True)
        for i in (1, 3, 5):
            x = -0.40 + .13 * i + .065
            reg(f"estator_alta_{i}", "compresor_alta",
                _estator_real(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 40, .035, .008, -35, .1), [M["comp_alta"]],
                suave=True)
    # 5. turbinas
    for i in range(2):
        x = 1.15 + .17 * i
        reg(f"turbina_alta_{i + 1}", "turbina_alta",
            rueda(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 46, .085, .02, -38, 10, .2, .17), [M["turb_alta"]],
            padre=rotor_alta, suave=real)
    for i in range(4):
        x = 1.58 + .14 * i
        reg(f"turbina_baja_{i + 1}", "turbina_baja",
            rueda(x, _tab(R_NUC, x) - .02, _tab(H_NUC, x), 58, .095, .02, -38, 10, .2, .09), [M["turb_baja"]],
            padre=rotor_baja, suave=real)
    # ejes concéntricos: el de baja por dentro (hasta el ventilador), el de alta como tubo que lo envuelve
    reg("eje_baja", "ejes", _cuna([(-1.4, 0), (-1.4, .09), (2.15, .09), (2.15, 0)], 0, 360, 10, completo=True,
                                  tapas=False)[:2], [M["eje_baja"]], padre=rotor_baja)
    tubo = [(-0.5, .12), (-0.5, .17), (1.4, .17), (1.4, .12)]
    reg("eje_alta", "ejes", _cuna(tubo, 0, 360, 10, completo=True, tapas=False)[:2], [M["eje_alta"]],
        padre=rotor_alta)

    # ---- llamas (emisivas, en la colección de efectos) ----
    llamas = []
    if real:
        llamas = _llamas_real(raiz, efectos)
    else:
        cono_m = bpy.data.meshes.new("llama")
        v = [(0, 0, 0)] + [(0, math.cos(math.tau * k / 8), math.sin(math.tau * k / 8)) for k in range(8)] + [(1, 0, 0)]
        cc = [(0, 1 + k, 1 + (k + 1) % 8) for k in range(8)] + [(9, 1 + (k + 1) % 8, 1 + k) for k in range(8)]
        cono_m.from_pydata(v, [], cc)
        cono_m.shade_smooth()
        m_naranja = _emisivo("tf_llama_naranja", (1.0, 0.28, 0.02), 1.6, alfa=0.7)
        m_azul = _emisivo("tf_llama_azul", (0.1, 0.35, 1.0), 2.5)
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

    flujo = hacer_flechas("flujo", 0 if real else CONFIG["flechas_bypass"], 0 if real else CONFIG["flechas_nucleo"])
    bocanada = hacer_flechas("bocanada", 0 if real else 20, 0 if real else 2)  # 10 por fuera por 1 por dentro
    estelas = _estelas_real(raiz, efectos, fps) if real else []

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
    _clave_oculto(todas + chorros + estelas, 1, True)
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
    aspa_objs, aspa_raiz = _aspa_hueca(col, efectos_pos=(0.6, -3.0, 0.75), real=real)
    for o in aspa_objs:
        o.hide_render = True
    _clave_oculto(aspa_objs, 1, True)

    for grupo in cunas:  # al principio todo cerrado
        _clave_oculto(grupo, 1, False)

    # ---- grupos que se mueven (despiece y montaje) ----
    # raiz -> traslado_<grupo> (solo se desplaza) -> carro_<grupo>_<rotor> (copia el giro de su rotor) -> piezas.
    # Así una pieza que gira puede deslizarse en línea recta aunque su rotor esté a medio giro.
    GRUPOS = {"ventilador": zonas["ventilador"], "compresor": zonas["compresor_baja"] + zonas["compresor_alta"],
              "camara": zonas["camara"] + llamas, "turbina": zonas["turbina_alta"] + zonas["turbina_baja"],
              "tobera": zonas["tobera"]}
    traslado = {}
    for g, objs in GRUPOS.items():
        t = bpy.data.objects.new("traslado_" + g, None)
        col.objects.link(t)
        t.parent = raiz
        traslado[g] = t
        carros = {}
        for o in objs:
            padre = o.parent
            if padre not in carros:
                carro = bpy.data.objects.new(f"carro_{g}_{padre.name}", None)
                col.objects.link(carro)
                carro.parent = t
                if padre in (rotor_baja, rotor_alta):
                    k = carro.constraints.new("COPY_ROTATION")
                    k.target = padre
                    k.use_x, k.use_y, k.use_z = True, False, False
                carros[padre] = carro
            loc = o.location.copy()
            o.parent = carros[padre]
            o.location = loc
    ETAPAS = ["ventilador", "compresor", "camara", "turbina", "tobera"]
    DESPIECE = {"ventilador": -1.5, "compresor": -0.7, "camara": 0.0, "turbina": 0.7, "tobera": 1.5}
    carcasas = [o for z in ("gondola", "bypass", "tambor", "tobera") for o in zonas[z]
                if o.name.startswith(("gondola_", "carcasa_nucleo_", "tambor_", "tobera_nucleo_"))]

    def _clave_traslado(g, f, dx=0.0, dz=0.0):
        traslado[g].location = (dx, 0.0, dz)
        traslado[g].keyframe_insert("location", frame=f)

    def forzar_oculto(objs, f0, f1):
        for o in objs:
            forzado.setdefault(o, []).append((f0, f1 + 1))
        _reclave(objs, f0, f1 + 1)

    def sin_carcasa(f0, f1):
        forzar_oculto(carcasas, f0, f1)

    def despiece(f0, f1, modo="despiece"):
        """despiece: se separan en el 60 % de la toma; separado: ya separadas; juntar: empiezan separadas y se juntan."""
        fm = f0 + max(int(round(0.6 * (f1 - f0))), 1)
        for g, dx in DESPIECE.items():
            if f0 > 1:
                _clave_traslado(g, f0 - 1, 0.0)   # sostiene el reposo hasta la toma (si no, Blender interpola)
            if modo == "despiece":
                _clave_traslado(g, f0, 0.0)
                _clave_traslado(g, fm, dx)
                _clave_traslado(g, f1, dx)
            elif modo == "separado":
                _clave_traslado(g, f0, dx)
                _clave_traslado(g, f1, dx)
            else:
                _clave_traslado(g, f0, dx)
                _clave_traslado(g, fm, 0.0)
                _clave_traslado(g, f1, 0.0)
            _clave_traslado(g, f1 + 1, 0.0)
        sin_carcasa(f0, f1)

    def armar(etapa):
        """Montaje: ejes y etapas anteriores en su lugar, sin carcasas; la etapa entra desde arriba (2 m) y frena en
        el 70 % de la toma; las posteriores no se ven. Las llamas solo desde la cámara."""
        k = ETAPAS.index(etapa)

        def hacer(f0, f1):
            sin_carcasa(f0, f1)
            for g in ETAPAS[k + 1:]:
                forzar_oculto(GRUPOS[g], f0, f1)
            fm = f0 + max(int(round(0.7 * (f1 - f0))), 1)
            if f0 > 1:
                _clave_traslado(etapa, f0 - 1, 0.0, 0.0)
            _clave_traslado(etapa, f0, 0.0, 2.0)
            _clave_traslado(etapa, fm, 0.0, 0.0)
            _clave_traslado(etapa, f1, 0.0, 0.0)
            _clave_traslado(etapa, f1 + 1, 0.0, 0.0)
        return hacer

    # ---- ala de avión y pilón (solo con la acción "ala") ----
    mat_ala = _metal("tf_ala", (0.74, 0.77, 0.82), 0.32) if real else _mat("tf_ala", (0.8, 0.82, 0.86), 0.2, 0.4, brillo=False)
    mat_pilon = _metal("tf_pilon", (0.62, 0.65, 0.70), 0.35) if real else _mat("tf_pilon", (0.7, 0.72, 0.76), 0.2, 0.4, brillo=False)
    ala_objs = _ala_malla(col, mat_ala, mat_pilon)
    _clave_oculto(ala_objs, 1, True)

    # ---- avión de pasajeros (solo con la acción "avion"): el motor construido cuelga del ala izquierda ----
    mat_vent = _metal("tf_ventanillas", (0.03, 0.035, 0.045), 0.35) if real else _mat("tf_ventanillas", (0.2, 0.22, 0.26), 0.2, 0.4, brillo=False)
    fv, fc, wv, wc = _fuselaje_geo()
    av_objs = [_obj("avion_fuselaje", col, (fv, fc), [mat_ala], suave=True),
               _obj("avion_ventanillas", col, (wv, wc), [mat_vent])]
    for nombre, geo in _avion_geo().items():
        av_objs.append(_obj("avion_" + nombre, col, geo, [mat_ala], suave=True))
    # segundo motor: góndola y ventilador simples, sin interior, colgados de la otra ala
    lazo2 = piel + [(x, r) for x, r in reversed(_muestras(L_BYP, -2.7, 2.3))]
    g2 = _cuna(lazo2, 0, 360, 96, completo=True, tapas=False)
    o2 = _obj("avion_gondola2", col, (g2[0], g2[1]), [M["gondola"]], suave=True)
    o2.parent, o2.location = raiz, (0, 2 * AV_Y, 0)
    c2 = _cuna([(-2.75, 0.0), (-2.5, .27), (-2.2, .5), (-1.9, .5), (-1.35, .30), (-1.35, 0.0)], 0, 360, 32,
               completo=True, tapas=False)
    o3 = _obj("avion_cubo2", col, (c2[0], c2[1]), [M["ventilador"]], suave=True)
    o3.parent, o3.location = raiz, (0, 2 * AV_Y, 0)
    gv = _rueda_real(-2.12, 1.66, .5, CONFIG["aspas_ventilador"], .38, .020, 68, -44, .5, .45, barrido=0.7, afinar=0.0,
                     est=7, pts=11, punta=False, expo_barrido=2.4, esp_raiz=0.8, ts_fino=True) if real else \
        _rueda(-2.12, 1.66, .5, CONFIG["aspas_ventilador"], .6, .055, 58, -24, .35, .45, barrido=0.12, afinar=0.0)
    o4 = _obj("avion_ventilador2", col, gv, [M["ventilador"]], suave=real)
    o4.parent, o4.location = raiz, (0, 2 * AV_Y, 0)
    pv2 = [(x, y + 2 * AV_Y, z) for y in (-0.16, 0.16) for x, z in [(-2.3, ZC + 1.95), (1.9, ZC + 1.62), (2.9, ZC + 2.63), (-0.6, ZC + 2.63)]]
    pc2 = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    av_objs += [o2, o3, o4, _obj("avion_pilon2", col, (pv2, pc2), [mat_pilon])]
    av_objs.append(ala_objs[1])   # el pilón del motor de la escena
    _clave_oculto(av_objs, 1, True)
    luces_av = []   # tiras de luz del estudio, más grandes y lejos, encendidas solo en las tomas del avión
    for nombre, pos, energia, tam, color in (("tira_frente_av", (-24, -16, 16), 16000, (3.0, 20.0), (1.0, 0.95, 0.9)),
                                             ("tira_borde_av", (18, 28, 20), 16000, (3.0, 20.0), (0.6, 0.78, 1.0)),
                                             ("tira_alta_av", (-4, 9.5, 34), 7000, (4.0, 24.0), (0.9, 0.93, 1.0))):
        luz = bpy.data.objects.new(nombre, bpy.data.lights.new(nombre, "AREA"))
        luz.data.shape, luz.data.size, luz.data.size_y = "RECTANGLE", tam[0], tam[1]
        luz.data.energy, luz.data.color = 0.0, color
        luz.location = pos
        luz.rotation_euler = (Vector((0.8, AV_Y, AV_Z - 0.5)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        col.objects.link(luz)
        luz.data.keyframe_insert("energy", frame=1)
        luces_av.append((luz, energia))

    def luz_avion(f0, f1):
        for luz, e in luces_av:
            for f, val in ((max(f0 - 1, 1), 0.0), (f0, e), (f1, e), (f1 + 1, 0.0)):
                luz.data.energy = val
                luz.data.keyframe_insert("energy", frame=f)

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

    # El estado de ocultar/mostrar de las carcasas lo deciden el corte (eventos) y las acciones que las fuerzan
    # ocultas durante una toma (sin_carcasa, armar_*). Cada vez que cambia algo se reescriben las claves del tramo.
    ev_corte = {}   # objeto -> [(cuadro, oculto)]
    forzado = {}    # objeto -> [(cuadro inicial, cuadro final excluido)]

    def _estado(o, f):
        if any(a <= f < b for a, b in forzado.get(o, ())):
            return True
        previos = [h for fr, h in ev_corte.get(o, ()) if fr <= f]
        return previos[-1] if previos else False

    iniciados = set(o for g in cunas for o in g)   # objetos con su clave en el cuadro 1 (si no, Blender extiende la primera)

    def _reclave(objs, f0, f1e):
        for o in objs:
            if o not in iniciados:
                iniciados.add(o)
                _clave_oculto([o], 1, False)
            marcas = {f0, f1e} | {fr for fr, _ in ev_corte.get(o, ()) if f0 <= fr <= f1e}
            for fr in sorted(marcas):
                _clave_oculto([o], fr, _estado(o, fr))

    def corte(f0, f1, n0, n1):
        """nivel 0 = cerrado, 1 = mitad abierta (el lado que mira a la cámara)."""
        for i, grupo in enumerate(cunas):
            centro = (i + 0.5) * paso
            d = min(centro, 360 - centro)          # distancia angular a la cámara, 0..180
            oculto0, oculto1 = n0 * 90 > d, n1 * 90 > d
            for o in grupo:
                ev_corte.setdefault(o, []).append((f0, oculto0))
            if oculto0 != oculto1:
                fc = min(max(f0 + int(round((d / 90 - n0) / (n1 - n0) * (f1 - f0))), f0 + 1), f1)
                for o in grupo:
                    ev_corte[o].append((fc, oculto1))
            _reclave(grupo, f0, f1 + 1)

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

    def sin_piso(f0, f1):  # en estilo real, el piso y el domo no entran en la toma del aspa
        piso = bpy.data.objects.get("piso_estudio")
        if real and piso:
            _clave_oculto([piso], f0, True)
            _clave_oculto([piso], f1 + 1, False)

    def girar_aspa(f0, f1):
        sin_piso(f0, f1)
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
        "flujo": (lambda f0, f1: mostrar(estelas, f0, f1)) if real else (lambda f0, f1: animar_flechas(flujo, f0, f1, False)),
        "bocanada": (lambda f0, f1: mostrar(estelas, f0, f1)) if real else (lambda f0, f1: animar_flechas(bocanada, f0, f1, True)),
        "estelas": lambda f0, f1: mostrar(estelas, f0, f1),       # en estilo "plano" no hay estelas: no hace nada
        "chorro": lambda f0, f1: mostrar(chorros, f0, f1),
        "mostrar_aspa": lambda f0, f1: (sin_piso(f0, f1), mostrar(aspa_objs, f0, f1)),
        "girar_aspa": girar_aspa,
        "ala": lambda f0, f1: mostrar(ala_objs, f0, f1),
        "avion": lambda f0, f1: (mostrar(av_objs, f0, f1), sin_piso(f0, f1), luz_avion(f0, f1)),
        "sin_carcasa": sin_carcasa,
        "despiece": lambda f0, f1: despiece(f0, f1, "despiece"),
        "separado": lambda f0, f1: despiece(f0, f1, "separado"),
        "juntar": lambda f0, f1: despiece(f0, f1, "juntar"),
    }
    for etapa in ETAPAS:
        acciones["armar_" + etapa] = armar(etapa)
    for z in zonas:
        acciones["resaltar_" + z] = resaltar(z)

    def p(x, dz=0.0):
        return (x, 0.0, ZC + dz)

    def sigue(nombre, grupo, x, dz=0.0):  # ancla que viaja con su grupo en el despiece y el montaje
        o = bpy.data.objects.new("ancla_" + nombre, None)
        col.objects.link(o)
        o.parent = traslado[grupo]
        o.location = (x, 0.0, dz)
        return o

    anclas = {
        "motor": p(0.15), "entrada": p(-2.75), "ventilador": sigue("ventilador", "ventilador", -2.12),
        "gondola": p(-1.0, 1.9), "bypass": p(0.4, 1.2),
        "compresor_baja": sigue("compresor_baja", "compresor", -0.85),
        "compresor_alta": sigue("compresor_alta", "compresor", 0.05),
        "camara": sigue("camara", "camara", 0.85), "turbina_alta": sigue("turbina_alta", "turbina", 1.25),
        "turbina_baja": sigue("turbina_baja", "turbina", 1.8), "ejes": p(0.3),
        "separacion": p(-1.1), "tobera": sigue("tobera", "tobera", 2.6), "chorro": p(3.4),
        "aspa": (0.6, -3.0, 1.2), "aspa_agujeros": (0.6, -3.0, 1.45),
        "avion": (0.8, AV_Y, AV_Z - 0.2),             # centro del avión, para planos generales
        "ala": (0.9, -2.5, ZC + 2.7),                 # centro del ala sobre el motor, para planos generales
        "ruta_nucleo": p(0.6, 0.45),                  # salida del compresor de alta, a media altura del canal
        "ruta_bypass": p(2.3, 1.1),                   # salida del conducto de derivación, a media altura
    }
    resaltables = (zonas["ventilador"] + zonas["compresor_baja"] + zonas["compresor_alta"] + zonas["turbina_alta"]
                   + zonas["turbina_baja"] + zonas["ejes"] + zonas["camara"])
    return {"anclas": anclas, "acciones": acciones, "resaltar": resaltables,
            "zonas": zonas, "rotores": (rotor_baja, rotor_alta)}


def _ala_malla(col, mat, mat_pilon):
    """Ala de avión simple, en flecha, con perfil biselado (lente achatada) y el pilón que la une al motor por
    arriba, un poco adelantada. Coordenadas de la escena: el motor está en y = 0, z = ZC."""
    z0 = ZC + 2.75                                   # plano medio del ala sobre el motor
    est = [(-9.0, 1.7), (-5.5, 2.5), (-2.0, 3.4), (1.5, 4.2), (5.0, 5.0)]  # (y, cuerda): se ensancha hacia el fuselaje
    def borde(y):                                    # x del borde de ataque: en flecha hacia atrás en la punta
        return -0.9 - 0.52 * y
    ss = [(1 - math.cos(math.pi * k / 7)) / 2 for k in range(8)]
    v, c = [], []
    n = 2 * len(ss) - 2
    for y, ch in est:
        grueso = 0.1 * ch
        sup = [(borde(y) + s_ * ch, y, z0 + grueso * math.sin(math.pi * s_ ** 0.7) ** 0.8) for s_ in ss]
        inf = [(borde(y) + s_ * ch, y, z0 - 0.45 * grueso * math.sin(math.pi * s_ ** 0.7) ** 0.8) for s_ in ss]
        v += sup + inf[::-1][1:-1]
    for j in range(len(est) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            c.append((j * n + i, j * n + i2, (j + 1) * n + i2, (j + 1) * n + i))
    c += [tuple(range(n)), tuple(range(len(est) * n - n, len(est) * n))[::-1]]
    ala = _obj("ala", col, (v, c), [mat], suave=True)
    # pilón: lámina afilada desde el techo de la góndola hasta la panza del ala
    pv, pc = [], []
    perfil = [(-2.3, ZC + 1.95), (1.9, ZC + 1.62), (2.9, z0 - 0.12), (-0.6, z0 - 0.12)]
    for y in (-0.16, 0.16):
        pv += [(x, y, z) for x, z in perfil]
    pc = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    pilon = _obj("ala_pilon", col, (pv, pc), [mat_pilon])
    return [ala, pilon]


# ---- avión de pasajeros simple (bimotor): fuselaje, alas con diedro, empenaje; el motor 1 es el de la escena ----
AV_Y = 9.5          # eje del fuselaje, en y (el motor construido está en y = 0, y el segundo en y = 19)
AV_Z = ZC + 2.75 + 0.8   # altura del eje del fuselaje (ala baja)
AV_X0, AV_X1, AV_RAD = -21.0, 23.0, 2.4
AV_COLA = 8.0       # donde empieza a afinarse la cola


def _loft_lente(est, punto, ss, invertir=False):
    """Placa con perfil de lente achatada. est: [(posición a lo largo de la envergadura, cuerda, x del borde de
    ataque, espesor relativo)]; punto(pos, x, t) da el punto 3D (t = desplazamiento del grosor)."""
    v, c = [], []
    n = 2 * len(ss) - 2
    for pos, ch, xle, gr in est:
        sup = [punto(pos, xle + s_ * ch, gr * ch * math.sin(math.pi * s_ ** 0.7) ** 0.8) for s_ in ss]
        inf = [punto(pos, xle + s_ * ch, -0.45 * gr * ch * math.sin(math.pi * s_ ** 0.7) ** 0.8) for s_ in ss]
        v += sup + inf[::-1][1:-1]
    for j in range(len(est) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            c.append((j * n + i, j * n + i2, (j + 1) * n + i2, (j + 1) * n + i))
    c += [tuple(range(n)), tuple(range(len(est) * n - n, len(est) * n))[::-1]]
    if invertir:
        c = [f[::-1] for f in c]
    return v, c


def _fuselaje_geo(anillo=64):
    """Tubo con nariz redondeada y cola que se afina hacia arriba. Devuelve (vértices, caras, línea de ventanillas)."""
    R, ln, xc = AV_RAD, 7.0, AV_COLA
    xs = []
    xs += [AV_X0 + ln * (1 - math.cos(math.pi / 2 * k / 16)) ** 1.0 for k in range(17)]
    xs += [AV_X0 + ln + (xc - AV_X0 - ln) * k / 4 for k in range(1, 4)]
    lt = AV_X1 - xc
    xs += [xc + lt * k / 18 for k in range(19)]
    v, c = [], []
    for x in xs:
        if x < AV_X0 + ln:
            u = (x - AV_X0) / ln
            r, dz = R * math.sqrt(max(1 - (1 - u) ** 2.3, 0.0)), -0.35 * R * (1 - u) ** 2
        elif x <= xc:
            r, dz = R, 0.0
        else:
            u = (x - xc) / lt
            r, dz = R * (1 - 0.84 * u ** 1.5), 3.4 * u ** 2.2
        r = max(r, 0.012)
        for j in range(anillo):
            f = math.tau * j / anillo
            v.append((x, AV_Y + r * math.cos(f), AV_Z + dz + r * 0.97 * math.sin(f)))
    for k in range(len(xs) - 1):
        for j in range(anillo):
            j2 = (j + 1) % anillo
            c.append((k * anillo + j, k * anillo + j2, (k + 1) * anillo + j2, (k + 1) * anillo + j))
    c += [tuple(range(anillo))[::-1], tuple(range(len(xs) * anillo - anillo, len(xs) * anillo))]
    wv, wc = [], []
    for lado in (0.305, math.pi - 0.305):
        for dz_ in (-0.022, 0.022):
            for x in (-13.0, 6.5):
                f = lado + (dz_ if lado < 1 else -dz_)
                wv.append((x, AV_Y + (R + 0.006) * math.cos(f), AV_Z + (R + 0.006) * 0.97 * math.sin(f)))
        b = len(wv) - 4
        wc.append((b, b + 1, b + 3, b + 2))
    return v, c, wv, wc


def _avion_geo():
    """Alas (con diedro ligero), estabilizador horizontal y deriva. Las alas entran en el fuselaje."""
    ss = [(1 - math.cos(math.pi * k / 10)) / 2 for k in range(11)]
    est = [(-9.0, 1.7), (-5.5, 2.5), (-2.0, 3.4), (1.5, 4.2), (5.0, 5.0), (7.5, 5.9), (10.5, 6.8)]
    e = [(y, ch, -0.9 - 0.52 * y, 0.1) for y, ch in est]
    ala_i = _loft_lente(e, lambda y, x, t: (x, y, ZC + 2.75 - 0.05 * y + t), ss)
    ala_d = _loft_lente(e, lambda y, x, t: (x, 2 * AV_Y - y, ZC + 2.75 - 0.05 * y + t), ss, invertir=True)
    zc_cola = lambda x: AV_Z + 3.4 * max((x - AV_COLA) / (AV_X1 - AV_COLA), 0.0) ** 2.2
    xh = 12.5
    eh = [(sp, ch, xh + 0.7 * sp, 0.07) for sp, ch in ((0.0, 4.6), (2.5, 3.5), (5.0, 2.5), (7.2, 1.6))]
    zh = zc_cola(xh + 2) + 0.15
    est_i = _loft_lente(eh, lambda sp, x, t: (x, AV_Y - sp, zh + 0.06 * sp + t), ss)
    est_d = _loft_lente(eh, lambda sp, x, t: (x, AV_Y + sp, zh + 0.06 * sp + t), ss, invertir=True)
    z_raiz = AV_Z + 3.4 * 0.45 ** 2.2 + 1.2
    ev = [(0.0, 7.0, 8.2, 0.07), (2.5, 6.0, 8.2 + 2.2, 0.065), (5.0, 4.7, 8.2 + 4.4, 0.06), (7.0, 3.4, 8.2 + 6.4, 0.055)]
    deriva = _loft_lente(ev, lambda sp, x, t: (x, AV_Y + t, z_raiz + sp), ss)
    return {"ala_i": ala_i, "ala_d": ala_d, "est_i": est_i, "est_d": est_d, "deriva": deriva}


def _aspa_hueca(col, efectos_pos, real=False):
    """Aspa de turbina grande, cortada a lo largo: se ve el interior con tres canales de aire de
    enfriamiento (cian) y la hilera de agujeritos de la película de aire en el borde de ataque."""
    raiz = bpy.data.objects.new("aspa_hueca", None)
    col.objects.link(raiz)
    raiz.location = efectos_pos
    raiz.rotation_mode = "XYZ"
    cuerpo_m = _mat("tf_aspa_cuerpo", (0.9, 0.62, 0.42), 0.55, 0.3, brillo=False)
    corte_m = _mat("tf_aspa_corte", (0.5, 0.56, 0.68), 0.0, 0.6, brillo=False)
    if real:
        cuerpo_m, corte_m = _aspa_materiales_real()
    canal_m = _emisivo("tf_aspa_canal", (0.2, 0.9, 1.0), 3.5)
    rcan = 0.007 if real else 0.016
    hoyo_m = _mat("tf_aspa_hoyo", (0.01, 0.01, 0.02), 0.0, 0.8, brillo=False)
    ALTO, CUERDA, GRUESO, NS, NU = 0.9, 0.42, (0.05 if real else 0.15), (12 if real else 7), (19 if real else 9)

    TS = [0, .06, .12, .2, .28, .36, .44, .52, .6, .68, .75, .81, .86, .90, .93, .96, .98, .995, 1.0] if real else [j / (NS - 1) for j in range(NS)]
    NS = len(TS)

    def sec(t):  # parámetros de la estación t (0 raíz, 1 punta): ancho, giro, desplazamiento
        f = 1.0 if (not real or t < 0.82) else math.sqrt(max(1 - ((t - 0.82) / 0.18) ** 2 * 0.92, 0.0))
        return CUERDA * (1 - 0.3 * t) * f, math.radians((45 if real else 32) * t), (0.12 if real else 0.08) * t

    def punto(t, u, y):
        ch, giro, dx = sec(t)
        X, Y = u * ch, y + (0.85 * (0.25 - u * u) * ch if real else 0.0)  # real: combado
        return (X * math.cos(giro) - Y * math.sin(giro) + dx, X * math.sin(giro) + Y * math.cos(giro), ALTO * t)

    def espesor(u):
        return GRUESO * (max(0.0, 1 - (2 * u) ** 2) ** 0.6) + 0.006

    sup = [(-0.5 + k / (NU - 1)) for k in range(NU)]
    lazo = [("t", u) for u in sup] + [("b", u) for u in reversed(sup)]
    n = len(lazo)
    v, c, idx = [], [], []
    for j in range(NS):
        t = TS[j]
        for tipo, u in lazo:
            v.append(punto(t, u, espesor(u) if tipo == "t" else 0.0))
    for j in range(NS - 1):
        for i in range(n):
            i2 = (i + 1) % n
            c.append((j * n + i, j * n + i2, (j + 1) * n + i2, (j + 1) * n + i))
            idx.append(1 if lazo[i][0] == "b" and lazo[i2][0] == "b" else 0)
    c += [tuple(range(n)), tuple(range((NS - 1) * n, NS * n))[::-1]]
    idx += [0, 0]
    objs = [_obj("aspa_hueca_cuerpo", col, (v, c), [cuerpo_m, corte_m], padre=raiz, idx=idx, pos=(0, 0, 0), suave=real)]
    objs[0].location = (0, 0, 0)
    # canales internos: tres tubos sobre el plano de corte
    tv, tc = [], []
    for k, u in enumerate((-0.28, 0.0, 0.27)):
        base = len(tv)
        for j in range(NS):
            t = TS[j]
            cx, cy, cz = punto(t, u, 0.0)
            for q in range(8):
                a = math.tau * q / 8
                tv.append((cx + rcan * math.cos(a), cy + rcan * math.sin(a), cz))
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
    if real:  # raíz en forma de pino: plataforma y tres pares de dientes que se angostan hacia abajo
        mitad = [(0.22, 0.0), (0.22, -0.02), (0.15, -0.02), (0.18, -0.05), (0.11, -0.05), (0.14, -0.085),
                 (0.07, -0.085), (0.09, -0.12)]
        perfil = mitad + [(-x, z) for x, z in reversed(mitad)]
        m_ = len(perfil)
        pv = [(x, y, z) for y in (-0.06, 0.12) for x, z in perfil]
        pc = [tuple(range(m_)), tuple(range(2 * m_ - 1, m_ - 1, -1))]
        pc += [(i, (i + 1) % m_, m_ + (i + 1) % m_, m_ + i) for i in range(m_)]
    objs.append(_obj("aspa_hueca_pie", col, (pv, pc), [_mat("tf_aspa_pie", (0.03, 0.03, 0.035), 0.9, 0.5, brillo=False) if real else corte_m], suave=False, padre=raiz, pos=(0, 0, 0)))
    if real:  # el aspa al rojo alumbra un poco su alrededor; se oculta con ella
        luz = bpy.data.objects.new("luz_aspa", bpy.data.lights.new("luz_aspa", "POINT"))
        luz.data.energy, luz.data.color, luz.data.shadow_soft_size = 0, (1.0, 0.35, 0.08), 0.1
        luz.parent = raiz
        luz.location = (0.35, -0.7, 0.6)
        col.objects.link(luz)
        objs.append(luz)
        # telón oscuro detrás del aspa: tapa el motor, que queda al fondo de la toma
        tel = bpy.data.objects.new("telon_aspa", bpy.data.meshes.new("telon_aspa"))
        tel.data.from_pydata([(-60, -2.5, -2), (60, -2.5, -2), (60, -2.5, 30), (-60, -2.5, 30)], [], [(0, 1, 2, 3)])
        tm = bpy.data.materials.new("tf_telon")
        tn = tm.node_tree
        tn.nodes.clear()
        te = tn.nodes.new("ShaderNodeEmission")
        te.inputs["Color"].default_value = (0.006, 0.008, 0.012, 1)
        tn.links.new(te.outputs[0], tn.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
        tel.data.materials.append(tm)
        col.objects.link(tel)
        for prop in ("visible_shadow", "visible_diffuse", "visible_glossy"):
            if hasattr(tel, prop):
                setattr(tel, prop, False)
        objs.append(tel)
    return objs, raiz
