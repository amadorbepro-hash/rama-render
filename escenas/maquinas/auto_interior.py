"""Interior y mecanismos del auto moderno (video 04): cabina, tablero con velocímetro, volante con bolsa, cinturón con
retractor / pretensor / limitador, módulo sensor, cables, jaula y zona de deformación (largueros, cajas, viga).

Coordenadas del auto: mira a -Y, conductor en x = -0.37. Todo cuelga de `raiz`. Las piezas que se aplastan con el frente
llevan claves de forma encadenadas movidas por drivers desde `ctrl["crush"]`.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from maquinas import choque_comun as C
from maquinas.auto_moderno import deformar, PASOS, NARIZ, Y_FUEGO

XD = -0.37                          # x del conductor
VOL = Vector((XD, -0.24, 0.90))     # centro del volante
INCL = math.radians(28)             # inclinación del volante (la cara mira hacia +Y y arriba)
BOLSA_C = Vector((XD, -0.12, 0.97)) # centro de la bolsa llena
HUB = Vector((XD, -0.285, 0.875))   # de dónde nace la bolsa


# ================================================================================ materiales
def materiales_interior(M):
    N = {}
    N["acero"] = C.mat("int_acero", (0.20, 0.21, 0.23), metal=1.0, rug=0.42)
    N["acero_osc"] = C.mat("int_acero_osc", (0.045, 0.05, 0.06), metal=1.0, rug=0.5)
    N["alumi"] = C.mat("int_alumi", (0.7, 0.72, 0.76), metal=1.0, rug=0.3)
    N["bolsa"] = C.mat("int_bolsa", (0.78, 0.76, 0.70), rug=0.75, sheen=0.6)
    C.ruido_bump(N["bolsa"], escala=900.0, fuerza=0.2)
    N["bolsa_vent"] = C.mat("int_bolsa_vent", (0.02, 0.02, 0.02), rug=0.8)
    N["cinta"] = C.mat("int_cinta", (0.16, 0.165, 0.18), rug=0.9, sheen=0.5)
    C.ruido_bump(N["cinta"], escala=1200.0, fuerza=0.3)
    N["pcb"] = C.mat("int_pcb", (0.01, 0.20, 0.06), metal=0.3, rug=0.3, coat=1.0, coat_rug=0.15)
    N["chip"] = C.mat("int_chip", (0.008, 0.008, 0.01), rug=0.3)
    N["oro"] = C.mat("int_oro", (0.85, 0.6, 0.2), metal=1.0, rug=0.3)
    N["cable_rojo"] = C.mat("int_cable_a", (0.55, 0.02, 0.02), rug=0.5, emision=(1.0, 0.6, 0.15), fuerza=0.0)
    N["cable_azul"] = C.mat("int_cable_b", (0.04, 0.18, 0.7), rug=0.5, emision=(1.0, 0.6, 0.15), fuerza=0.0)
    N["led_modulo"] = C.mat("int_led", (0.02, 0.02, 0.02), rug=0.3, emision=(1.0, 0.85, 0.3), fuerza=0.0)
    C.con_propiedad(N["led_modulo"], "flash", (1.0, 0.82, 0.35), 40.0)
    N["carga"] = C.mat("int_carga", (0.35, 0.12, 0.04), metal=0.5, rug=0.4, emision=(1, 0.35, 0.05), fuerza=0.0)
    C.con_propiedad(N["carga"], "brilla_p", (1.0, 0.38, 0.06), 25.0)
    N["goma_pedal"] = C.mat("int_goma_pedal", (0.01, 0.01, 0.012), rug=0.8)
    N["dial"] = C.mat("int_dial", (0.012, 0.014, 0.018), rug=0.35)
    N["tinta"] = C.emisivo("int_tinta", (0.92, 0.94, 0.98), 2.2)
    N["tinta_roja"] = C.emisivo("int_tinta_roja", (1.0, 0.18, 0.05), 3.0)
    N["tinta_mph"] = C.emisivo("int_tinta_mph", (0.9, 0.55, 0.15), 1.6)
    N["aguja"] = C.emisivo("int_aguja", (1.0, 0.32, 0.04), 7.0)
    N["pantalla"] = C.emisivo("int_pantalla", (0.08, 0.16, 0.30), 0.8)
    N["alfombra"] = C.mat("int_alfombra", (0.018, 0.018, 0.02), rug=1.0)
    C.ruido_bump(N["alfombra"], escala=1200.0, fuerza=0.5)
    N["cuero"] = C.mat("int_cuero", (0.015, 0.014, 0.016), rug=0.5, coat=0.3, coat_rug=0.3)
    C.ruido_bump(N["cuero"], escala=600.0, fuerza=0.25)
    N["costura"] = C.mat("int_costura", (0.4, 0.3, 0.18), rug=0.8)
    N["reflector"] = C.emisivo("int_reflector", (0.9, 0.55, 0.12), 0.0)
    return N


def _obj(nombre, bm, col, mats, raiz, **kw):
    o = C.desde_bmesh(nombre, bm, col, mats, padre=raiz, **kw)
    return o


def _viga(nombre, col, mat, raiz, x, z, w, h, y0, y1, n=36, radio=0.018):
    """Viga hueca rectangular con esquinas redondas a lo largo de y (para que pueda aplastarse)."""
    esq = [(-w / 2 + radio, -h / 2), (w / 2 - radio, -h / 2), (w / 2, -h / 2 + radio), (w / 2, h / 2 - radio),
           (w / 2 - radio, h / 2), (-w / 2 + radio, h / 2), (-w / 2, h / 2 - radio), (-w / 2, -h / 2 + radio)]
    anillos = []
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        anillos.append([(x + a, y, z + b) for a, b in esq])
    V, F = C.loft(anillos, tapa_ini=True, tapa_fin=True)
    return C.objeto(nombre, V, F, col, [mat], padre=raiz, suave=True, angulo_filo=35)


# ================================================================================ zona de deformación
def construir_zona(col, raiz, N, M, ctrl):
    """Largueros, cajas de choque y viga del parachoques. Devuelve (objetos, lista de los que se deforman)."""
    obj = []
    for s in (-1, 1):
        # larguero: del cortafuegos hacia el frente, con un pliegue de fábrica (corrugado)
        L = _viga("larguero_" + ("d" if s > 0 else "i"), col, N["acero"], raiz, s * 0.46, 0.46, 0.085, 0.115, -2.12, -0.58, 60)
        obj.append(L)
        cj = _viga("caja_choque_" + ("d" if s > 0 else "i"), col, N["alumi"], raiz, s * 0.46, 0.46, 0.115, 0.14, -2.27, -2.12, 10)
        obj.append(cj)
    viga = _viga("viga_parachoques", col, N["acero_osc"], raiz, 0.0, 0.46, 1.34, 0.12, -2.29, -2.275, 3, radio=0.04)
    # viga: caja ancha a lo largo de x (mismo mallado que las otras para deformarse)
    bm = C.bm_caja((0, -2.27, 0.46), (1.30, 0.075, 0.13), bisel=0.02, seg=2)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > 0.1], cuts=18)
    C.poner_material(bm, 0)
    bpy.data.objects.remove(viga, do_unlink=True)
    viga = _obj("viga_parachoques", bm, col, [N["acero_osc"]], raiz)
    obj.append(viga)
    # radiador + travesaño frontal
    rad = C.bm_caja((0, -2.05, 0.60), (0.62, 0.05, 0.40), bisel=0.01, seg=1)
    C.poner_material(rad, 0)
    bmesh.ops.subdivide_edges(rad, edges=[e for e in rad.edges if abs(e.verts[0].co.y - e.verts[1].co.y) > 0.03], cuts=4)
    radiador = _obj("radiador", rad, col, [N["acero_osc"]], raiz)
    obj.append(radiador)
    for o in obj:
        pass
    return obj


def hacer_deformables(objs, ctrl, subdividir=False):
    """Claves de forma encadenadas con `deformar` y drivers desde ctrl["crush"]."""
    for o in objs:
        if o.type != "MESH":
            continue
        ks = C.claves_encadenadas(o, deformar, PASOS)
        for i, k in enumerate(ks):
            expr = f"max(0.0, min(1.0, (c - {PASOS[i - 1] if i else 0.0}) / {PASOS[i] - (PASOS[i - 1] if i else 0.0)}))"
            C.driver_valor(o.data.shape_keys, f'key_blocks["{k.name}"].value', ctrl, "crush", expr)


# ================================================================================ jaula (cabina rígida)
def construir_jaula(col, raiz, N):
    obj = []
    for s in (-1, 1):
        sx = s * 0.80
        # estribos, pilares A, B y C, rieles del techo
        obj.append(_viga("estribo_" + str(s), col, N["acero_osc"], raiz, sx, 0.30, 0.12, 0.14, -0.55, 1.65, 8))
        obj.append(C.objeto("pilar_a_" + str(s), *_tubo_caja((sx, -0.55, 0.38), (sx * 0.68, -0.10, 1.30), 0.06), col, [N["acero_osc"]], padre=raiz))
        obj.append(C.objeto("pilar_b_" + str(s), *_tubo_caja((sx, 0.55, 0.30), (sx * 0.68, 0.52, 1.31), 0.07), col, [N["acero_osc"]], padre=raiz))
        obj.append(C.objeto("pilar_c_" + str(s), *_tubo_caja((sx, 1.62, 0.40), (sx * 0.66, 1.14, 1.29), 0.06), col, [N["acero_osc"]], padre=raiz))
        obj.append(C.objeto("riel_techo_" + str(s), *_tubo_caja((sx * 0.66, -0.06, 1.345), (sx * 0.64, 1.12, 1.345), 0.045), col, [N["acero_osc"]], padre=raiz))
    for y in (-0.05, 0.55, 1.08):
        obj.append(C.objeto(f"marco_techo_{y}", *_tubo_caja((-0.50, y, 1.35), (0.50, y, 1.35), 0.04), col, [N["acero_osc"]], padre=raiz))
    # piso de la cabina con túnel
    bm = C.bm_caja((0, 0.55, 0.23), (1.62, 2.2, 0.03), bisel=0.008, seg=1)
    C.poner_material(bm, 0)
    obj.append(_obj("piso_cabina", bm, col, [N["acero_osc"]], raiz))
    bm = C.bm_caja((0, -0.60, 0.50), (1.60, 0.03, 0.55), bisel=0.008, seg=1)
    C.poner_material(bm, 0)
    obj.append(_obj("cortafuegos", bm, col, [N["acero_osc"]], raiz))
    return obj


def _tubo_caja(a, b, w):
    """Barra rectangular entre dos puntos. Devuelve (V, F)."""
    a, b = Vector(a), Vector(b)
    d = (b - a)
    L = d.length
    d.normalize()
    arriba = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    u = d.cross(arriba).normalized()
    v = d.cross(u).normalized()
    V = []
    for p in (a, b):
        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            V.append(tuple(p + u * su * w / 2 + v * sv * w / 2))
    F = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    return V, F


# ================================================================================ asientos, tablero, consola
def construir_cabina(col, raiz, N, M):
    obj = []
    # asiento del conductor y copiloto
    for x in (XD, 0.37):
        base = C.bm_caja((x, 0.30, 0.37), (0.50, 0.58, 0.14), bisel=0.045, seg=3)
        C.poner_material(base, 0)
        resp = C.bm_caja((0, 0, 0), (0.50, 0.14, 0.64), bisel=0.05, seg=3)
        bmesh.ops.rotate(resp, verts=resp.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-14), 3, "X"))
        bmesh.ops.translate(resp, verts=resp.verts[:], vec=(x, 0.60, 0.78))
        C.poner_material(resp, 0)
        # laterales (bolsters) más altos
        lat = []
        for sx in (-1, 1):
            b = C.bm_caja((0, 0, 0), (0.085, 0.16, 0.62), bisel=0.03, seg=2)
            bmesh.ops.rotate(b, verts=b.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-14), 3, "X"))
            bmesh.ops.translate(b, verts=b.verts[:], vec=(x + sx * 0.23, 0.55, 0.78))
            C.poner_material(b, 0)
            lat.append(b)
        rep = C.bm_caja((0, 0, 0), (0.28, 0.12, 0.20), bisel=0.04, seg=2)
        bmesh.ops.rotate(rep, verts=rep.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-10), 3, "X"))
        bmesh.ops.translate(rep, verts=rep.verts[:], vec=(x, 0.70, 1.20))
        C.poner_material(rep, 0)
        obj.append(_obj("asiento_" + ("c" if x < 0 else "p"), C.unir(base, resp, rep, *lat), col, [N["cuero"]], raiz))
    # banca trasera
    base = C.bm_caja((0, 1.25, 0.36), (1.48, 0.55, 0.16), bisel=0.05, seg=2)
    C.poner_material(base, 0)
    resp = C.bm_caja((0, 1.62, 0.80), (1.48, 0.14, 0.62), bisel=0.05, seg=2)
    C.poner_material(resp, 0)
    obj.append(_obj("banca_trasera", C.unir(base, resp), col, [N["cuero"]], raiz))
    # alfombra del piso
    bm = C.bm_caja((0, 0.50, 0.26), (1.55, 2.0, 0.02), bisel=0.006, seg=1)
    C.poner_material(bm, 0)
    obj.append(_obj("alfombra", bm, col, [N["alfombra"]], raiz))
    # tablero: cuerpo con cubierta suave, binnacle y pantalla central
    tab = C.bm_caja((0, -0.46, 0.80), (1.70, 0.30, 0.20), bisel=0.05, seg=3)
    C.poner_material(tab, 0)
    inf = C.bm_caja((0, -0.52, 0.55), (1.70, 0.18, 0.55), bisel=0.04, seg=2)
    C.poner_material(inf, 0)
    bin_ = C.bm_caja((XD, -0.465, 0.965), (0.52, 0.20, 0.13), bisel=0.045, seg=3)
    C.poner_material(bin_, 0)
    obj.append(_obj("tablero", C.unir(tab, inf, bin_), col, [N["cuero"]], raiz))
    pant = C.bm_caja((0.0, -0.355, 0.88), (0.30, 0.02, 0.16), bisel=0.008, seg=1)
    C.poner_material(pant, 0)
    obj.append(_obj("pantalla_central", pant, col, [N["pantalla"]], raiz))
    # consola central, palanca, freno de mano
    con = C.bm_caja((0.0, 0.32, 0.40), (0.24, 1.15, 0.34), bisel=0.04, seg=2)
    C.poner_material(con, 0)
    pal = C.bm_cilindro((0.0, 0.08, 0.66), 0.018, 0.14, lados=10)
    C.poner_material(pal, 1)
    obj.append(_obj("consola", C.unir(con, pal), col, [N["cuero"], N["acero"]], raiz))
    # pedales
    pedales = []
    for x, nom in ((XD - 0.12, "freno"), (XD + 0.02, "acelerador")):
        p = C.bm_caja((x, -0.47, 0.40), (0.08 if nom == "freno" else 0.05, 0.015, 0.14), bisel=0.004, seg=1)
        bmesh.ops.rotate(p, verts=p.verts[:], cent=(x, -0.47, 0.40), matrix=Matrix.Rotation(math.radians(20), 3, "X"))
        C.poner_material(p, 0)
        pedales.append(p)
    obj.append(_obj("pedales", C.unir(*pedales), col, [N["goma_pedal"]], raiz))
    # espejo retrovisor y visera
    esp = C.bm_caja((0.0, -0.10, 1.34), (0.26, 0.04, 0.07), bisel=0.01, seg=1)
    C.poner_material(esp, 0)
    obj.append(_obj("retrovisor", esp, col, [N["chip"]], raiz))
    # cielo (techo interior)
    cielo = C.bm_caja((0, 0.52, 1.37), (0.98, 1.10, 0.02), bisel=0.01, seg=1)
    C.poner_material(cielo, 0)
    obj.append(_obj("cielo", cielo, col, [N["alfombra"]], raiz))
    return obj


# ================================================================================ velocímetro
def _arco(c, r0, r1, a0, a1, n=40):
    V, F = [], []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        for r in (r0, r1):
            V.append((c[0] + r * math.sin(a), c[1], c[2] + r * math.cos(a)))
    for i in range(n):
        F.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    return V, F


def construir_velocimetro(col, raiz, N):
    """Dial analógico 0-220 km/h con escala interior en mph. El plano del dial mira a +Y inclinado un poco hacia arriba."""
    c = Vector((XD, -0.372, 0.985))
    sw = math.radians(270)
    a_ini = -math.radians(135)

    def ang(v):
        return a_ini + sw * v / 220.0

    padre = bpy.data.objects.new("dial_velocimetro", None)
    col.objects.link(padre)
    padre.parent = raiz
    padre.location = c
    padre.rotation_euler = (math.radians(-18), 0, 0)    # la cara mira hacia +Y y un poco arriba
    obj = []
    # cara del dial (mira a -Y por construcción: la volteamos con rotación Z = pi)
    bm = C.bm_cilindro((0, 0, 0), 0.092, 0.008, eje="Y", lados=48)
    bm_b = C.bm_cilindro((0, -0.003, 0), 0.098, 0.004, eje="Y", lados=48)
    C.poner_material(bm, 0)
    C.poner_material(bm_b, 1)
    d = C.desde_bmesh("dial_cara", C.unir(bm, bm_b), col, [N["dial"], N["acero_osc"]], padre=padre, suave=True)
    obj.append(d)
    # marcas y números (en el plano XZ, mirando a +Y)
    marcas = bmesh.new()
    marcas_roja = bmesh.new()
    for v in range(0, 221, 10):
        a = ang(v)
        mayor = (v % 20 == 0)
        r0 = 0.066 if mayor else 0.073
        w = 0.0045 if mayor else 0.0025
        p0 = Vector((-math.sin(a) * r0, 0.0045, math.cos(a) * r0))
        p1 = Vector((-math.sin(a) * 0.085, 0.0045, math.cos(a) * 0.085))
        t = Vector((math.cos(a), 0, math.sin(a))) * w / 2
        vs = [marcas_roja.verts.new(p0 - t), marcas_roja.verts.new(p0 + t), marcas_roja.verts.new(p1 + t), marcas_roja.verts.new(p1 - t)] \
            if v >= 180 else [marcas.verts.new(p0 - t), marcas.verts.new(p0 + t), marcas.verts.new(p1 + t), marcas.verts.new(p1 - t)]
        (marcas_roja if v >= 180 else marcas).faces.new(vs)
    obj.append(C.desde_bmesh("dial_marcas", marcas, col, [N["tinta"]], padre=padre, suave=False))
    obj.append(C.desde_bmesh("dial_marcas_rojas", marcas_roja, col, [N["tinta_roja"]], padre=padre, suave=False))
    mph = bmesh.new()
    for v in range(0, 140, 10):     # escala interior en mph (km/h = mph * 1.609)
        a = ang(v * 1.609)
        if a > ang(220):
            break
        r0, r1 = 0.050, 0.056
        p0 = Vector((-math.sin(a) * r0, 0.0045, math.cos(a) * r0))
        p1 = Vector((-math.sin(a) * r1, 0.0045, math.cos(a) * r1))
        t = Vector((math.cos(a), 0, math.sin(a))) * 0.0014
        mph.faces.new([mph.verts.new(p0 - t), mph.verts.new(p0 + t), mph.verts.new(p1 + t), mph.verts.new(p1 - t)])
    obj.append(C.desde_bmesh("dial_mph", mph, col, [N["tinta_mph"]], padre=padre, suave=False))
    # números cada 20 km/h
    for v in range(0, 221, 20):
        a = ang(v)
        cu = bpy.data.curves.new(f"num_{v}", "FONT")
        cu.body = str(v)
        cu.size = 0.016
        cu.align_x = cu.align_y = "CENTER"
        o = bpy.data.objects.new(f"dial_num_{v}", cu)
        col.objects.link(o)
        o.parent = padre
        r = 0.0525
        o.location = (-math.sin(a) * r, 0.0048, math.cos(a) * r)
        o.rotation_euler = (math.radians(-90), 0, 0)   # el texto mira a +Y
        o.rotation_euler = (math.radians(90), 0, math.radians(180))
        cu.materials.append(N["tinta_roja"] if v >= 180 else N["tinta"])
        obj.append(o)
    # aguja: pivote que gira alrededor de Y (eje del dial)
    piv = bpy.data.objects.new("aguja_pivote", None)
    col.objects.link(piv)
    piv.parent = padre
    piv.location = (0, 0.007, 0)
    ag = bmesh.new()
    pts = [(-0.0035, 0, -0.015), (0.0035, 0, -0.015), (0.0016, 0, 0.082), (-0.0016, 0, 0.082)]
    ag.faces.new([ag.verts.new(p) for p in pts])
    cubo = C.bm_cilindro((0, 0.001, 0), 0.0085, 0.006, eje="Y", lados=16)
    C.poner_material(cubo, 1)
    aguja = C.desde_bmesh("aguja", C.unir(ag, cubo), col, [N["aguja"], N["acero_osc"]], padre=piv, suave=False)
    obj.append(aguja)
    return {"obj": obj, "pivote": piv, "ang": ang, "padre": padre}


# ================================================================================ volante y bolsa
def construir_volante(col, raiz, N):
    """Volante de tres brazos con tapa central (dos solapas en H), inflador y bolsa."""
    g = bpy.data.objects.new("volante_grupo", None)
    col.objects.link(g)
    g.parent = raiz
    g.location = VOL
    g.rotation_euler = (INCL, 0, 0)    # +X rota el plano XZ hacia +Y: la cara mira a +Y y arriba
    obj = []
    # eje local del volante: plano XZ, el conductor ve la cara desde +Y
    R, r = 0.185, 0.0155
    n, m = 56, 10
    anillos = []
    for i in range(n):
        a = math.tau * i / n
        c, s = math.cos(a), math.sin(a)
        anillo = []
        for j in range(m):
            b = math.tau * j / m
            rr = R + r * math.cos(b) * (1.0 + 0.25 * (math.cos(2 * a) * 0 + 0))
            anillo.append((rr * c, r * 0.92 * math.sin(b), rr * s))
        anillos.append(anillo)
    V, F = C.loft(anillos, cerrado=True)
    # el loft cierra solo en un sentido: añadimos el cierre longitudinal
    n_pts = m
    for j in range(n_pts):
        j2 = (j + 1) % n_pts
        F.append(((n - 1) * n_pts + j, (n - 1) * n_pts + j2, j2, j))
    rim = C.objeto("volante_aro", V, F, col, [N["cuero"]], padre=g, suave=True)
    obj.append(rim)
    bm_esp = bmesh.new()
    for ang_ in (math.radians(180 + 0), math.radians(0), math.radians(270)):
        b = C.bm_caja((0, 0, 0), (0.17, 0.014, 0.034), bisel=0.005, seg=1)
        bmesh.ops.translate(b, verts=b.verts[:], vec=(0.115, 0, 0))
        bmesh.ops.rotate(b, verts=b.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(ang_, 3, "Y"))
        C.poner_material(b, 0)
        bm_esp = C.unir(bm_esp, b)
    obj.append(C.desde_bmesh("volante_brazos", bm_esp, col, [N["acero_osc"]], padre=g, suave=True))
    # cubo con tapa: el cubo es un cilindro corto; la tapa son dos solapas (arriba y abajo) con articulación en x
    cubo = C.bm_cilindro((0, -0.012, 0), 0.062, 0.03, eje="Y", lados=32)
    C.poner_material(cubo, 0)
    obj.append(C.desde_bmesh("volante_cubo", cubo, col, [N["acero_osc"]], padre=g, suave=True))
    tapas = []
    for s, nombre in ((1, "tapa_sup"), (-1, "tapa_inf")):
        piv = bpy.data.objects.new("pivote_" + nombre, None)
        col.objects.link(piv)
        piv.parent = g
        piv.location = (0, 0.004, s * 0.062)       # bisagra en el borde exterior de la solapa
        b = C.bm_cilindro((0, 0.006, 0), 0.062, 0.016, eje="Y", lados=32)
        for v in b.verts:
            v.co.z = max(v.co.z, 0.001) if s > 0 else min(v.co.z, -0.001)
            v.co.z -= s * 0.062
        C.poner_material(b, 0)
        t = C.desde_bmesh(nombre, b, col, [N["cuero"]], padre=piv, suave=True)
        tapas.append((piv, t, s))
        obj.append(t)
    # inflador: disco con pastillas
    infl = C.bm_cilindro((0, -0.035, 0), 0.052, 0.03, eje="Y", lados=28)
    C.poner_material(infl, 0)
    pastillas = []
    for k in range(8):
        a = math.tau * k / 8
        p = C.bm_cilindro((0.038 * math.cos(a), -0.052, 0.038 * math.sin(a)), 0.009, 0.014, eje="Y", lados=10)
        C.poner_material(p, 1)
        pastillas.append(p)
    inflador = C.desde_bmesh("inflador", C.unir(infl, *pastillas), col, [N["acero"], N["oro"]], padre=g, suave=True)
    obj.append(inflador)
    # columna de dirección
    col_ = C.bm_cilindro((0, -0.10, 0), 0.025, 0.18, eje="Y", lados=14)
    C.poner_material(col_, 0)
    obj.append(C.desde_bmesh("columna", col_, col, [N["acero_osc"]], padre=g, suave=True))
    return {"obj": obj, "grupo": g, "tapas": tapas, "inflador": inflador, "aro": rim}


def construir_bolsa(col, raiz, N, ctrl):
    """Bolsa de aire: esfera aplastada con costuras y ventilas, con claves encadenadas
    plegada -> 1/3 -> 2/3 -> llena y claves relativas a la llena (abolladura de la cabeza, desinflado)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=36, v_segments=22, radius=1.0)
    rad = Vector((0.185, 0.155, 0.20))
    for v in bm.verts:
        p = v.co
        # forma: más ancha adelante (cara hacia el conductor), cola hacia el volante
        y = p.y
        k = 1.0 if y > -0.2 else 0.78 + 0.22 * (y + 1.0) / 0.8
        v.co = Vector((p.x * rad.x * k, p.y * rad.y, p.z * rad.z * k)) + BOLSA_C
    # aplana el lado de atrás hacia el volante
    for v in bm.verts:
        if v.co.y < BOLSA_C.y - 0.10:
            v.co.y = BOLSA_C.y - 0.10 + (v.co.y - (BOLSA_C.y - 0.10)) * 0.25
    for f in bm.faces:
        f.material_index = 0
    # ventilas (dos puntos oscuros) por material
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y < BOLSA_C.y - 0.04 and abs(abs(c.x - BOLSA_C.x) - 0.12) < 0.03 and abs(c.z - BOLSA_C.z) < 0.04:
            f.material_index = 1
    o = _obj("bolsa", bm, col, [N["bolsa"], N["bolsa_vent"]], raiz)
    base_co = [v.co.copy() for v in o.data.vertices]
    hub = HUB

    def etapa(p, f):
        # f en 0..1 = cuánto de la bolsa llena: crece desde el cubo, primero hacia el conductor y hacia arriba
        s = Vector((0.12 + 0.88 * f, 0.10 + 0.90 * f ** 0.8, 0.10 + 0.90 * f))
        q = hub + Vector(((p.x - hub.x) * s.x, (p.y - hub.y) * s.y, (p.z - hub.z) * s.z))
        return q

    o.shape_key_add(name="Basis", from_mo=False) if False else o.shape_key_add(name="Basis", from_mix=False)
    for j, p in enumerate(base_co):
        o.data.shape_keys.key_blocks["Basis"].data[j].co = etapa(p, 0.0)   # plegada dentro del cubo
    previa = o.data.shape_keys.key_blocks["Basis"]
    llena = None
    for i, f in enumerate((1 / 3, 2 / 3, 1.0)):
        k = o.shape_key_add(name=f"infla_{i + 1}", from_mix=False)
        k.relative_key = previa
        for j, p in enumerate(base_co):
            k.data[j].co = etapa(p, f)
        previa = k
        llena = k
    # abolladura: la cabeza empuja el centro de la cara hacia el volante
    cab = Vector((XD, -0.02, 1.10))
    dent = o.shape_key_add(name="abolla", from_mix=False)
    dent.relative_key = llena
    for j, p in enumerate(base_co):
        d = (p - cab).length
        w = max(0.0, 1.0 - d / 0.17) ** 1.3
        dent.data[j].co = p + Vector((0.0, -0.15 * w, -0.01 * w)) + Vector(((cab.x - p.x) * 0.0, 0, 0))
    des = o.shape_key_add(name="desinfla", from_mix=False)
    des.relative_key = llena
    for j, p in enumerate(base_co):
        s = Vector((0.82, 0.45, 0.75))
        des.data[j].co = hub + Vector(((p.x - hub.x) * s.x, (p.y - hub.y) * s.y, (p.z - hub.z) * s.z)) + Vector((0, 0, -0.03))
    ks = o.data.shape_keys
    exprs = {"infla_1": "max(0,min(1,b))", "infla_2": "max(0,min(1,b-1))", "infla_3": "max(0,min(1,b-2))"}
    for nombre, e in exprs.items():
        C.driver_valor(ks, f'key_blocks["{nombre}"].value', ctrl, "bolsa", e, var="b")
    C.driver_valor(ks, 'key_blocks["abolla"].value', ctrl, "dent", "max(0,min(1,b))", var="b")
    C.driver_valor(ks, 'key_blocks["desinfla"].value', ctrl, "desinfla", "max(0,min(1,b))", var="b")
    return o


