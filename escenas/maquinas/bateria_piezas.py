"""Piezas nuevas del viaje micro del video 03 (calor, fallas y fuga): una función por lugar, firma (sc, col, N).

Las registra y construye perezosamente bateria_viaje.py (acciones "micro_*" de la ficha). El calor es color sobre el material,
como en el video 2: azul -> naranja -> blanco, animado en los nodos del material (clase Calor).
Todo se arma en los cuadros 1..N de la toma que lleva la acción; bateria_viaje corre las animaciones al cuadro de la toma.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import bateria_micro as bm
from . import bateria_telefono as bt

AZ = (0.03, 0.22, 1.0)
NA = (1.0, 0.30, 0.03)
BL = (1.0, 0.90, 0.70)
RJ = (1.0, 0.06, 0.02)
KE = 0.3     # escala general de la emisión del calor (el etalonaje del canal quema lo que pasa de ~1)
Z0 = 500.0   # altura de las zonas micro (bateria_viaje.ORG): sirve para ondas en z con coordenadas de mundo


# ---------------------------------------------------------------- material con calor
class Calor:
    """Principled con emisión que va de azul a naranja y a blanco, controlada por 4 valores animables:
    frente (onda que avanza por el eje, en unidades del objeto o z de mundo), cal (0..1 todo a la vez), bl (0..1 blanco),
    apaga (0..1 apaga el azul). dest=1 añade un destello blanco justo en el frente."""

    def __init__(self, nombre, base, metal=0.0, rug=0.5, az=1.0, na=6.0, bl=30.0, c_az=AZ, c_na=NA, c_bl=BL,
                 eje="x", ancho=0.6, dest=0.0, bump=None, nitido=False):
        az, na, bl = az * KE, na * KE, bl * KE
        self.m = m = bm.mat(nombre, base, metal, rug, bump=bump)
        nt = m.node_tree
        N, L = nt.nodes, nt.links
        b = next(n for n in N if n.type == "BSDF_PRINCIPLED")

        def val(nom, v):
            n = N.new("ShaderNodeValue")
            n.name = nom
            n.outputs[0].default_value = v
            return n

        def mth(op, a=None, c=None, d=None, clamp=False):
            n = N.new("ShaderNodeMath")
            n.operation, n.use_clamp = op, clamp
            for i, x in enumerate((a, c, d)):
                if x is None:
                    continue
                if isinstance(x, (int, float)):
                    n.inputs[i].default_value = x
                else:
                    L.new(x, n.inputs[i])
            return n.outputs[0]

        self.frente, self.cal, self.bl, self.apaga = val("frente", -99.0), val("cal", 0.0), val("bl", 0.0), val("apaga", 0.0)
        if eje == "z":
            oi = N.new("ShaderNodeObjectInfo")
            sp = N.new("ShaderNodeSeparateXYZ")
            L.new(oi.outputs["Location"], sp.inputs[0])
            c = sp.outputs[2]
        else:
            tc = N.new("ShaderNodeTexCoord")
            sp = N.new("ShaderNodeSeparateXYZ")
            L.new(tc.outputs["Object"], sp.inputs[0])
            c = sp.outputs[0 if eje == "x" else 1]
        dif = mth("SUBTRACT", self.frente.outputs[0], c)
        fac = mth("MAXIMUM", mth("DIVIDE", dif, ancho, clamp=True), self.cal.outputs[0])
        blf = self.bl.outputs[0]
        if dest:
            des = mth("SUBTRACT", 1.0, mth("DIVIDE", mth("ABSOLUTE", dif), ancho, clamp=False), clamp=True)
            blf = mth("MAXIMUM", blf, des)

        def mix(f, a, c2):
            n = N.new("ShaderNodeMix")
            n.data_type = "RGBA"
            L.new(f, n.inputs["Factor"])
            n.inputs["A"].default_value = (*a, 1) if isinstance(a, tuple) else (0, 0, 0, 1)
            if not isinstance(a, tuple):
                L.new(a, n.inputs["A"])
            n.inputs["B"].default_value = (*c2, 1)
            return n.outputs["Result"]

        # nitido: el color salta de azul a naranja de golpe (sin lavanda ni rosa en el medio); la intensidad sigue continua
        col1 = mix(mth("MULTIPLY", mth("SUBTRACT", fac, 0.35), 6.0, clamp=True) if nitido else fac, c_az, c_na)
        col2 = mix(blf, col1, c_bl)
        a_e = mth("MULTIPLY_ADD", self.apaga.outputs[0], -az, az)
        s1 = mth("MULTIPLY_ADD", fac, mth("SUBTRACT", na, a_e), a_e)
        s2 = mth("MULTIPLY_ADD", blf, bl, s1)
        L.new(col2, b.inputs["Emission Color"])
        L.new(s2, b.inputs["Emission Strength"])

    def k(self, que, f, v):
        s = getattr(self, que).outputs[0]
        s.default_value = v
        s.keyframe_insert("default_value", frame=int(round(f)))

    def lineal(self):
        ad = self.m.node_tree.animation_data
        if ad and ad.action:
            for fc in bt._curvas(ad.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"


# ---------------------------------------------------------------- utilidades
def lineal(o):
    bm.lineal(o)


def llaves(o, prop, lista, lin=True):
    for f, v in lista:
        setattr(o, prop, v)
        o.keyframe_insert(prop, frame=int(round(f)))
    if lin:
        bm.lineal(o, prop)


def aparece(o, f, f_fin=None, esc=1.0):
    """Invisible (escala 0) hasta el cuadro f; desde ahí tamaño normal; si f_fin, vuelve a desaparecer."""
    o.scale = (0, 0, 0)
    o.keyframe_insert("scale", frame=max(1, int(f) - 1))
    o.scale = (esc, esc, esc)
    o.keyframe_insert("scale", frame=max(2, int(f)))
    if f_fin:
        o.keyframe_insert("scale", frame=int(f_fin) - 1)
        o.scale = (0, 0, 0)
        o.keyframe_insert("scale", frame=int(f_fin))


def luz_punto(col, nombre, pos, claves, radio=0.3, vol=1.0):
    """Luz puntual animada: claves = [(cuadro, energia, color)]."""
    ld = bpy.data.lights.new(nombre, "POINT")
    ld.shadow_soft_size = radio
    ld.volume_factor = vol
    o = bpy.data.objects.new(nombre, ld)
    col.objects.link(o)
    o.location = pos
    for f, e, c in claves:
        ld.energy, ld.color = e, c
        ld.keyframe_insert("energy", frame=max(1, int(round(f))))
        ld.keyframe_insert("color", frame=max(1, int(round(f))))
    return o


def chispas(col, centro, f, n, rnd, mat, vel=(0.5, 1.6), vida=9, dir=None, abre=1.0, r=0.012, g=0.0, N=None):
    """Ráfaga de chispas: esferas que salen del centro en el cuadro f. dir = vector medio (None = en todas direcciones)."""
    sal = []
    for i in range(n):
        if dir is None:
            v = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
        else:
            v = Vector(dir).normalized() + Vector((rnd.gauss(0, abre), rnd.gauss(0, abre), rnd.gauss(0, abre))) * 0.5
        v = v.normalized() * rnd.uniform(*vel)
        o = bm.esfera(f"chispa_{f}_{i}", col, r * rnd.uniform(0.6, 1.4), mat, (6, 4))
        t0 = f + rnd.randint(0, 2)
        t1 = t0 + vida + rnd.randint(-2, 4)
        o.scale = (0, 0, 0)
        o.keyframe_insert("scale", frame=max(1, t0 - 1))
        o.scale = (1, 1, 1)
        o.keyframe_insert("scale", frame=max(2, t0))
        o.scale = (0, 0, 0)
        o.keyframe_insert("scale", frame=t1)
        o.location = Vector(centro)
        o.keyframe_insert("location", frame=max(1, t0))
        d = (t1 - t0) / 24.0
        o.location = Vector(centro) + v * d + Vector((0, 0, -g * d * d * 0.5))
        o.keyframe_insert("location", frame=t1)
        bm.lineal(o)
        sal.append(o)
    return sal


def mat_chispa():
    return bt._emisivo("m_chispa", (1.0, 0.72, 0.30), 26.0), bt._emisivo("m_chispa_b", (1.0, 0.95, 0.85), 60.0)


def luces(col, k=1.0, centro=(0, 0, 0.3)):
    bm.luz(col, "llave", (-3.5, -5.5, 3.0), 1100 * k, (1.0, 0.62, 0.32), centro, 3.0)
    bm.luz(col, "contra", (3.5, 5.0, 3.0), 1700 * k, (0.40, 0.65, 1.0), centro, 3.0)
    bm.luz(col, "relleno", (5.0, -5.0, 0.5), 160 * k, (0.30, 0.80, 1.0), centro, 3.0)


def _mats_lamina(M, apaga_n=None):
    """Diccionario de materiales para bm.lamina con recubrimiento que se calienta (devuelve (M2, calor_a, calor_c))."""
    ca = Calor("m_rec_anodo", (0.10, 0.105, 0.12), 0.5, 0.55, az=1.2, na=5.0, bl=10.0, c_bl=(0.70, 0.85, 1.0), eje="x", ancho=0.5, dest=1.0, bump=(500, 0.5))
    cc = Calor("m_rec_catodo", (0.008, 0.008, 0.012), 0.35, 0.5, az=1.2, na=5.0, bl=10.0, c_bl=(0.70, 0.85, 1.0), eje="x", ancho=0.5, dest=1.0, bump=(500, 0.6))
    M2 = dict(M)
    M2["grafito"], M2["negro"] = ca.m, cc.m
    M2["alu"] = bm.mat("m_alu_l", (0.50, 0.55, 0.66), 1.0, 0.30, bump=(70, 0.006))
    M2["cobre"] = bm.mat("m_cobre_l", (0.80, 0.36, 0.20), 1.0, 0.24, bump=(60, 0.008))
    return M2, ca, cc


# ======================================================================================
# 1. MEMBRANA con mota que perfora, poros que se cierran y separador que se derrite
def _membrana(sc, col, N, fase):
    """fase: perfora (t42) | calienta (t58) | cierra (t59) | junta (t60). Plano de la membrana = xz en y=0; la cámara mira desde -y."""
    M = bm.mats()
    rnd = random.Random(11)
    bm.mundo(sc, base=(0.006, 0.012, 0.03))
    caliente = fase != "perfora"
    mem = Calor("m_membrana", (0.008, 0.02, 0.07), 0.0, 0.45, az=0.7, na=0.9, bl=5.0, eje="x")
    ox = Calor("m_oxido_c", (0.035, 0.03, 0.09), 1.0, 0.16, az=0.0, na=0.8, bl=2.0, bump=(50, 0.03))
    gr = Calor("m_grafito_c", (0.02, 0.022, 0.03), 0.55, 0.45, az=0.0, na=1.2, bl=2.5)
    en = Calor("m_enlace_c", (0.30, 0.34, 0.42), 1.0, 0.30, az=0.0, na=0.6, bl=1.5)
    cos = (math.cos, math.sin)
    px = [-2.4 + 0.6 * i for i in range(9)]
    pz = [-0.9 + 0.4 * j for j in range(7)]
    sitio = (0.6, 0.3)
    # membrana con poros
    b = bmesh.new()
    bt._bm_caja(b, (0, 0, 0.3), (5.6, 0.05, 3.0), 0, 0.004)
    membrana = bt._objeto("membrana", col, b, [mem.m])
    hu = bmesh.new()
    for x in px:
        for z in pz:
            r = 0.22 if (fase == "perfora" and (x, z) == (round(sitio[0], 1), round(sitio[1], 1))) else 0.10
            bt._bm_cil(hu, (x, 0, z), r, 0.6, eje="Y", lados=16)
    cut = bt._objeto("poros", col, hu, [mem.m])
    cut.hide_render = cut.hide_viewport = True
    bo = membrana.modifiers.new("poros", "BOOLEAN")
    bo.operation, bo.object, bo.solver, bo.use_self = "DIFFERENCE", cut, "EXACT", True
    # cátodo detrás: cristales en láminas apiladas, dos planos de profundidad
    cr = bmesh.new()
    for capa, y0 in enumerate((0.85, 1.75)):
        for i in range(9):
            for j in range(5):
                if capa and (i + j) % 2:
                    continue
                ang = rnd.uniform(-9, 9)
                for q in range(5):
                    bt._bm_caja(cr, (-2.5 + i * 0.62 + capa * 0.3, y0 + q * 0.062, -0.75 + j * 0.62), (0.50, 0.036, 0.52), 0, 0.006, ang + q * 1.5)
    crist = bt._objeto("cristales", col, cr, [ox.m])
    # ánodo delante: dos hojas de panal (de canto a la membrana), en un empty girado 90 grados
    ge = bt._empty("anodo_panal", col, (0, -0.55, 0))
    ge.rotation_euler = (math.pi / 2, 0, 0)
    if fase == "junta":
        for k in range(2):
            a, e = bm.hexa_capa(col, f"hoja{k}", 0.55, 6.4, 3.4, k * 0.6, gr.m, en.m, desfase=(0.3 if k else 0.0, 0.0), centro=(0.0, 0.3))
            a.parent = e.parent = ge
    # brillo naranja entre la membrana y el cátodo: hace brillar los poros
    brillo = bt._emisivo("m_brillo_poros", (1.0, 0.32, 0.04), 0.0)
    bt._cajas("brillo", col, [brillo], [((0, 2.7, 0.3), (9.0, 0.02, 5.0), 0)])
    sock = brillo.node_tree.nodes["Emission"].inputs["Strength"]

    def brilla(lista):
        for f, v in lista:
            sock.default_value = v
            sock.keyframe_insert("default_value", frame=int(round(f)))
    # animación por fase
    ch_na, ch_bl = mat_chispa()
    luces(col, 0.3, (0, 0, 0.3))
    if fase == "perfora":
        fc = round(N * 0.50)
        # la mota: cono central y púas, acero oscuro; la punta se pone naranja al tocar
        mota_m = Calor("m_mota", (0.55, 0.57, 0.60), 1.0, 0.28, az=0.0, na=3.0, bl=6.0, bump=(80, 0.05))
        mb = bmesh.new()
        bmesh.ops.create_uvsphere(mb, u_segments=10, v_segments=6, radius=0.17, matrix=Matrix.Translation((0, -0.05, 0)) @ Matrix.Diagonal((1, 1.2, 1, 1)))
        rot = Matrix.Rotation(math.pi / 2, 4, "X")
        bmesh.ops.create_cone(mb, cap_ends=True, cap_tris=True, segments=7, radius1=0.15, radius2=0.0, depth=0.85,
                              matrix=Matrix.Translation((0, -0.45, 0)) @ rot)
        for i in range(6):
            a = math.tau * i / 6 + 0.4
            tilt = rnd.uniform(0.35, 0.8)
            m = Matrix.Translation((math.cos(a) * 0.1, -0.1, math.sin(a) * 0.1)) @ Matrix.Rotation(a, 4, "Y") @ Matrix.Rotation(math.pi / 2 + tilt, 4, "X")
            bmesh.ops.create_cone(mb, cap_ends=True, cap_tris=True, segments=5, radius1=0.05, radius2=0.0, depth=rnd.uniform(0.28, 0.45),
                                  matrix=m @ Matrix.Translation((0, 0, 0.15)))
        mota = bt._objeto("mota", col, mb, [mota_m.m], suave=False)
        mota.rotation_euler = (0, 0, 0.0)
        for f, y, rz in ((1, 2.6, 0.5), (fc - 5, 1.1, 0.15), (fc, 0.82, 0.05), (fc + 6, 0.55, 0.0), (round(N * 0.72), 0.12, 0.0), (N, 0.02, 0.0)):
            mota.location = (sitio[0], y, sitio[1])
            mota.rotation_euler = (0, 0, rz)
            mota.keyframe_insert("location", frame=f)
            mota.keyframe_insert("rotation_euler", frame=f)
        bm.lineal(mota)
        mota_m.k("cal", 1, 0.0)
        mota_m.k("cal", fc - 4, 0.0)
        mota_m.k("cal", fc + 8, 1.0)
        mota_m.k("bl", fc, 0.0)
        mota_m.k("bl", fc + 3, 0.7)
        mota_m.k("bl", fc + 14, 0.1)
        mota_m.lineal()
        # el parche que cubría el agujero se rompe al contacto; cuatro lengüetas dobladas hacia la cámara
        pb = bmesh.new()
        bt._bm_cil(pb, (0, 0, 0), 0.23, 0.05, eje="Y", lados=20)
        parche = bt._objeto("parche", col, pb, [mem.m], pos=(sitio[0], 0, sitio[1]))
        aparece(parche, 1)
        parche.scale = (1, 1, 1)
        parche.keyframe_insert("scale", frame=1)
        parche.keyframe_insert("scale", frame=fc - 1)
        parche.scale = (0, 0, 0)
        parche.keyframe_insert("scale", frame=fc + 1)
        for i in range(6):
            a = math.tau * i / 6
            lb = bmesh.new()
            bt._bm_caja(lb, (0, 0, 0.13), (0.10, 0.02, 0.26), 0, 0.003)
            l_ = bt._objeto(f"lengueta{i}", col, lb, [mem.m], pos=(sitio[0] + math.cos(a) * 0.17, -0.03, sitio[1] + math.sin(a) * 0.17))
            l_.rotation_euler = Vector((math.cos(a) * 0.8, -0.6, math.sin(a) * 0.8)).to_track_quat("Z", "Y").to_euler()
            aparece(l_, fc)
        # chispas y destello
        chispas(col, (sitio[0], -0.05, sitio[1]), fc, 34, rnd, ch_na, vel=(0.6, 2.2), vida=10, dir=(0, -1, 0), abre=1.4, g=1.5)
        chispas(col, (sitio[0], -0.05, sitio[1]), fc + 1, 12, rnd, ch_bl, vel=(0.3, 1.2), vida=7, dir=(0, -1, 0), abre=1.2, r=0.016)
        fl = bm.esfera("destello", col, 0.11, bt._emisivo("m_dest", (1.0, 0.85, 0.6), 12.0), (10, 6), pos=(sitio[0], -0.04, sitio[1]))
        aparece(fl, fc, fc + 5)
        luz_punto(col, "luz_perfora", (sitio[0], -0.4, sitio[1]), [(1, 0, NA), (fc - 1, 0, NA), (fc + 1, 260, BL), (fc + 14, 60, NA), (N, 40, NA)], 0.3)
        # el calor local alrededor del agujero tiñe la membrana de lado
        mem.k("frente", 1, -99)
        mem.k("frente", fc, -99)
        mem.lineal()
        brilla([(1, 0.6), (fc, 0.6), (fc + 6, 1.8), (N, 1.2)])
    else:
        # poros calientes (t58): la membrana y los poros pasan de azul a naranja; el brillo del fondo sale por los agujeros
        ini = {"calienta": (0.0, 0.65), "cierra": (1.0, 1.0), "junta": (1.0, 1.0)}[fase]
        if fase == "calienta":
            for tipo_, f0_, f1_, v0, v1 in (("cal", 1, N, 0.0, 1.0),):
                for q in (mem, ox, gr, en):
                    q.k(tipo_, f0_, v0)
                    q.k(tipo_, f1_ * 0.8, v1)
            brilla([(1, 0.3), (round(N * 0.7), 2.5), (N, 3.5)])
        else:
            for q in (mem, ox, gr, en):
                q.k("cal", 1, 1.0)
            if fase == "cierra":
                mem.k("bl", 1, 0.0)
                mem.k("bl", round(N * 0.9), 0.75)
                brilla([(1, 2.5), (N, 2.0)])
            else:
                mem.k("bl", 1, 0.7)
                mem.k("bl", N, 1.0)
                brilla([(1, 1.8), (N, 5.0)])
        # poros que se cierran: gotas de membrana blanda que crecen desde cada borde (cera)
        discos = []
        for x in px:
            for z in pz:
                sb = bmesh.new()
                bt._bm_esfera(sb, (0, 0, 0), 0.16, seg=(12, 7), escala=(1, 0.42, 1))
                o = bt._objeto(f"blando_{x}_{z}", col, sb, [mem.m], suave=True, pos=(x, 0, z))
                d = math.hypot(x, z - 0.3)
                if fase == "calienta":
                    o.scale = (0, 0, 0)
                elif fase == "cierra":
                    t0 = round(N * (0.10 + 0.50 * d / 3.2))
                    aparece(o, 1)
                    o.scale = (0, 0, 0)
                    o.keyframe_insert("scale", frame=max(1, t0))
                    o.scale = (1.05, 1.05, 1.05)
                    o.keyframe_insert("scale", frame=max(2, t0 + round(N * 0.22)))
                else:
                    o.scale = (1.05, 1.0, 1.05)
                discos.append(o)
        # gotas de cera que escurren por la membrana derretida
        if fase != "calienta":
            for i in range(16):
                gx = rnd.uniform(-2.5, 2.5)
                gz0 = rnd.uniform(0.6, 1.7)
                sb = bmesh.new()
                bt._bm_esfera(sb, (0, 0, 0), 0.05, seg=(8, 5), escala=(1, 0.8, 1.5))
                o = bt._objeto(f"gota_{i}", col, sb, [mem.m], suave=True, pos=(gx, -0.05, gz0))
                t0 = round(N * rnd.uniform(0.15, 0.6)) if fase == "cierra" else rnd.randint(1, round(N * 0.4))
                aparece(o, t0)
                o.location = (gx, -0.05, gz0)
                o.keyframe_insert("location", frame=t0)
                o.location = (gx, -0.05, gz0 - rnd.uniform(0.7, 1.4))
                o.keyframe_insert("location", frame=N)
                bm.lineal(o)
        if fase == "junta":
            # ánodo y cátodo avanzan hacia la membrana derretida; chispas por toda la línea
            ge.location = (0, -0.55, 0)
            ge.keyframe_insert("location", frame=1)
            ge.location = (0, -0.12, 0)
            ge.keyframe_insert("location", frame=round(N * 0.7))
            crist.location = (0, 0, 0)
            crist.keyframe_insert("location", frame=1)
            crist.location = (0, -0.55, 0)
            crist.keyframe_insert("location", frame=round(N * 0.7))
            bm.lineal(ge)
            bm.lineal(crist)
            for i in range(24):
                p = (rnd.uniform(-2.6, 2.6), -0.06, rnd.uniform(-0.9, 1.5))
                chispas(col, p, round(N * rnd.uniform(0.45, 0.95)), 6, rnd, ch_bl if i % 3 == 0 else ch_na, vel=(0.4, 1.4), vida=8, dir=(0, -1, 0), abre=1.3, g=1.0)
            luz_punto(col, "luz_junta", (0, -1.2, 0.3), [(1, 20, NA), (round(N * 0.6), 80, NA), (N, 260, BL)], 0.5)
        else:
            luz_punto(col, "luz_calor", (0, -1.4, 0.3), [(1, 10, NA), (N, 30, NA)], 0.5)
    for q in (mem, ox, gr, en):
        q.lineal()


# ======================================================================================
# 2. PILA con acciones (arco, engorda, ola, cadena, blanco)
CAPAS = [("foil_cu", 0.03), ("coat_a", 0.13), ("sep", 0.06), ("coat_c", 0.13), ("foil_al", 0.03)]


def _pila(col, nP=6, W=3.2, D=2.2, eje="x", ancho=0.6, dest=0.0, agujero=None, tamanos=None, cadena=False):
    """Pila de nP periodos (cobre / grafito / separador / negro / aluminio), cada capa un objeto con origen en su centro.
    Devuelve (calores por tipo, lista [(periodo, tipo, objeto, z, h)], altura total)."""
    base = {
        "foil_cu": dict(base=(0.95, 0.42, 0.24), metal=1.0, rug=0.15, az=0.0, na=3.0, bl=14.0),
        "coat_a": dict(base=(0.10, 0.105, 0.12), metal=0.5, rug=0.55, az=0.55, na=3.6, bl=14.0, bump=(500, 0.5)),
        "sep": dict(base=(0.16, 0.17, 0.24), metal=0.0, rug=0.34, az=0.12, na=3.2, bl=9.0),
        "coat_c": dict(base=(0.008, 0.008, 0.012), metal=0.35, rug=0.5, az=0.55, na=3.6, bl=14.0, bump=(500, 0.6)),
        "foil_al": dict(base=(0.70, 0.78, 0.92), metal=1.0, rug=0.13, az=0.0, na=3.0, bl=14.0),
    }
    calores = {}
    for t, p in base.items():
        calores[t] = Calor("m_" + t, p["base"], p["metal"], p["rug"], az=p["az"], na=p["na"], bl=p["bl"], eje=eje, ancho=ancho, dest=dest,
                           bump=p.get("bump"))
    alt = {t: h for t, h in CAPAS}
    if tamanos:
        alt.update(tamanos)
    paso = sum(alt.values())
    H = paso * nP
    z = -H / 2
    lista = []
    for k in range(nP):
        for t, _ in CAPAS:
            h = alt[t]
            cen = z + h / 2
            piezas = [((0, 0, 0), (W - (0.06 if t.startswith("coat") else 0.0), D - (0.08 if t.startswith("coat") else 0.0), 1.0), 0, 0.0)]
            ob = None
            if agujero and k == agujero[0] and t == "sep":
                # separador con un agujerito en el borde de delante
                lg = bmesh.new()
                x0, x1 = -W / 2, agujero[1] - 0.09
                bt._bm_caja(lg, ((x0 + x1) / 2, 0, 0), (x1 - x0, D, 1.0), 0, 0.0)
                x0, x1 = agujero[1] + 0.09, W / 2
                bt._bm_caja(lg, ((x0 + x1) / 2, 0, 0), (x1 - x0, D, 1.0), 0, 0.0)
                ob = bt._objeto(f"{t}{k}", col, lg, [calores[t].m], pos=(0, 0, cen))
            if ob is None:
                bt_ = bmesh.new()
                bt._bm_caja(bt_, (0, 0, 0), (piezas[0][1][0], piezas[0][1][1], 1.0), 0, 0.0)
                ob = bt._objeto(f"{t}{k}", col, bt_, [calores[t].m], pos=(0, 0, cen))
            ob.scale = (1, 1, h)
            lista.append((k, t, ob, cen, h))
            z += h
    return calores, lista, H


def _pila_zona(sc, col, N, accion):
    """accion: arco | engorda | ola | cadena | blanca."""
    M = bm.mats()
    rnd = random.Random(21)
    bm.mundo(sc)
    ch_na, ch_bl = mat_chispa()
    nP, W, D = 6, 3.2, 2.2
    eje = "z" if accion == "cadena" else "x"
    tam = {"sep": 0.09} if accion == "arco" else None
    ag = (2, 0.45) if accion == "arco" else None
    calores, capas, H = _pila(col, nP, W, D, eje=eje, ancho=(0.35 if accion == "cadena" else 0.8), dest=(1.0 if accion == "cadena" else 0.0),
                              agujero=ag, tamanos=tam)
    cs = list(calores.values())
    # contexto de t30: la placa de circuito grande y oscura debajo, con su luz
    bm.placa(col, "fondo", (2.0, 0.0), 34, 22, semilla=12, z=-H / 2 - 0.16, tono=0.07)
    bm.luz(col, "llave", (-4.0, -5.0, 4.5), 380, (1.0, 0.7, 0.5), (0, 0, 0.3), 3.0)
    bm.luz(col, "contra", (3.0, 6.0, 1.8), 1500, (0.4, 0.65, 1.0), (0, 0, 0.3), 3.0)
    bm.luz(col, "relleno", (6.0, -5.0, 1.0), 120, (0.3, 0.8, 1.0), (2, 0, 0.3), 3.0)
    # cámara cerca: la pila llena el cuadro; atrás, una placa oscura desenfocada y luz de piso bajo
    if accion == "arco":
        k = 2
        zs = {t: z for kk, t, o, z, h in capas if kk == k}
        zA, zC = zs["coat_a"] - 0.02, zs["coat_c"] + 0.02
        # el arco: 5 versiones del rayo en zigzag, alternadas cada 2 cuadros
        x0 = ag[1]
        yf = -D / 2 - 0.01
        arc_m = bt._emisivo("m_arco", (0.75, 0.90, 1.0), 22.0)
        vers = []
        for v in range(5):
            ab = bmesh.new()
            pts = [(x0, yf, zA)]
            for s in range(1, 6):
                pts.append((x0 + rnd.uniform(-0.055, 0.055), yf - rnd.uniform(0, 0.03), zA + (zC - zA) * s / 6 + rnd.uniform(-0.01, 0.01)))
            pts.append((x0, yf, zC))
            for a_, b_ in zip(pts, pts[1:]):
                dvec = Vector(b_) - Vector(a_)
                bmesh.ops.create_cone(ab, cap_ends=True, cap_tris=False, segments=5, radius1=0.014, radius2=0.014, depth=dvec.length,
                                      matrix=Matrix.Translation((Vector(a_) + Vector(b_)) / 2) @ dvec.to_track_quat("Z", "Y").to_matrix().to_4x4())
            vers.append(bt._objeto(f"rayo{v}", col, ab, [arc_m]))
        f_a = round(N * 0.12)
        for v, o in enumerate(vers):
            for f in range(1, N + 1):
                on = f >= f_a and ((f // 2) % len(vers)) == v and not (f % 7 == 0)
                o.scale = (1, 1, 1) if on else (0, 0, 0)
                o.keyframe_insert("scale", frame=f)
            for fc in bt._curvas(o.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
        nuc = bm.esfera("nucleo", col, 0.05, bt._emisivo("m_nucleo", (1.0, 0.97, 0.9), 30.0), (10, 6), pos=(x0, yf, (zA + zC) / 2))
        aparece(nuc, f_a)
        for i in range(12):
            chispas(col, (x0, yf, (zA + zC) / 2), f_a + i * max(1, round(N * 0.06)), 5, rnd, ch_bl if i % 2 else ch_na, vel=(0.3, 1.0), vida=7,
                    dir=(0, -1, 0.2), abre=1.2, r=0.010, g=1.2)
        luz_punto(col, "luz_arco", (x0, yf - 0.25, (zA + zC) / 2), [(1, 0, AZ), (f_a - 1, 0, AZ), (f_a + 1, 30, BL), (N, 20, AZ)], 0.05)
        for q in cs:
            q.k("cal", 1, 0.0)
            q.k("cal", N, 0.12)
            q.lineal()
    elif accion == "engorda":
        # carcasa: dos placas; el separador engorda y los recubrimientos adelgazan (la altura total se mantiene)
        tot = H
        paredes = bt._cajas("carcasa", col, [bm.mat("m_carcasa", (0.22, 0.24, 0.28), 1.0, 0.42)], [((0, 0, tot / 2 + 0.09), (W + 0.5, D + 0.4, 0.16), 0, 0.02),
                                                              ((0, 0, -tot / 2 - 0.09), (W + 0.5, D + 0.4, 0.16), 0, 0.02)])
        sep1, coat1 = 0.19, 0.065
        h1 = {t: (sep1 if t == "sep" else coat1 if t.startswith("coat") else h) for t, h in CAPAS}
        z0 = -tot / 2
        z1 = {}
        z = z0
        for k in range(nP):
            for t, _ in CAPAS:
                z1[(k, t)] = z + h1[t] / 2
                z += h1[t]
        f0, f1 = round(N * 0.12), round(N * 0.85)
        for k, t, ob, zc, h in capas:
            ob.location, ob.scale = (0, 0, zc), (1, 1, h)
            ob.keyframe_insert("location", frame=f0)
            ob.keyframe_insert("scale", frame=f0)
            ob.location, ob.scale = (0, 0, z1[(k, t)]), (1, 1, h1[t])
            ob.keyframe_insert("location", frame=f1)
            ob.keyframe_insert("scale", frame=f1)
            bm.lineal(ob)
        ca, cc = calores["coat_a"], calores["coat_c"]
        for q in (ca, cc):
            q.k("apaga", f0, 0.0)
            q.k("apaga", f1, 0.95)
        calores["sep"].k("bl", f0, 0.0)
        calores["sep"].k("bl", f1, 0.35)
        for q in cs:
            q.lineal()
    elif accion == "ola":
        # ola naranja que recorre la pila de un lado al otro; a su paso el azul pasa a naranja
        for q in cs:
            q.k("frente", 1, -2.4)
            q.k("frente", round(N * 0.88), 2.4 + 0.8)
            q.lineal()
        luz_punto(col, "luz_ola", (-1.6, -1.8, 0.3), [(1, 20, NA), (round(N * 0.88), 20, NA)], 0.4).location = (-1.6, -1.8, 0.3)
        lo = luz_punto(col, "luz_ola2", (-1.8, -1.8, 0.3), [(1, 250, NA), (N, 250, NA)], 0.6)
        lo.location = (-1.8, -1.8, 0.3)
        lo.keyframe_insert("location", frame=1)
        lo.location = (2.0, -1.8, 0.3)
        lo.keyframe_insert("location", frame=round(N * 0.88))
        bm.lineal(lo)
        for i in range(10):
            f = round(N * (0.1 + 0.08 * i))
            x = -2.0 + 4.0 * (f / max(1, N * 0.88))
            chispas(col, (x, -D / 2 - 0.02, rnd.uniform(-0.9, 0.9)), f, 5, rnd, ch_na, vel=(0.3, 1.0), vida=9, dir=(0, -1, 0.5), abre=1.3, g=1.0)
    elif accion == "cadena":
        # destellos que saltan de capa en capa hacia arriba: frente z (coordenada de mundo)
        z_lo, z_hi = Z0 - H / 2 - 0.2, Z0 + H / 2 + 0.2
        for q in cs:
            q.k("frente", 1, z_lo)
            q.k("frente", round(N * 0.9), z_hi + 0.3)
            q.lineal()
        per = H / nP
        for k in range(nP):
            zc = -H / 2 + (k + 0.5) * per
            f = 1 + (round(N * 0.9) - 1) * ((zc + H / 2 + 0.2) / (H + 0.4))
            chispas(col, (rnd.uniform(-1, 1), -D / 2 - 0.02, zc), round(f), 8, rnd, ch_bl, vel=(0.4, 1.6), vida=8, dir=(0, -1, 0.3), abre=1.3, r=0.013, g=1.0)
        lo = luz_punto(col, "luz_cadena", (0, -1.6, -H / 2), [(1, 400, BL), (N, 400, BL)], 0.4)
        lo.location = (0, -1.6, -H / 2 - 0.1)
        lo.keyframe_insert("location", frame=1)
        lo.location = (0, -1.6, H / 2 + 0.1)
        lo.keyframe_insert("location", frame=round(N * 0.9))
        bm.lineal(lo)
    elif accion == "blanca":
        # ya casi todo naranja; el blanco avanza y se come el azul que quedaba
        for q in cs:
            q.k("cal", 1, 0.8)
            q.k("cal", round(N * 0.3), 1.0)
            q.k("bl", 1, 0.25)
            q.k("bl", round(N * 0.35), 0.35)
            q.k("bl", round(N * 0.85), 0.55)
            q.lineal()
        luz_punto(col, "luz_blanca", (0, -1.8, 0.0), [(1, 300, NA), (round(N * 0.85), 1100, (1.0, 0.85, 0.6)), (N, 1300, (1.0, 0.85, 0.6))], 0.6)
        for i in range(6):
            chispas(col, (rnd.uniform(-1.4, 1.4), -D / 2 - 0.02, rnd.uniform(-0.9, 0.9)), round(N * rnd.uniform(0.2, 0.8)), 5, rnd, ch_bl,
                    vel=(0.3, 1.0), vida=8, dir=(0, -1, 0), abre=1.2, g=1.0)
    for q in cs:
        q.lineal()


# ======================================================================================
# 5. LÁMINAS que se tocan, separador que se mete, líquido con burbujas
def _laminas_zona(sc, col, N, accion):
    """accion: tocarse | separador | liquido | liquido_sep."""
    M = bm.mats()
    rnd = random.Random(33)
    bm.mundo(sc)
    M2, ca, cc = _mats_lamina(M)
    ancho, largo = 3.0, 2.4
    ch_na, ch_bl = mat_chispa()
    if accion == "tocarse":
        ano = bm.lamina("anodo", col, M2, "anodo", ancho, largo, (0, 0, 0.9), curva=10)
        cat = bm.lamina("catodo", col, M2, "catodo", ancho, largo, (0, 0, -0.9), curva=-8)
        fc = round(N * 0.55)
        for o, z0, z1, r0, r1 in ((ano, 1.0, 0.03, (0.30, -0.18, 0.1), (0, 0, 0)), (cat, -1.0, -0.03, (-0.26, 0.22, -0.1), (0, 0, 0))):
            for f, z, r in ((1, z0, r0), (round(N * 0.2), z0 * 0.85, r0), (fc, z1, r1), (N, z1, r1)):
                o.location, o.rotation_euler = (0, 0.0, z), r
                o.keyframe_insert("location", frame=f)
                o.keyframe_insert("rotation_euler", frame=f)
            bm.lineal(o)
        # destello: la onda cruza toda la lámina en 8 cuadros, queda un brillo azul-blanco que decae
        for q in (ca, cc):
            q.k("frente", 1, -9.0)
            q.k("frente", fc, -2.0)
            q.k("frente", fc + 9, 2.2)
            q.k("bl", 1, 0.0)
            q.k("bl", fc, 0.0)
            q.k("bl", fc + 3, 0.9)
            q.k("bl", N, 0.25)
            q.lineal()
        cu = M["cobre"]
        luz_punto(col, "luz_toque", (0, -1.5, 0.0), [(1, 0, AZ), (fc - 1, 0, AZ), (fc + 2, 160, BL), (N, 40, AZ)], 0.5)
        chispas(col, (0, -largo / 2 * 0.5, 0.0), fc, 26, rnd, ch_bl, vel=(0.8, 2.4), vida=10, dir=(0, -1, 0.3), abre=1.6, g=1.0)
        bm.luz(col, "contra_b", (0, 3.0, 1.0), 600, (0.5, 0.75, 1.0), (0, 0, 0), 2.0)
    elif accion == "separador":
        ano = bm.lamina("anodo", col, M2, "anodo", ancho, largo, (0, 0, 0.03), curva=0)
        cat = bm.lamina("catodo", col, M2, "catodo", ancho, largo, (0, 0, -0.03), curva=0)
        pel = bmesh.new()
        bt._bm_caja(pel, (0, 0, 0), (ancho * 1.02, largo * 1.02, 0.014), 0, 0.004)
        film_m = bm.mat("m_film", (0.78, 0.82, 0.95), 0.0, 0.32, emi=(0.55, 0.65, 1.0), emi_f=0.55)
        film = bt._objeto("film", col, pel, [film_m], pos=(0, 0, 0))
        f0, f1 = round(N * 0.10), round(N * 0.75)
        film.location = (0, -(largo * 1.3), 0.0)
        film.keyframe_insert("location", frame=1)
        film.keyframe_insert("location", frame=f0)
        film.location = (0, 0, 0)
        film.keyframe_insert("location", frame=f1)
        bm.lineal(film)
        for o, z in ((ano, 0.5), (cat, -0.5)):
            o.location = (0, 0, 0.03 if z > 0 else -0.03)
            o.keyframe_insert("location", frame=f0)
            o.location = (0, 0, z)
            o.keyframe_insert("location", frame=f1)
            bm.lineal(o)
        for q in (ca, cc):
            q.k("bl", 1, 0.5)
            q.k("bl", f0 + 3, 0.0)
            q.k("apaga", f0, 0.0)
            q.k("apaga", f1, 0.7)
            q.lineal()
    else:
        con_sep = accion == "liquido_sep"
        gap = 0.75
        ano = bm.lamina("anodo", col, M2, "anodo", ancho, largo, (0, 0, gap / 2 + 0.02))
        cat = bm.lamina("catodo", col, M2, "catodo", ancho, largo, (0, 0, -gap / 2 - 0.02), rot=(math.pi, 0, 0))
        ano.rotation_euler = (math.pi, 0, 0)   # los recubrimientos hacia adentro no cambian: las láminas son simétricas
        # el líquido: volumen translúcido ámbar entre las láminas
        lq = bpy.data.materials.new("m_electrolito")
        nt = lq.node_tree
        nt.nodes.clear()
        so = nt.nodes.new("ShaderNodeOutputMaterial")
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Color"].default_value = (1.0, 0.55, 0.15, 1)
        vol.inputs["Density"].default_value = 1.6
        vol.inputs["Emission Color"].default_value = (1.0, 0.38, 0.06, 1)
        vol.inputs["Emission Strength"].default_value = 0.0
        nt.links.new(vol.outputs["Volume"], so.inputs["Volume"])
        vb = bmesh.new()
        bt._bm_caja(vb, (0, 0, 0), (ancho * 0.97, largo * 0.97, gap), 0, 0.0)
        liq = bt._objeto("liquido", col, vb, [lq])
        es = vol.inputs["Emission Strength"]
        for f, v in ((1, 0.0), (N, 1.4)):
            es.default_value = v
            es.keyframe_insert("default_value", frame=f)
        if con_sep:
            pel = bmesh.new()
            bt._bm_caja(pel, (0, 0, 0), (ancho * 0.99, largo * 0.99, 0.014), 0, 0.004)
            film_m = bm.mat("m_film", (0.85, 0.88, 0.98), 0.0, 0.30, emi=(0.70, 0.78, 1.0), emi_f=0.8)
            bt._objeto("film", col, pel, [film_m])
        # los recubrimientos van de azul a naranja
        for q in (ca, cc):
            q.k("cal", 1, 0.3)
            q.k("cal", round(N * 0.7), 1.0)
            q.lineal()
        # burbujas que suben; algunas explotan arriba
        bub = bt._emisivo("m_burbuja", (1.0, 0.62, 0.20), 7.0)
        bub2 = bt._emisivo("m_burbuja_b", (1.0, 0.92, 0.75), 14.0)
        for i in range(90):
            r = rnd.choice((0.025, 0.035, 0.05, 0.075))
            x = rnd.uniform(-ancho / 2 + 0.1, ancho / 2 - 0.1)
            y = rnd.uniform(-largo / 2 + 0.1, 0.25 if i % 3 else largo / 2 - 0.1)
            zb = rnd.uniform(-gap / 2 + 0.05, gap / 2 - 0.1)
            t0 = round(rnd.uniform(1, N * 0.7))
            t1 = min(N, t0 + round(rnd.uniform(N * 0.3, N * 0.8)))
            o = bm.esfera(f"burbuja_{i}", col, r, bub2 if i % 5 == 0 else bub, (8, 5))
            o.scale = (0, 0, 0)
            o.keyframe_insert("scale", frame=max(1, t0 - 1))
            o.scale = (1, 1, 1)
            o.keyframe_insert("scale", frame=max(2, t0 + 3))
            o.location = (x, y, zb)
            o.keyframe_insert("location", frame=t0)
            o.location = (x + rnd.uniform(-0.1, 0.1), y + rnd.uniform(-0.1, 0.1), min(gap / 2 - 0.04, zb + rnd.uniform(0.25, 0.7)))
            o.keyframe_insert("location", frame=t1)
            bm.lineal(o)
        luz_punto(col, "luz_liquido", (0, -1.0, 0.0), [(1, 20, NA), (N, 120, NA)], 0.5, vol=0.0)
    for q in (ca, cc):
        q.lineal()
    luces(col, 1.6 if accion in ("separador", "tocarse") else 0.9, (0, 0, 0))


# ======================================================================================
# 9. PELÍCULA (SEI) que se agrieta sobre el grafito
def _sei(sc, col, N, fase):
    """fase: entra (t46, la costra entera y el panal pasa de azul a ámbar) | grieta (t47, se agrieta y se descascara)."""
    rnd = random.Random(44)
    bm.mundo(sc, base=(0.006, 0.012, 0.03))
    M = bm.mats()
    gr = Calor("m_grafito_s", (0.02, 0.022, 0.03), 0.55, 0.45, az=0.0, na=3.5, bl=10.0)
    en = Calor("m_enlace_s", (0.30, 0.34, 0.42), 1.0, 0.30, az=0.0, na=2.0, bl=6.0)
    costra = Calor("m_costra", (0.04, 0.06, 0.10), 0.0, 0.32, az=0.15, na=1.4, bl=5.0, eje="x")
    # panal debajo: dos hojas
    for k in range(2):
        bm.hexa_capa(col, f"hoja{k}", 0.30, 6.0, 4.2, -0.02 - k * 0.5, gr.m, en.m, desfase=(0.3 if k else 0.0, 0.0), centro=(0.0, 0.0))
    # brillo naranja bajo la costra: se ve por las grietas
    brillo = bt._emisivo("m_brillo_sei", (1.0, 0.30, 0.04), 0.0)
    bt._cajas("brillo", col, [brillo], [((0, 0, 0.12), (5.4, 3.6, 0.02), 0)])
    sock = brillo.node_tree.nodes["Emission"].inputs["Strength"]
    # azulejos de costra: rejilla irregular de cuadriláteros, cada uno un objeto que se despega
    nx, ny = 17, 11
    X0, X1, Y0, Y1 = -2.7, 2.7, -1.8, 1.8
    pts = {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            x = X0 + (X1 - X0) * i / nx
            y = Y0 + (Y1 - Y0) * j / ny
            jx = 0 if i in (0, nx) else rnd.uniform(-0.09, 0.09)
            jy = 0 if j in (0, ny) else rnd.uniform(-0.09, 0.09)
            pts[(i, j)] = Vector((x + jx, y + jy))
    origen = Vector((rnd.uniform(-1.0, 1.0), rnd.uniform(-0.6, 0.6)))
    azulejos = []
    for i in range(nx):
        for j in range(ny):
            q = [pts[(i, j)], pts[(i + 1, j)], pts[(i + 1, j + 1)], pts[(i, j + 1)]]
            c = sum(q, Vector((0, 0))) / 4
            q = [c + (p - c) * 0.93 for p in q]   # la fisura base entre azulejos
            esp = rnd.uniform(0.035, 0.060)
            b = bmesh.new()
            vs = [b.verts.new((p.x - c.x, p.y - c.y, 0)) for p in q] + [b.verts.new((p.x - c.x, p.y - c.y, esp)) for p in q]
            b.faces.new(vs[0:4][::-1])
            b.faces.new(vs[4:8])
            for e in range(4):
                b.faces.new((vs[e], vs[(e + 1) % 4], vs[4 + (e + 1) % 4], vs[4 + e]))
            bmesh.ops.recalc_face_normals(b, faces=b.faces[:])
            o = bt._objeto(f"azulejo_{i}_{j}", col, b, [costra.m], pos=(c.x, c.y, 0.14))
            azulejos.append((o, c))
    if fase == "entra":
        # entran sin romperse: algún azulejo se levanta apenas en el borde; el calor sube
        sock_k = [(1, 0.0), (round(N * 0.45), 1.2), (N, 4.0)]
        for q in (gr, en):
            q.k("cal", 1, 0.0)
            q.k("cal", round(N * 0.85), 1.0)
        costra.k("cal", 1, 0.0)
        costra.k("cal", N, 0.7)
        for o, c in azulejos:
            if rnd.random() < 0.10:
                d0 = round(N * rnd.uniform(0.5, 0.8))
                o.keyframe_insert("rotation_euler", frame=1)
                o.keyframe_insert("location", frame=1)
                o.location.z += rnd.uniform(0.01, 0.03)
                o.rotation_euler = (rnd.uniform(-0.07, 0.07), rnd.uniform(-0.07, 0.07), 0)
                o.keyframe_insert("rotation_euler", frame=N)
                o.keyframe_insert("location", frame=N)
                bm.lineal(o)
    else:
        sock_k = [(1, 1.5), (N, 6.0)]
        for q in (gr, en):
            q.k("cal", 1, 1.0)
        costra.k("cal", 1, 0.5)
        costra.k("cal", N, 1.0)
        ch_na, ch_bl = mat_chispa()
        for o, c in azulejos:
            d = (c - origen).length
            t0 = max(2, round(N * (0.06 + 0.50 * d / 4.0)) + rnd.randint(0, 3))
            t1 = min(N, t0 + round(N * rnd.uniform(0.25, 0.45)))
            if rnd.random() < 0.38:
                continue    # se quedan en su sitio
            loc0, rot0 = o.location.copy(), (0, 0, 0)
            o.keyframe_insert("location", frame=1)
            o.keyframe_insert("rotation_euler", frame=1)
            o.keyframe_insert("location", frame=t0)
            o.keyframe_insert("rotation_euler", frame=t0)
            lev = rnd.uniform(0.08, 0.25)
            o.location = loc0 + Vector((rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), lev))
            o.rotation_euler = (rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), rnd.uniform(-0.5, 0.5))
            o.keyframe_insert("location", frame=t1)
            o.keyframe_insert("rotation_euler", frame=t1)
            bm.lineal(o)
            if rnd.random() < 0.55:
                chispas(col, (c.x, c.y, 0.18), t0, 2, rnd, ch_na, vel=(0.2, 0.8), vida=10, dir=(0, 0, 1), abre=1.0, r=0.012, g=0.8)
    for f, v in sock_k:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)
    for q in (gr, en, costra):
        q.lineal()
    luces(col, 1.0, (0, 0, 0))
    luz_punto(col, "luz_sei", (0, -1.0, 0.8), [(1, 20, NA), (N, 280, NA)], 0.5)


# ======================================================================================
# 12. RED DEL CÁTODO que suelta oxígeno
def _catodo(sc, col, N, fase):
    """fase: red (t64, la red al rojo) | oxigeno (t66, los átomos de oxígeno rojos se sueltan al líquido y chocan)."""
    rnd = random.Random(55)
    bm.mundo(sc, base=(0.010, 0.006, 0.010))
    ch_na, ch_bl = mat_chispa()
    metal = Calor("m_cobalto", (0.07, 0.06, 0.16), 1.0, 0.18, az=0.0, na=2.6, bl=10.0, c_na=RJ, bump=(60, 0.03))
    oxi = Calor("m_oxigeno", (0.30, 0.02, 0.02), 0.3, 0.25, az=0.0, na=7.0, bl=24.0, c_na=RJ)
    oxs = Calor("m_oxigeno_s", (0.30, 0.02, 0.02), 0.3, 0.25, az=0.0, na=5.0, bl=20.0, c_na=RJ)
    esp = 0.55
    nx, ny = 10, 6
    X0, Y0 = -(nx - 1) * esp / 2, -(ny - 1) * esp / 2
    zs_metal = (-1.1, 0.0, 1.1)
    # plantillas de esfera
    seg_u, seg_v = 10, 6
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

    def malla(nombre, puntos, r, mt):
        vs, fs = [], []
        for p in puntos:
            base = len(vs)
            vs += [(p[0] + r * x, p[1] + r * y, p[2] + r * z) for x, y, z in pl_v]
            fs += [tuple(base + k for k in f) for f in pl_f]
        me = bpy.data.meshes.new(nombre)
        me.from_pydata(vs, [], fs)
        me.materials.append(mt)
        for p in me.polygons:
            p.use_smooth = True
        o = bpy.data.objects.new(nombre, me)
        col.objects.link(o)
        return o

    atomos_m, atomos_o, arriba = [], [], []
    for k, zm in enumerate(zs_metal):
        for i in range(nx):
            for j in range(ny):
                x, y = X0 + i * esp + (esp / 2 if k % 2 else 0), Y0 + j * esp
                x, y = x * math.cos(0.44) - y * math.sin(0.44), x * math.sin(0.44) + y * math.cos(0.44)   # girada: no se mira por el túnel de una fila
                atomos_m.append((x, y, zm))
                for s_ in (-1, 1):   # el oxígeno queda desfasado media celda del metal
                    atomos_o.append((x + esp / 2, y, zm + s_ * 0.42))
                    arriba.append(s_ > 0)
    libres_idx = [i for i in range(len(atomos_o)) if arriba[i]]
    rnd.shuffle(libres_idx)
    n_libres = 8 if fase == "red" else 56
    libres = set(libres_idx[:n_libres])
    estaticos = [p for i, p in enumerate(atomos_o) if i not in libres]
    malla("metal", atomos_m, 0.16, metal.m)
    malla("oxigeno_fijo", estaticos, 0.12, oxs.m)
    # calor: la red entera al rojo
    for q in (metal, oxs, oxi):
        q.k("cal", 1, 0.55 if fase == "red" else 1.0)
        q.k("cal", N, 1.0)
    # electrolito: neblina cálida atrás
    brillo = bt._emisivo("m_neblina", (0.9, 0.22, 0.05), 0.25)
    bt._cajas("neblina", col, [brillo], [((0, 3.2, 0.2), (14, 0.05, 6), 0)])
    # oxígeno que se suelta: sacudida, salida hacia el líquido, destello donde choca
    ini = round(N * (0.12 if fase == "oxigeno" else 0.55))
    for n, i in enumerate(sorted(libres)):
        p = Vector(atomos_o[i])
        o = bm.esfera(f"o2_{n}", col, 0.12, oxi.m, (10, 6), pos=p)
        t0 = ini + rnd.randint(0, round(N * 0.45))
        t1 = min(N, t0 + round(N * rnd.uniform(0.35, 0.5)))
        dirv = Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(0.4, 1.0), 0.35 * (1 if p.z > 0 else 1) * rnd.uniform(0.4, 1.4))).normalized()
        fin = p + dirv * rnd.uniform(1.2, 2.4)
        for f, loc in ((1, p), (t0 - 4, p), (t0 - 2, p + Vector((rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03), 0.03))),
                       (t0, p), ((t0 + t1) // 2, p + (fin - p) * 0.55 + Vector((rnd.uniform(-0.2, 0.2), 0, rnd.uniform(-0.2, 0.2)))), (t1, fin)):
            o.location = loc
            o.keyframe_insert("location", frame=max(1, f))
        bm.lineal(o)
        if t1 < N:
            chispas(col, fin, t1, 4, rnd, ch_bl, vel=(0.2, 0.8), vida=6, r=0.016)
            fl = bm.esfera(f"choque_{n}", col, 0.17, bt._emisivo("m_choque", (1.0, 0.9, 0.7), 40.0), (8, 5), pos=fin)
            aparece(fl, t1, t1 + 4)
    luces(col, 0.4, (0, 0, 0))
    luz_punto(col, "luz_roja", (0, -2.0, 0.0), [(1, 220, RJ), (N, 600, RJ)], 0.5)
    luz_punto(col, "luz_roja2", (0, 1.5, 1.5), [(1, 160, RJ), (N, 400, RJ)], 0.5)
    for q in (metal, oxs, oxi):
        q.lineal()


# ======================================================================================
# REHECHO SOBRE LAS ESCENAS APROBADAS (t28 membrana/cristales/placa, t31 corte, t30 placa): mismos materiales, luz y contexto
import re  # noqa: E402


def _nombres(col):
    return {re.sub(r"\.\d+$", "", o.name): o for o in col.objects}


def _t28_base(sc, col, N):
    """La escena aprobada t28 sin los iones ni los electrones (queda: grafito, cobre, membrana, cristales, placa, chip)."""
    import prueba_viaje as pv

    pv.t28(sc, col, N)
    for o in list(col.objects):
        if re.match(r"^(li_|e_)\d+", o.name):
            bpy.data.objects.remove(o, do_unlink=True)
    return _nombres(col)


def _invisible(o):
    """Operando de Boolean que no se ve (los ocultos con hide_render no cortan cuando van en una colección)."""
    o.visible_camera = o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
    o.visible_transmission = o.visible_volume_scatter = False


def _funde(col, N, rnd):
    """La misma pared de poros, en malla propia: los poros se abren hasta dejar hilos, la pared cede y escurre."""
    mc = Calor("m_membrana_f", (0.012, 0.016, 0.03), 0.0, 0.5, az=1.5, na=0.8, bl=0.6, c_na=(1.0, 0.27, 0.02), c_bl=(1.0, 0.55, 0.22), eje="y", ancho=1.5, nitido=True)
    HY, HZ, n = 0.30, 0.125, 24
    b = bmesh.new()
    abre = {}
    for i in range(9):
        for k in range(-2, 9):
            cy, cz = -2.4 + 0.6 * i, -0.05 + 0.25 * k
            poro = 0 <= k <= 6
            am = rnd.uniform(0.35, 0.95)
            anillos = []
            for j in range(n):
                a = math.tau * j / n
                c, s = math.cos(a), math.sin(a)
                q = 1.0 / max(abs(c), abs(s))
                ext = (c * q * HY, s * q * HZ)
                r0 = 0.10 if poro else 0.02
                fila = []
                for u in (0.0, 0.45, 1.0):
                    p = (c * r0 * (1 - u) + ext[0] * u, s * r0 * (1 - u) + ext[1] * u)
                    v = b.verts.new((0, cy + p[0], cz + p[1]))
                    k_ = am * (1 - u) * (0.86 if poro else 0.0)
                    abre[v] = (ext[0] * k_ - p[0] * k_, ext[1] * k_ - p[1] * k_)
                    fila.append(v)
                anillos.append(fila)
            for j in range(n):
                a_, c_ = anillos[j], anillos[(j + 1) % n]
                for u in range(2):
                    b.faces.new((a_[u], a_[u + 1], c_[u + 1], c_[u]))
            if not poro:
                b.faces.new([f[0] for f in anillos])
    b.verts.ensure_lookup_table()
    b.verts.index_update()
    d_abre = {tuple(round(x, 4) for x in v.co): d for v, d in abre.items()}
    bmesh.ops.remove_doubles(b, verts=b.verts[:], dist=0.0005)
    bmesh.ops.recalc_face_normals(b, faces=b.faces[:])
    o = bt._objeto("membrana_f", col, b, [mc.m], suave=True, pos=(-1.0, 0.0, 0.0))
    o.shape_key_add(name="base")
    k1, k2 = o.shape_key_add(name="abre"), o.shape_key_add(name="cede")
    zb, H = -0.675, 2.75
    for v in o.data.vertices:
        x, y, z = v.co
        dy, dz = d_abre.get(tuple(round(q, 4) for q in v.co), (0.0, 0.0))
        k1.data[v.index].co = (x, y + dy, z + dz)
        h = max(0.0, (z - zb) / H)
        am = 1.25 + 0.50 * math.sin(2.1 * y + 0.6) + 0.22 * math.sin(5.3 * y)
        k2.data[v.index].co = (x - 0.28 * math.sin(math.pi * h) * (1 + 0.6 * math.sin(3 * y)), y + 0.07 * math.sin(4 * z + 2 * y) * h, z - am * h ** 1.15)
    so = o.modifiers.new("grosor", "SOLIDIFY")
    so.thickness, so.offset = 0.05, 0.0
    su = o.modifiers.new("suave", "SUBSURF")
    su.levels = su.render_levels = 1
    for kb, ll in ((k1, ((1, 0.0), (round(N * 0.10), 0.05), (round(N * 0.75), 1.0))), (k2, ((1, 0.0), (round(N * 0.25), 0.06), (N, 1.0)))):
        for f, v in ll:
            kb.value = v
            kb.keyframe_insert("value", frame=f)
    for i in range(14):   # gotas que se estiran y caen
        sb = bmesh.new()
        bt._bm_esfera(sb, (0, 0, 0), 0.045, seg=(10, 7), escala=(1, 1, 1.7))
        y, z0 = rnd.uniform(-2.4, 2.4), rnd.uniform(0.2, 1.2)
        g = bt._objeto(f"gota_f{i}", col, sb, [mc.m], suave=True, pos=(-1.14, y, z0))
        t0 = round(N * rnd.uniform(0.25, 0.6))
        aparece(g, t0)
        g.keyframe_insert("location", frame=t0)
        g.location = (-1.2, y, z0 - rnd.uniform(0.5, 0.9))
        g.keyframe_insert("location", frame=N)
    mc.k("cal", 1, 0.25)
    mc.k("cal", round(N * 0.5), 1.0)
    mc.k("bl", 1, 0.0)
    mc.k("bl", N, 0.15)
    mc.lineal()
    luz_punto(col, "luz_funde", (-2.0, -0.6, 0.9), [(1, 5, NA), (round(N * 0.5), 12, NA), (N, 18, NA)], 0.4)


def _mem_ctx(sc, col, N, fase):
    """fase: perfora | calienta | cierra | junta | separador. Membrana de t28 con poros animables (colección Boolean) y Calor."""
    rnd = random.Random(17)
    D = _t28_base(sc, col, N)
    for k in ("membrana", "poros"):
        bpy.data.objects.remove(D[k], do_unlink=True)
    if fase == "funde":
        return _funde(col, N, rnd)
    ch_na, ch_bl = mat_chispa()
    mc = Calor("m_membrana_c", (0.05, 0.11, 0.30), 0.0, 0.5, az=1.5, na=1.2, bl=2.0, c_na=(1.0, 0.30, 0.05), c_bl=(1.0, 0.55, 0.22), eje="y", ancho=1.5, nitido=True)
    mb = bmesh.new()
    bt._bm_caja(mb, (0, 0, 0), (0.05, 5.8, 2.6), 0, 0.004)
    mem = bt._objeto("membrana_c", col, mb, [mc.m], pos=(-1.0, 0.0, 0.55))
    pc = bpy.data.collections.new("poros_c")
    poros = []
    for z in (-0.05, 0.235, 0.47, 0.705, 0.94, 1.175, 1.45):
        for y in (-2.4, -1.8, -1.2, -0.6, 0.0, 0.6, 1.2, 1.8, 2.4):
            pb = bmesh.new()
            bt._bm_cil(pb, (0, 0, 0), 0.10, 0.6, eje="X", lados=40)
            po = bt._objeto(f"poro_{len(poros)}", col, pb, [mc.m])
            po.parent = mem
            po.location = (0, y, z - 0.55)
            _invisible(po)
            pc.objects.link(po)
            poros.append(po)
    hueco = None
    if fase == "perfora":   # agujero nuevo, a un lado de los poros, que aparece cuando pasa la esquirla
        pb = bmesh.new()
        bt._bm_cil(pb, (0, 0, 0), 0.17, 0.6, eje="X", lados=7)
        hueco = bt._objeto("agujero", col, pb, [mc.m])
        hueco.parent = mem
        hueco.location = (0, 0.3, 0.705 - 0.55)
        _invisible(hueco)
        pc.objects.link(hueco)
        hueco.scale = (1, 0.001, 0.001)
        hueco.keyframe_insert("scale", frame=1)
    bo = mem.modifiers.new("poros", "BOOLEAN")
    bo.operand_type, bo.collection = "COLLECTION", pc
    bo.operation, bo.solver = "DIFFERENCE", "FLOAT"
    f_hit = round(N * 0.5)
    if fase == "perfora":
        sh = bpy.data.meshes.new("esquirla")
        vs = [(0.30, 0.0, 0.0), (-0.16, 0.0, 0.0)]
        anillo = [(0.02, 0.075, 0.01), (-0.01, 0.01, 0.085), (0.04, -0.06, -0.02), (-0.02, -0.02, -0.06), (0.10, 0.03, -0.05), (-0.08, -0.04, 0.05)]
        vs = [(a * 2.2, b * 2.2, c * 2.2) for a, b, c in vs + anillo]
        fs = []
        for i in range(2, 8):
            fs += [(0, i, 2 + (i - 1) % 6), (1, 2 + (i - 1) % 6, i)]
        sh.from_pydata(vs, [], fs)
        sh.materials.append(bm.mat("m_esquirla", (0.88, 0.90, 0.96), 1.0, 0.16, emi=(1.0, 0.45, 0.12), emi_f=0.5))
        for p in sh.polygons:
            p.use_smooth = False
        es = bpy.data.objects.new("esquirla", sh)
        col.objects.link(es)
        P = (-1.0, 0.3, 0.705)
        for f, x in ((1, -0.42), (round(N * 0.2), -0.42), (f_hit, P[0]), (f_hit + 14, -2.3), (N, -2.4)):
            es.location = (x, P[1], P[2])
            es.keyframe_insert("location", frame=f)
        for f, a in ((1, 0.0), (f_hit, 5.5), (N, 5.5)):
            es.rotation_euler = (a, 0.3, math.pi)
            es.keyframe_insert("rotation_euler", frame=f)
        bm.lineal(es, "location")
        bm.lineal(es, "rotation_euler")
        hueco.scale = (1, 0.001, 0.001)
        hueco.keyframe_insert("scale", frame=f_hit - 1)
        hueco.scale = (1, 1, 1)
        hueco.keyframe_insert("scale", frame=f_hit)
        for i in range(3):
            chispas(col, P, f_hit + i, 6, rnd, ch_bl if i % 2 else ch_na, vel=(0.4, 1.3), vida=8, dir=(-0.6, -1.0, 0.3), abre=1.3, r=0.014, g=1.2)
        fl = bm.esfera("destello", col, 0.12, bt._emisivo("m_destello", (1.0, 0.85, 0.55), 6.0), (10, 6), pos=P)
        aparece(fl, f_hit, f_hit + 4)
        luz_punto(col, "luz_chispa", (-1.4, -0.3, 0.5), [(1, 0, NA), (f_hit - 1, 0, NA), (f_hit, 90, BL), (f_hit + 6, 10, NA), (N, 10, NA)], 0.15)
        mc.k("cal", 1, 0.0)
        mc.k("cal", f_hit, 0.0)
        mc.k("cal", N, 0.35)
    elif fase == "calienta":
        from . import contexto
        niv = contexto.TOMA.get("calor_nivel")
        if niv:   # tope: azul a naranja moderado, el nivel manda (0.3 = empieza, 0.7 = todo naranja); sin blanco
            c0, c1 = (min(1.0, max(0.0, (float(v) - 0.30) / 0.40)) for v in niv)
            mc.k("cal", 1, c0)
            mc.k("cal", N, c1)
            mc.k("apaga", 1, 0.0)
            mc.k("apaga", round(N * 0.7), 1.0)
        else:
            mc.k("cal", 1, 0.0)
            mc.k("cal", round(N * 0.85), 1.0)
            mc.k("bl", round(N * 0.5), 0.0)
            mc.k("bl", N, 0.15)
    elif fase in ("cierra", "junta"):
        ini = 1 if fase == "junta" else 0
        mc.k("cal", 1, 1.0 if fase == "junta" else 0.3)
        mc.k("cal", round(N * 0.3), 1.0)
        mc.k("bl", 1, 0.1 if fase == "junta" else 0.0)
        mc.k("bl", N, 0.2 if fase == "junta" else 0.15)
        for n, po in enumerate(poros):
            y, z = po.location.y, po.location.z + 0.55
            d = math.hypot(y, (z - 0.55) * 1.6)
            t0 = round(N * (0.08 + 0.022 * d * 2.0))
            t1 = min(N - 1, t0 + round(N * 0.36))
            if fase == "junta":
                po.scale = (1, 0.07, 0.07)
                po.keyframe_insert("scale", frame=1)
            else:
                po.scale = (1, 1, 1)
                po.keyframe_insert("scale", frame=1)
                po.keyframe_insert("scale", frame=t0)
                po.scale = (1, 0.07, 0.07)
                po.keyframe_insert("scale", frame=t1)
        bd = mem.modifiers.new("hunde", "SIMPLE_DEFORM")
        bd.deform_method, bd.deform_axis = "BEND", "Z"
        bd.angle = 0.0 if fase == "cierra" else 0.10
        bd.keyframe_insert("angle", frame=1)
        bd.angle = 0.20 if fase == "cierra" else 0.14
        bd.keyframe_insert("angle", frame=round(N * 0.85))
        if fase == "junta":
            # el ánodo (panal + cobre) y el cátodo se arriman a la membrana; chispas donde la tocan
            f0, f1 = round(N * 0.15), round(N * 0.7)
            for n, o in D.items():
                if re.match(r"^hoja\d", n) or n == "cobre":
                    llaves(o, "location", [(1, o.location[:]), (f0, o.location[:]), (f1, (o.location.x + 0.38, o.location.y, o.location.z))], lin=False)
                if n == "cristales":
                    llaves(o, "location", [(1, o.location[:]), (f0, o.location[:]), (f1, (o.location.x - 0.12, o.location.y, o.location.z))], lin=False)
            for i in range(6):
                chispas(col, (-1.0, rnd.uniform(-2, 2), rnd.uniform(0, 1.3)), f1 + i, 5, rnd, ch_na, vel=(0.3, 1.0), vida=8, dir=(0, -1, 0.3), abre=1.2, g=1.0)
    elif fase == "separador":
        mc.k("cal", 1, 0.0)
        mem.location = (-1.0, 0.0, 0.55 + 3.4)
        mem.keyframe_insert("location", frame=1)
        mem.keyframe_insert("location", frame=round(N * 0.1))
        mem.location = (-1.0, 0.0, 0.55)
        mem.keyframe_insert("location", frame=round(N * 0.7))
    mc.lineal()
    for o in poros:
        if o.animation_data:
            bm.lineal(o, "scale")
    if mem.modifiers.get("hunde") and mem.modifiers["hunde"].id_data.animation_data:
        pass


def _cat_ctx(sc, col, N, fase):
    """Cristales en capas de t28 calentándose; el oxígeno son partículas rojas pequeñas que escapan de entre las capas."""
    rnd = random.Random(64)
    D = _t28_base(sc, col, N)
    cr = D["cristales"]
    cm = Calor("m_oxido_c", (0.02, 0.02, 0.04), 1.0, 0.22, az=0.0, na=1.2, bl=0.0, c_na=(1.0, 0.22, 0.03), bump=(50, 0.03))
    cr.data.materials[0] = cm.m
    cm.k("cal", 1, 0.05)
    cm.k("cal", N, 0.5)
    cm.lineal()
    oxi = bt._emisivo("m_o2", (1.0, 0.10, 0.03), 5.0)
    ch_na, ch_bl = mat_chispa()
    n = 9 if fase == "red" else 70
    ini = round(N * (0.45 if fase == "red" else 0.08))
    for i in range(n):
        ci, k, q = rnd.randrange(5), rnd.randrange(3), rnd.randrange(5)
        p = Vector((-0.55 + ci * 0.66 + rnd.uniform(-0.2, 0.2), -2.45 - 0.2, k * 0.47 + 0.03 + q * 0.062))
        o = bm.esfera(f"o2_{i}", col, rnd.uniform(0.020, 0.036), oxi, (8, 5), pos=p)
        t0 = ini + rnd.randint(0, round(N * 0.5))
        t1 = min(N, t0 + round(N * rnd.uniform(0.3, 0.45)))
        d = Vector((rnd.uniform(-0.5, 0.5), -1.0, rnd.uniform(0.15, 0.9))).normalized() * rnd.uniform(0.6, 1.5)
        for f, loc in ((1, p), (t0, p), ((t0 + t1) // 2, p + d * 0.5 + Vector((rnd.uniform(-0.1, 0.1), 0, rnd.uniform(-0.08, 0.08)))), (t1, p + d)):
            o.location = loc
            o.keyframe_insert("location", frame=max(1, f))
        bm.lineal(o)
        aparece(o, t0, t1)
        if i % 4 == 0 and t1 < N:
            chispas(col, p + d, t1, 2, rnd, ch_na, vel=(0.1, 0.4), vida=5, r=0.012)
    luz_punto(col, "luz_roja", (0.9, -3.3, 0.8), [(1, 0, RJ), (ini, 10, RJ), (N, 70, RJ)], 0.4)


def _corte_ctx(sc, col, N, fase):
    """fase: arco | tocarse. El corte de t31: la rendija azul se cierra; salta un arco (o solo se tocan) y la línea de contacto se calienta."""
    import prueba_viaje as pv

    rnd = random.Random(31)
    pv.t31(sc, col, N)
    D = _nombres(col)
    ch_na, ch_bl = mat_chispa()
    gap = 0.034
    arco = fase == "arco"
    f_a, f_b = round(N * 0.10), round(N * (0.50 if arco else 0.55))
    f_c = round(N * 0.72)
    res = 0.010 if arco else 0.0
    for n, o in D.items():
        m = re.match(r"^(anodo|catodo|gap|granos)(-?\d+)", n)
        if not m:
            continue
        idx = int(m.group(2))
        if idx >= 0:
            z = o.location.z
            pts = [(1, z), (f_a, z), (f_b, z - (gap - res))]
            if arco:
                pts.append((f_c, z - gap))
            llaves(o, "location", [(f, (o.location.x, o.location.y, v)) for f, v in pts], lin=False)
        if n == "gap-1":
            llaves(o, "scale", [(1, (1, 1, 1)), (f_a, (1, 1, 1)), (f_b, (1, 1, max(res / gap, 0.02))), (N, (1, 1, 0.02))], lin=False)
    Y = -3.0
    x0 = 0.45
    zc = -gap + gap * 0.5 if False else -res / 2
    f_arco = f_b if arco else f_b
    if arco:
        arc_m = bt._emisivo("m_arco", (0.75, 0.90, 1.0), 12.0)
        vers = []
        for v in range(5):
            ab = bmesh.new()
            pts = [(x0, Y - 0.004, -0.001)]
            for s in range(1, 5):
                pts.append((x0 + rnd.uniform(-0.09, 0.09), Y - rnd.uniform(0.004, 0.03), rnd.uniform(-0.05, 0.05)))
            pts.append((x0 + rnd.uniform(-0.01, 0.01), Y - 0.004, -res - 0.001))
            for a_, b_ in zip(pts, pts[1:]):
                dv = Vector(b_) - Vector(a_)
                if dv.length < 1e-5:
                    continue
                bmesh.ops.create_cone(ab, cap_ends=True, cap_tris=False, segments=5, radius1=0.006, radius2=0.006, depth=dv.length,
                                      matrix=Matrix.Translation((Vector(a_) + Vector(b_)) / 2) @ dv.to_track_quat("Z", "Y").to_matrix().to_4x4())
            vers.append(bt._objeto(f"rayo{v}", col, ab, [arc_m]))
        for v, o in enumerate(vers):
            for f in range(1, N + 1):
                on = f_b <= f <= f_c + 3 and ((f // 2) % 5) == v and f % 7 != 0
                o.scale = (1, 1, 1) if on else (0, 0, 0)
                o.keyframe_insert("scale", frame=f)
            for fc in bt._curvas(o.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
        nuc = bm.esfera("nucleo", col, 0.012, bt._emisivo("m_nucleo", (1.0, 0.97, 0.9), 14.0), (8, 5), pos=(x0, Y - 0.006, -res / 2))
        aparece(nuc, f_b, f_c + 3)
        for i in range(8):
            chispas(col, (x0, Y - 0.01, -res / 2), f_b + i * max(1, round(N * 0.03)), 5, rnd, ch_bl if i % 2 else ch_na, vel=(0.08, 0.35), vida=7,
                    dir=(0, -1, 0.1), abre=1.2, r=0.0035, g=0.5)
        luz_punto(col, "luz_arco", (x0, Y - 0.25, -res / 2), [(1, 0, AZ), (f_b - 1, 0, AZ), (f_b + 1, 14, BL), (f_c + 3, 10, AZ), (f_c + 5, 2, NA), (N, 2, NA)], 0.03)
    # línea de contacto que se calienta y se extiende por el filo
    lin = Calor("m_linea_calor", (0.30, 0.10, 0.05), 0.0, 0.4, az=0.0, na=5.0, bl=6.0, eje="x", ancho=1.6, dest=1.0)
    fc0 = f_c if arco else f_b
    lo = bt._cajas("linea_calor", col, [lin.m], [((0, 0, 0), (10.0, 0.02, 0.012), 0)], pos=(0, Y - 0.006, 0.0))
    aparece(lo, fc0)
    lin.k("frente", fc0, x0 - 0.4)
    lin.k("frente", min(N, fc0 + round(N * 0.3)), 6.0)
    lin.lineal()
    for i in range(7):
        f = fc0 + round(N * 0.04 * i)
        x = x0 + (i - 2) * 0.35
        chispas(col, (x, Y - 0.01, 0.0), f, 4, rnd, ch_na if i % 2 else ch_bl, vel=(0.06, 0.3), vida=8, dir=(0, -1, 0.3), abre=1.2, r=0.006, g=0.5)
    luz_punto(col, "luz_contacto", (x0, Y - 0.35, 0.0), [(1, 0, NA), (fc0, 0, NA), (fc0 + 3, 6, BL), (N, 3, NA)], 0.04)


# ---------------------------------------------------------------- calor genérico sobre una zona (calor_nivel de la ficha)
_CAL = {}
_NO_CALOR = ("placa", "fondo", "pista", "chip", "suelo", "mundo", "piso")


def calentar_zona(raiz, lugar, f0, f1, a, b, bordes=False):
    """Suma un brillo naranja (nivel 0..1) a los materiales de la zona, animado entre f0 y f1 (copias de los
    materiales solo para esta zona). Varias tomas sobre la misma zona se encadenan: el nivel se mantiene entre ellas."""
    reg = _CAL.setdefault(lugar, {"mats": {}, "vals": [], "ult": 0.0})
    if not reg["mats"]:
        from . import contexto
        bordes = bool(contexto.TOMA.get("calor_bordes", bordes))
        objs = [o for o in raiz.children_recursive if o.type == "MESH" and not any(k in o.name.lower() for k in _NO_CALOR)]
        for o in objs:
            for i, sl in enumerate(o.material_slots):
                m = sl.material
                if m is None or not m.use_nodes:
                    continue
                if m.name not in reg["mats"]:
                    mc = m.copy()
                    mc.name = f"{m.name}_h_{lugar}"
                    reg["mats"][m.name] = mc
                    nt = mc.node_tree
                    sal = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
                    if sal is None or not sal.inputs["Surface"].links:
                        continue
                    origen = sal.inputs["Surface"].links[0].from_socket
                    v = nt.nodes.new("ShaderNodeValue")
                    v.name = "calor_h"
                    em = nt.nodes.new("ShaderNodeEmission")
                    # color: naranja, hacia ámbar al subir de 0.6
                    mixc = nt.nodes.new("ShaderNodeMix")
                    mixc.data_type = "RGBA"
                    mixc.inputs["A"].default_value = (1.0, 0.28, 0.05, 1)
                    mixc.inputs["B"].default_value = (1.0, 0.42, 0.10, 1) if bordes else (1.0, 0.62, 0.30, 1)
                    mt = nt.nodes.new("ShaderNodeMath")
                    mt.operation, mt.use_clamp = "MULTIPLY", True
                    mt.inputs[1].default_value = 2.5
                    rs = nt.nodes.new("ShaderNodeMath")
                    rs.operation = "SUBTRACT"
                    rs.inputs[1].default_value = 0.6
                    nt.links.new(v.outputs[0], rs.inputs[0])
                    nt.links.new(rs.outputs[0], mt.inputs[0])
                    nt.links.new(mt.outputs[0], mixc.inputs["Factor"])
                    nt.links.new(mixc.outputs["Result"], em.inputs["Color"])
                    fu = nt.nodes.new("ShaderNodeMath")
                    fu.operation = "MULTIPLY"
                    fu.inputs[1].default_value = 2.4 * KE
                    nt.links.new(v.outputs[0], fu.inputs[0])
                    if bordes:   # capas oscuras con el calor en los bordes: la emisión pesa más de canto y la base se oscurece un poco
                        lw = nt.nodes.new("ShaderNodeLayerWeight")
                        lw.inputs["Blend"].default_value = 0.35
                        mb = nt.nodes.new("ShaderNodeMath")
                        mb.operation = "MULTIPLY_ADD"
                        mb.inputs[1].default_value = 3.0
                        mb.inputs[2].default_value = 0.12
                        nt.links.new(lw.outputs["Fresnel"], mb.inputs[0])
                        fb = nt.nodes.new("ShaderNodeMath")
                        fb.operation = "MULTIPLY"
                        nt.links.new(fu.outputs[0], fb.inputs[0])
                        nt.links.new(mb.outputs[0], fb.inputs[1])
                        nt.links.new(fb.outputs[0], em.inputs["Strength"])
                        osc = nt.nodes.new("ShaderNodeBsdfDiffuse")
                        osc.inputs["Color"].default_value = (0.01, 0.01, 0.015, 1)
                        mo = nt.nodes.new("ShaderNodeMixShader")
                        mf = nt.nodes.new("ShaderNodeMath")
                        mf.operation = "MULTIPLY"
                        mf.use_clamp = True
                        mf.inputs[1].default_value = 0.55
                        nt.links.new(v.outputs[0], mf.inputs[0])
                        nt.links.new(mf.outputs[0], mo.inputs[0])
                        nt.links.new(origen, mo.inputs[1])
                        nt.links.new(osc.outputs[0], mo.inputs[2])
                        origen = mo.outputs[0]
                    else:
                        nt.links.new(fu.outputs[0], em.inputs["Strength"])
                    ad = nt.nodes.new("ShaderNodeAddShader")
                    nt.links.new(origen, ad.inputs[0])
                    nt.links.new(em.outputs[0], ad.inputs[1])
                    nt.links.new(ad.outputs[0], sal.inputs["Surface"])
                    reg["vals"].append(v)
                sl.material = reg["mats"][m.name]
    prev = reg["ult"]
    for v in reg["vals"]:
        for fr, val, modo in ((max(1, f0 - 1), prev, "CONSTANT"), (f0, a, "LINEAR"), (f1, b, "CONSTANT")):
            v.outputs[0].default_value = val
            v.outputs[0].keyframe_insert("default_value", frame=fr)
        ad = v.id_data.animation_data
        for fc in bt._curvas(ad.action):
            for kp in fc.keyframe_points:
                if int(round(kp.co.x)) in (max(1, f0 - 1), f0, f1):
                    kp.interpolation = "LINEAR" if int(round(kp.co.x)) == f0 else "CONSTANT"
    reg["ult"] = b
    return len(reg["vals"])
