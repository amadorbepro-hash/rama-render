"""Piezas del "viaje hacia dentro" del video 03 (prueba del 2026-12-14): del teléfono a las láminas y a los átomos.

No es una máquina de ficha (no tiene construir): son funciones sueltas que usa render/escenas/prueba_viaje.py.
Reusa materiales, luces, compositor y mallas de bateria_telefono.py sin tocarlo. Unidades "de cuento":
fuera del cuarto, cada escena trae su propia escala (láminas ~1 m, átomos ~0.2 m) y su cámara.

  mundo()          fondo azul noche con "tiras de softbox" para que el metal tenga qué reflejar
  placa()          placa de circuito grande (chips, blindajes, trazas de oro, tornillos): fondo desenfocado y pista de cobre
  hexa_capa()      una hoja de grafito: átomos de carbono en panal + enlaces
  camara()         cámara con claves, mirada animada y profundidad de campo
  bandada()        muchas esferas que se mueven en línea (electrones, iones)
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import bateria_telefono as bt

AZUL = (0.25, 0.55, 1.0)
CIAN = (0.30, 0.90, 1.0)
AMBAR = (1.0, 0.55, 0.20)


# ---------------------------------------------------------------- materiales
def mat(nombre, color, metal=0.0, rug=0.5, emi=None, emi_f=0.0, bump=None):
    """Principled con ruido opcional en la normal: bump=(escala, fuerza)."""
    m = bt._mat(nombre, color, metal, rug, emi=emi, emi_f=emi_f)
    if bump:
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        ru = nt.nodes.new("ShaderNodeTexNoise")
        ru.inputs["Scale"].default_value = bump[0]
        ru.inputs["Detail"].default_value = 8.0
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump[1]
        bp.inputs["Distance"].default_value = 0.02
        nt.links.new(ru.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _sep():
    """Separador: membrana translúcida azul pálida."""
    m = mat("m_sep", (0.10, 0.22, 0.55), 0.0, 0.25, emi=(0.04, 0.18, 1.0), emi_f=0.45)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Alpha"].default_value = 0.75
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    return m


def _litio():
    """Esfera de litio con volumen: borde luminoso y centro azul profundo (con emisión pareja, de cerca era un disco plano)."""
    m = bt._emisivo("m_li", (0.03, 0.22, 1.0), 4.5)
    nt = m.node_tree
    em = next(n for n in nt.nodes if n.type == "EMISSION")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    ma = nt.nodes.new("ShaderNodeMath")
    ma.operation = "MULTIPLY_ADD"
    ma.inputs[1].default_value, ma.inputs[2].default_value = 4.2, 0.7
    nt.links.new(lw.outputs["Facing"], ma.inputs[0])
    nt.links.new(ma.outputs[0], em.inputs["Strength"])
    return m


def mats():
    """Los materiales del viaje, creados una vez por escena."""
    return {
        "cobre": mat("m_cobre", (0.95, 0.42, 0.24), 1.0, 0.13, bump=(60, 0.008)),
        "alu": mat("m_alu", (0.70, 0.78, 0.92), 1.0, 0.12, bump=(70, 0.006)),
        "grafito": mat("m_grafito", (0.02, 0.022, 0.03), 0.55, 0.45, bump=(500, 0.6)),
        "negro": mat("m_negro", (0.008, 0.008, 0.012), 0.35, 0.50, bump=(500, 0.6)),
        "plata": mat("m_plata", (0.86, 0.88, 0.92), 1.0, 0.20, bump=(40, 0.03)),
        "sep": _sep(),
        "li": _litio(),
        "e": bt._emisivo("m_e", (0.05, 0.85, 1.0), 14.0),
        "carbono": mat("m_carbono", (0.020, 0.026, 0.042), 0.9, 0.30),
        "enlace": mat("m_enlace", (0.30, 0.34, 0.42), 1.0, 0.30),
        "oxido": mat("m_oxido", (0.035, 0.03, 0.09), 1.0, 0.16, bump=(50, 0.03)),
    }


MODO_FICHA = [False]   # True cuando lo usa una ficha: no toca el mundo ni crea cámara (lo hace desde_ficha)


def tiras_locales(col, esc=1.0):
    """Tiras de luz (paneles de área) que el metal refleja: sustituyen a las tiras del mundo en modo ficha."""
    return [bt._luz(col, nombre, "AREA", pos, f * 130 * esc, color, apunta=(0, 0, 0.3), tam=tam, forma=True)
            for nombre, pos, tam, color, f in (("tira_azul", (9.0, -3.0, 3.0), (1.4, 12.0), (0.30, 0.55, 1.0), 7.0),
                                               ("tira_ambar", (-8.0, -5.0, 6.0), (1.2, 10.0), (1.0, 0.55, 0.22), 5.0),
                                               ("tira_fria", (0.0, 9.0, 6.0), (10.0, 1.0), (0.75, 0.85, 1.0), 4.0))]


# ---------------------------------------------------------------- mundo, escena, cámara
def mundo(sc, base=(0.004, 0.008, 0.022), fuerza=1.0, tiras=None):
    """Mundo con dos 'softbox' en tira (azul frío y ámbar) sobre un fondo azul noche muy oscuro: el metal los refleja."""
    if MODO_FICHA[0]:
        return None
    w = bpy.data.worlds.new("w_micro")
    sc.world = w
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    tiras = tiras or (((0.30, 0.55, 1.0), 6.0, "X", 0.55, 0.14), ((1.0, 0.55, 0.22), 4.0, "Z", -0.45, 0.12),
                      ((0.75, 0.85, 1.0), 3.0, "Y", 0.6, 0.08), ((1.0, 0.7, 0.4), 3.0, "X", -0.7, 0.07))
    col_total = None
    for k, (color, f, eje, centro, ancho) in enumerate(tiras):
        # banda estrecha: 1 donde |coord - centro| < ancho
        d = bt._math(nt, "SUBTRACT", sp.outputs[eje], centro)
        a = bt._math(nt, "ABSOLUTE", d.outputs[0])
        c = bt._math(nt, "LESS_THAN", a.outputs[0], ancho)
        suav = bt._math(nt, "MULTIPLY", c.outputs[0], f)
        rgb = nt.nodes.new("ShaderNodeMix")
        rgb.data_type = "RGBA"
        rgb.inputs["Factor"].default_value = 1.0
        rgb.inputs["A"].default_value = (0, 0, 0, 1)
        rgb.inputs["B"].default_value = (*color, 1)
        nt.links.new(c.outputs[0], rgb.inputs["Factor"])
        esc = nt.nodes.new("ShaderNodeMix")
        esc.data_type = "RGBA"
        esc.blend_type = "MULTIPLY"
        esc.inputs["Factor"].default_value = 1.0
        nt.links.new(rgb.outputs["Result"], esc.inputs["A"])
        esc.inputs["B"].default_value = (f, f, f, 1)
        if col_total is None:
            col_total = esc.outputs["Result"]
        else:
            suma = nt.nodes.new("ShaderNodeMix")
            suma.data_type = "RGBA"
            suma.blend_type = "ADD"
            suma.inputs["Factor"].default_value = 1.0
            nt.links.new(col_total, suma.inputs["A"])
            nt.links.new(esc.outputs["Result"], suma.inputs["B"])
            col_total = suma.outputs["Result"]
    base_n = nt.nodes.new("ShaderNodeMix")
    base_n.data_type = "RGBA"
    base_n.blend_type = "ADD"
    base_n.inputs["Factor"].default_value = 1.0
    base_n.inputs["B"].default_value = (*base, 1)
    nt.links.new(col_total, base_n.inputs["A"])
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = fuerza
    nt.links.new(base_n.outputs["Result"], bg.inputs["Color"])
    # la cámara ve un fondo azul noche; solo los reflejos y la luz ambiental ven las tiras (si no, el fondo se ve como una pared blanca)
    lp = nt.nodes.new("ShaderNodeLightPath")
    fondo = nt.nodes.new("ShaderNodeBackground")
    fondo.inputs["Color"].default_value = (*base, 1)
    fondo.inputs["Strength"].default_value = 1.0
    mz = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mz.inputs[0])
    nt.links.new(bg.outputs[0], mz.inputs[1])
    nt.links.new(fondo.outputs[0], mz.inputs[2])
    sal = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(mz.outputs[0], sal.inputs[0])
    return w


def preparar(sc, pct=33.333, muestras=16, fps=24, raytracing=False):
    motores = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in motores else "BLENDER_EEVEE"
    sc.render.fps = fps
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = int(round(pct))
    sc.eevee.taa_render_samples = muestras
    for att, val in (("shadow_ray_count", 2), ("shadow_step_count", 8), ("use_raytracing", raytracing)):
        try:
            setattr(sc.eevee, att, val)
        except (AttributeError, TypeError):
            pass
    sc.render.image_settings.file_format = "PNG"


def acabado(sc):
    """Mismo etalonaje y look de contraste que luz_cine del video 03."""
    bt._etalonaje(sc)
    for nombre in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = nombre
            break
        except TypeError:
            pass


def luz(col, nombre, pos, energia, color, apunta, tam=1.0, forma=None, corte=None):
    return bt._luz(col, nombre, "AREA", pos, energia, color, apunta=apunta, tam=(tam, tam) if forma is None else tam,
                   forma=forma, corte=corte)


def camara(sc, claves, lente=35, fstop=None, clip=0.02, nombre="cam"):
    """claves: [(cuadro, (x, y, z) de la cámara, (x, y, z) de lo que mira)]. Devuelve la cámara; la deja activa."""
    if MODO_FICHA[0]:
        return None
    mira = bpy.data.objects.new(nombre + "_mira", None)
    sc.collection.objects.link(mira)
    datos = bpy.data.cameras.new(nombre)
    datos.lens, datos.clip_start, datos.clip_end = lente, clip, 400
    cam = bpy.data.objects.new(nombre, datos)
    sc.collection.objects.link(cam)
    for f, p, t in claves:
        cam.location, mira.location = p, t
        cam.keyframe_insert("location", frame=f)
        mira.keyframe_insert("location", frame=f)
    k = cam.constraints.new("TRACK_TO")
    k.target, k.track_axis, k.up_axis = mira, "TRACK_NEGATIVE_Z", "UP_Y"
    if fstop:
        datos.dof.use_dof = True
        datos.dof.focus_object = mira
        datos.dof.aperture_fstop = fstop
    sc.camera = cam
    return cam


def lineal(o, prop="location"):
    ac = o.animation_data.action if o.animation_data else None
    if not ac:
        return
    for fc in bt._curvas(ac):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def esfera(nombre, col, r, material, seg=(10, 6), pos=(0, 0, 0), suave=True):
    bm = bmesh.new()
    bt._bm_esfera(bm, (0, 0, 0), r, seg=seg)
    return bt._objeto(nombre, col, bm, [material], suave=suave, pos=pos)


def bandada(nombre, col, material, r, puntos, rutas, f_ini, v, fps=24, seg=(8, 5), fin_en=None):
    """Esferas que recorren rutas: rutas = lista de listas de (x, y, z); v = unidades por segundo.
    Cada esfera: [(retraso en cuadros, ruta)]. 'puntos' = lista de (retraso_cuadros, ruta_idx)."""
    lista = []
    for i, (retraso, ruta) in enumerate(puntos):
        o = esfera(f"{nombre}_{i}", col, r, material, seg)
        pts = rutas[ruta]
        t = f_ini + retraso
        o.location = pts[0]
        o.keyframe_insert("location", frame=t)
        for a, b in zip(pts, pts[1:]):
            t += (Vector(b) - Vector(a)).length / v * fps
            o.location = b
            o.keyframe_insert("location", frame=round(t))
        lineal(o)
        lista.append(o)
    return lista


# ---------------------------------------------------------------- hoja de grafito
def hexa_capa(col, nombre, d, ancho, largo, z, mat_a, mat_e, desfase=(0.0, 0.0), centro=(0.0, 0.0)):
    """Panal de carbono (enlace d): átomos como esferas metálicas oscuras y enlaces claros. Rectángulo ancho x largo."""
    a1, a2 = Vector((1.5 * d, 0.866 * d)), Vector((1.5 * d, -0.866 * d))
    xs, ys = ancho / 2, largo / 2
    cx, cy = centro
    dentro = lambda p: abs(p.x - cx) <= xs and abs(p.y - cy) <= ys  # noqa: E731
    atomos, enlaces = {}, []
    n = int(max(ancho, largo) / d) + 4
    ofs = Vector(desfase)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            A = a1 * i + a2 * j + ofs
            B = A + Vector((d, 0))
            if dentro(A):
                atomos[(round(A.x, 4), round(A.y, 4))] = A
            if dentro(B):
                atomos[(round(B.x, 4), round(B.y, 4))] = B
            for vec in (Vector((d, 0)), Vector((-0.5 * d, -0.866 * d)), Vector((-0.5 * d, 0.866 * d))):
                Bn = A + vec
                if dentro(A) and dentro(Bn):
                    enlaces.append((A, Bn))
    # sin bmesh.ops por átomo (con miles era cuadrático: 4 minutos): plantillas de esfera y cilindro copiadas a mano
    seg_u, seg_v = 9, 5
    pl_v, pl_f = [(0.0, 0.0, 1.0)], []
    for j in range(1, seg_v):
        th = math.pi * j / seg_v
        for i in range(seg_u):
            ph = math.tau * i / seg_u
            pl_v.append((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    pl_v.append((0.0, 0.0, -1.0))
    for i in range(seg_u):
        pl_f.append((0, 1 + i, 1 + (i + 1) % seg_u))
    for j in range(seg_v - 2):
        for i in range(seg_u):
            a0, a1 = 1 + j * seg_u + i, 1 + j * seg_u + (i + 1) % seg_u
            pl_f.append((a0, a1, a1 + seg_u, a0 + seg_u))
    ult = 1 + (seg_v - 1) * seg_u
    for i in range(seg_u):
        pl_f.append((ult, 1 + (seg_v - 2) * seg_u + (i + 1) % seg_u, 1 + (seg_v - 2) * seg_u + i))
    ra_v, ra_f = [], []
    r = d * 0.27
    for p in atomos.values():
        base = len(ra_v)
        ra_v += [(p.x + r * x, p.y + r * y, z + r * zz) for x, y, zz in pl_v]
        ra_f += [tuple(base + k for k in f) for f in pl_f]
    me = bpy.data.meshes.new(nombre + "_at")
    me.from_pydata(ra_v, [], ra_f)
    me.materials.append(mat_a)
    for f in me.polygons:
        f.use_smooth = True
    ra = bpy.data.objects.new(nombre + "_at", me)
    col.objects.link(ra)
    lados = 6
    re_v, re_f = [], []
    rb = d * 0.085
    for A, B in enlaces:
        v = Vector((B.x - A.x, B.y - A.y, 0))
        ln = v.length
        u = v.normalized()
        w = Vector((-u.y, u.x, 0))
        base = len(re_v)
        for k in range(lados):
            ang = math.tau * k / lados
            off = w * (rb * math.cos(ang)) + Vector((0, 0, rb * math.sin(ang)))
            re_v.append((A.x + off.x, A.y + off.y, z + off.z))
            re_v.append((B.x + off.x, B.y + off.y, z + off.z))
        for k in range(lados):
            k2 = (k + 1) % lados
            re_f.append((base + 2 * k, base + 2 * k + 1, base + 2 * k2 + 1, base + 2 * k2))
    me2 = bpy.data.meshes.new(nombre + "_en")
    me2.from_pydata(re_v, [], re_f)
    me2.materials.append(mat_e)
    for f in me2.polygons:
        f.use_smooth = True
    re = bpy.data.objects.new(nombre + "_en", me2)
    col.objects.link(re)
    return ra, re


# ---------------------------------------------------------------- placa de circuito grande
def placa(col, nombre, centro, ancho, largo, semilla=5, z=0.0, tono=1.0):
    """Placa de circuito con trazas de oro, chips con patas, blindajes, componentes y tornillos. Unidades de la escena."""
    rnd = random.Random(semilla)
    cx, cy = centro
    pcb = mat(nombre + "_pcb", (0.004, 0.035, 0.040), 0.35, 0.30, bump=(300, 0.04))
    oro = mat(nombre + "_oro", (0.95 * tono, 0.66 * tono, 0.24 * tono), 1.0, 0.22)
    chip = mat(nombre + "_chip", (0.012, 0.012, 0.016), 0.30, 0.30)
    escudo = mat(nombre + "_escudo", (0.75 * tono, 0.78 * tono, 0.84 * tono), 1.0, 0.26, bump=(200, 0.05))
    ceram = mat(nombre + "_ceram", (0.16 * tono, 0.10 * tono, 0.05 * tono), 0.2, 0.45)
    flex = mat(nombre + "_flex", (0.92, 0.45, 0.07), 0.0, 0.4)
    mats_ = [pcb, oro, chip, escudo, ceram, flex]
    bm = bmesh.new()
    bt._bm_caja(bm, (cx, cy, z - 0.03), (ancho, largo, 0.06), 0, 0.01)
    x0, x1, y0, y1 = cx - ancho / 2, cx + ancho / 2, cy - largo / 2, cy + largo / 2
    ocupado = []

    def libre(x, y, r):
        return all((x - ox) ** 2 + (y - oy) ** 2 > (r + orr) ** 2 for ox, oy, orr in ocupado)
    # trazas de oro (pistas con codos de 45 grados)
    w, h = ancho * 0.0035, 0.010
    for _ in range(int(ancho * largo * 5)):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        dx, dy = rnd.choice(((1, 0), (0, 1)))
        for _ in range(rnd.randint(2, 5)):
            ln = rnd.uniform(0.3, 1.6) * ancho * 0.12
            sx, sy = dx * ln, dy * ln
            if x0 < x + sx < x1 and y0 < y + sy < y1:
                bt._bm_caja(bm, (x + sx / 2, y + sy / 2, z + h / 2), (abs(sx) + w if dx else w, abs(sy) + w if dy else w, h), 1)
                x, y = x + sx, y + sy
            dx, dy = (dy, dx) if rnd.random() < 0.5 else (dx, dy)
    # blindajes metálicos con escalón
    for _ in range(max(3, int(ancho * largo * 0.18))):
        lx, ly = rnd.uniform(ancho * 0.09, ancho * 0.17), rnd.uniform(largo * 0.09, largo * 0.17)
        x, y = rnd.uniform(x0 + lx, x1 - lx), rnd.uniform(y0 + ly, y1 - ly)
        r = max(lx, ly) * 0.6
        if not libre(x, y, r):
            continue
        bt._bm_caja(bm, (x, y, z + 0.05), (lx, ly, 0.10), 3, 0.012)
        bt._bm_caja(bm, (x, y, z + 0.105), (lx * 0.78, ly * 0.78, 0.012), 3, 0.004)
        ocupado.append((x, y, r))
    # chips con patas y marca
    for _ in range(max(4, int(ancho * largo * 0.35))):
        lx = ly = rnd.uniform(ancho * 0.05, ancho * 0.13)
        x, y = rnd.uniform(x0 + lx, x1 - lx), rnd.uniform(y0 + ly, y1 - ly)
        r = lx * 0.75
        if not libre(x, y, r):
            continue
        bt._bm_caja(bm, (x, y, z + 0.03), (lx, ly, 0.06), 2, 0.006)
        bt._bm_cil(bm, (x - lx * 0.3, y + ly * 0.3, z + 0.063), lx * 0.05, 0.004, lados=10, mi=3)
        for k in range(6):
            t = (k / 5 - 0.5) * lx * 0.8
            for s in (-1, 1):
                bt._bm_caja(bm, (x + t, y + s * (ly / 2 + lx * 0.04), z + 0.012), (lx * 0.06, lx * 0.12, 0.012), 1)
                bt._bm_caja(bm, (x + s * (lx / 2 + lx * 0.04), y + t, z + 0.012), (lx * 0.12, lx * 0.06, 0.012), 1)
        ocupado.append((x, y, r))
    # pasivos diminutos
    s = ancho * 0.0065
    for _ in range(int(ancho * largo * 28)):
        x, y = rnd.uniform(x0 + s, x1 - s), rnd.uniform(y0 + s, y1 - s)
        if not libre(x, y, s):
            continue
        rot = rnd.choice((0.0, 90.0))
        mi = 4 if rnd.random() < 0.6 else 2
        bt._bm_caja(bm, (x, y, z + 0.016), (s * 1.8, s, 0.032), mi, 0.003, rot)
        ocupado.append((x, y, s))
    # tornillos
    for sx, sy in ((x0 + ancho * 0.05, y0 + largo * 0.07), (x1 - ancho * 0.05, y0 + largo * 0.07),
                   (x0 + ancho * 0.05, y1 - largo * 0.07), (x1 - ancho * 0.05, y1 - largo * 0.07)):
        bt._bm_cil(bm, (sx, sy, z + 0.02), ancho * 0.018, 0.04, lados=16, mi=3)
        bt._bm_caja(bm, (sx, sy, z + 0.042), (ancho * 0.026, ancho * 0.005, 0.006), 2)
        bt._bm_caja(bm, (sx, sy, z + 0.042), (ancho * 0.005, ancho * 0.026, 0.006), 2)
    # cable plano naranja con su conector
    bt._bm_caja(bm, (cx + ancho * 0.1, y1 - largo * 0.12, z + 0.03), (ancho * 0.30, largo * 0.07, 0.01), 5)
    bt._bm_caja(bm, (cx - ancho * 0.07, y1 - largo * 0.12, z + 0.045), (ancho * 0.06, largo * 0.10, 0.05), 3, 0.005)
    return bt._objeto(nombre, col, bm, mats_, suave=False)


# ---------------------------------------------------------------- hoja con recubrimiento
def lamina(nombre, col, M, tipo, ancho, largo, pos, rot=(0, 0, 0), esp=0.010, rec=0.016, pestana=True, curva=0.0):
    """Lámina de electrodo: metal + recubrimiento a las dos caras + pestaña de metal desnudo arriba.
    tipo 'anodo' = cobre + grafito; 'catodo' = aluminio + recubrimiento negro. Se centra en su origen; largo en y."""
    metal = M["cobre"] if tipo == "anodo" else M["alu"]
    capa = M["grafito"] if tipo == "anodo" else M["negro"]
    R = bt._empty(nombre, col, pos)
    R.rotation_euler = rot
    bt._cajas(nombre + "_metal", col, [metal], [((0, 0, 0), (ancho, largo, esp), 0, 0.004)], R)
    alto = largo * (0.74 if pestana else 1.0)
    bt._cajas(nombre + "_rec", col, [capa], [((0, -(largo - alto) / 2, esp / 2 + rec / 2), (ancho * 0.97, alto * 0.98, rec), 0, 0.005),
                                              ((0, -(largo - alto) / 2, -esp / 2 - rec / 2), (ancho * 0.97, alto * 0.98, rec), 0, 0.005)], R)
    if pestana:
        bt._cajas(nombre + "_pest", col, [metal], [((ancho * 0.25, largo / 2 + largo * 0.06, 0), (ancho * 0.22, largo * 0.14, esp), 0, 0.003)], R)
    if curva:   # una hoja de papel metálico no es una tabla: se curva y así recoge degradados de luz
        for o in R.children:
            sub = o.modifiers.new("sub", "SUBSURF")
            sub.subdivision_type, sub.levels, sub.render_levels = "SIMPLE", 4, 4
            bd = o.modifiers.new("curva", "SIMPLE_DEFORM")
            bd.deform_method, bd.deform_axis, bd.angle = "BEND", "X", math.radians(curva)
    return R
