"""Lugar CARRETERA del video 04: carretera recta de dos carriles en un pastizal seco, al atardecer, que termina en un muro.

Todo en una colección aparte (no en `col`): el modo rayos X solo toca el auto. Metros, el muro con su cara en y = -2.40
(el auto mira hacia -Y), la carretera se extiende hacia +Y más de 300 m.
"""
import math
import os
import random

import bpy
from mathutils import Vector

from maquinas import choque_comun as C

Y_MURO = -2.385           # cara del muro que ve el auto
SOL_ELEV = 11.0           # grados
SOL_AZ = 130.0            # grados hacia -X desde -Y


# ------------------------------------------------------------------------------------------ materiales
def _nodos(m):
    nt = m.node_tree
    return nt, C._bsdf(m)


def _mat_asfalto():
    m = C.mat("via_asfalto", (0.035, 0.036, 0.040), rug=0.88)
    nt, b = _nodos(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 3.0
    ruido.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], ruido.inputs["Vector"])
    grano = nt.nodes.new("ShaderNodeTexNoise")
    grano.inputs["Scale"].default_value = 260.0
    grano.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], grano.inputs["Vector"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 0.55
    deform = nt.nodes.new("ShaderNodeTexNoise")        # tuerce las grietas: nada de baldosas
    deform.inputs["Scale"].default_value = 1.7
    deform.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], deform.inputs["Vector"])
    suma_v = nt.nodes.new("ShaderNodeVectorMath")
    suma_v.operation = "ADD"
    nt.links.new(tc.outputs["Object"], suma_v.inputs[0])
    nt.links.new(deform.outputs["Color"], suma_v.inputs[1])
    nt.links.new(suma_v.outputs[0], vor.inputs["Vector"])
    grieta = nt.nodes.new("ShaderNodeMapRange")
    grieta.inputs["From Min"].default_value = 0.0
    grieta.inputs["From Max"].default_value = 0.007
    grieta.inputs["To Min"].default_value = 0.0
    grieta.inputs["To Max"].default_value = 1.0
    nt.links.new(vor.outputs["Distance"], grieta.inputs["Value"])
    # color: asfalto con manchas y grietas más oscuras; dos huellas de rueda más lisas y oscuras
    mezcla = nt.nodes.new("ShaderNodeMix")
    mezcla.data_type = "RGBA"
    mezcla.inputs[6].default_value = (0.020, 0.021, 0.025, 1)
    mezcla.inputs[7].default_value = (0.060, 0.060, 0.066, 1)
    nt.links.new(ruido.outputs["Fac"], mezcla.inputs[0])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    # líneas: |x| < 0.12 alrededor de +-0.14 (doble amarilla), |x| ~ 2.85 (bordes blancos)
    def banda(centro, ancho):
        a = nt.nodes.new("ShaderNodeMath")
        a.operation = "SUBTRACT"
        a.inputs[1].default_value = centro
        nt.links.new(sep.outputs["X"], a.inputs[0])
        v = nt.nodes.new("ShaderNodeMath")
        v.operation = "ABSOLUTE"
        nt.links.new(a.outputs[0], v.inputs[0])
        r = nt.nodes.new("ShaderNodeMath")
        r.operation = "LESS_THAN"
        r.inputs[1].default_value = ancho
        nt.links.new(v.outputs[0], r.inputs[0])
        return r
    desgaste = nt.nodes.new("ShaderNodeMath")       # la pintura se despostilla con ruido de grano
    desgaste.operation = "GREATER_THAN"
    desgaste.inputs[1].default_value = 0.46
    nt.links.new(grano.outputs["Fac"], desgaste.inputs[0])
    am1, am2 = banda(-0.115, 0.055), banda(0.115, 0.055)
    bl1, bl2 = banda(-2.80, 0.075), banda(2.80, 0.075)
    suma_a = nt.nodes.new("ShaderNodeMath")
    suma_a.operation = "ADD"
    nt.links.new(am1.outputs[0], suma_a.inputs[0])
    nt.links.new(am2.outputs[0], suma_a.inputs[1])
    suma_b = nt.nodes.new("ShaderNodeMath")
    suma_b.operation = "ADD"
    nt.links.new(bl1.outputs[0], suma_b.inputs[0])
    nt.links.new(bl2.outputs[0], suma_b.inputs[1])
    ma = nt.nodes.new("ShaderNodeMath")
    ma.operation = "MULTIPLY"
    nt.links.new(suma_a.outputs[0], ma.inputs[0])
    nt.links.new(desgaste.outputs[0], ma.inputs[1])
    mb = nt.nodes.new("ShaderNodeMath")
    mb.operation = "MULTIPLY"
    nt.links.new(suma_b.outputs[0], mb.inputs[0])
    nt.links.new(desgaste.outputs[0], mb.inputs[1])
    c1 = nt.nodes.new("ShaderNodeMix")
    c1.data_type = "RGBA"
    nt.links.new(ma.outputs[0], c1.inputs[0])
    nt.links.new(mezcla.outputs[2], c1.inputs[6])
    c1.inputs[7].default_value = (0.58, 0.40, 0.02, 1)
    c2 = nt.nodes.new("ShaderNodeMix")
    c2.data_type = "RGBA"
    nt.links.new(mb.outputs[0], c2.inputs[0])
    nt.links.new(c1.outputs[2], c2.inputs[6])
    c2.inputs[7].default_value = (0.55, 0.55, 0.52, 1)
    c3 = nt.nodes.new("ShaderNodeMix")
    c3.data_type = "RGBA"
    solo = nt.nodes.new("ShaderNodeMath")          # grietas solo donde el ruido grande es alto
    solo.operation = "LESS_THAN"
    solo.inputs[1].default_value = 0.52
    nt.links.new(ruido.outputs["Fac"], solo.inputs[0])
    gmax = nt.nodes.new("ShaderNodeMath")
    gmax.operation = "MAXIMUM"
    nt.links.new(grieta.outputs[0], gmax.inputs[0])
    nt.links.new(solo.outputs[0], gmax.inputs[1])
    nt.links.new(gmax.outputs[0], c3.inputs[0])
    c3.inputs[6].default_value = (0.004, 0.004, 0.005, 1)
    nt.links.new(c2.outputs[2], c3.inputs[7])
    nt.links.new(c3.outputs[2], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(grano.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    # hueco del bache: el asfalto es un plano opaco, asi que se recorta una elipse (mas chica que el hoyo) para ver adentro
    sx = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sx.inputs[0])
    ex = nt.nodes.new("ShaderNodeMath"); ex.operation = "ADD"; ex.inputs[1].default_value = 0.75
    nt.links.new(sx.outputs["X"], ex.inputs[0])
    ex2 = nt.nodes.new("ShaderNodeMath"); ex2.operation = "MULTIPLY"; ex2.inputs[1].default_value = 1.0 / 0.84
    nt.links.new(ex.outputs[0], ex2.inputs[0])
    ex3 = nt.nodes.new("ShaderNodeMath"); ex3.operation = "POWER"; ex3.inputs[1].default_value = 2.0
    nt.links.new(ex2.outputs[0], ex3.inputs[0])
    ey = nt.nodes.new("ShaderNodeMath"); ey.operation = "SUBTRACT"; ey.inputs[1].default_value = 40.0
    nt.links.new(sx.outputs["Y"], ey.inputs[0])
    ey2 = nt.nodes.new("ShaderNodeMath"); ey2.operation = "MULTIPLY"; ey2.inputs[1].default_value = 1.0 / 0.65
    nt.links.new(ey.outputs[0], ey2.inputs[0])
    ey3 = nt.nodes.new("ShaderNodeMath"); ey3.operation = "POWER"; ey3.inputs[1].default_value = 2.0
    nt.links.new(ey2.outputs[0], ey3.inputs[0])
    ed = nt.nodes.new("ShaderNodeMath"); ed.operation = "ADD"
    nt.links.new(ex3.outputs[0], ed.inputs[0]); nt.links.new(ey3.outputs[0], ed.inputs[1])
    al = nt.nodes.new("ShaderNodeMath"); al.operation = "GREATER_THAN"; al.inputs[1].default_value = -1.0   # recorte desactivado: debajo del asfalto esta el pasto
    nt.links.new(ed.outputs[0], al.inputs[0])
    nt.links.new(al.outputs[0], b.inputs["Alpha"])
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass
    return m


def _mat_pasto():
    m = C.mat("via_pasto", (0.30, 0.20, 0.06), rug=0.95)
    nt, b = _nodos(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 0.35
    n1.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 60.0
    n2.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mz = nt.nodes.new("ShaderNodeMix")
    mz.data_type = "RGBA"
    mz.inputs[6].default_value = (0.13, 0.095, 0.050, 1)
    mz.inputs[7].default_value = (0.30, 0.235, 0.115, 1)
    nt.links.new(n1.outputs["Fac"], mz.inputs[0])
    mz2 = nt.nodes.new("ShaderNodeMix")
    mz2.data_type = "RGBA"
    mz2.inputs[7].default_value = (0.08, 0.05, 0.02, 1)
    mz2.inputs[0].default_value = 0.45
    nt.links.new(mz.outputs[2], mz2.inputs[6])
    nt.links.new(n2.outputs["Fac"], mz2.inputs[0])
    nt.links.new(mz2.outputs[2], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.05
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def _mat_grava():
    m = C.mat("via_grava", (0.22, 0.19, 0.15), rug=0.95)
    C.ruido_bump(m, escala=140.0, fuerza=0.8)
    nt, b = _nodos(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 90.0
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    mz = nt.nodes.new("ShaderNodeMix")
    mz.data_type = "RGBA"
    mz.inputs[6].default_value = (0.07, 0.06, 0.05, 1)
    mz.inputs[7].default_value = (0.24, 0.21, 0.17, 1)
    nt.links.new(n.outputs["Fac"], mz.inputs[0])
    nt.links.new(mz.outputs[2], b.inputs["Base Color"])
    return m


def _mat_concreto():
    m = C.mat("via_concreto", (0.34, 0.33, 0.31), rug=0.9)
    nt, b = _nodos(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 2.2
    n1.inputs["Detail"].default_value = 7.0
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 180.0
    n2.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mz = nt.nodes.new("ShaderNodeMix")
    mz.data_type = "RGBA"
    mz.inputs[6].default_value = (0.28, 0.29, 0.32, 1)
    mz.inputs[7].default_value = (0.46, 0.48, 0.52, 1)
    nt.links.new(n1.outputs["Fac"], mz.inputs[0])
    # manchas de agua en vertical (ruido estirado en z), suciedad en la base, grietas finas y marcas de encofrado
    mpv = nt.nodes.new("ShaderNodeMapping")
    mpv.inputs["Scale"].default_value = (9.0, 9.0, 0.9)
    nt.links.new(tc.outputs["Object"], mpv.inputs["Vector"])
    nv = nt.nodes.new("ShaderNodeTexNoise")
    nv.inputs["Scale"].default_value = 3.0
    nv.inputs["Detail"].default_value = 6.0
    nt.links.new(mpv.outputs[0], nv.inputs["Vector"])
    rv = nt.nodes.new("ShaderNodeMapRange")
    rv.inputs["From Min"].default_value = 0.45
    rv.inputs["From Max"].default_value = 0.80
    nt.links.new(nv.outputs["Fac"], rv.inputs["Value"])
    mh = nt.nodes.new("ShaderNodeMix")
    mh.data_type = "RGBA"
    mh.inputs[7].default_value = (0.30, 0.31, 0.33, 1)       # mancha de humedad / oxido
    nt.links.new(rv.outputs[0], mh.inputs[0])
    nt.links.new(mz.outputs[2], mh.inputs[6])
    sepz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sepz.inputs[0])
    bz = nt.nodes.new("ShaderNodeMapRange")                     # suciedad: 1 en el pie del muro (z local -0.9) a 0 en z = -0.15
    bz.inputs["From Min"].default_value = -0.15
    bz.inputs["From Max"].default_value = -0.9
    nt.links.new(sepz.outputs["Z"], bz.inputs["Value"])
    mb = nt.nodes.new("ShaderNodeMix")
    mb.data_type = "RGBA"
    mb.inputs[7].default_value = (0.06, 0.05, 0.04, 1)
    nt.links.new(bz.outputs[0], mb.inputs[0])
    nt.links.new(mh.outputs[2], mb.inputs[6])
    vo = nt.nodes.new("ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 1.6
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    gr = nt.nodes.new("ShaderNodeMapRange")                     # grieta: 1 cuando la distancia al borde es casi 0
    gr.inputs["From Min"].default_value = 0.012
    gr.inputs["From Max"].default_value = 0.0
    nt.links.new(vo.outputs["Distance"], gr.inputs["Value"])
    mg = nt.nodes.new("ShaderNodeMix")
    mg.data_type = "RGBA"
    mg.inputs[7].default_value = (0.15, 0.15, 0.15, 1)
    mg.inputs[0].default_value = 0.0                            # sin grietas Voronoi: parecian barro agrietado
    nt.links.new(mb.outputs[2], mg.inputs[6])
    fz = nt.nodes.new("ShaderNodeMath")                         # juntas de encofrado cada ~0.6 m en z
    fz.operation = "MULTIPLY"
    fz.inputs[1].default_value = 1.65
    nt.links.new(sepz.outputs["Z"], fz.inputs[0])
    ff = nt.nodes.new("ShaderNodeMath")
    ff.operation = "FRACT"
    nt.links.new(fz.outputs[0], ff.inputs[0])
    fj = nt.nodes.new("ShaderNodeMath")
    fj.operation = "LESS_THAN"
    fj.inputs[1].default_value = 0.012
    nt.links.new(ff.outputs[0], fj.inputs[0])
    mj = nt.nodes.new("ShaderNodeMix")
    mj.data_type = "RGBA"
    mj.inputs[7].default_value = (0.05, 0.05, 0.05, 1)
    nt.links.new(fj.outputs[0], mj.inputs[0])
    nt.links.new(mg.outputs[2], mj.inputs[6])
    # chevrones de reflectivo negro y amarillo en la franja alta de la cara frontal
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sn = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sn.inputs[0])
    cara = nt.nodes.new("ShaderNodeMath")
    cara.operation = "GREATER_THAN"
    cara.inputs[1].default_value = 0.9
    nt.links.new(sn.outputs["Y"], cara.inputs[0])
    anx = nt.nodes.new("ShaderNodeMath")
    anx.operation = "ABSOLUTE"
    nt.links.new(sn.outputs["X"], anx.inputs[0])
    lado = nt.nodes.new("ShaderNodeMath")
    lado.operation = "GREATER_THAN"
    lado.inputs[1].default_value = 0.9
    nt.links.new(anx.outputs[0], lado.inputs[0])
    abx = nt.nodes.new("ShaderNodeMath")
    abx.operation = "ABSOLUTE"
    nt.links.new(sep.outputs["X"], abx.inputs[0])
    aby = nt.nodes.new("ShaderNodeMath")
    aby.operation = "ABSOLUTE"
    nt.links.new(sep.outputs["Y"], aby.inputs[0])
    ab = nt.nodes.new("ShaderNodeMath")     # u = |x| en la cara frontal, |y| en los costados
    ab.operation = "MULTIPLY"
    ab.use_clamp = False
    nt.links.new(abx.outputs[0], ab.inputs[0])
    nt.links.new(cara.outputs[0], ab.inputs[1])
    ab2 = nt.nodes.new("ShaderNodeMath")
    ab2.operation = "MULTIPLY"
    nt.links.new(aby.outputs[0], ab2.inputs[0])
    nt.links.new(lado.outputs[0], ab2.inputs[1])
    abs_ = nt.nodes.new("ShaderNodeMath")
    abs_.operation = "ADD"
    nt.links.new(ab.outputs[0], abs_.inputs[0])
    nt.links.new(ab2.outputs[0], abs_.inputs[1])
    s = nt.nodes.new("ShaderNodeMath")
    s.operation = "ADD"
    nt.links.new(abs_.outputs[0], s.inputs[0])
    nt.links.new(sep.outputs["Z"], s.inputs[1])
    mult = nt.nodes.new("ShaderNodeMath")
    mult.operation = "MULTIPLY"
    mult.inputs[1].default_value = 2.2
    nt.links.new(s.outputs[0], mult.inputs[0])
    frac = nt.nodes.new("ShaderNodeMath")
    frac.operation = "FRACT"
    nt.links.new(mult.outputs[0], frac.inputs[0])
    st = nt.nodes.new("ShaderNodeMath")
    st.operation = "GREATER_THAN"
    st.inputs[1].default_value = 0.5
    nt.links.new(frac.outputs[0], st.inputs[0])
    zb = nt.nodes.new("ShaderNodeMath")     # franja entre z = 1.05 y 1.65 (z local del muro, centro en 0.9)
    zb.operation = "GREATER_THAN"
    zb.inputs[1].default_value = 0.12
    nt.links.new(sep.outputs["Z"], zb.inputs[0])
    zt = nt.nodes.new("ShaderNodeMath")
    zt.operation = "LESS_THAN"
    zt.inputs[1].default_value = 0.78
    nt.links.new(sep.outputs["Z"], zt.inputs[0])
    z2 = nt.nodes.new("ShaderNodeMath")
    z2.operation = "MULTIPLY"
    nt.links.new(zb.outputs[0], z2.inputs[0])
    nt.links.new(zt.outputs[0], z2.inputs[1])
    # solo la cara que mira a +Y (y local mínima del lado +): normal y > 0
    cl = nt.nodes.new("ShaderNodeMath")
    cl.operation = "ADD"
    nt.links.new(cara.outputs[0], cl.inputs[0])
    nt.links.new(lado.outputs[0], cl.inputs[1])
    z3 = nt.nodes.new("ShaderNodeMath")
    z3.operation = "MULTIPLY"
    nt.links.new(z2.outputs[0], z3.inputs[0])
    nt.links.new(cl.outputs[0], z3.inputs[1])
    cc = nt.nodes.new("ShaderNodeMix")
    cc.data_type = "RGBA"
    nt.links.new(st.outputs[0], cc.inputs[0])
    cc.inputs[6].default_value = (0.012, 0.012, 0.012, 1)
    cc.inputs[7].default_value = (0.62, 0.43, 0.02, 1)
    cf = nt.nodes.new("ShaderNodeMix")
    cf.data_type = "RGBA"
    nt.links.new(z3.outputs[0], cf.inputs[0])
    nt.links.new(mj.outputs[2], cf.inputs[6])
    nt.links.new(cc.outputs[2], cf.inputs[7])
    nt.links.new(cf.outputs[2], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


# ------------------------------------------------------------------------------------------ geometría
def _plano(nombre, col, x0, x1, y0, y1, z, mat, sub=1):
    V = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    return C.objeto(nombre, V, [(0, 1, 2, 3)], col, [mat], suave=False)


def _muro(col, mat):
    bm = C.bm_caja((0, Y_MURO - 0.5, 0.9), (4.5, 1.0, 1.8), bisel=0.045, seg=2)
    import bmesh
    # despostillado: mueve vértices al azar un poco (no los de la cara frontal plana)
    rnd = random.Random(5)
    for v in bm.verts:
        if abs(v.co.y - Y_MURO) > 0.02 or abs(v.co.x) > 2.1 or v.co.z > 1.7 or v.co.z < 0.1:
            v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * 0.006
    o = C.desde_bmesh("muro", bm, col, [mat], pos=(0, 0, 0))
    # el material usa coordenadas de objeto: origen en el centro del muro
    o.location = (0, Y_MURO - 0.5, 0.9)
    me = o.data
    for v in me.vertices:
        v.co -= Vector((0, Y_MURO - 0.5, 0.9))
    return o


def _poste(col, mat, x, y, alto=8.2):
    objs = []
    bm = C.bm_cilindro((x, y, alto / 2), 0.13, alto, lados=10, radio2=0.095)
    bm2 = C.bm_caja((x, y, alto - 0.5), (2.2, 0.10, 0.12), bisel=0.01, seg=1)
    out = C.unir(bm, bm2)
    return C.desde_bmesh("poste", out, col, [mat])


def _cables(col, mat, x, y0, y1, alto, n):
    """Tres cables con catenaria entre postes consecutivos (sale del eje Y)."""
    V, F = [], []
    ys = [y0 + (y1 - y0) * i / n for i in range(n + 1)]
    for dx in (-0.95, 0.0, 0.95):
        for a, b in zip(ys, ys[1:]):
            pts = []
            for k in range(9):
                t = k / 8
                pts.append((x + dx, a + (b - a) * t, alto - 0.5 - 0.9 * 4 * t * (1 - t)))
            v, f, _ = C.tubo(pts, 0.012, lados=4, tapas=False)
            base = len(V)
            V += v
            F += [tuple(i + base for i in q) for q in f]
    return C.objeto("cables_luz", V, F, col, [mat], suave=False)


def _guardarriel(col, mat_metal, mat_poste, x, y0, y1):
    import bmesh
    V, F = [], []
    perfil = [(0.0, 0.52), (0.03, 0.55), (0.05, 0.62), (0.03, 0.66), (0.045, 0.70), (0.0, 0.74), (-0.01, 0.80),
              (-0.01, 0.88), (0.0, 0.92), (0.045, 0.94)]
    # W-beam: dos ondas
    p = [(-0.005, 0.50), (0.040, 0.545), (0.040, 0.58), (-0.005, 0.625), (-0.005, 0.665), (0.040, 0.71), (0.040, 0.745),
         (-0.005, 0.79)]
    for i, (dx, z) in enumerate(p):
        V.append((x + dx, y0, z))
        V.append((x + dx, y1, z))
    for i in range(len(p) - 1):
        a, b = 2 * i, 2 * (i + 1)
        F.append((a, a + 1, b + 1, b))
    viga = C.objeto("guardarriel", V, F, col, [mat_metal], suave=False)
    mod = viga.modifiers.new("grosor", "SOLIDIFY")
    mod.thickness = 0.004
    y = y0
    bms = []
    while y < y1:
        bms.append(C.bm_caja((x - 0.12, y, 0.40), (0.1, 0.18, 0.8), bisel=0.01, seg=1))
        y += 3.8
    postes = C.desde_bmesh("guardarriel_postes", C.unir(*bms), col, [mat_poste], suave=False)
    return [viga, postes]


def _cerros(col, mat):
    rnd = random.Random(2)
    n = 120
    anillos = []
    R = 900.0
    for cap, (r, h0) in enumerate(((R, 0.0), (R, 40.0))):
        anillo = []
        for i in range(n):
            a = math.tau * i / n
            h = 55 + 40 * math.sin(a * 3 + 1.1) + 28 * math.sin(a * 7 + 0.3) + 14 * math.sin(a * 17) + 8 * math.sin(a * 41)
            h = max(h, 10) if cap else 0
            anillo.append((r * math.cos(a), r * math.sin(a), -6 + h))
        anillos.append(anillo)
    V, F = C.loft(anillos, cerrado=True)
    return C.objeto("cerros", V, F, col, [mat], suave=True)


def _bache(col, M):
    rnd = random.Random(9)
    n = 20
    anillos = []
    for r, z in ((0.60, 0.0046), (0.48, 0.0046), (0.36, 0.0046), (0.0, 0.0046)):
        anillos.append([(r * (1 + 0.18 * math.sin(3 * a + 1) + 0.1 * math.sin(5 * a)) * math.cos(a) * 1.15,
                         r * (1 + 0.18 * math.sin(3 * a + 1) + 0.1 * math.sin(5 * a)) * math.sin(a), z)
                        for a in [math.tau * i / n for i in range(n)]])
    # el último anillo (r=0) es un punto repetido: se deja como fondo cerrado
    V, F = C.loft(anillos, cerrado=True)
    o = C.objeto("bache", V, F, col, [M["bache"]], suave=True)
    o.location = (-0.75, 40.0, 0.0)
    o.scale = (1.7, 1.5, 1.0)   # grande para que se vea alrededor de la rueda
    # borde de asfalto roto, claro, alrededor del hoyo: sin el, el hoyo negro se pierde sobre el asfalto oscuro
    Vb, Fb = [], []
    m = 24
    for i in range(m):
        a = math.tau * i / m
        k = 1 + 0.18 * math.sin(3 * a + 1) + 0.1 * math.sin(5 * a)
        for r, z in ((0.60, 0.0050), (0.78 + 0.07 * math.sin(7 * a + 2), 0.0048)):
            Vb.append((r * k * math.cos(a) * 1.15, r * k * math.sin(a), z))
    for i in range(m):
        j = (i + 1) % m
        Fb.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    ob = C.objeto("bache_borde", Vb, Fb, col, [M["bache_borde"]], suave=False)
    ob.location = o.location
    ob.scale = o.scale
    return o


# ------------------------------------------------------------------------------------------ cielo y luz
def _sol_hdri(img):
    """Dirección (azimut, elevación en rad) del punto más brillante de un HDRI equirrectangular (convención de Blender)."""
    import numpy as np
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[:, :, :3].sum(axis=2)
    # suaviza un poco para no quedarse con un pixel quemado suelto
    k = 5
    lum = lum[:, :].copy()
    iy, ix = np.unravel_index(np.argmax(lum), lum.shape)
    u, v = (ix + 0.5) / w, (iy + 0.5) / h
    phi, theta = (u - 0.5) * math.tau, (v - 0.5) * math.pi
    return math.atan2(math.cos(theta) * math.sin(phi), -math.cos(theta) * math.cos(phi)), theta


def _cielo(sc, col_luces, assets=None):
    global SOL_ELEV
    mundo = sc.world or bpy.data.worlds.new("mundo_choque")
    sc.world = mundo
    mundo.use_nodes = True
    nt = mundo.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    ruta = os.path.join(assets, "polyhaven", "bambanani_sunset", "bambanani_sunset.hdr") if assets else ""
    objetivo = Vector((-math.sin(math.radians(SOL_AZ)), -math.cos(math.radians(SOL_AZ)), 0.0))
    if ruta and os.path.exists(ruta):
        img = bpy.data.images.load(ruta)
        az_s, el_s = _sol_hdri(img)
        SOL_ELEV = max(math.degrees(el_s), 2.0)
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = img
        mp = nt.nodes.new("ShaderNodeMapping")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp.inputs["Rotation"].default_value = (0, 0, az_s - math.atan2(objetivo.y, objetivo.x))
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        bg.inputs["Strength"].default_value = 1.0
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        nt.links.new(bg.outputs[0], sal.inputs[0])
    else:
        sky = nt.nodes.new("ShaderNodeTexSky")
        try:
            sky.sky_type = "NISHITA"
        except TypeError:
            pass
        sky.sun_elevation = math.radians(SOL_ELEV)
        sky.sun_disc = False
        for atr, v in (("air_density", 1.4), ("dust_density", 2.2), ("ozone_density", 4.0), ("altitude", 200.0)):
            if hasattr(sky, atr):
                setattr(sky, atr, v)
        mejor = (9, 0.0)
        for k in range(360):
            sky.sun_rotation = math.radians(k)
            try:
                d = Vector(sky.sun_direction)
            except Exception:
                break
            d.z = 0
            if d.length < 1e-6:
                continue
            err = (d.normalized() - objetivo).length
            if err < mejor[0]:
                mejor = (err, math.radians(k))
        sky.sun_rotation = mejor[1]
        bg.inputs["Strength"].default_value = 1.1
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        nt.links.new(bg.outputs[0], sal.inputs[0])
    # luces: sol bajo cálido (llave rasante por el lado del conductor) y contraluz frío
    luces = []
    s = bpy.data.lights.new("sol_atardecer", "SUN")
    s.energy = 4.0
    s.color = (1.0, 0.56, 0.24)
    s.angle = math.radians(2.0)
    o = bpy.data.objects.new("sol_atardecer", s)
    col_luces.objects.link(o)
    sol_dir = Vector((-math.sin(math.radians(SOL_AZ)) * math.cos(math.radians(SOL_ELEV)),
                      -math.cos(math.radians(SOL_AZ)) * math.cos(math.radians(SOL_ELEV)), math.sin(math.radians(SOL_ELEV))))
    o.rotation_euler = (-sol_dir).to_track_quat("-Z", "Y").to_euler()
    luces.append(o)
    f = bpy.data.lights.new("contra_frio", "SUN")
    f.energy = 0.9
    f.color = (0.45, 0.60, 1.0)
    f.angle = math.radians(20.0)
    o2 = bpy.data.objects.new("contra_frio", f)
    col_luces.objects.link(o2)
    d2 = Vector((0.5, -0.45, -0.75))      # viene de atrás-arriba: ilumina por encima y por detrás del auto
    d2 = Vector((0.3, -0.5, -0.8))
    o2.rotation_euler = d2.to_track_quat("-Z", "Y").to_euler()
    luces.append(o2)
    return luces


# ------------------------------------------------------------------------------------------ entrada
def construir(sc, assets=None):
    """Arma la carretera. Devuelve {"anclas": {...}, "objetos": [...], "luces": [...], "mundo": mundo}."""
    col = bpy.data.collections.new("carretera")
    sc.collection.children.link(col)
    M = {
        "asfalto": _mat_asfalto(), "pasto": _mat_pasto(), "grava": _mat_grava(), "concreto": _mat_concreto(),
        "madera": C.mat("via_madera", (0.10, 0.065, 0.04), rug=0.9),
        "metal": C.mat("via_metal", (0.55, 0.57, 0.6), metal=1.0, rug=0.4),
        "cable": C.mat("via_cable", (0.01, 0.01, 0.012), rug=0.5),
        "cerros": C.mat("via_cerros", (0.030, 0.026, 0.040), rug=1.0),
        "bache": C.mat("via_bache", (0.004, 0.004, 0.005), rug=0.95),
        "bache_borde": C.mat("via_bache_borde", (0.075, 0.075, 0.08), rug=0.9),
    }
    C.ruido_bump(M["madera"], escala=40.0, fuerza=0.5)
    objs = []
    # el suelo: pasto grande, carretera, acotamientos
    objs.append(_plano("pasto", col, -1500, 1500, -1500, 1500, -0.01, M["pasto"]))
    objs.append(_plano("grava_i", col, -4.6, -3.0, Y_MURO - 1.0, 330, 0.002, M["grava"]))
    objs.append(_plano("grava_d", col, 3.0, 4.6, Y_MURO - 1.0, 330, 0.002, M["grava"]))
    objs.append(_plano("asfalto", col, -3.0, 3.0, Y_MURO - 1.0, 330, 0.004, M["asfalto"]))
    objs.append(_muro(col, M["concreto"]))
    for k, y in enumerate(range(20, 320, 45)):
        objs.append(_poste(col, M["madera"], -6.3, y))
    objs.append(_cables(col, M["cable"], -6.3, 20, 290, 8.2, 6))
    objs += _guardarriel(col, M["metal"], M["madera"], -3.9, 5.0, 85.0)
    objs.append(_bache(col, M))
    objs.append(_cerros(col, M["cerros"]))
    luces = _cielo(sc, col, assets)
    anclas = {"muro": (0.0, -2.9, 0.9), "bache": (-0.75, 40.0, 0.05), "campo": (-3.0, -0.8, 0.9), "orilla": (-7.0, 2.0, 0.0)}
    return {"anclas": anclas, "objetos": objs, "luces": luces, "col": col, "mundo": sc.world}
