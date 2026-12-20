"""Laboratorio de choques (video 04, parte 2): nave cerrada en (400, 0, 0), Bel Air 1959 (turquesa y blanco, aletas, cromo)
contra Malibu 2009 (vino metálico) a 64 km/h, desplazados 40 %, con dos maniquíes amarillos de pruebas.

construir(col, E) -> dict(raiz, anclas, grupos, objetos, ...)
estado(ms) -> dict;  canales(R, f, s, interp);  ver(R, visible, f);  accion_luces(E) -> fn(f0, f1)
Ejes del lab: el Bel Air viene de +Y hacia -Y (frente en su -Y local), el Malibu de -Y hacia +Y (girado 180 grados).
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from maquinas import auto_moderno as A
from maquinas import auto_sketchfab as AS
from maquinas import choque_comun as C
from maquinas import contexto

ORIGEN = Vector((400.0, 0.0, 0.0))
V_AUTO = 17.8
T_FRENA = 0.090
XBA, XMB = 0.57, -0.57        # desplazamiento lateral: ~40 % de traslape
LBA, LMB = 5.4, 4.87
CRUSH_BA, CRUSH_MB = 1.0, 0.6
UP_PISO_BA, UP_PISO_MB = 0.62, 0.07
XD = 0.40                     # asiento del conductor (lado exterior de cada auto en la pista)
ZP = 0.32                     # altura del pivote del maniquí


def _sm(x):
    return C.suavizar(x)


def _r(x, a, b):
    return C.rampa(x, a, b)


# ---------------------------------------------------------------------------------------------- utilidades
def _suave(tab, vueltas=3):
    """Polilínea de filas (y, a, b, ...) suavizada con Chaikin (abierta) para interpolar sin quiebres."""
    pts = C.chaikin([tuple(r) for r in tab], vueltas, cerrado=False)
    pts = [tuple(tab[0])] + pts + [tuple(tab[-1])]
    return pts


def _interp(pts, y):
    if y <= pts[0][0]:
        return pts[0][1:]
    for a, b in zip(pts, pts[1:]):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / max(b[0] - a[0], 1e-9)
            return tuple(a[k] + (b[k] - a[k]) * t for k in range(1, len(a)))
    return pts[-1][1:]


def _se(hw, zb, zt, n=3.4, N=36):
    """Anillo (x, z) de una superelipse (rectángulo redondeado)."""
    pts = []
    zc, hz = (zb + zt) / 2, (zt - zb) / 2
    for k in range(N):
        a = math.tau * k / N
        c, s = math.cos(a), math.sin(a)
        pts.append((hw * math.copysign(abs(c) ** (2 / n), c), zc + hz * math.copysign(abs(s) ** (2 / n), s)))
    return pts


def _obj_bm(nombre, bm, col, mats, padre):
    C.poner_material(bm, 0) if not any(f.material_index for f in bm.faces) else None
    return C.desde_bmesh(nombre, bm, col, mats, padre=padre)


def _vf_a_bm(V, F, idx=None):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V]
    for i, f in enumerate(F):
        try:
            fc = bm.faces.new([vs[j] for j in f])
            if idx is not None:
                fc.material_index = idx[i]
        except ValueError:
            pass
    return bm


# ---------------------------------------------------------------------------------------------- carrocería genérica
class Coche:
    """Parámetros de un coche y sus piezas. Frente en -Y local, longitud centrada en y = 0."""

    def __init__(self, nombre, L, tabla, cab_ctrl, cab_y, belt_dh, arco, ejes, pilares, ancho_cab, exp_cab=3.0):
        self.nombre, self.L = nombre, L
        self.tabla = _suave(tabla)
        self.cab_ctrl = _suave(cab_ctrl)
        self.cab_y = cab_y
        self.belt_dh = belt_dh
        self.arco = arco
        self.ejes = ejes
        self.pilares = pilares
        self.ancho_cab = ancho_cab
        self.exp_cab = exp_cab

    def anillo_casco(self, y):
        hw, zb, zt = _interp(self.tabla, y)
        return _se(hw, zb, zt)


def _casco_inferior(co, col, raiz, mats, dos_tonos):
    ys = []
    y = -co.L / 2
    while y < co.L / 2:
        ys.append(y)
        y += 0.06 if abs(y) > 1.0 else 0.10
    ys.append(co.L / 2)
    anillos = []
    for y in ys:
        a = co.anillo_casco(y)
        anillos.append([(x, y, z) for x, z in a])
    # extremos más cerrados
    V, F = C.loft(anillos, tapa_ini=True, tapa_fin=True)
    V = [list(v) for v in V]
    # pasos de rueda: sube el fondo del casco alrededor de cada eje
    for v in V:
        for ya in co.ejes:
            dy = v[1] - ya
            if abs(dy) < co.arco and v[2] < 0.33 + math.sqrt(co.arco ** 2 - dy * dy):
                v[2] = max(v[2], 0.33 + math.sqrt(max(co.arco ** 2 - dy * dy, 0.0)) * 0.98)
    # quita la tapa del techo bajo la cabina (se ve el interior)
    ya, yb = co.cab_y
    borra = set()
    n = len(anillos[0])
    for fi, f in enumerate(F[:-2]):
        pts = [Vector(V[i]) for i in f]
        cx = sum(p.x for p in pts) / 4
        cy = sum(p.y for p in pts) / 4
        cz = sum(p.z for p in pts) / 4
        hw, zb, zt = _interp(co.tabla, cy)
        if ya + 0.05 < cy < yb - 0.05 and cz > zt - 0.04 and abs(cx) < hw - co.ancho_cab + 0.01:
            borra.add(fi)
    F2 = [f for i, f in enumerate(F) if i not in borra]
    bm = _vf_a_bm(V, F2)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        c = f.calc_center_median()
        f.material_index = 0
        if dos_tonos is not None and dos_tonos(c, f.normal):
            f.material_index = 1
    ob = C.desde_bmesh(co.nombre + "_cuerpo", bm, col, mats, padre=raiz)
    return ob


def _cabina(co, col, raiz, mats, tono_techo=0):
    """Invernadero: arco abierto por abajo; caras clasificadas en pintura (0), parabrisas (1), lateral (2), trasero (3)."""
    ya, yb = co.cab_y
    ys = [ya + i * 0.04 for i in range(int((yb - ya) / 0.04) + 1)]
    N = 28
    anillos = []
    H = []
    for y in ys:
        h = _interp(co.cab_ctrl, y)[0]
        hw, zb, zt = _interp(co.tabla, y)
        wb = hw - co.ancho_cab
        z0 = zt - 0.02
        pts = []
        for k in range(N + 1):
            th = math.pi * k / N
            c, s = math.cos(th), math.sin(th)
            t = abs(s) ** (2 / co.exp_cab)
            x = wb * math.copysign(abs(c) ** (2 / 3.0), c) * (1 - 0.16 * t)
            pts.append((x, y, z0 + h * t))
        anillos.append(pts)
        H.append(h)
    V, F = C.loft(anillos, cerrado=False)
    nn = N + 1
    keep, idx = [], []
    hmax = max(H)
    ys_techo = [y for y, h in zip(ys, H) if h > 0.90 * hmax]
    y0t, y1t = min(ys_techo), max(ys_techo)
    zt_max = max(_interp(co.tabla, y)[2] for y in ys) - 0.02 + hmax
    for fi, f in enumerate(F):
        pts = [Vector(V[i]) for i in f]
        c = sum(pts, Vector()) / 4
        hmed = sum(H[i // nn] for i in f) / 4
        if hmed < 0.04:
            continue
        keep.append(f)
        zt = _interp(co.tabla, c.y)[2]
        alto = c.z - (zt - 0.02)
        if c.y < y0t - 0.02:
            cls = 1 if alto > 0.03 else 0                       # parabrisas
        elif c.y > y1t + 0.02:
            cls = 3 if alto > 0.03 else 0                       # luneta
        elif c.z > zt_max - 0.07 or abs(c.x) < 0.30 and alto > 0.7 * hmax:
            cls = 0                                             # techo
        elif any(a_ < c.y < b_ for a_, b_ in co.pilares) or alto < 0.04:
            cls = 0                                             # pilares y cintura
        else:
            cls = 2                                             # vidrio lateral
        idx.append(cls)
    bm = _vf_a_bm(V, keep, idx)
    # normales hacia fuera: comprueba la cara del techo y vuelca si hace falta
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    techo = max(bm.faces, key=lambda f: f.calc_center_median().z)
    if techo.normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    clases = {}
    for f in bm.faces:
        clases.setdefault(f.material_index, []).append(f)
    # partir en objetos por clase (cada uno con su material)
    me = bpy.data.meshes.new("_cab")
    bm.to_mesh(me)
    objs = {}
    nombres = {0: "techo", 1: "parabrisas", 2: "lateral", 3: "trasero"}
    for cls, nom in nombres.items():
        b2 = bmesh.new()
        b2.from_mesh(me)
        borrar = [f for f in b2.faces if f.material_index != cls]
        bmesh.ops.delete(b2, geom=borrar, context="FACES")
        for f in b2.faces:
            f.material_index = 0
        if not b2.faces:
            b2.free()
            continue
        m = mats[cls]
        o = C.desde_bmesh(f"{co.nombre}_{nom}", b2, col, [m], padre=raiz)
        objs[nom] = o
    bpy.data.meshes.remove(me)
    bm.free()
    return objs


# ---------------------------------------------------------------------------------------------- materiales
def _materiales(M):
    L = {}
    L["turquesa"] = C.mat("lab_turquesa", (0.035, 0.42, 0.40), metal=0.1, rug=0.22, coat=1.0, coat_rug=0.03)
    L["blanco"] = C.mat("lab_blanco", (0.68, 0.68, 0.64), metal=0.05, rug=0.25, coat=1.0, coat_rug=0.03)
    L["vino"] = C.mat("lab_vino", (0.075, 0.003, 0.010), metal=0.5, rug=0.30, coat=1.0, coat_rug=0.015)
    C.ruido_bump(L["vino"], escala=900.0, fuerza=0.03)
    L["vidrio"] = M["vidrio"]
    L["cromo"] = M["cromo"]
    L["negro"] = M["negro_brillo"]
    L["plastico"] = M["plastico"]
    L["goma"] = M["goma"]
    L["rojo"] = M["lente_roja"]
    L["faro"] = M["luz_led"]
    L["lente"] = M["lente"]
    L["interior"] = C.mat("lab_interior_claro", (0.35, 0.33, 0.28), rug=0.6, sheen=0.3)
    L["interior_osc"] = C.mat("lab_interior_osc", (0.02, 0.02, 0.025), rug=0.7)
    L["acero"] = C.mat("lab_acero", (0.07, 0.075, 0.085), metal=1.0, rug=0.5)
    L["acero_claro"] = C.mat("lab_acero_claro", (0.35, 0.36, 0.38), metal=1.0, rug=0.35)
    L["amarillo"] = C.mat("lab_maniqui_amarillo", (0.80, 0.52, 0.015), rug=0.35, coat=0.5, coat_rug=0.15)
    L["negro_m"] = C.mat("lab_maniqui_negro", (0.012, 0.012, 0.014), rug=0.5)
    L["chaqueta"] = C.mat("lab_maniqui_ropa", (0.045, 0.050, 0.065), rug=0.9, sheen=0.4)
    L["bolsa"] = C.mat("lab_bolsa", (0.82, 0.80, 0.74), rug=0.8, sheen=0.5)
    L["vidrio_roto"] = _vidrio_roto()
    L["ambar"] = C.mat("lab_ambar", (0.9, 0.35, 0.03), rug=0.1, alfa=0.8, emision=(1.0, 0.4, 0.05), fuerza=0.5)
    return L


def _vidrio_roto():
    """Parabrisas estrellado: telaraña de grietas blancas (Voronoi, distancia al borde) sobre vidrio transparente."""
    m = C.mat("lab_vidrio_roto", (0.8, 0.85, 0.9), rug=0.15, alfa=0.9, ior=1.5)
    nt = m.node_tree
    b = C._bsdf(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    v = nt.nodes.new("ShaderNodeTexVoronoi")
    v.feature = "DISTANCE_TO_EDGE"
    v.inputs["Scale"].default_value = 13.0
    nt.links.new(tc.outputs["Object"], v.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 0.045
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.10
    nt.links.new(v.outputs["Distance"], mr.inputs["Value"])
    nt.links.new(mr.outputs[0], b.inputs["Alpha"])
    b.inputs["Base Color"].default_value = (0.9, 0.92, 0.95, 1)
    b.inputs["Roughness"].default_value = 0.3
    return m


# ---------------------------------------------------------------------------------------------- nave
def _plano(nombre, col, padre, x0, x1, y0, y1, z, mat, inv=False):
    V = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    F = [(0, 1, 2, 3)] if not inv else [(3, 2, 1, 0)]
    return C.objeto(nombre, V, F, col, [mat], suave=False, padre=padre)


def _pared(nombre, col, padre, a, b, mat):
    """Cuadrilátero entre cuatro esquinas (a..b diagonal opuesta con z de 0 a 9 en x o y fijos)."""
    V, F = a
    return C.objeto(nombre, V, F, col, [mat], suave=False, padre=padre)


def _sector(r, a0, a1, z, n=10):
    V = [(0, 0, z)] + [(r * math.cos(a0 + (a1 - a0) * i / n), r * math.sin(a0 + (a1 - a0) * i / n), z) for i in range(n + 1)]
    F = [(0, i + 1, i + 2) for i in range(n)]
    return V, F


def _blanco_negro_cuadrantes(nombre, col, padre, r, mats):
    """Círculo de calibración: dos cuadrantes amarillos y dos negros. Plano en XY (se rota para ponerlo en una puerta)."""
    obs = []
    for k, (a0, m) in enumerate(((0, 0), (90, 1), (180, 0), (270, 1))):
        V, F = _sector(r, math.radians(a0), math.radians(a0 + 90), 0.0)
        obs.append(C.objeto(f"{nombre}_{k}", V, F, col, [mats[m]], suave=False, padre=padre))
    return obs


def _nave(col, L):
    raiz = bpy.data.objects.new("lab_raiz", None)
    col.objects.link(raiz)
    raiz.location = ORIGEN
    objs = []
    m_piso = C.mat("lab_piso", (0.17, 0.18, 0.19), metal=0.0, rug=0.5, coat=0.0, coat_rug=0.2)
    C.ruido_bump(m_piso, escala=40.0, fuerza=0.02)
    m_pared = C.mat("lab_pared", (0.50, 0.53, 0.55), rug=0.7)
    C.ruido_bump(m_pared, escala=60.0, fuerza=0.05)
    m_techo = C.mat("lab_techo", (0.55, 0.56, 0.58), rug=0.8)
    m_techo.use_backface_culling = True
    m_amar = C.mat("lab_linea_amarilla", (0.85, 0.55, 0.01), rug=0.5)
    m_neg = C.mat("lab_linea_negra", (0.006, 0.006, 0.007), rug=0.6)
    m_estruc = C.mat("lab_estructura", (0.16, 0.17, 0.19), metal=0.6, rug=0.5)
    X, Y, H = 17.0, 30.0, 9.0
    objs.append(_plano("lab_piso", col, raiz, -X, X, -Y, Y, 0.0, m_piso))
    objs.append(_plano("lab_techo", col, raiz, -X, X, -Y, Y, H, m_techo, inv=True))
    for nom, (V, F) in (("p_n", ([(-X, Y, 0), (X, Y, 0), (X, Y, H), (-X, Y, H)], [(3, 2, 1, 0)])),
                        ("p_s", ([(-X, -Y, 0), (X, -Y, 0), (X, -Y, H), (-X, -Y, H)], [(0, 1, 2, 3)])),
                        ("p_e", ([(X, -Y, 0), (X, Y, 0), (X, Y, H), (X, -Y, H)], [(3, 2, 1, 0)])),
                        ("p_o", ([(-X, -Y, 0), (-X, Y, 0), (-X, Y, H), (-X, -Y, H)], [(0, 1, 2, 3)]))):
        objs.append(C.objeto("lab_" + nom, V, F, col, [m_pared], suave=False, padre=raiz))
    # líneas del piso: amarillas a los lados de la pista, ranura negra del cable al centro, bandas de seguridad
    for x in (-2.6, 2.6):
        objs.append(_plano(f"lab_linea_{x}", col, raiz, x - 0.07, x + 0.07, -Y, Y, 0.002, m_amar))
    objs.append(_plano("lab_ranura", col, raiz, -0.05, 0.05, -Y, Y, 0.002, m_neg))
    for k, x in enumerate((-9.0, 9.0)):
        objs.append(_plano(f"lab_franja_{k}", col, raiz, x - 0.4, x + 0.4, -Y, Y, 0.002, m_amar))
        for j in range(-17, 17):
            y0 = j * 2.0
            objs.append(_plano(f"lab_hazard_{k}_{j}", col, raiz, x - 0.4, x + 0.4, y0, y0 + 0.6, 0.003, m_neg))
    techo_objs = [objs[1]]
    # vigas del techo y bancos de reflectores
    for y in range(-24, 25, 6):
        bm = C.bm_caja((0, y, H - 0.35), (2 * X, 0.5, 0.5), bisel=0.02, seg=1)
        C.poner_material(bm, 0)
        objs.append(C.desde_bmesh(f"lab_viga_{y}", bm, col, [m_estruc], padre=raiz))
        techo_objs.append(objs[-1])
    m_carc = C.mat("lab_carcasa_reflector", (0.02, 0.02, 0.022), metal=0.8, rug=0.4)
    bancos = []
    ys = (-7.5, -4.5, -1.5, 1.5, 4.5, 7.5)
    for i, y in enumerate(ys):
        for lado, x in enumerate((-1.6, 1.6)):
            m_lamp = C.mat(f"lab_lampara_{i}_{lado}", (0.9, 0.78, 0.6), rug=0.3, emision=(1.0, 0.82, 0.62), fuerza=0.0)
            C.con_propiedad(m_lamp, "enc", (1.0, 0.82, 0.62), 30.0)
            bm = C.bm_caja((0, 0, 0), (2.8, 1.1, 0.30), bisel=0.02, seg=1)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            for f in bm.faces:
                f.material_index = 1 if f.normal.z < -0.9 else 0
            b = C.desde_bmesh(f"lab_banco_{i}_{lado}", bm, col, [m_carc, m_lamp], padre=raiz, pos=(x, y, H - 0.9))
            b["enc"] = 0.0
            ld = bpy.data.lights.new(f"lab_foco_{i}_{lado}", "AREA")
            ld.shape = "RECTANGLE"
            ld.size, ld.size_y = 2.6, 1.0
            ld.color = (1.0, 0.84, 0.66)
            ld.energy = 0.0
            lo = bpy.data.objects.new(ld.name, ld)
            col.objects.link(lo)
            lo.parent = raiz
            lo.location = (x, y, H - 1.08)
            lo.rotation_euler = (0, 0, 0)
            objs += [b, lo]
            techo_objs.append(b)
            bancos.append((b, lo))
    # luz ambiente de nave grande: paneles de techo siempre encendidos, suaves (el contraste lo siguen dando los focos)
    for ix, ay in enumerate((-18.0, -6.0, 6.0, 18.0)):
        for jx, ax in enumerate((-9.0, 9.0)):
            la = bpy.data.lights.new(f"lab_ambiente_{ix}_{jx}", "AREA")
            la.shape = "RECTANGLE"
            la.size, la.size_y = 9.0, 9.0
            la.color = (0.92, 0.95, 1.0)
            la.energy = 320.0      # era 400 con sombra; sin sombra llega mas luz
            la.use_shadow = False   # relleno de 9 x 9 m: su sombra es casi invisible y era lo que hacia lento el lab
            lao = bpy.data.objects.new(la.name, la)
            col.objects.link(lao)
            lao.parent = raiz
            lao.location = (ax, ay, H - 0.3)
            objs.append(lao)
    # luz de paredes: cuatro paneles de lado que bañan las paredes de enfrente (nave grande, paredes claras)
    for k, (px, py) in enumerate(((X - 1.0, 0.0), (-X + 1.0, 0.0), (0.0, Y - 1.0), (0.0, -Y + 1.0))):
        lw = bpy.data.lights.new(f"lab_pared_luz_{k}", "AREA")
        lw.shape = "RECTANGLE"
        lw.size, lw.size_y = 14.0, 5.0
        lw.color = (0.95, 0.97, 1.0)
        lw.energy = 1450.0     # era 1800 con sombra
        lw.use_shadow = False       # luz de paredes: relleno, sin sombra (ahorro de render, 2026-12-20)
        lwo = bpy.data.objects.new(lw.name, lw)
        col.objects.link(lwo)
        lwo.parent = raiz
        lwo.location = (px, py, 5.5)
        lwo.rotation_euler = Vector((-px, -py, -1.5)).to_track_quat("-Z", "Y").to_euler()
        objs.append(lwo)
    # trípodes con cámaras de alta velocidad
    m_tri = C.mat("lab_tripode", (0.02, 0.02, 0.022), metal=0.9, rug=0.4)
    m_cam = C.mat("lab_camara", (0.05, 0.05, 0.055), metal=0.5, rug=0.35)
    for k, (x, y) in enumerate(((-5.5, -4.0), (5.5, -4.0), (-5.5, 4.0), (5.5, 4.0), (-6.5, 9.0), (6.5, -9.0))):
        pts = []
        top = Vector((x, y, 1.45))
        for a in (0, 120, 240):
            ar = math.radians(a + 20 * k)
            f = Vector((x + 0.55 * math.cos(ar), y + 0.55 * math.sin(ar), 0.0))
            V, F, _ = C.tubo([f, top], 0.018, lados=6, tapas=False)
            pts.append(_vf_a_bm(V, F))
        bm = C.unir(*pts)
        C.poner_material(bm, 0)
        objs.append(C.desde_bmesh(f"lab_tripode_{k}", bm, col, [m_tri], padre=raiz))
        d = (Vector((0, 0, 0.8)) - Vector((x, y, 1.55)))
        cam = C.bm_caja((0, 0, 0), (0.22, 0.34, 0.20), bisel=0.02, seg=2)
        lente = C.bm_cilindro((0, 0.22, 0), 0.07, 0.16, eje="Y", lados=18)
        bm = C.unir(cam, lente)
        C.poner_material(bm, 0)
        o = C.desde_bmesh(f"lab_camara_{k}", bm, col, [m_cam], padre=raiz, pos=(x, y, 1.55))
        o.rotation_euler = d.to_track_quat("Y", "Z").to_euler()
        objs.append(o)
    # marcas de calibración en el piso
    for k, (x, y) in enumerate(((-3.8, -6.0), (3.8, -6.0), (-3.8, 6.0), (3.8, 6.0))):
        gr = bpy.data.objects.new(f"lab_marca_{k}", None)
        col.objects.link(gr)
        gr.parent = raiz
        gr.location = (x, y, 0.004)
        objs.append(gr)
        for o in _blanco_negro_cuadrantes(f"lab_cuad_{k}", col, gr, 0.30, (m_amar, m_neg)):
            objs.append(o)
    return raiz, objs, bancos, techo_objs


# ---------------------------------------------------------------------------------------------- Bel Air y Malibu
def _faro_redondo(x, y, z, r, L, col, raiz):
    pass


def _tren_ruedas(col, raiz, M, co, x):
    ruedas = {}
    for nombre, (px, py) in (("rd_d", (x, co.ejes[0])), ("rd_i", (-x, co.ejes[0])), ("rt_d", (x, co.ejes[1])), ("rt_i", (-x, co.ejes[1]))):
        piv = bpy.data.objects.new(f"{co.nombre}_piv_{nombre}", None)
        col.objects.link(piv)
        piv.parent = raiz
        piv.location = (px, py, A.R_RUEDA)
        for o in A._rueda(col, M, f"{co.nombre}_{nombre}"):
            o.parent = piv
            if px < 0:
                o.rotation_euler = (0, 0, math.pi)
        ruedas[nombre] = piv
    return ruedas


def _cuerpo_maniqui(col, raiz, L, X, nombre):
    """Maniquí de pruebas sentado (cadera en (X, 0.30, 0.45)). Devuelve (pivote, [cuerpo, cabeza])."""
    piv = bpy.data.objects.new(nombre + "_piv", None)
    col.objects.link(piv)
    piv.parent = raiz
    piv.location = (X, 0.30, ZP)
    o = Vector((X, 0.30, 0.46))

    def r(p):   # a coordenadas relativas al pivote
        return tuple(Vector(p) - o)

    def cap(a, b, rad, mat, rad2=None):
        rad2 = rad if rad2 is None else rad2
        V, F, _ = C.tubo([r(a), r(b)], rad, lados=28, tapas=False, radio_fin=rad2)
        bm = C.unir(_vf_a_bm(V, F), C.bm_esfera(r(a), rad, seg=28, anillos=14), C.bm_esfera(r(b), rad2, seg=28, anillos=14))
        C.poner_material(bm, mat)
        return bm
    ch, pa, pi, ne = 0, 1, 2, 3
    P = []
    b = C.bm_esfera(r((X, 0.30, 0.50)), 1.0, esc=(0.17, 0.14, 0.11), seg=32, anillos=18); C.poner_material(b, pa); P.append(b)
    b = C.bm_esfera(r((X, 0.32, 0.88)), 1.0, esc=(0.19, 0.12, 0.28), seg=36, anillos=22); C.poner_material(b, ch); P.append(b)
    for s in (-1, 1):
        P.append(cap((X + s * 0.23, 0.33, 1.05), (X + s * 0.28, 0.10, 0.83), 0.056, ch, 0.047))
        b = C.bm_esfera(r((X + s * 0.23, 0.33, 1.05)), 0.066, seg=28, anillos=16); C.poner_material(b, ne); P.append(b)
        b = C.bm_esfera(r((X + s * 0.28, 0.10, 0.83)), 0.053, seg=28, anillos=16); C.poner_material(b, ne); P.append(b)
        P.append(cap((X + s * 0.28, 0.10, 0.83), (X + s * 0.19, -0.28, 0.94), 0.046, ch, 0.036))
        P.append(cap((X + s * 0.10, 0.28, 0.50), (X + s * 0.11, -0.14, 0.52), 0.082, pa, 0.064))
        b = C.bm_esfera(r((X + s * 0.11, -0.14, 0.52)), 0.068, seg=28, anillos=16); C.poner_material(b, ne); P.append(b)
        P.append(cap((X + s * 0.11, -0.14, 0.52), (X + s * 0.11, -0.40, 0.17), 0.060, pa, 0.044))
        b = C.bm_esfera(r((X + s * 0.11, -0.46, 0.12)), 1.0, esc=(0.06, 0.13, 0.05), seg=20, anillos=12); C.poner_material(b, ne); P.append(b)
        b = C.bm_esfera(r((X + s * 0.19, -0.30, 0.94)), 1.0, esc=(0.05, 0.05, 0.05), seg=20, anillos=12); C.poner_material(b, pi); P.append(b)
    cuerpo = C.desde_bmesh(nombre + "_cuerpo", C.unir(*P), col, [A_M["chaqueta"], A_M["chaqueta"], A_M["amarillo"], A_M["negro_m"]], padre=piv)
    # cabeza y cuello segmentado
    H = []
    for k in range(4):
        b = C.bm_cilindro(r((X, 0.32 - 0.004 * k, 1.13 + 0.028 * k)), 0.055, 0.022, eje="Z", lados=16); C.poner_material(b, ne); H.append(b)
    b = C.bm_esfera(r((X, 0.30, 1.30)), 1.0, esc=(0.095, 0.105, 0.12), seg=36, anillos=24); C.poner_material(b, pi); H.append(b)
    for s in (-1, 1):   # círculos de cuadrantes a los lados de la cabeza
        d = C.bm_cilindro(r((X + s * 0.093, 0.30, 1.31)), 0.040, 0.004, eje="X", lados=20); C.poner_material(d, ne); H.append(d)
        d = C.bm_cilindro(r((X + s * 0.096, 0.30, 1.31)), 0.028, 0.004, eje="X", lados=20); C.poner_material(d, pi); H.append(d)
    cabeza = C.desde_bmesh(nombre + "_cabeza", C.unir(*H), col, [A_M["chaqueta"], A_M["chaqueta"], A_M["amarillo"], A_M["negro_m"]], padre=piv)
    return piv, [cuerpo, cabeza]


A_M = {}


def _interior(col, raiz, co_nombre, L, X, bolsa, bucket):
    """Piso, cortafuegos, pedales, columna y volante, tablero, asientos. Devuelve dict de objetos por grupo."""
    r = {}
    acero = L["acero"]
    bm = C.bm_caja((0, 0.55, 0.22), (1.70, 2.3, 0.03), bisel=0.01, seg=1)
    C.poner_material(bm, 0)
    suelo = C.desde_bmesh(co_nombre + "_piso_int", bm, col, [L["interior_osc"]], padre=raiz)
    bm = C.bm_caja((0, -0.62, 0.55), (1.70, 0.03, 0.70), bisel=0.01, seg=1)
    C.poner_material(bm, 0)
    fuego = C.desde_bmesh(co_nombre + "_cortafuegos", bm, col, [L["interior_osc"]], padre=raiz)
    vig = []
    for x in (-0.80, 0.80):
        vig.append(C.bm_caja((x, 0.55, 0.20), (0.11, 2.3, 0.16), bisel=0.015, seg=1))
    vig.append(C.bm_caja((0, 0.55, 0.26), (0.26, 2.3, 0.14), bisel=0.03, seg=2))
    for y in (-0.45, 0.20, 0.85, 1.50):
        vig.append(C.bm_caja((0, y, 0.17), (1.70, 0.07, 0.07), bisel=0.01, seg=1))
    for x in (-0.28, 0.28):
        vig.append(C.bm_caja((x, 0.55, 0.19), (0.04, 2.3, 0.05), bisel=0.005, seg=1))
    for v in vig:
        C.poner_material(v, 0)
    vigas = C.desde_bmesh(co_nombre + "_vigas_piso", C.unir(*vig), col, [acero], padre=raiz)
    ped = []
    for k, x in enumerate((X - 0.10, X + 0.06)):
        b = C.bm_caja((x, -0.50, 0.30), (0.07 if k else 0.05, 0.05, 0.16), bisel=0.008, seg=1)
        C.poner_material(b, 0)
        ped.append(b)
    pedales = C.desde_bmesh(co_nombre + "_pedales", C.unir(*ped), col, [L["interior_osc"]], padre=raiz)
    r["piso"] = [suelo, fuego, pedales, vigas]
    r["resaltar"] = [vigas, pedales]
    # columna y volante
    V, F, _ = C.tubo([(X, -0.52, 0.80), (X, -0.28, 0.95)], 0.022, lados=10, tapas=True)
    col_ = C.desde_bmesh(co_nombre + "_columna", _vf_a_bm(V, F), col, [acero], padre=raiz)
    aro = []
    for k in range(40):
        a = math.tau * k / 40
        aro.append((X + 0.19 * math.cos(a), -0.28 + 0.0, 0.95 + 0.19 * math.sin(a) * 0.9))
    aro.append(aro[0])
    V, F, _ = C.tubo(aro, 0.013 if not bolsa else 0.017, lados=8, tapas=False)
    arom = _vf_a_bm(V, F)
    hub = C.bm_cilindro((X, -0.285, 0.95), 0.045 if not bolsa else 0.075, 0.03, eje="Y", lados=20)
    rayos = []
    for a in (0, 120, 240):
        ar = math.radians(a + 90)
        V, F, _ = C.tubo([(X, -0.285, 0.95), (X + 0.185 * math.cos(ar), -0.285, 0.95 + 0.17 * math.sin(ar))], 0.009, lados=6, tapas=True)
        rayos.append(_vf_a_bm(V, F))
    bm = C.unir(arom, hub, *rayos)
    C.poner_material(bm, 0)
    vol = C.desde_bmesh(co_nombre + "_volante", bm, col, [L["negro"] if bolsa else L["cromo"]], padre=raiz)
    r["volante"] = [col_, vol]
    # tablero y asientos
    bm = C.bm_caja((0, -0.42, 0.90), (1.75, 0.32, 0.22), bisel=0.04, seg=3)
    C.poner_material(bm, 0)
    tab = C.desde_bmesh(co_nombre + "_tablero", bm, col, [L["interior_osc"] if bolsa else L["interior"]], padre=raiz)
    asientos = []
    if bucket:
        for x in (-0.40, 0.40):
            b1 = C.bm_caja((x, 0.30, 0.40), (0.50, 0.55, 0.16), bisel=0.05, seg=3)
            b2 = C.bm_caja((x, 0.58, 0.72), (0.50, 0.12, 0.60), bisel=0.05, seg=3)
            asientos.append(C.unir(b1, b2))
    else:
        b1 = C.bm_caja((0, 0.30, 0.38), (1.55, 0.60, 0.16), bisel=0.05, seg=3)
        b2 = C.bm_caja((0, 0.62, 0.72), (1.55, 0.14, 0.62), bisel=0.05, seg=3)
        asientos.append(C.unir(b1, b2))
    b3 = C.bm_caja((0, 1.45, 0.45), (1.55, 0.55, 0.32), bisel=0.05, seg=3)
    b4 = C.bm_caja((0, 1.70, 0.80), (1.55, 0.14, 0.62), bisel=0.05, seg=3)
    asientos.append(C.unir(b3, b4))
    bm = C.unir(*asientos)
    C.poner_material(bm, 0)
    ass = C.desde_bmesh(co_nombre + "_asientos", bm, col, [L["interior_osc"] if bolsa else L["interior"]], padre=raiz)
    r["otros"] = [tab, ass]
    return r


def _bel_air(col, L, M, lab):
    co = Coche("belair", LBA, [
        (-2.70, 0.80, 0.42, 0.66), (-2.58, 0.93, 0.30, 0.82), (-2.30, 0.99, 0.24, 0.90), (-1.2, 1.00, 0.22, 0.95),
        (-0.55, 1.00, 0.22, 0.99), (0.9, 1.00, 0.22, 0.99), (1.7, 1.00, 0.24, 0.98), (2.4, 0.98, 0.28, 0.97),
        (2.62, 0.90, 0.34, 0.93), (2.70, 0.78, 0.42, 0.86)],
        [(-0.80, 0.0), (-0.45, 0.20), (-0.05, 0.43), (0.10, 0.44), (1.10, 0.44), (1.35, 0.38), (1.75, 0.03), (1.80, 0.0)],
        (-0.85, 1.80), 0.0, 0.42, (-1.55, 1.50), [(-0.12, 0.00), (0.48, 0.60), (1.18, 1.30)], 0.10)
    raiz = bpy.data.objects.new("belair_raiz", None)
    col.objects.link(raiz)
    raiz.parent = lab
    # dos tonos: barrido blanco en la aleta trasera y en los costados altos
    def dos(c, n):
        return c.y > 0.3 and c.z > 0.82 and abs(n.x) < 0.6 or (c.y > 1.7 and c.z > 0.75)
    cuerpo = _casco_inferior(co, col, raiz, [L["turquesa"], L["blanco"]], dos)
    cab = _cabina(co, col, raiz, [L["blanco"], L["vidrio"], L["vidrio"], L["vidrio"]])
    # parabrisas estrellado: mismo mallado, otro material (aparece a los 20 ms)
    roto = bpy.data.objects.new("belair_parabrisas_roto", cab["parabrisas"].data)
    col.objects.link(roto)
    roto.parent = raiz
    roto.data.materials.clear() if False else None
    roto.data = cab["parabrisas"].data.copy()
    roto.data.materials.clear()
    roto.data.materials.append(L["vidrio_roto"])
    roto.scale = (0.0, 0.0, 0.0)
    # frente: parachoques y parrilla de cromo, faros, aletas con cromo y calaveras de ojo de gato
    delante = bpy.data.objects.new("belair_frente_grupo", None)
    col.objects.link(delante)
    delante.parent = raiz
    piezas = []
    bm = C.bm_caja((0, -2.74, 0.50), (2.06, 0.20, 0.17), bisel=0.06, seg=4)
    for p in bm.verts:   # curva el parachoques (la parte central sale)
        p.co.y -= 0.12 * (1 - min(abs(p.co.x) / 1.03, 1.0) ** 2)
    C.poner_material(bm, 0)
    piezas.append(C.desde_bmesh("belair_parachoques", bm, col, [L["cromo"]], padre=delante))
    bm = C.bm_caja((0, -2.60, 0.68), (1.50, 0.10, 0.22), bisel=0.02, seg=2)
    for k in range(5):
        C.poner_material(bm, 0)
    barras = [C.bm_caja((0, -2.67, 0.62 + 0.04 * k), (1.44, 0.03, 0.018), bisel=0.004, seg=1) for k in range(6)]
    fondo = C.bm_caja((0, -2.62, 0.68), (1.46, 0.04, 0.26), bisel=0.01, seg=1)
    C.poner_material(fondo, 0)
    piezas.append(C.desde_bmesh("belair_parrilla_fondo", fondo, col, [L["negro"]], padre=delante))
    bmb = C.unir(*barras)
    C.poner_material(bmb, 0)
    piezas.append(C.desde_bmesh("belair_parrilla", bmb, col, [L["cromo"]], padre=delante))
    for s in (-1, 1):
        aro = C.bm_cilindro((s * 0.78, -2.62, 0.82), 0.115, 0.07, eje="Y", lados=24)
        C.poner_material(aro, 0)
        piezas.append(C.desde_bmesh(f"belair_aro_faro_{s}", aro, col, [L["cromo"]], padre=delante))
        lente = C.bm_cilindro((s * 0.78, -2.66, 0.82), 0.088, 0.03, eje="Y", lados=24)
        C.poner_material(lente, 0)
        piezas.append(C.desde_bmesh(f"belair_faro_{s}", lente, col, [L["faro"]], padre=delante))
    # aletas traseras horizontales (ala de murciélago) con calavera de ojo de gato
    aletas = []
    for s in (-1, 1):
        perfil = [(1.15, 0.98), (1.60, 1.03), (2.10, 1.10), (2.62, 1.18), (2.72, 1.12), (2.66, 1.00), (2.40, 0.97)]
        V, F = [], []
        for k, (y, z) in enumerate(perfil):
            V.append((s * 0.84, y, z))
            V.append((s * 1.05, y, z - 0.015))
        # cara superior en forma de tira
        n = len(perfil)
        for k in range(n - 1):
            F.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) if s > 0 else (2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1))
        # costado exterior hacia abajo
        base = len(V)
        for k, (y, z) in enumerate(perfil):
            V.append((s * 1.05, y, 0.94))
        for k in range(n - 1):
            a, b = 2 * k + 1, 2 * k + 3
            F.append((a, base + k, base + k + 1, b) if s > 0 else (a, b, base + k + 1, base + k))
        bm = _vf_a_bm(V, F)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        aletas.append(bm)
        ce = C.bm_esfera((s * 0.98, 2.69, 1.06), 1.0, esc=(0.06, 0.035, 0.035), seg=14, anillos=8)
        C.poner_material(ce, 0)
        piezas.append(C.desde_bmesh(f"belair_ojo_gato_{s}", ce, col, [L["rojo"]], padre=raiz))
    bm = C.unir(*aletas)
    C.poner_material(bm, 0)
    piezas.append(C.desde_bmesh("belair_aletas", bm, col, [L["turquesa"]], padre=raiz))
    # parachoques trasero
    bm = C.bm_caja((0, 2.76, 0.52), (1.95, 0.14, 0.15), bisel=0.05, seg=3)
    C.poner_material(bm, 0)
    piezas.append(C.desde_bmesh("belair_parachoques_t", bm, col, [L["cromo"]], padre=raiz))
    # moldura cromada de costado
    for s in (-1, 1):
        pts = [(s * 1.012, y, 0.82 + 0.0) for y in [-1.5 + 0.2 * i for i in range(20)]]
        V, F, _ = C.tubo(pts, 0.008, lados=6, tapas=False)
        piezas.append(C.desde_bmesh(f"belair_moldura_{s}", _vf_a_bm(V, F), col, [L["cromo"]], padre=raiz))
    ruedas = _tren_ruedas(col, raiz, M, co, 0.80)
    # interior
    inte = _interior(col, raiz, "belair", L, XD, False, False)
    # chasis de escalera (grupo de rayos X)
    ch = []
    for s in (-1, 1):
        b = C.bm_caja((s * 0.55, 0.0, 0.14), (0.10, 5.0, 0.12), bisel=0.01, seg=1)
        C.poner_material(b, 0)
        ch.append(b)
    for y in (-2.2, -1.2, -0.2, 0.8, 1.8, 2.4):
        b = C.bm_caja((0, y, 0.14), (1.10, 0.08, 0.10), bisel=0.01, seg=1)
        C.poner_material(b, 0)
        ch.append(b)
    chasis = C.desde_bmesh("belair_chasis", C.unir(*ch), col, [L["acero"]], padre=raiz)
    piv, mani = _cuerpo_maniqui(col, raiz, L, XD, "belair_maniqui")
    return dict(co=co, raiz=raiz, cuerpo=cuerpo, cab=cab, roto=roto, delante=delante, piezas=piezas, ruedas=ruedas, inte=inte,
                chasis=chasis, piv=piv, mani=mani)


def _malibu(col, L, M, lab):
    co = Coche("malibu", LMB, [
        (-2.435, 0.68, 0.40, 0.62), (-2.30, 0.80, 0.30, 0.76), (-2.0, 0.875, 0.26, 0.82), (-1.2, 0.895, 0.24, 0.87),
        (-0.70, 0.895, 0.24, 0.91), (0.9, 0.895, 0.24, 0.94), (1.8, 0.88, 0.26, 0.97), (2.25, 0.83, 0.30, 0.95),
        (2.435, 0.72, 0.40, 0.90)],
        [(-0.85, 0.0), (-0.20, 0.32), (0.15, 0.50), (0.35, 0.51), (1.00, 0.50), (1.40, 0.43), (1.85, 0.03), (1.90, 0.0)],
        (-0.85, 1.90), 0.0, 0.40, (-1.45, 1.40), [(-0.08, 0.00), (0.55, 0.65), (1.25, 1.35)], 0.09)
    raiz = bpy.data.objects.new("malibu_raiz", None)
    col.objects.link(raiz)
    raiz.parent = lab
    cuerpo = _casco_inferior(co, col, raiz, [L["vino"]], None)
    cab = _cabina(co, col, raiz, [L["vino"], L["vidrio"], L["vidrio"], L["vidrio"]])
    delante = bpy.data.objects.new("malibu_frente_grupo", None)
    col.objects.link(delante)
    delante.parent = raiz
    piezas = []
    # parrilla de dos niveles: barra superior del color de la carrocería y rejilla inferior negra, con faros alargados
    bm = C.bm_caja((0, -2.42, 0.64), (1.0, 0.07, 0.07), bisel=0.02, seg=2)
    C.poner_material(bm, 0)
    piezas.append(C.desde_bmesh("malibu_barra", bm, col, [L["vino"]], padre=delante))
    bm = C.bm_caja((0, -2.41, 0.56), (0.95, 0.05, 0.10), bisel=0.01, seg=1)
    C.poner_material(bm, 0)
    piezas.append(C.desde_bmesh("malibu_rejilla_alta", bm, col, [L["negro"]], padre=delante))
    bm = C.bm_caja((0, -2.40, 0.40), (1.30, 0.08, 0.14), bisel=0.02, seg=2)
    C.poner_material(bm, 0)
    piezas.append(C.desde_bmesh("malibu_rejilla_baja", bm, col, [L["negro"]], padre=delante))
    bm = C.bm_caja((0, -2.43, 0.30), (1.62, 0.10, 0.12), bisel=0.03, seg=2)
    C.poner_material(bm, 0)
    piezas.append(C.desde_bmesh("malibu_faldon", bm, col, [L["plastico"]], padre=delante))
    for s in (-1, 1):
        V = [(s * 0.46, -2.36, 0.74), (s * 0.84, -2.18, 0.74), (s * 0.88, -2.05, 0.70), (s * 0.50, -2.33, 0.62),
             (s * 0.46, -2.36, 0.62)]
        lente = C.bm_caja((0, 0, 0), (0.46, 0.14, 0.11), bisel=0.03, seg=3)
        bmesh.ops.rotate(lente, verts=lente.verts[:], cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(s * math.radians(-26), 3, "Z"))
        bmesh.ops.translate(lente, verts=lente.verts[:], vec=(s * 0.66, -2.26, 0.70))
        C.poner_material(lente, 0)
        piezas.append(C.desde_bmesh(f"malibu_faro_{s}", lente, col, [L["faro"]], padre=delante))
        tr = C.bm_caja((s * 0.62, 2.40, 0.88), (0.46, 0.06, 0.10), bisel=0.02, seg=2)
        C.poner_material(tr, 0)
        piezas.append(C.desde_bmesh(f"malibu_calavera_{s}", tr, col, [L["rojo"]], padre=raiz))
    bm = C.bm_caja((0, 2.46, 0.42), (1.60, 0.10, 0.14), bisel=0.03, seg=2)
    C.poner_material(bm, 0)
    piezas.append(C.desde_bmesh("malibu_faldon_t", bm, col, [L["plastico"]], padre=raiz))
    ruedas = _tren_ruedas(col, raiz, M, co, 0.76)
    inte = _interior(col, raiz, "malibu", L, XD, True, True)
    # jaula de cabina (grupo de rayos X)
    jaula = []
    for s in (-1, 1):
        sx = s * 0.78
        for (a, b) in (((sx, -0.55, 0.40), (s * 0.66, -0.08, 1.35)), ((sx, 0.55, 0.32), (s * 0.66, 0.55, 1.37)),
                       ((sx, 1.50, 0.40), (s * 0.62, 1.30, 1.34)), ((s * 0.66, -0.08, 1.37), (s * 0.62, 1.30, 1.37))):
            V, F, _ = C.tubo([a, b], 0.034, lados=8, tapas=True)
            jaula.append(_vf_a_bm(V, F))
    jaula.append(C.bm_caja((0, 0.55, 1.40), (1.26, 0.08, 0.04), bisel=0.01, seg=1))
    jaula.append(C.bm_caja((0, 0.0, 1.38), (1.26, 0.08, 0.04), bisel=0.01, seg=1))
    bmj = C.unir(*jaula)
    C.poner_material(bmj, 0)
    jaula_o = C.desde_bmesh("malibu_jaula", bmj, col, [L["acero_claro"]], padre=raiz)
    piv, mani = _cuerpo_maniqui(col, raiz, L, XD, "malibu_maniqui")
    # bolsa de aire
    bolsa = C.desde_bmesh("malibu_bolsa", C.bm_esfera((XD, -0.28, 0.98), 1.0, esc=(0.24, 0.20, 0.22), seg=20, anillos=12),
                          col, [L["bolsa"]], padre=raiz)
    bolsa.scale = (0.0, 0.0, 0.0)
    return dict(co=co, raiz=raiz, cuerpo=cuerpo, cab=cab, delante=delante, piezas=piezas, ruedas=ruedas, inte=inte,
                jaula=jaula_o, piv=piv, mani=mani, bolsa=bolsa)


# ---------------------------------------------------------------------------------------------- modelos reales (Sketchfab)
def _ruedas_sf(col, raiz, objs, patron, radio):
    """Agrupa las piezas de rueda por posición, las cuelga de un pivote en el eje y devuelve ({nombre: pivote}, [piezas])."""
    import re
    ps = [o for o in objs if re.match(patron, o.name)]
    grupos = {}
    for o in ps:
        vs = [v.co for v in o.data.vertices]
        cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
        cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
        grupos.setdefault(("d" if cx > 0 else "i", "d" if cy < 0 else "t"), []).append(o)
    ruedas = {}
    for (lado, eje), grupo in grupos.items():
        # centro del eje: de la pieza más grande en radio (el neumático)
        neu = max(grupo, key=lambda o: max(v.co.z for v in o.data.vertices) - min(v.co.z for v in o.data.vertices))
        vs = [v.co for v in neu.data.vertices]
        cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
        cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
        cz = (min(v.z for v in vs) + max(v.z for v in vs)) / 2
        nombre = ("rd_" if eje == "d" else "rt_") + lado
        piv = bpy.data.objects.new(f"{raiz.name}_piv_{nombre}", None)
        col.objects.link(piv)
        piv.parent = raiz
        piv.location = (cx, cy, cz)
        for o in grupo:
            o.data.transform(Matrix.Translation((-cx, -cy, -cz)))
            o.parent = piv
        ruedas[nombre] = piv
    return ruedas, ps


def _separar_caras(o, criterio, nombre):
    """Saca de `o` las caras que cumplen criterio(poly) y devuelve un objeto nuevo con ellas (o None)."""
    me = o.data
    sel = [p.index for p in me.polygons if criterio(p)]
    if not sel:
        return None
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    nuevo_bm = bmesh.new()
    mapa = {}
    for i in sel:
        f = bm.faces[i]
        vs = []
        for v in f.verts:
            if v.index not in mapa:
                mapa[v.index] = nuevo_bm.verts.new(v.co)
            vs.append(mapa[v.index])
        nf = nuevo_bm.faces.new(vs)
        nf.material_index = f.material_index
        nf.smooth = True
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in sel], context="FACES_ONLY")
    bm.to_mesh(me)
    bm.free()
    me2 = bpy.data.meshes.new(nombre)
    nuevo_bm.to_mesh(me2)
    nuevo_bm.free()
    for m in me.materials:
        me2.materials.append(m)
    ob = bpy.data.objects.new(nombre, me2)
    for c in o.users_collection:
        c.objects.link(ob)
    return ob


def _bel_air_sf(col, L, M, lab):
    """Biscayne 1959 real (turquesa, techo blanco) en lugar del Bel Air hecho a mano. Mismas claves que `_bel_air`."""
    raiz = bpy.data.objects.new("belair_raiz", None)
    col.objects.link(raiz)
    raiz.parent = lab
    objs = AS.importar("biscayne", col, LBA, nariz=-LBA / 2, girar=True, prefijo="bs")
    AS.pintar_biscayne(objs)
    ruedas, rueda_objs = _ruedas_sf(col, raiz, objs, r"^bs_wheel\d*_wheel", 0.34)
    cuerpo = [o for o in objs if o not in rueda_objs]
    for o in cuerpo:
        o.parent = raiz
    parab = next(o for o in cuerpo if "windscreen" in o.name)
    # parabrisas estrellado: mismo mallado, material de vidrio roto (aparece a los 20 ms)
    roto = bpy.data.objects.new("belair_parabrisas_roto", parab.data.copy())
    col.objects.link(roto)
    roto.parent = raiz
    roto.data.materials.clear()
    roto.data.materials.append(L["vidrio_roto"])
    roto.scale = (0.0, 0.0, 0.0)
    delante = bpy.data.objects.new("belair_frente_grupo", None)
    col.objects.link(delante)
    delante.parent = raiz
    inte = _interior(col, raiz, "belair", L, XD, False, False)
    for o in inte["otros"]:          # tablero y asientos: ya vienen en el modelo real
        bpy.data.objects.remove(o, do_unlink=True)
    inte["otros"] = []
    ch = []
    for s in (-1, 1):
        b = C.bm_caja((s * 0.55, 0.0, 0.14), (0.10, 5.0, 0.12), bisel=0.01, seg=1)
        C.poner_material(b, 0)
        ch.append(b)
    for y in (-2.2, -1.2, -0.2, 0.8, 1.8, 2.4):
        b = C.bm_caja((0, y, 0.14), (1.10, 0.08, 0.10), bisel=0.01, seg=1)
        C.poner_material(b, 0)
        ch.append(b)
    chasis = C.desde_bmesh("belair_chasis", C.unir(*ch), col, [L["acero"]], padre=raiz)
    piv, mani = _cuerpo_maniqui(col, raiz, L, XD, "belair_maniqui")
    return dict(co=None, raiz=raiz, cuerpo=cuerpo[0], cab=dict(parabrisas=parab), roto=roto, delante=delante, piezas=[],
                ruedas=ruedas, inte=inte, chasis=chasis, piv=piv, mani=mani, deformables=cuerpo + [roto])


def _preparar_corte(objs):
    """Corte de la cabina del Malibu (lado del conductor, de la cintura al techo): el material mezcla con transparente
    donde x>0.15, z>0.72, y>-0.7 (marco del auto) multiplicado por la propiedad de objeto `corte` (0 o 1 por toma)."""
    for o in objs:
        o["corte"] = 0.0
    mats = {sl.material for o in objs for sl in o.material_slots if sl.material and sl.material.node_tree}
    for mat in mats:
        nt = mat.node_tree
        sal = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
        if sal is None or not sal.inputs["Surface"].links:
            continue
        orig = sal.inputs["Surface"].links[0].from_socket
        tc = nt.nodes.new("ShaderNodeTexCoord")
        xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], xyz.inputs[0])
        def cmp(op, eje, val):
            n = nt.nodes.new("ShaderNodeMath")
            n.operation = op
            n.inputs[1].default_value = val
            nt.links.new(xyz.outputs[eje], n.inputs[0])
            return n.outputs[0]
        def mul(a_, b_):
            n = nt.nodes.new("ShaderNodeMath")
            n.operation = "MULTIPLY"
            nt.links.new(a_, n.inputs[0])
            nt.links.new(b_, n.inputs[1])
            return n.outputs[0]
        m = mul(mul(cmp("GREATER_THAN", "X", 0.15), cmp("GREATER_THAN", "Z", 0.72)), cmp("GREATER_THAN", "Y", -0.7))
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_type = "OBJECT"
        at.attribute_name = "corte"
        m = mul(m, at.outputs["Fac"])
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(m, mx.inputs[0])
        nt.links.new(orig, mx.inputs[1])
        nt.links.new(tr.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], sal.inputs["Surface"])




def _malibu_sf(col, L, M, lab):
    """Malibu LT 2009 real (vino metálico). Mismas claves que `_malibu`."""
    raiz = bpy.data.objects.new("malibu_raiz", None)
    col.objects.link(raiz)
    raiz.parent = lab
    objs = AS.importar("malibu", col, LMB, nariz=-LMB / 2, decimar=0.3, prefijo="mb")
    AS.pintar_malibu(objs, None)
    _preparar_corte(objs)
    objs += AS.tapas_malibu(objs, col)
    for o in objs:
        o.parent = raiz
    delante = bpy.data.objects.new("malibu_frente_grupo", None)
    col.objects.link(delante)
    delante.parent = raiz
    inte = _interior(col, raiz, "malibu", L, XD, True, True)
    for o in inte["otros"]:
        bpy.data.objects.remove(o, do_unlink=True)
    inte["otros"] = []
    jaula = []
    for s in (-1, 1):
        sx = s * 0.78
        for (a, b) in (((sx, -0.55, 0.40), (s * 0.66, -0.08, 1.35)), ((sx, 0.55, 0.32), (s * 0.66, 0.55, 1.37)),
                       ((sx, 1.50, 0.40), (s * 0.62, 1.30, 1.34)), ((s * 0.66, -0.08, 1.37), (s * 0.62, 1.30, 1.37))):
            V, F, _ = C.tubo([a, b], 0.034, lados=8, tapas=True)
            jaula.append(_vf_a_bm(V, F))
    jaula.append(C.bm_caja((0, 0.55, 1.40), (1.26, 0.08, 0.04), bisel=0.01, seg=1))
    jaula.append(C.bm_caja((0, 0.0, 1.38), (1.26, 0.08, 0.04), bisel=0.01, seg=1))
    bmj = C.unir(*jaula)
    C.poner_material(bmj, 0)
    jaula_o = C.desde_bmesh("malibu_jaula", bmj, col, [L["acero_claro"]], padre=raiz)
    piv, mani = _cuerpo_maniqui(col, raiz, L, XD, "malibu_maniqui")
    bolsa = C.desde_bmesh("malibu_bolsa", C.bm_esfera((XD, -0.28, 0.98), 1.0, esc=(0.24, 0.20, 0.22), seg=20, anillos=12),
                          col, [L["bolsa"]], padre=raiz)
    bolsa.scale = (0.0, 0.0, 0.0)
    return dict(co=None, raiz=raiz, cuerpo=objs[0], cab={}, delante=delante, piezas=[], ruedas={}, inte=inte, jaula=jaula_o,
                piv=piv, mani=mani, bolsa=bolsa, deformables=objs)


# ---------------------------------------------------------------------------------------------- deformación
def _def(p, c, nose, yf, cab_len, cmax, cabina_suave):
    """Acordeón del frente + empuje de la cabina. nose: y del morro; yf: base del parabrisas; cmax: aplastamiento máximo."""
    x, y, z = p
    if c <= 0:
        return Vector(p)
    f = min(c / cmax, 1.0)
    span = (yf + cab_len) - nose
    s = max(0.0, min(1.0, (y - nose) / span))
    dy = c * (1 - s) ** (1.4 if not cabina_suave else 2.2)
    u = (y - nose) / max(yf - nose, 1e-6)
    dz = 0.0
    dx = 0.0
    if u < 1.0:
        if z > 0.74:
            dz = f * (0.30 * A._tienda(u, 0.50, 0.46) + 0.09 * A._tienda(u, 0.82, 0.14) - 0.06 * A._tienda(u, 0.20, 0.12)
                      + 0.03 * A._tri(u * 5.0 + 0.2) * (1 - u))
            dx = -x * 0.09 * f * A._tienda(u, 0.5, 0.46)
        else:
            dz = -0.07 * f * (A._tienda(u, 0.06, 0.16) if z < 0.6 else 0.0)
            dx = math.copysign(1.0, x if x else 1.0) * 0.07 * f * (0.5 * A._tienda(u, 0.45, 0.5) + 0.5 * (A._tri(u * 4.0 + 0.1) - 0.5))
    elif not cabina_suave and z > 1.0:
        dz = 0.10 * f * max(0.0, 1.0 - abs((y - (yf + cab_len * 0.4)) / (cab_len * 0.6)))   # el techo se arquea
    ruido = math.sin(7.3 * x + 11.1 * z + 3.7 * y) * 0.009 * f
    return Vector((x + dx + ruido, y + dy, z + dz + ruido * 0.7))


def _hacer_deformable(objs, ctrl, prop, pasos, fn):
    for o in objs:
        ks = C.claves_encadenadas(o, fn, pasos)
        for i, k in enumerate(ks):
            a = pasos[i - 1] if i else 0.0
            expr = f"max(0.0, min(1.0, (c - {a}) / {pasos[i] - a}))"
            C.driver_valor(o.data.shape_keys, f'key_blocks["{k.name}"].value', ctrl, prop, expr)


# ---------------------------------------------------------------------------------------------- construcción
def construir(col, E):
    A_M.clear()
    sc = bpy.context.scene
    cl = bpy.data.collections.new("laboratorio")
    col.children.link(cl)
    M = E["M"]
    L = _materiales(M)
    A_M.update(L)
    nave_raiz, nave_objs, bancos, techo_objs = _nave(cl, L)
    ctrl = bpy.data.objects.new("ctrl_lab", None)
    cl.objects.link(ctrl)
    ctrl["cba"] = 0.0
    ctrl["cmb"] = 0.0
    BA = _bel_air_sf(cl, L, M, nave_raiz) if AS.existe("biscayne") else _bel_air(cl, L, M, nave_raiz)
    MB = _malibu_sf(cl, L, M, nave_raiz) if AS.existe("malibu") else _malibu(cl, L, M, nave_raiz)
    pasos_ba = tuple(CRUSH_BA * k / 4 for k in (1, 2, 3, 4))
    pasos_mb = tuple(CRUSH_MB * k / 4 for k in (1, 2, 3, 4))
    # piezas que se deforman con el frente: casco, cabina (techo, parabrisas, laterales, trasero) e interior delantero
    if "deformables" in BA:
        def_ba = BA["deformables"] + [BA["chasis"]] + list(BA["inte"]["otros"])
        fba = lambda p, c: _def(p, c, -LBA / 2, -1.33, 1.0, CRUSH_BA, False)
    else:
        def_ba = [BA["cuerpo"], BA["cab"]["techo"], BA["cab"]["parabrisas"], BA["cab"]["lateral"], BA["roto"], BA["chasis"]]
        def_ba += list(BA["inte"]["otros"])
        fba = lambda p, c: _def(p, c, -LBA / 2, -0.85, 1.0, CRUSH_BA, False)
    if "deformables" in MB:
        def_mb = MB["deformables"]
    else:
        def_mb = [MB["cuerpo"], MB["cab"]["techo"], MB["cab"]["parabrisas"], MB["cab"]["lateral"]]
    fmb = lambda p, c: _def(p, c, -LMB / 2, -0.85, 0.3, CRUSH_MB, True)
    _hacer_deformable([o for o in def_ba if o.type == "MESH"], ctrl, "cba", pasos_ba, fba)
    _hacer_deformable([o for o in def_mb if o.type == "MESH"], ctrl, "cmb", pasos_mb, fmb)
    # vidrio roto (esquirlas) y chispas de vidrio que salen del choque
    rnd = random.Random(11)
    vid = []
    for i in range(60):
        Ls = rnd.uniform(0.02, 0.07)
        V = [(0, 0, 0), (Ls, 0.2 * Ls, 0), (0.3 * Ls, -0.25 * Ls, 0.004), (0.3 * Ls, 0, 0.01)]
        F = [(0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)]
        mat = L["vidrio_roto"] if i % 3 else L["ambar"]
        o = C.objeto(f"lab_esquirla_{i}", V, F, cl, [mat], suave=False, padre=nave_raiz)
        o["v"] = (rnd.uniform(-3.5, 3.5), rnd.uniform(-5.0, 5.0), rnd.uniform(1.0, 5.5))
        o["w"] = tuple(rnd.uniform(-20, 20) for _ in range(3))
        o["p0"] = (rnd.uniform(-0.6, 0.7), rnd.uniform(-0.3, 0.3), rnd.uniform(0.6, 1.05))
        o.scale = (0.0, 0.0, 0.0)
        vid.append(o)
    # anclas
    def anc(nombre, padre, pos):
        e = bpy.data.objects.new("ancla_" + nombre, None)
        cl.objects.link(e)
        e.parent = padre
        e.location = pos
        return e
    anclas = {
        "laboratorio": anc("laboratorio", nave_raiz, (0, 0, 3.0)), "pista": anc("pista", nave_raiz, (0, 0, 0.7)),
        "belair": anc("belair", BA["raiz"], (0, 0, 0.7)), "belair_frente": anc("belair_frente", BA["raiz"], (0, -2.7, 0.7)),
        "pies_belair": anc("pies_belair", BA["raiz"], (XD, -0.30, 0.25)),
        "maniqui_belair": anc("maniqui_belair", BA["piv"], (0, 0, 0.84)),
        "malibu": anc("malibu", MB["raiz"], (0, 0, 0.7)),
        "pies_malibu": anc("pies_malibu", MB["raiz"], (XD, -0.30, 0.25)),
        "maniqui_malibu": anc("maniqui_malibu", MB["piv"], (0, 0, 0.84)),
    }
    grupos = {
        "chasis_belair": [BA["chasis"]],
        "piso_belair": list(BA["inte"]["resaltar"]),
        "piso_malibu": list(MB["inte"]["resaltar"]),
        "jaula_malibu": [MB["jaula"]],
    }
    todos = [o for o in cl.all_objects]
    R = dict(col=cl, raiz=nave_raiz, objetos=todos, anclas=anclas, grupos=grupos, BA=BA, MB=MB, ctrl=ctrl, bancos=bancos, techo=techo_objs,
             vid=vid, luces=[l for _, l in bancos])
    return R


# ---------------------------------------------------------------------------------------------- movimiento
def _desp(ms):
    """Desplazamiento de cada auto (m) desde el contacto: frena en T_FRENA, y se queda."""
    if ms <= 0:
        return 0.0
    t = ms / 1000.0
    if t <= T_FRENA:
        return V_AUTO * t - V_AUTO * t * t / (2 * T_FRENA)
    return V_AUTO * T_FRENA / 2


def estado(ms):
    s = {"ms": ms}
    d = _desp(ms)
    dmax = V_AUTO * T_FRENA / 2
    u = min(d / dmax, 1.0)
    s["u"] = u
    aprox = V_AUTO * (-ms / 1000.0) if ms < 0 else 0.0
    giro = 0.07 * _sm(_r(ms, 60, 300))
    deriva = 0.22 * _sm(_r(ms, 80, 300))
    s["ba_y"] = LBA / 2 + aprox - d + deriva
    s["mb_y"] = -LMB / 2 - aprox + d + deriva * 0.5
    s["ba_rz"] = giro
    s["mb_rz"] = math.pi + giro
    s["cba"] = CRUSH_BA * _sm(u) if ms > 0 else 0.0
    s["cmb"] = CRUSH_MB * _sm(u) if ms > 0 else 0.0
    s["rueda"] = (-aprox / A.R_RUEDA) if ms < 0 else 0.0
    # piso, columna y maniquíes
    s["piso_ba"] = UP_PISO_BA * _sm(_r(ms, 0, 80))
    s["piso_mb"] = UP_PISO_MB * _sm(_r(ms, 0, 80))
    s["vol_ba"] = 0.26 * _sm(_r(ms, 0, 80))
    lunge = 0.31 * _sm(_r(ms, 25, 66)) - 0.08 * _sm(_r(ms, 68, 130))
    s["mani_ba"] = -lunge
    s["inc_ba"] = 0.55 * _sm(_r(ms, 25, 66)) - 0.25 * _sm(_r(ms, 68, 130))
    s["mani_mb"] = -(0.30 * _sm(_r(ms, 30, 72)) - 0.10 * _sm(_r(ms, 76, 150)))
    s["inc_mb"] = 0.50 * _sm(_r(ms, 30, 72)) - 0.30 * _sm(_r(ms, 76, 150))
    s["bolsa"] = _sm(_r(ms, 15, 45)) * (1.0 - 0.45 * _sm(_r(ms, 72, 130)))
    s["roto"] = 1.0 if ms >= 20 else 0.0
    return s


def canales(R, f, s, interp="LINEAR"):
    ms = s["ms"]
    BA, MB = R["BA"], R["MB"]
    for car, y_key, rz_key, x in ((BA, "ba_y", "ba_rz", XBA), (MB, "mb_y", "mb_rz", XMB)):
        r = car["raiz"]
        r.location = (x, s[y_key], 0.0)
        r.rotation_euler = (0, 0, s[rz_key])
        C.clave(r, "location", -1, f, interp)
        C.clave(r, "rotation_euler", 2, f, interp)
        for piv in car["ruedas"].values():
            piv.rotation_euler[0] = s["rueda"]
            C.clave(piv, "rotation_euler", 0, f, interp)
    ctrl = R["ctrl"]
    ctrl["cba"], ctrl["cmb"] = s["cba"], s["cmb"]
    for p in ("cba", "cmb"):
        ctrl.keyframe_insert(f'["{p}"]', frame=f)
        C.clave(ctrl, f'["{p}"]', -1, f, interp) if False else None
    # el frente (parachoques, parrilla, faros) retrocede con el aplastamiento
    for car, k, cm in ((BA, "cba", CRUSH_BA), (MB, "cmb", CRUSH_MB)):
        d = car["delante"]
        d.location = (0.0, s[k] * 0.98, -0.05 * min(s[k] / cm, 1.0))
        C.clave(d, "location", -1, f, interp)
    # piso, columna, maniquí y bolsa
    for car, kp, kv, km, ki in ((BA, "piso_ba", "vol_ba", "mani_ba", "inc_ba"), (MB, "piso_mb", None, "mani_mb", "inc_mb")):
        for o in car["inte"]["piso"]:
            o.location = (0.0, s[kp], 0.0)
            C.clave(o, "location", 1, f, interp)
        for o in car["inte"]["volante"]:
            o.location = (0.0, s[kv] if kv else 0.6 * s[kp], 0.04 * s[kp] / 0.62 if kv else 0.0)
            C.clave(o, "location", -1, f, interp)
        car["piv"].location = (XD, 0.30 + s[km], ZP)
        car["piv"].rotation_euler = (s[ki], 0, 0)
        C.clave(car["piv"], "location", -1, f, interp)
        C.clave(car["piv"], "rotation_euler", 0, f, interp)
    b = MB["bolsa"]
    sc = max(s["bolsa"], 0.0001)
    b.scale = (sc, sc, sc)
    C.clave(b, "scale", -1, f, interp)
    r = BA["roto"]
    v = 1.0 if s["roto"] else 0.0
    r.scale = (v, v, v)
    C.clave(r, "scale", -1, f, "CONSTANT")
    BA["cab"]["parabrisas"].scale = (1 - v + 0.0001, 1 - v + 0.0001, 1 - v + 0.0001)
    C.clave(BA["cab"]["parabrisas"], "scale", -1, f, "CONSTANT")
    # esquirlas de vidrio
    tt = max(ms - 12.0, 0.0) / 1000.0
    vis = 1.0 if ms >= 12 else 0.0
    for o in R["vid"]:
        p0, vv, w = Vector(o["p0"]), Vector(o["v"]), Vector(o["w"])
        pos = p0 + vv * tt + Vector((0, 0, -4.9 * tt * tt))
        pos.z = max(pos.z, 0.02)
        o.location = pos
        o.rotation_euler = (w.x * tt, w.y * tt, w.z * tt)
        o.scale = (vis, vis, vis)
        C.clave(o, "location", -1, f, interp)
        C.clave(o, "rotation_euler", -1, f, interp)
        C.clave(o, "scale", -1, f, "CONSTANT")


def ver(R, visible, f):
    C.ocultar(R["objetos"], f, not visible)


def accion_luces(E):
    """Los bancos de reflectores se encienden uno tras otro entre f0 y f1, con un parpadeo de arranque."""
    def fn(f0, f1):
        bancos = E["lab"]["bancos"]
        n = len(bancos)
        for i, (o, luz) in enumerate(bancos):
            a = f0 + (f1 - f0) * (i / max(n, 1)) * 0.7
            b = a + max(2, (f1 - f0) * 0.15)
            parp = [(a, 0.0), (a + 1, 1.0), (a + 2, 0.15), (a + 3, 1.0), (b, 1.0)]
            for cu, v in parp:
                o["enc"] = v
                luz.data.energy = 1400.0 * v
                o.keyframe_insert('["enc"]', frame=int(cu))
                luz.data.keyframe_insert("energy", frame=int(cu))
            o["enc"] = 1.0
            luz.data.energy = 1400.0
    return fn


def luces(R, f, on):
    """Línea base de los reflectores (constante)."""
    for o, luz in R["bancos"]:
        v = 1.0 if on else 0.0
        o["enc"] = v
        luz.data.energy = 1400.0 * v
        o.keyframe_insert('["enc"]', frame=f)
        luz.data.keyframe_insert("energy", frame=f)
        C.fixar_constante(o, ('["enc"]',), f)
        C.fixar_constante(luz.data, ("energy",), f)


def estructura(R, rayos, f):
    """Chasis y jaula solo existen a la vista en las tomas de rayos X."""
    C.ocultar([R["BA"]["chasis"], R["MB"]["jaula"]], f, not rayos)


def cielo(R, quitar, f):
    """Vista cenital: sin techo, vigas ni bancos de reflectores delante de la cámara (las luces siguen)."""
    C.ocultar(R["techo"][1:] + list(R["luces"]), f, quitar)
    t = R["techo"][0]   # el techo sigue tapando el HDRI (da sombra) pero la cámara no lo ve
    t.visible_camera = not quitar
    t.keyframe_insert("visible_camera", frame=f)
    C.fixar_constante(t, ("visible_camera",), f)


def corte(R, activo, f):
    """Corte de la cabina del Malibu (solo la toma que mira dentro)."""
    for o in R["MB"]["deformables"]:
        if "corte" in o.keys():
            o["corte"] = 1.0 if activo else 0.0
            o.keyframe_insert('["corte"]', frame=f)
            C.fixar_constante(o, ('["corte"]',), f)