# ================================================================================ cinturón
def puntos_cinta(retro=0.0):
    """Trayectoria de la cinta (tres puntos) sobre el torso sentado: (punto, peso de seguimiento del torso)."""
    return [
        ((-0.835, 0.52, 1.28), 0.0),     # anillo guía en el pilar B
        ((-0.62, 0.40, 1.24), 0.55),
        ((-0.50, 0.255, 1.17), 0.92),    # hombro
        ((-0.44, 0.20, 1.04), 1.0),
        ((-0.36, 0.185, 0.92), 1.0),     # pecho
        ((-0.30, 0.20, 0.78), 0.95),
        ((-0.25, 0.235, 0.64), 0.7),     # cadera interior (lengüeta)
        ((-0.22, 0.34, 0.585), 0.2),
    ]


def construir_cinturon(col, raiz, N, ctrl):
    """Cinta como cinta plana con claves: avance (m del torso hacia -Y), hueco (cinta floja), suelto (colgada del pilar)."""
    pts = [Vector(p) for p, _ in puntos_cinta()]
    pesos = [w for _, w in puntos_cinta()]
    # subdivide la polilínea suavemente
    lisa = []
    N_ = 40
    cur = C.chaikin([tuple(p) + (w,) for p, w in zip(pts, pesos)], 3, cerrado=False)
    cuerpo = [Vector(p[:3]) for p in cur]
    w_ = [p[3] for p in cur]
    # tramo de regazo: de la lengüeta al ancla exterior baja
    lap = [Vector(p) for p in ((-0.22, 0.34, 0.585), (-0.40, 0.42, 0.60), (-0.60, 0.46, 0.58), (-0.80, 0.50, 0.40))]
    lap_c = C.chaikin([tuple(p) + (w,) for p, w in zip(lap, (0.25, 0.4, 0.15, 0.0))], 3, cerrado=False)
    pts_t = cuerpo + [Vector(p[:3]) for p in lap_c[1:]]
    w_t = w_ + [p[3] for p in lap_c[1:]]
    V, F = C.cinta_plana([tuple(p) for p in pts_t], 0.048, 0.004, normal_ref=(0.3, 0.9, 0.0))
    o = C.objeto("cinta_cinturon", V, F, col, [N["cinta"]], padre=raiz, suave=False)
    base = [v.co.copy() for v in o.data.vertices]
    nv = len(base) // 4 if False else None
    # peso por vértice según su punto de la polilínea (4 vértices por punto)
    def peso(j):
        return w_t[min(j // 4, len(w_t) - 1)]
    o.shape_key_add(name="Basis", from_mix=False)
    # avance: 1 m de desplazamiento hacia -Y ponderado (value = m)
    k1 = o.shape_key_add(name="avance", from_mix=False)
    k2 = o.shape_key_add(name="hueco", from_mix=False)
    k3 = o.shape_key_add(name="suelto", from_mix=False)
    colgando = [Vector((-0.80, 0.52, 1.28)), Vector((-0.82, 0.50, 0.90))]
    for j, p in enumerate(base):
        w = peso(j)
        k1.data[j].co = p + Vector((0.0, -1.0, 0.18)) * w * 1.0
        k2.data[j].co = p + Vector((0.0, -1.0, 0.0)) * min(w, 1.0) * 1.0 + Vector((0.0, 0, 0.0))
        # suelto: todo hacia el pilar, colgando recto
        t = min(j // 4, len(pts_t) - 1) / max(len(pts_t) - 1, 1)
        q = Vector((-0.82 + 0.02 * t, 0.50 + 0.01 * t, 1.28 - 0.95 * min(t * 1.25, 1.0)))
        k3.data[j].co = q + (p - Vector(pts_t[min(j // 4, len(pts_t) - 1)]))
    ks = o.data.shape_keys
    C.driver_valor(ks, 'key_blocks["avance"].value', ctrl, "avance", "a")
    C.driver_valor(ks, 'key_blocks["hueco"].value', ctrl, "hueco", "a")
    C.driver_valor(ks, 'key_blocks["suelto"].value', ctrl, "suelto", "a")
    # lengüeta y hebilla
    leng = C.bm_caja((-0.22, 0.34, 0.585), (0.075, 0.035, 0.10), bisel=0.008, seg=1)
    C.poner_material(leng, 0)
    lengueta = _obj("lengueta", leng, col, [N["acero"]], raiz)
    heb = C.bm_caja((-0.12, 0.36, 0.55), (0.04, 0.05, 0.14), bisel=0.01, seg=2)
    C.poner_material(heb, 0)
    hebilla = _obj("hebilla", heb, col, [N["acero_osc"]], raiz)
    anilla = C.bm_caja((-0.835, 0.52, 1.28), (0.065, 0.02, 0.06), bisel=0.006, seg=1)
    C.poner_material(anilla, 0)
    o_an = _obj("anillo_guia", anilla, col, [N["acero"]], raiz)
    return {"cinta": o, "lengueta": lengueta, "hebilla": hebilla, "anillo": o_an}


def construir_retractor(col, raiz, N):
    """Carrete + pretensor (tubo con carga y pistón) + limitador (barra de torsión) en la base del pilar B."""
    centro = Vector((-0.76, 0.55, 0.28))
    caja = C.bm_caja((centro.x, centro.y, centro.z), (0.11, 0.15, 0.17), bisel=0.012, seg=2)
    C.poner_material(caja, 0)
    carcasa = _obj("retractor_caja", caja, col, [N["acero_osc"]], raiz)
    carcasa.display_type = "TEXTURED"
    # carrete que gira (eje X)
    piv = bpy.data.objects.new("carrete_pivote", None)
    col.objects.link(piv)
    piv.parent = raiz
    piv.location = centro
    bm = C.bm_cilindro((0, 0, 0), 0.034, 0.09, eje="X", lados=24)
    C.poner_material(bm, 0)
    for k in range(4):
        a = math.tau * k / 4
        r = C.bm_caja((0.0, 0.0, 0.0), (0.095, 0.012, 0.062), bisel=0.002, seg=1)
        bmesh.ops.translate(r, verts=r.verts[:], vec=(0, 0, 0.024))
        bmesh.ops.rotate(r, verts=r.verts[:], cent=(0, 0, 0), matrix=Matrix.Rotation(a, 3, "X"))
        C.poner_material(r, 1)
        bm = C.unir(bm, r)
    # cinta enrollada
    rollo = C.bm_cilindro((0, 0, 0), 0.050, 0.055, eje="X", lados=28)
    C.poner_material(rollo, 2)
    bm = C.unir(bm, rollo)
    carrete = C.desde_bmesh("carrete", bm, col, [N["acero"], N["alumi"], N["cinta"]], padre=piv, suave=True)
    # limitador: barra de torsión (se ve girar) en el eje del carrete
    barra = C.bm_cilindro((0.058, 0, 0), 0.013, 0.05, eje="X", lados=14)
    C.poner_material(barra, 0)
    for k in range(6):
        a = math.tau * k / 6
        ranura = C.bm_caja((0.058, 0.0, 0.0), (0.05, 0.004, 0.012), bisel=0.0, seg=1)
        bmesh.ops.translate(ranura, verts=ranura.verts[:], vec=(0, 0, 0.011))
        bmesh.ops.rotate(ranura, verts=ranura.verts[:], cent=(0.058, 0, 0), matrix=Matrix.Rotation(a, 3, "X"))
        C.poner_material(ranura, 1)
        barra = C.unir(barra, ranura)
    lim = C.desde_bmesh("limitador", barra, col, [N["alumi"], N["oro"]], padre=piv, suave=True)
    # pretensor: tubo de la carga con pistón y engrane
    tubo = C.bm_cilindro((centro.x - 0.075, centro.y, centro.z + 0.14), 0.020, 0.30, eje="Z", lados=16)
    C.poner_material(tubo, 0)
    tubo_o = _obj("pretensor_tubo", tubo, col, [N["acero"]], raiz)
    carga = C.bm_cilindro((centro.x - 0.075, centro.y, centro.z + 0.285), 0.024, 0.045, eje="Z", lados=14)
    C.poner_material(carga, 0)
    carga_o = _obj("pretensor_carga", carga, col, [N["carga"]], raiz)
    pist = C.bm_cilindro((centro.x - 0.075, centro.y, centro.z + 0.06), 0.015, 0.10, eje="Z", lados=12)
    C.poner_material(pist, 0)
    piston = _obj("pretensor_piston", pist, col, [N["alumi"]], raiz)
    return {"caja": carcasa, "carrete_piv": piv, "carrete": carrete, "limitador": lim, "tubo": tubo_o, "carga": carga_o,
            "piston": piston, "centro": centro}


# ================================================================================ sensor y cables
def construir_sensor(col, raiz, N):
    caja = C.bm_caja((0.0, -0.20, 0.36), (0.12, 0.10, 0.045), bisel=0.008, seg=2)
    C.poner_material(caja, 0)
    pcb = C.bm_caja((0.0, -0.20, 0.386), (0.105, 0.085, 0.004), bisel=0.0, seg=1)
    C.poner_material(pcb, 1)
    chips = []
    for dx, dy, w, h in ((-0.03, 0.01, 0.025, 0.025), (0.02, -0.015, 0.018, 0.018), (0.035, 0.02, 0.012, 0.012)):
        c = C.bm_caja((dx, -0.20 + dy, 0.392), (w, h, 0.006), bisel=0.001, seg=1)
        C.poner_material(c, 2)
        chips.append(c)
    conector = C.bm_caja((-0.06, -0.20, 0.37), (0.02, 0.04, 0.02), bisel=0.002, seg=1)
    C.poner_material(conector, 2)
    cuerpo = C.desde_bmesh("modulo_bolsa", C.unir(caja, pcb, conector, *chips), col, [N["acero_osc"], N["pcb"], N["chip"]],
                           padre=raiz, suave=False)
    led = C.bm_cilindro((0.04, -0.20, 0.394), 0.006, 0.004, lados=10)
    C.poner_material(led, 0)
    led_o = _obj("modulo_led", led, col, [N["led_modulo"]], raiz)
    led_o["flash"] = 0.0
    return {"modulo": cuerpo, "led": led_o}


def _cable(nombre, col, raiz, mat, pts, radio=0.007):
    P = C.chaikin([tuple(p) for p in pts], 3, cerrado=False)
    V, F, T = C.tubo(P, radio, lados=6, tapas=True)
    o = C.objeto(nombre, V, F, col, [mat], padre=raiz, suave=True)
    at = o.data.attributes.new("t", "FLOAT", "POINT")
    at.data.foreach_set("value", T)
    # emisión de un pulso que corre: máscara por distancia al valor de la propiedad
    nt = mat.node_tree
    b = C._bsdf(mat)
    a_t = nt.nodes.new("ShaderNodeAttribute")
    a_t.attribute_type, a_t.attribute_name = "GEOMETRY", "t"
    prop = "pulso_a" if "a" in nombre[-1] else "pulso_b"
    a_p = nt.nodes.new("ShaderNodeAttribute")
    a_p.attribute_type, a_p.attribute_name = "OBJECT", "pulso"
    rest = nt.nodes.new("ShaderNodeMath")
    rest.operation = "SUBTRACT"
    nt.links.new(a_t.outputs["Fac"], rest.inputs[0])
    nt.links.new(a_p.outputs["Fac"], rest.inputs[1])
    ab = nt.nodes.new("ShaderNodeMath")
    ab.operation = "ABSOLUTE"
    nt.links.new(rest.outputs[0], ab.inputs[0])
    inv = nt.nodes.new("ShaderNodeMapRange")
    inv.inputs["From Min"].default_value = 0.0
    inv.inputs["From Max"].default_value = 0.10
    inv.inputs["To Min"].default_value = 1.0
    inv.inputs["To Max"].default_value = 0.0
    nt.links.new(ab.outputs[0], inv.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 30.0
    nt.links.new(inv.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], b.inputs["Emission Strength"])
    o["pulso"] = -5.0
    return o


def construir_cables(col, raiz, N, ret_centro):
    a = _cable("cable_retractor_a", col, raiz, N["cable_rojo"],
               [(0.0, -0.20, 0.38), (-0.20, -0.10, 0.34), (-0.50, 0.15, 0.30), (-0.72, 0.45, 0.30)])
    b = _cable("cable_volante_b", col, raiz, N["cable_azul"],
               [(0.0, -0.20, 0.38), (-0.12, -0.30, 0.45), (-0.30, -0.35, 0.60), (-0.38, -0.33, 0.78), (XD, -0.30, 0.84)])
    return {"a": a, "b": b}


# ================================================================================ efectos
def construir_efectos(col, raiz, M):
    """Polvo del impacto (esferas grises que se hinchan), vapor del radiador y esquirlas de los faros."""
    polvo_mat = C.mat("fx_polvo", (0.50, 0.46, 0.40), rug=1.0, alfa=0.30)
    vapor_mat = C.mat("fx_vapor", (0.9, 0.92, 0.95), rug=1.0, alfa=0.35)
    esquirla_mat = C.mat("fx_esquirla", (0.8, 0.9, 1.0), metal=0.0, rug=0.05, alfa=0.55, ior=1.5)
    import random
    rnd = random.Random(4)
    polvo, vapor, esquirlas = [], [], []
    for i in range(14):
        bm = C.bm_esfera((0, 0, 0), 0.22, seg=10, anillos=7)
        C.poner_material(bm, 0)
        o = _obj(f"polvo_{i}", bm, col, [polvo_mat], None, suave=True)
        o.location = (rnd.uniform(-1.1, 1.1), -2.42, rnd.uniform(0.2, 1.1))
        o["v"] = (rnd.uniform(-0.6, 0.6), rnd.uniform(0.7, 2.2), rnd.uniform(0.0, 1.0))
        o.scale = (0.0005, 0.0005, 0.0005)
        polvo.append(o)
    for i in range(10):
        bm = C.bm_esfera((0, 0, 0), 0.18, seg=10, anillos=7)
        C.poner_material(bm, 0)
        o = _obj(f"vapor_{i}", bm, col, [vapor_mat], None, suave=True)
        o.location = (rnd.uniform(-0.45, 0.45), rnd.uniform(-1.8, -1.3), 1.0)
        o["v"] = (rnd.uniform(-0.2, 0.2), rnd.uniform(-0.15, 0.25), rnd.uniform(0.5, 1.2))
        o.scale = (0.0005, 0.0005, 0.0005)
        vapor.append(o)
    ambar_mat = C.mat("fx_esquirla_ambar", (0.95, 0.30, 0.02), rug=0.08, alfa=0.9, ior=1.5, emision=(1.0, 0.35, 0.02), fuerza=0.6)
    negro_mat = C.mat("fx_esquirla_negra", (0.02, 0.02, 0.025), rug=0.3)
    for i in range(44):
        s = rnd.choice((-1, 1))
        # lasca triangular (cuña) de cristal del faro, de 3 a 11 cm
        L = rnd.uniform(0.03, 0.11)
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in ((0, 0, 0), (L, 0.15 * L, 0), (0.35 * L, -0.2 * L, 0.0), (0.3 * L, 0.0, 0.012))]
        bm.faces.new((vs[0], vs[1], vs[2]))
        bm.faces.new((vs[0], vs[3], vs[1]))
        bm.faces.new((vs[1], vs[3], vs[2]))
        bm.faces.new((vs[2], vs[3], vs[0]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        C.poner_material(bm, 0)
        mat = ambar_mat if i % 4 == 0 else (negro_mat if i % 7 == 0 else esquirla_mat)
        o = _obj(f"esquirla_{i}", bm, col, [mat], None, suave=False)
        o.location = (s * rnd.uniform(0.40, 0.80), -2.40, rnd.uniform(0.62, 0.80))
        o["v"] = (s * rnd.uniform(0.4, 2.6), rnd.uniform(0.8, 4.5), rnd.uniform(0.4, 3.2))
        o["w"] = (rnd.uniform(-12, 12), rnd.uniform(-12, 12), rnd.uniform(-12, 12))
        o.scale = (0.0005, 0.0005, 0.0005)
        esquirlas.append(o)
    return {"polvo": polvo, "vapor": vapor, "esquirlas": esquirlas}
