"""Piezas "macro" del video 03 para usar desde la ficha (desde_ficha "maquinas_extra": ["bateria_macro"]).

Lugares de escala grande, lejos del cuarto y entre sí (300 m), armados solo si una toma usa su acción:
  cable      dentro del cable y del puerto USB-C, hasta las pistas de la placa     (t06 t14 t15)
  compuerta  chip de carga enorme, compuerta, conector de batería                 (t16 t18 t19)
  fabrica    rodillos de electrodo con una mota, soldadora de pestaña             (t40 t88)
  interior   dentro del teléfono cerrado a escala hormiga, prensa de la pila       (t21 t90 t91 t92)
  despiece   teléfono abierto en capas, dos bolsas, bolsa que no cabe              (t87 t89 t93)
  puerta     plataforma mojada de noche, avión en la manga, terminal, siluetas     (t12 t76 t78 t81 t82)
  vuelo      el mismo avión sobre nubes con luna                                   (t83)
  detalles   pelo sobre la almohada, caída del teléfono, tapa translúcida, bolsillo (t10 t41 t03 t85)
Ver videos/03_bateria_telefono/lugares_macro.md.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import bateria_telefono as bt

ORG = {"cable": (0, 0, 1000), "interior": (300, 0, 1000), "despiece": (600, 0, 1000),
       "compuerta": (0, 300, 1000), "fabrica": (300, 300, 1000), "puerta": (600, 300, 1000),
       "vuelo": (0, 600, 1000), "detalles": (300, 600, 1000)}
AZUL = (0.25, 0.55, 1.0)
AMBAR = (1.0, 0.55, 0.20)
ORO = (0.95, 0.68, 0.22)

_RAIZ = {}
_HECHO = {}      # lugar -> dict de piezas (el armado perezoso se hace una sola vez)
_ANCLA = {}      # nombre de ancla -> objeto
_CONSTRUCTORES = {}
rad = math.radians


# ---- armado perezoso ---------------------------------------------------------------------------
def _lugar(nombre):
    """Devuelve las piezas del lugar; lo arma la primera vez (colección propia, raíz en ORG)."""
    if nombre in _HECHO:
        return _HECHO[nombre]
    sc = bpy.context.scene
    col = bpy.data.collections.new("macro_" + nombre)
    sc.collection.children.link(col)
    antes = set(bpy.data.objects)
    H = {}
    _HECHO[nombre] = H
    _CONSTRUCTORES[nombre](col, _RAIZ[nombre], H)
    for o in set(bpy.data.objects) - antes:
        if o.parent is None and o is not _RAIZ[nombre]:
            o.parent = _RAIZ[nombre]
            o.matrix_parent_inverse.identity()
        for c in list(o.users_collection):
            if c is not col:
                c.objects.unlink(o)
        if o.name not in col.objects:
            col.objects.link(o)
    return H


def _accion(lugar, fn):
    def correr(f0, f1):
        fn(_lugar(lugar), int(f0), int(f1))
    return correr


# ---- mallas con atributo u (largo recorrido) para pulsos que corren por un material ------------------
def _capa_u(bm):
    return bm.verts.layers.float.get("u") or bm.verts.layers.float.new("u")


def _tubo_u(bm, pts, r, lados=6, mi=0, ru=None):
    """Tubo por una ruta; cada vértice lleva u = x (así un pulso corre de una pieza a otra sin cortes)."""
    lay = _capa_u(bm)
    pts = [Vector(p) for p in pts]
    anillos = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(a).normalized()
        v = t.cross(u).normalized()
        rr = r if ru is None else r * ru[i]
        fila = []
        for k in range(lados):
            ve = bm.verts.new(p + (u * math.cos(math.tau * k / lados) + v * math.sin(math.tau * k / lados)) * rr)
            ve[lay] = p.x
            fila.append(ve)
        anillos.append(fila)
    for i in range(len(pts) - 1):
        for k in range(lados):
            k2 = (k + 1) % lados
            f = bm.faces.new((anillos[i][k], anillos[i][k2], anillos[i + 1][k2], anillos[i + 1][k]))
            f.material_index = mi


def _caja_u(bm, c, d, mi=0, bisel=0.0, rotz=0.0):
    """Caja cuyo u es la x de cada vértice."""
    lay = _capa_u(bm)
    antes = set(bm.verts)
    bt._bm_caja(bm, c, d, mi, bisel, rotz)
    for v in set(bm.verts) - antes:
        v[lay] = v.co.x


def _u_x(bm):
    lay = _capa_u(bm)
    for v in bm.verts:
        v[lay] = v.co.x


def _mat_pulso(nombre, base, metal, rug, freq=0.5, pw=5.0, fuerza=10.0, azul=(0.22, 0.55, 1.0), rojo=(1.0, 0.10, 0.02)):
    """Material con pulsos que corren por u. Propiedades de objeto: fase (corre), amp (brillo del tren 1), amp2 (tren
    denso extra: se amontonan), rojo (0..1: el metal se pone al rojo)."""
    m = bt._mat(nombre, base, metal, rug)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    u = bt._nodo(nt, "ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="u")
    fase, amp = bt._attr(nt, "fase"), bt._attr(nt, "amp")
    amp2, roj = bt._attr(nt, "amp2"), bt._attr(nt, "rojo")

    def tren(f, ph, amp_out):
        t = bt._math(nt, "MULTIPLY", u.outputs["Fac"], f)
        t = bt._math(nt, "SUBTRACT", t.outputs[0], ph)
        t = bt._math(nt, "MULTIPLY", t.outputs[0], math.tau)
        t = bt._math(nt, "SINE", t.outputs[0])
        t = bt._math(nt, "MAXIMUM", t.outputs[0], 0.0)
        t = bt._math(nt, "POWER", t.outputs[0], pw)
        return bt._math(nt, "MULTIPLY", t.outputs[0], amp_out)
    t1 = tren(freq, fase.outputs["Fac"], amp.outputs["Fac"])
    f2 = bt._math(nt, "MULTIPLY", fase.outputs["Fac"], 1.37)
    t2 = tren(freq * 2.3, f2.outputs[0], bt._math(nt, "MULTIPLY", amp2.outputs["Fac"], 0.5).outputs[0])
    suma = bt._math(nt, "ADD", t1.outputs[0], t2.outputs[0])
    luz = bt._attr(nt, "luz")
    caliente = bt._math(nt, "ADD", bt._math(nt, "MULTIPLY", roj.outputs["Fac"], 1.6).outputs[0],
                        bt._math(nt, "MULTIPLY", luz.outputs["Fac"], 0.35).outputs[0])
    fu = bt._math(nt, "ADD", bt._math(nt, "MULTIPLY", suma.outputs[0], fuerza).outputs[0], caliente.outputs[0])
    nt.links.new(fu.outputs[0], b.inputs["Emission Strength"])
    mix = bt._nodo(nt, "ShaderNodeMix", data_type="RGBA")
    mix.inputs[6].default_value = (*azul, 1)
    mix.inputs[7].default_value = (*rojo, 1)
    nt.links.new(roj.outputs["Fac"], mix.inputs[0])
    nt.links.new(mix.outputs[2], b.inputs["Emission Color"])
    return m


def _pulso_props(o, fase=0.0, amp=1.0, amp2=0.0, rojo=0.0):
    o["fase"], o["amp"], o["amp2"], o["rojo"] = float(fase), float(amp), float(amp2), float(rojo)


def _corre(H, f0, f1, fase=None, amp=None, amp2=None, rojo=None, modo="LINEAR", lista="pulsos"):
    """Anima todas las piezas con pulso del lugar: fase (corre), amp, amp2, rojo."""
    for o in H[lista]:
        for prop, v in (("@fase", fase), ("@amp", amp), ("@amp2", amp2), ("@rojo", rojo)):
            if v is not None:
                bt.anim(o, prop, f0, f1, v, modo if prop == "@fase" else "BEZIER")


def _luz_p(col, nombre, pos, e, color, corte=None, apunta=None, tam=None, forma=None, tipo=None):
    tipo = tipo or ("AREA" if tam else "POINT")
    return bt._luz(col, nombre, tipo, pos, e, color, apunta, tam, corte, forma)


def _mat_rugosa(nombre, color, metal, rug, escala=80, fuerza=0.15):
    from . import bateria_micro as bm
    return bm.mat(nombre, color, metal, rug, bump=(escala, fuerza))


def _sup_mate(nombre, color, rug=0.65):
    return bt._mat(nombre, color, 0.0, rug)


# ===============================================================================================
#  CABLE: dentro del cable, el puerto USB-C y las pistas de la placa (todo a lo largo de x; u = x)
# ===============================================================================================
X_CABLE0, X_PUNTA, X_PUERTO1, X_PLACA1 = -9.0, 9.4, 20.0, 50.0
PCB_Z = -1.2
RJ = 1.6          # radio de la funda
FREQ = 0.8        # pulsos por metro


def _hebra(bm, cy, cz, x0, x1, giro, fase0, r_orb, n_hilos, r_hilo, mi, paso=0.12, destino=None, r_in=0.13):
    """Una hebra de cobre trenzada: n_hilos finos que giran alrededor de su eje, y la hebra gira alrededor del cable."""
    n = int((x1 - x0) / paso) + 1
    xs = [x0 + (x1 - x0) * i / (n - 1) for i in range(n)]
    for k in range(n_hilos):
        pts = []
        for x in xs:
            a = fase0 + giro * x
            c_y, c_z = cy + r_orb * math.cos(a), cz + r_orb * math.sin(a)
            if destino is not None and x > X_PUNTA - 1.6:   # al final las hebras se abren hacia la paleta
                t = min(1.0, (x - (X_PUNTA - 1.6)) / 1.4)
                t = t * t * (3 - 2 * t)
                c_y, c_z = c_y + (destino[0] - c_y) * t, c_z + (destino[1] - c_z) * t
            if k == 0:
                pts.append((x, c_y, c_z))
            else:
                b = (k - 1) * math.tau / max(1, n_hilos - 1) + 3.1 * x
                pts.append((x, c_y + r_in * math.cos(b), c_z + r_in * math.sin(b)))
        _tubo_u(bm, pts, r_hilo, 8, mi)


def _cable(col, raiz, H):
    rnd = random.Random(6)
    cobre = _mat_pulso("cab_cobre", (0.95, 0.40, 0.20), 1.0, 0.22, freq=FREQ, pw=18.0, fuerza=6.0)
    oroM = _mat_pulso("cab_oro", ORO, 1.0, 0.18, freq=FREQ, pw=18.0, fuerza=5.0)
    traza = _mat_pulso("cab_traza", (0.92, 0.62, 0.22), 0.85, 0.35, freq=FREQ, pw=18.0, fuerza=6.0)
    goma = bt._mat("cab_goma", (0.050, 0.075, 0.17), 0.0, 0.42)
    nt = goma.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    ru = nt.nodes.new("ShaderNodeTexNoise")
    ru.inputs["Scale"].default_value, ru.inputs["Detail"].default_value = 60.0, 6.0
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 0.35, 0.02
    nt.links.new(ru.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    malla = bt._mat("cab_malla", (0.70, 0.78, 0.92), 1.0, 0.22)
    cobre_p = bt._mat("cab_cobre_corte", (0.98, 0.45, 0.22), 1.0, 0.18, emi=(1.0, 0.42, 0.15), emi_f=0.5)
    cinta = bt._mat("cab_aislante", (0.05, 0.14, 0.45), 0.2, 0.35)
    metal = bt._mat("cab_carcasa", (0.80, 0.82, 0.88), 1.0, 0.20)
    negro = bt._mat("cab_plastico", (0.015, 0.018, 0.026), 0.1, 0.35)
    pcb = bt._mat("cab_pcb", (0.006, 0.060, 0.080), 0.3, 0.32)
    pulsos = []
    # funda exterior (se ve por dentro) con tres anillos de refuerzo
    bm = bmesh.new()
    bt._bm_tubo(bm, [(X_CABLE0 + i * 0.5, 0, 0) for i in range(int((X_PUNTA - X_CABLE0) / 0.5) + 1)], RJ, 48, 0)
    bt._objeto("cab_funda", col, bm, [goma], suave=True)
    bm = bmesh.new()
    for x in (-3.0, 3.0, 8.4):
        bt._bm_tubo(bm, [(x - 0.15, 0, 0), (x - 0.15, 0, 0), (x + 0.15, 0, 0)], RJ - 0.04, 48, 0)
        bt._bm_tubo(bm, [(x - 0.15, 0, 0), (x + 0.15, 0, 0)], RJ - 0.10, 48, 0)
    bt._objeto("cab_anillos", col, bm, [cinta], suave=True)
    # malla de blindaje: dos juegos de hilos de aluminio, en hélice contraria
    bm = bmesh.new()
    n_h = 10
    for sentido in (1, -1):
        for k in range(n_h):
            pts = []
            x = X_CABLE0 + 0.3
            while x < X_PUNTA - 0.6:
                a = math.tau * k / n_h + sentido * 1.7 * x
                pts.append((x, (RJ - 0.2) * math.cos(a), (RJ - 0.2) * math.sin(a)))
                x += 0.22
            bt._bm_tubo(bm, pts, 0.07, 6, 0)
    bt._objeto("cab_malla", col, bm, [malla], suave=True)
    # cara del corte del cable: funda, malla, aislante y los siete cobres
    bm = bmesh.new()
    bt._bm_cil(bm, (X_CABLE0 - 0.05, 0, 0), RJ, 0.10, "X", 48, 0)
    bt._bm_cil(bm, (X_CABLE0 - 0.10, 0, 0), RJ - 0.22, 0.10, "X", 48, 1)
    bt._bm_cil(bm, (X_CABLE0 - 0.14, 0, 0), RJ - 0.34, 0.10, "X", 48, 2)
    bt._objeto("cab_corte", col, bm, [goma, malla, cinta], suave=True)
    bm = bmesh.new()
    for i in range(7):
        yy, zz = (0, 0) if i == 0 else (0.56 * math.cos(math.tau * (i - 1) / 6), 0.56 * math.sin(math.tau * (i - 1) / 6))
        bt._bm_cil(bm, (X_CABLE0 - 0.22, yy, zz), 0.27, 0.10, "X", 24, 0)
        for w in range(7):
            a = math.tau * w / 6
            bt._bm_cil(bm, (X_CABLE0 - 0.27, yy + 0.13 * math.cos(a) * (w > 0), zz + 0.13 * math.sin(a) * (w > 0)), 0.045, 0.06, "X", 10, 0)
    bt._objeto("cab_corte_cobres", col, bm, [cobre_p], suave=True)
    _luz_p(col, "cab_corte_l", (X_CABLE0 - 6, 1.5, 2.5), 2500, (1.0, 0.7, 0.45), corte=20, apunta=(X_CABLE0, 0, 0), tam=(3, 3))
    _luz_p(col, "cab_corte_az", (X_CABLE0 - 5, -2.5, -1.5), 1800, (0.35, 0.55, 1.0), corte=20, apunta=(X_CABLE0, 0, 0), tam=(3, 3))
    _luz_p(col, "cab_int_l", (X_CABLE0 + 3.5, 0, 0.0), 700, (1.0, 0.62, 0.35), corte=None, apunta=None, tam=None)
    _luz_p(col, "cab_int_az", (X_CABLE0 + 6.0, 0, 0.0), 500, (0.4, 0.6, 1.0), corte=None, apunta=None, tam=None)
    # hebras de cobre trenzadas: una central y seis alrededor; al final se abren hacia la paleta
    ys = [0.0, -2.0, -1.3, -0.65, 0.65, 1.3, 2.0]
    for i in range(7):
        bm = bmesh.new()
        if i == 0:
            _hebra(bm, 0, 0, X_CABLE0 + 0.2, X_PUNTA, 0.0, 0.0, 0.0, 7, 0.07, 0, destino=(0.0, 0.2))
        else:
            _hebra(bm, 0, 0, X_CABLE0 + 0.2, X_PUNTA, 0.7, math.tau * (i - 1) / 6, 0.56, 7, 0.07, 0, destino=(ys[i], 0.2))
        o = bt._objeto(f"cab_hebra_{i}", col, bm, [cobre], suave=True)
        _pulso_props(o, fase=rnd.uniform(0, 0.15))
        pulsos.append(o)
    # paleta (la lengüeta de la placa del enchufe) con gotas de soldadura
    xm = (X_PUNTA - 0.6 + X_PUERTO1) / 2
    bm = bmesh.new()
    _caja_u(bm, (xm, 0, 0.0), (X_PUERTO1 - X_PUNTA + 0.6, 5.2, 0.26), 0, 0.03)
    bt._objeto("cab_paleta", col, bm, [pcb], suave=False)
    bm = bmesh.new()
    for i in range(7):
        bt._bm_esfera(bm, (X_PUNTA - 0.1, ys[i], 0.2), 0.17, 0, (10, 6), (1.4, 1, 0.5))
    bt._objeto("cab_soldadura", col, bm, [metal], suave=True)
    # dedos de oro de la paleta (arriba y abajo)
    bm = bmesh.new()
    for j in range(12):
        y = -2.3 + 0.42 * j
        for zs in (1, -1):
            _caja_u(bm, ((X_PUNTA + 1.2 + X_PUERTO1) / 2, y, zs * 0.152), (X_PUERTO1 - X_PUNTA - 1.2, 0.22, 0.03), 0, 0.008)
    dedos = bt._objeto("cab_dedos", col, bm, [oroM], suave=False)
    _pulso_props(dedos)
    pulsos.append(dedos)
    # carcasa metálica del puerto: dos tapas y dos medios cilindros que forman el estadio
    bm = bmesh.new()
    xa, xb = X_PUNTA + 0.4, X_PUERTO1
    for s in (1, -1):
        bt._bm_caja(bm, ((xa + xb) / 2, 0, s * 1.12), (xb - xa, 5.2, 0.08), 0, 0.02)
        bt._bm_caja(bm, ((xa + xb) / 2, s * 2.62, 0), (xb - xa, 0.08, 2.2), 0, 0.02)
    bt._objeto("cab_puerto", col, bm, [metal], suave=False)
    # placa con pistas
    bm = bmesh.new()
    _caja_u(bm, ((X_PUERTO1 - 1.5 + X_PLACA1) / 2, 0, PCB_Z - 0.06), (X_PLACA1 - X_PUERTO1 + 1.5, 20.0, 0.12), 0, 0.02)
    bt._objeto("cab_placa", col, bm, [pcb], suave=False)
    bm = bmesh.new()
    lay = _capa_u(bm)
    for j in range(8):
        y0 = -2.1 + 4.2 * j / 7
        y1 = (j - 3.5) * 1.6
        xs0, xs1 = X_PUERTO1 + 1.0, X_PUERTO1 + 1.0 + abs(y1 - y0)
        pts = [(X_PUERTO1 - 1.3, y0), (xs0, y0), (xs1, y1), (X_PLACA1 - 4.0, y1)]
        # bajada vertical desde el dedo hasta la placa (uno de cada dos dedos)
        _caja_u(bm, (X_PUERTO1 - 1.2, y0, (PCB_Z + 0.152) / 2 + 0.03), (0.22, 0.22, 0.152 - PCB_Z), 0, 0.02)
        for (xa_, ya_), (xb_, yb_) in zip(pts, pts[1:]):
            largo = math.hypot(xb_ - xa_, yb_ - ya_)
            if largo < 0.01:
                continue
            ang = math.atan2(yb_ - ya_, xb_ - xa_)
            n = max(2, int(largo / 0.3))
            for q in range(n):
                t0, t1 = q / n, (q + 1) / n
                cx_, cy_ = xa_ + (xb_ - xa_) * (t0 + t1) / 2, ya_ + (yb_ - ya_) * (t0 + t1) / 2
                antes = set(bm.verts)
                bt._bm_caja(bm, (cx_, cy_, PCB_Z + 0.05), (largo / n + 0.03, 0.22, 0.10), 0, 0.016, math.degrees(ang))
                for v in set(bm.verts) - antes:
                    v[lay] = v.co.x
    pistas = bt._objeto("cab_pistas", col, bm, [traza], suave=False)
    _pulso_props(pistas)
    pulsos.append(pistas)
    # chip al final de las pistas y componentes sueltos
    bm = bmesh.new()
    bt._bm_caja(bm, (X_PLACA1 - 1.0, 0, PCB_Z + 0.7), (4.0, 9.0, 1.4), 0, 0.1)
    for k in range(5):
        for s in (-1, 1):
            bt._bm_caja(bm, (X_PLACA1 - 3.2, s * (k - 2) * 0, PCB_Z + 0.1), (0.1, 0.1, 0.1), 0)
    for i in range(16):
        x, y = rnd.uniform(X_PUERTO1 + 6, X_PLACA1 - 6), rnd.choice((-1, 1)) * rnd.uniform(3.8, 7.5)
        bt._bm_caja(bm, (x, y, PCB_Z + 0.32), (rnd.uniform(0.6, 1.4), rnd.uniform(0.5, 1.0), 0.64), 0, 0.05, rnd.choice((0, 90)))
    bt._objeto("cab_chip", col, bm, [negro], suave=False)
    # luces: tiras que el cobre refleja, azul frío al principio y ámbar al fondo
    for i, x in enumerate((-4.0, 3.0)):
        _luz_p(col, f"cab_t{i}", (x, 0.0, 1.25), 260, (0.45, 0.65, 1.0), corte=20, apunta=(x, 0, 0), tam=(0.8, 6.0), forma=True)
    _luz_p(col, "cab_t2", (8.0, 0.0, 1.25), 260, (0.45, 0.65, 1.0), corte=14, apunta=(8, 0, 0), tam=(0.8, 4.0), forma=True)
    _luz_p(col, "cab_amb", (7.0, 0.5, -1.0), 150, (1.0, 0.55, 0.22), corte=10)
    _luz_p(col, "cab_puerto_l", ((X_PUNTA + X_PUERTO1) / 2, 0, 0.7), 110, (1.0, 0.78, 0.45), corte=14)
    _luz_p(col, "cab_placa_l", (X_PUERTO1 + 6, 0, 5.5), 3500, (0.5, 0.75, 1.0), corte=40, apunta=(X_PUERTO1 + 8, 0, PCB_Z), tam=(5, 14), forma=True)
    _luz_p(col, "cab_placa_l2", (X_PUERTO1 + 18, -6, 4.5), 2500, (1.0, 0.6, 0.3), corte=40, apunta=(X_PUERTO1 + 18, 0, PCB_Z), tam=(6, 10), forma=True)
    H["pulsos"] = pulsos


def _a_cable_corre(H, f0, f1):
    """t14: los pulsos se amontonan y el cobre se pone rojo (se mueve poco, brilla mucho)."""
    n = f1 - f0
    _corre(H, f0, f1, fase=2.2, amp=1.0)
    _corre(H, f0 + int(n * 0.15), f0 + int(n * 0.55), amp2=1.0)
    _corre(H, f0 + int(n * 0.35), f1 - 1, rojo=1.0)


def _a_cable_pulso(H, f0, f1):
    """t15: un pulso viaja del cable al puerto y a las pistas; el ancla lo sigue (pico de sin: u*freq - fase = 0,25)."""
    freq = FREQ
    x0, x1 = X_CABLE0 + 2.0, X_PLACA1 - 5.0
    # el pulso que sigue es el de fase ((x * freq) - 0,25) = 0 en x0 -> fase total que recorre el tramo
    ph0, ph1 = x0 * freq - 0.25, x1 * freq - 0.25
    _corre(H, f0, f0 + 1, fase=ph0, amp=1.0, amp2=0.0, rojo=0.0)
    _corre(H, f0 + 1, f1, fase=ph1, modo="LINEAR")
    ac = _ANCLA["macro_cable_pulso"]
    bt.salto(ac, "location", f0, (x0, 0, 0.0))
    n = f1 - f0 - 1
    tt = [f0 + 1 + n * (xk - x0) / (x1 - x0) for xk in (X_PUERTO1 - 1.0, X_PUERTO1 + 1.0, x1)]
    bt.anim(ac, "location", f0 + 1, tt[0], (X_PUERTO1 - 1.0, 0, 0.15), "LINEAR")
    bt.anim(ac, "location", tt[0], tt[1], (X_PUERTO1 + 1.0, 0, PCB_Z + 0.1), "LINEAR")
    bt.anim(ac, "location", tt[1], f1, (x1, 0, PCB_Z + 0.1), "LINEAR")


def _a_cable_inicio(H, f0, f1):
    """t06: pulsos azules corren por los contactos mientras la cámara entra."""
    _corre(H, f0, f0 + 1, fase=0.0, amp=1.0, amp2=0.0, rojo=0.0)
    _corre(H, f0 + 1, f1, fase=1.6, modo="LINEAR")


# ===============================================================================================
#  COMPUERTA: chip de carga como un edificio, compuerta que cierra, conector de la batería
# ===============================================================================================
def _mat_on(nombre, color, fuerza):
    """Emisivo que se enciende con la propiedad de objeto 'on' (0..1) y deja un tono oscuro apagado."""
    m = bt._mat(nombre, (0.02, 0.025, 0.04), 0.2, 0.35)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    on = bt._attr(nt, "on")
    b.inputs["Emission Color"].default_value = (*color, 1)
    nt.links.new(bt._math(nt, "MULTIPLY", on.outputs["Fac"], fuerza).outputs[0], b.inputs["Emission Strength"])
    return m


def _trazas_x(bm, filas, x0, x1, w=0.34, h=0.14, z=0.07, paso=0.35, y_fn=None):
    """Pistas rectas con u = x. filas: lista de y."""
    lay = _capa_u(bm)
    for y in filas:
        n = max(2, int((x1 - x0) / paso))
        for q in range(n):
            xa, xb = x0 + (x1 - x0) * q / n, x0 + (x1 - x0) * (q + 1) / n
            antes = set(bm.verts)
            bt._bm_caja(bm, ((xa + xb) / 2, y, z), (xb - xa + 0.02, w, h), 0, 0.02)
            for v in set(bm.verts) - antes:
                v[lay] = v.co.x


def _compuerta(col, raiz, H):
    rnd = random.Random(19)
    FQ = 0.35
    ent = _mat_pulso("cp_ent", (0.92, 0.62, 0.22), 0.85, 0.35, freq=FQ, pw=14.0, fuerza=4.0)
    sal = _mat_pulso("cp_sal", (0.92, 0.62, 0.22), 0.85, 0.35, freq=FQ, pw=14.0, fuerza=4.0)
    reb = _mat_pulso("cp_reb", (0.92, 0.62, 0.22), 0.85, 0.35, freq=FQ, pw=14.0, fuerza=5.0, azul=(0.6, 0.85, 1.0))
    pcb = bt._mat("cp_pcb", (0.006, 0.060, 0.080), 0.3, 0.30)
    chipM = bt._mat("cp_chip", (0.014, 0.016, 0.024), 0.55, 0.28)
    pata = bt._mat("cp_pata", (0.80, 0.82, 0.88), 1.0, 0.22)
    marca = _mat_on("cp_marca", AZUL, 9.0)
    seg = _mat_on("cp_seg", (0.3, 0.7, 1.0), 14.0)
    acero = _mat_rugosa("cp_acero", (0.55, 0.58, 0.65), 1.0, 0.30, 90, 0.06)
    aviso = _mat_on("cp_aviso", (1.0, 0.55, 0.1), 6.0)
    negro = bt._mat("cp_negro", (0.012, 0.014, 0.02), 0.1, 0.4)
    oroM = bt._mat("cp_oro", ORO, 1.0, 0.2)
    bolsa = bt._mat("cp_bolsa", (0.8, 0.82, 0.88), 1.0, 0.3)
    nucleo = _mat_on("cp_nucleo", (0.1, 0.35, 1.0), 6.0)
    # placa y componentes sueltos
    bm = bmesh.new()
    bt._bm_caja(bm, (8, 0, -0.5), (80, 50, 1.0), 0, 0.05)
    bt._objeto("cp_placa", col, bm, [pcb])
    bm = bmesh.new()
    for i in range(70):
        x, y = rnd.uniform(-34, 30), rnd.uniform(-22, 22)
        if abs(y) < 8 and -8 < x < 34:
            continue
        w, d, hh = rnd.uniform(0.8, 2.4), rnd.uniform(0.6, 1.4), rnd.uniform(0.5, 1.6)
        bt._bm_caja(bm, (x, y, hh / 2), (w, d, hh), 0, 0.08, rnd.choice((0, 90)))
    bt._objeto("cp_comp", col, bm, [negro])
    bm = bmesh.new()
    for i in range(30):
        x, y = rnd.uniform(-34, 30), rnd.uniform(-22, 22)
        if abs(y) < 8 and -8 < x < 34:
            continue
        bt._bm_cil(bm, (x, y, 0.9), rnd.uniform(0.4, 0.8), 1.8, "Z", 20, 0)
    bt._objeto("cp_cond", col, bm, [acero], suave=True)
    # chip enorme con patas
    ZC = 2.6
    bm = bmesh.new()
    bt._bm_caja(bm, (0, 0, ZC), (9.0, 9.0, 5.2), 0, 0.22)
    bt._objeto("cp_chip", col, bm, [chipM])
    bm = bmesh.new()
    for k in range(14):
        t = (k / 13 - 0.5) * 7.6
        for s in (-1, 1):
            bt._bm_caja(bm, (s * 5.1, t, 0.35), (1.4, 0.42, 0.14), 0, 0.03)
            bt._bm_caja(bm, (s * 4.75, t, 0.9), (0.18, 0.42, 1.2), 0, 0.03)
            bt._bm_caja(bm, (t, s * 5.1, 0.35), (0.42, 1.4, 0.14), 0, 0.03)
            bt._bm_caja(bm, (t, s * 4.75, 0.9), (0.42, 0.18, 1.2), 0, 0.03)
    bt._objeto("cp_patas", col, bm, [pata])
    # marca grabada en la tapa: marco + círculo de segmentos que se encienden
    bm = bmesh.new()
    bt._bm_caja(bm, (0, 0, ZC + 2.62), (6.4, 0.16, 0.05), 0)
    bt._bm_caja(bm, (0, 0, ZC + 2.62), (0.16, 6.4, 0.05), 0)
    bt._bm_caja(bm, (-3.2, 0, ZC + 2.62), (0.16, 6.4, 0.05), 0)
    bt._bm_caja(bm, (3.2, 0, ZC + 2.62), (0.16, 6.4, 0.05), 0)
    bt._bm_caja(bm, (0, -3.2, ZC + 2.62), (6.4, 0.16, 0.05), 0)
    bt._bm_caja(bm, (0, 3.2, ZC + 2.62), (6.4, 0.16, 0.05), 0)
    marc = bt._objeto("cp_marca", col, bm, [marca])
    marc["on"] = 0.15
    segs = []
    for i in range(10):
        bm = bmesh.new()
        a = math.tau * i / 10 - math.pi / 2
        bt._bm_caja(bm, (2.0 * math.cos(a), 2.0 * math.sin(a), ZC + 2.66), (0.9, 0.55, 0.08), 0, 0.02, math.degrees(a) + 90)
        o = bt._objeto(f"cp_seg_{i}", col, bm, [seg])
        o["on"] = 0.0
        segs.append(o)
    # flancos del chip: ventanas azules (se encienden)
    bm = bmesh.new()
    for k in range(6):
        bt._bm_caja(bm, (-4.52, (k - 2.5) * 1.3, ZC + 0.6), (0.06, 0.7, 2.6), 0)
        bt._bm_caja(bm, (4.52, (k - 2.5) * 1.3, ZC + 0.6), (0.06, 0.7, 2.6), 0)
    ven = bt._objeto("cp_ventanas", col, bm, [marca])
    ven["on"] = 0.15
    # pistas de entrada (a la izquierda), salida (a la derecha hasta el conector) y rebote
    filas = [(k - 3.5) * 1.0 for k in range(8)]
    bm = bmesh.new()
    _trazas_x(bm, filas, -36, -5.0)
    te = bt._objeto("cp_pistas_ent", col, bm, [ent]); _pulso_props(te); te["luz"] = 1.0
    bm = bmesh.new()
    _trazas_x(bm, filas, 5.2, 34.0)
    ts = bt._objeto("cp_pistas_sal", col, bm, [sal]); _pulso_props(ts, amp=1.0); ts["luz"] = 1.0
    bm = bmesh.new()
    _trazas_x(bm, [y + 0.5 for y in filas], 18, 34.0, w=0.14, h=0.1, z=0.05)
    tr = bt._objeto("cp_pistas_reb", col, bm, [reb]); _pulso_props(tr, amp=0.0)
    H["ent"], H["sal"], H["reb"], H["pulsos"] = [te], [ts], [tr], [te, ts]
    # compuerta: dos postes, travesaño y barrotes que bajan
    bm = bmesh.new()
    for s in (-1, 1):
        bt._bm_caja(bm, (16, s * 6.6, 2.4), (1.2, 1.0, 4.8), 0, 0.08)
    bt._bm_caja(bm, (16, 0, 4.7), (1.2, 13.6, 0.7), 0, 0.08)
    bt._objeto("cp_marco", col, bm, [acero])
    bm = bmesh.new()
    for k in range(13):
        bt._bm_caja(bm, (16, (k - 6) * 0.95, 1.4), (0.5, 0.42, 3.4), 0, 0.06)
    bt._bm_caja(bm, (16, 0, 3.1), (0.6, 12.4, 0.4), 0, 0.05)
    comp = bt._objeto("cp_compuerta", col, bm, [acero])
    comp.location.z = 3.0     # abierta: los barrotes cuelgan sobre las pistas (bajan hasta z=0)
    bm = bmesh.new()
    bt._bm_caja(bm, (15.35, 0, 4.7), (0.06, 12.6, 0.28), 0)
    av = bt._objeto("cp_aviso", col, bm, [aviso])
    av["on"] = 0.1
    # conector de la batería y la bolsa que hay detrás
    bm = bmesh.new()
    bt._bm_caja(bm, (27.5, 0, 1.3), (4.0, 11.0, 2.6), 0, 0.15)
    bt._objeto("cp_conector", col, bm, [negro])
    bm = bmesh.new()
    for k in range(14):
        bt._bm_caja(bm, (25.4, (k - 6.5) * 0.74, 1.3), (0.5, 0.36, 0.5), 0, 0.04)
    bt._objeto("cp_conector_pines", col, bm, [oroM])
    bm = bmesh.new()
    bt._bm_caja(bm, (40, 0, 1.2), (20, 18, 2.2), 0, 0.5)
    bt._objeto("cp_bolsa", col, bm, [bolsa])
    bm = bmesh.new()
    bt._bm_caja(bm, (40, 0, 2.34), (19.0, 17.0, 0.1), 0, 0.2)
    nuc = bt._objeto("cp_bolsa_luz", col, bm, [nucleo])
    nuc["on"] = 0.5
    H.update({"segs": segs, "marca": marc, "ventanas": ven, "compuerta": comp, "aviso": av, "nucleo": nuc})
    # luces
    _luz_p(col, "cp_tira1", (-14, -2, 9), 5500, (0.45, 0.65, 1.0), corte=60, apunta=(-10, 0, 0), tam=(6, 22), forma=True)
    _luz_p(col, "cp_tira2", (18, 4, 8), 3600, (1.0, 0.62, 0.30), corte=60, apunta=(18, 0, 0), tam=(5, 18), forma=True)
    _luz_p(col, "cp_chip_l", (0, -6.5, 4.0), 900, (0.5, 0.75, 1.0), corte=25, apunta=(0, 0, 2.6), tam=(4, 3), forma=True)
    _luz_p(col, "cp_conec_l", (21, -6, 4.0), 700, (1.0, 0.7, 0.4), corte=20, apunta=(26, 0, 1.3), tam=(3, 3), forma=True)
    _luz_p(col, "cp_bolsa_l", (40, 0, 7), 2200, (0.35, 0.55, 1.0), corte=40, apunta=(40, 0, 1.0), tam=(12, 12), forma=True)


def _a_chip_enciende(H, f0, f1):
    """t18: el chip se enciende azul: marca, ventanas y el círculo de segmentos hasta llenarse."""
    n = f1 - f0
    _corre(H, f0, f0 + 1, fase=0.0, amp=1.0)
    _corre(H, f0 + 1, f1, fase=2.0, modo="LINEAR")
    bt.anim(H["marca"], "@on", f0 + int(n * 0.05), f0 + int(n * 0.5), 1.0)
    bt.anim(H["ventanas"], "@on", f0 + int(n * 0.1), f0 + int(n * 0.6), 1.0)
    for i, o in enumerate(H["segs"]):
        bt.anim(o, "@on", f0 + int(n * (0.15 + 0.07 * i)), f0 + int(n * (0.22 + 0.07 * i)), 1.0)


def _a_compuerta_cierra(H, f0, f1):
    """t19: el chip está lleno (100 %); la compuerta baja; los pulsos de salida se detienen y las pistas se apagan."""
    n = f1 - f0
    for o in H["segs"]:
        bt.anim(o, "@on", f0, f0 + 1, 1.0)
    bt.anim(H["marca"], "@on", f0, f0 + 1, 1.0)
    bt.anim(H["ventanas"], "@on", f0, f0 + 1, 1.0)
    _corre(H, f0, f0 + 1, fase=0.0, amp=1.0)
    t_c = f0 + int(n * 0.45)
    _corre(H, f0 + 1, t_c + int(n * 0.1), fase=1.2, modo="LINEAR")
    bt.anim(H["compuerta"], "location", t_c, t_c + int(n * 0.18), (0, 0, 0.0), "BEZIER")
    bt.anim(H["aviso"], "@on", t_c, t_c + int(n * 0.12), 1.0)
    for o in H["pulsos"]:
        bt.anim(o, "@amp", t_c + int(n * 0.1), t_c + int(n * 0.3), 0.0)
        bt.anim(o, "@luz", t_c + int(n * 0.1), t_c + int(n * 0.35), 0.0)
    bt.anim(H["marca"], "@on", t_c + int(n * 0.2), f1, 0.25)


def _a_conector_rebote(H, f0, f1):
    """t16: los pulsos llegan al conector, no caben en la bolsa llena y rebotan hacia atrás."""
    n = f1 - f0
    _corre(H, f0, f0 + 1, fase=0.0, amp=1.0)
    _corre(H, f0 + 1, f1, fase=3.0, modo="LINEAR")
    for o in H["reb"]:
        bt.anim(o, "@fase", f0, f0 + 1, 3.0)
        bt.anim(o, "@amp", f0, f0 + int(n * 0.3), 1.0)
        bt.anim(o, "@fase", f0 + 1, f1, -2.0, "LINEAR")
    bt.anim(H["nucleo"], "@on", f0, f1, 1.0)
    bt.anim(H["marca"], "@on", f0, f0 + 1, 1.0)
    bt.anim(H["ventanas"], "@on", f0, f0 + 1, 1.0)


# ===============================================================================================
#  FÁBRICA: rodillos de electrodo con una mota, y la soldadora de pestaña
# ===============================================================================================
SOLD_X = 46.0


def _fabrica(col, raiz, H):
    rnd = random.Random(40)
    acero = _mat_rugosa("fb_acero", (0.62, 0.66, 0.74), 1.0, 0.24, 120, 0.05)
    acero_o = _mat_rugosa("fb_acero_o", (0.20, 0.23, 0.30), 1.0, 0.36, 60, 0.08)
    piso = bt._mat("fb_piso", (0.025, 0.035, 0.055), 0.2, 0.22)
    pared = bt._mat("fb_pared", (0.012, 0.018, 0.03), 0.1, 0.6)
    lamp = bt._emisivo("fb_lampara", (1.0, 0.82, 0.6), 14.0)
    lamp_az = bt._emisivo("fb_lampara_az", (0.5, 0.75, 1.0), 10.0)
    verde = bt._emisivo("fb_piloto", (0.2, 1.0, 0.4), 6.0)
    naranja = bt._emisivo("fb_piloto_n", (1.0, 0.5, 0.1), 6.0)
    # nave: piso brillante, columnas, máquinas al fondo con pilotos, lámparas colgando
    bm = bmesh.new()
    bt._bm_caja(bm, (20, 0, -0.1), (160, 80, 0.2), 0)
    bt._objeto("fb_piso", col, bm, [piso])
    bm = bmesh.new()
    for k in range(-3, 6):
        for s in (-1, 1):
            bt._bm_caja(bm, (k * 12.0, s * 18, 6), (1.2, 1.2, 12), 0, 0.05)
    for k in range(14):
        bt._bm_caja(bm, (rnd.uniform(-30, 70), 30 + rnd.uniform(0, 4), rnd.uniform(2, 4)), (rnd.uniform(6, 12), rnd.uniform(3, 6), rnd.uniform(4, 8)), 0, 0.1)
    bt._objeto("fb_fondo", col, bm, [acero_o])
    bm = bmesh.new()
    for k in range(40):
        bt._bm_caja(bm, (rnd.uniform(-28, 68), 26.5, rnd.uniform(0.8, 6)), (0.25, 0.1, 0.25), 0)
    bt._objeto("fb_pilotos", col, bm, [verde])
    bm = bmesh.new()
    for k in range(16):
        bt._bm_caja(bm, (rnd.uniform(-28, 68), 26.5, rnd.uniform(0.8, 6)), (0.25, 0.1, 0.25), 0)
    bt._objeto("fb_pilotos_n", col, bm, [naranja])
    bm = bmesh.new()
    for k in range(-2, 7):
        bt._bm_caja(bm, (k * 9.0, 0, 11.5), (0.15, 0.15, 3.0), 0)
        bt._bm_caja(bm, (k * 9.0, 0, 9.9), (2.8, 0.7, 0.18), 0)
    bt._objeto("fb_lamparas", col, bm, [lamp])
    bm = bmesh.new()
    for k in range(-2, 7):
        bt._bm_caja(bm, (k * 9.0, 8, 8.5), (0.7, 2.8, 0.18), 0)
    bt._objeto("fb_lamparas_az", col, bm, [lamp_az])
    # rodillos de acero: eje en y; la lámina pasa a z = 1.8
    RR = 0.95
    bm = bmesh.new()
    bt._bm_cil(bm, (0, 0, 0), RR, 4.4, "Y", 64, 0)
    bt._bm_cil(bm, (0, -2.45, 0), 0.34, 0.6, "Y", 24, 0)
    bt._bm_cil(bm, (0, 2.45, 0), 0.34, 0.6, "Y", 24, 0)
    inf = bt._objeto("fb_rodillo_inf", col, bm, [acero], suave=True, pos=(0, 0, 1.8 - RR - 0.015))
    bm = bmesh.new()
    bt._bm_cil(bm, (0, 0, 0), RR, 4.4, "Y", 64, 0)
    bt._bm_cil(bm, (0, -2.45, 0), 0.34, 0.6, "Y", 24, 0)
    bt._bm_cil(bm, (0, 2.45, 0), 0.34, 0.6, "Y", 24, 0)
    sup = bt._objeto("fb_rodillo_sup", col, bm, [acero], suave=True, pos=(0, 0, 1.8 + RR + 0.015))
    # marcos y cojinetes
    bm = bmesh.new()
    for s in (-1, 1):
        bt._bm_caja(bm, (0, s * 3.4, 1.8), (2.4, 0.9, 5.6), 0, 0.08)
        bt._bm_caja(bm, (0, s * 3.4, 0.2), (4.6, 1.8, 0.4), 0, 0.05)
    bt._bm_caja(bm, (0, 0, 4.9), (2.4, 7.4, 0.5), 0, 0.08)
    bt._objeto("fb_bastidor", col, bm, [acero_o])
    # lámina: se desliza (textura que corre con 'desp') y una mota pegada
    lam = bt._mat("fb_lamina", (0.012, 0.014, 0.020), 0.45, 0.45)
    nt = lam.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = bt._nodo(nt, "ShaderNodeTexCoord")
    sp = bt._nodo(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    des = bt._attr(nt, "desp")
    xx = bt._math(nt, "SUBTRACT", sp.outputs["X"], des.outputs["Fac"])
    onda = bt._nodo(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
    onda.inputs["Scale"].default_value = 1.4
    onda.inputs["Distortion"].default_value = 3.0
    mp = bt._nodo(nt, "ShaderNodeCombineXYZ")
    nt.links.new(xx.outputs[0], mp.inputs["X"])
    nt.links.new(sp.outputs["Y"], mp.inputs["Y"])
    nt.links.new(mp.outputs[0], onda.inputs["Vector"])
    mz = bt._nodo(nt, "ShaderNodeMapRange")
    mz.inputs["To Min"].default_value, mz.inputs["To Max"].default_value = 0.30, 0.62
    nt.links.new(onda.outputs["Fac"], mz.inputs["Value"])
    nt.links.new(mz.outputs["Result"], b.inputs["Roughness"])
    bm = bmesh.new()
    bt._bm_caja(bm, (0, 0, 0), (30, 3.4, 0.05), 0, 0.01)
    lamina = bt._objeto("fb_lamina", col, bm, [lam], pos=(-4, 0, 1.8))
    lamina["desp"] = 0.0
    bm = bmesh.new()
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.11)
    for v in res["verts"]:
        v.co *= rnd.uniform(0.7, 1.3)
    mota_m = bt._mat_capa("fb_mota", (0.85, 0.87, 0.92), 1.0, 0.2, fuerza=4.0)
    mota = bt._objeto("fb_mota", col, bm, [mota_m], suave=False, pos=(-7.0, 0.35, 1.85))
    mota["calor"] = 0.0
    mota["hollin"] = 0.0
    # soldadora de pestaña (a SOLD_X)
    xs = SOLD_X
    bm = bmesh.new()
    bt._bm_caja(bm, (xs, 0, 0.5), (8, 7, 1.0), 0, 0.06)
    bt._objeto("fb_banco", col, bm, [acero_o])
    folio = bt._mat("fb_folio", (0.88, 0.86, 0.80), 1.0, 0.30)
    alu = bt._mat("fb_pestana", (0.78, 0.82, 0.90), 1.0, 0.18)
    bm = bmesh.new()
    for k in range(8):
        bt._bm_caja(bm, (xs - 2.0, 0, 1.03 + k * 0.022), (5.0 - 0.02 * k, 4.2, 0.02), 0)
    bt._objeto("fb_capas", col, bm, [folio])
    bm = bmesh.new()
    bt._bm_caja(bm, (xs + 1.1, 0, 1.24), (3.4, 1.1, 0.05), 0, 0.01)
    pest = bt._objeto("fb_pestana", col, bm, [alu])
    # el cabezal: un bloque de acero con punta estriada; sube y baja
    bm = bmesh.new()
    bt._bm_caja(bm, (0, 0, 1.4), (1.7, 1.5, 2.2), 0, 0.06)
    bt._bm_caja(bm, (0, 0, 0.12), (1.5, 1.2, 0.24), 0, 0.02)
    for i in range(6):
        for j in range(5):
            bt._bm_caja(bm, ((i - 2.5) * 0.24, (j - 2) * 0.22, -0.02), (0.14, 0.12, 0.08), 0)
    bt._bm_caja(bm, (0, 0, 3.4), (0.9, 0.9, 2.4), 0)
    cab = bt._objeto("fb_cabezal", col, bm, [acero], pos=(xs + 1.6, 0, 1.27 + 4.0))
    # soldadura: huella y pico
    bm = bmesh.new()
    for i in range(6):
        for j in range(5):
            bt._bm_caja(bm, ((i - 2.5) * 0.24, (j - 2) * 0.22, 0.0), (0.18, 0.16, 0.025), 0)
    huella = bt._objeto("fb_huella", col, bm, [bt._mat("fb_huella", (0.35, 0.38, 0.45), 1.0, 0.45)], pos=(xs + 1.6, 0, 1.272))
    huella.scale = (0.001, 0.001, 0.001)
    bm = bmesh.new()
    bt._bm_cil(bm, (0, 0, 0), 0.11, 0.55, "Z", 10, 0, 0.0)
    pico_m = bt._mat_capa("fb_pico", (0.75, 0.78, 0.86), 1.0, 0.25, fuerza=1.6)
    pico = bt._objeto("fb_pico", col, bm, [pico_m], suave=True, pos=(xs + 2.7, 0.48, 1.55))
    pico.scale = (0.001, 0.001, 0.001)
    pico["calor"] = 0.0
    pico["hollin"] = 0.0
    chispa = bt._emisivo("fb_chispa", (1.0, 0.8, 0.45), 22.0)
    chispas = bt._chispas("fb_chispa", col, raiz, 18, chispa, 0.035)
    # luces de la nave: focos cálidos, blancos fríos y un contraluz azul
    _luz_p(col, "fb_llave", (-4.0, -6.0, 5.0), 1400, (1.0, 0.72, 0.42), corte=40, apunta=(0, 0, 1.8), tam=(3, 3), forma=True)
    _luz_p(col, "fb_contra", (5.0, 6.0, 4.0), 2600, (0.40, 0.62, 1.0), corte=40, apunta=(0, 0, 1.8), tam=(2.5, 6), forma=True)
    _luz_p(col, "fb_relleno", (0, -7, 0.8), 500, (0.4, 0.65, 1.0), corte=25, apunta=(0, 0, 1.8), tam=(6, 1), forma=True)
    _luz_p(col, "fb_sold_l", (xs - 3, -5, 4), 500, (1.0, 0.7, 0.45), corte=30, apunta=(xs + 1.6, 0, 1.3), tam=(3, 3), forma=True)
    _luz_p(col, "fb_sold_c", (xs + 4, 5, 3.5), 700, (0.4, 0.65, 1.0), corte=30, apunta=(xs + 1.6, 0, 1.3), tam=(2, 5), forma=True)
    _luz_p(col, "fb_fondo_l", (30, 16, 6), 4000, (0.5, 0.7, 1.0), corte=60, apunta=(30, 26, 3), tam=(10, 5), forma=True)
    H.update({"inf": inf, "sup": sup, "lamina": lamina, "mota": mota, "cabezal": cab, "huella": huella, "pico": pico,
              "chispas": chispas, "pest": pest, "RR": RR})


def _a_laminar(H, f0, f1):
    """t40: la lámina corre entre los rodillos; una mota queda pegada y se pone naranja."""
    n = f1 - f0
    fps = bpy.context.scene.render.fps
    v = 2.2   # m/s
    d = v * n / fps
    RR = H["RR"]
    ang = d / RR
    bt.anim(H["lamina"], "@desp", f0, f1, d, "LINEAR")
    bt.anim(H["inf"], "rotation_euler", f0, f1, (0, -ang, 0), "LINEAR")
    bt.anim(H["sup"], "rotation_euler", f0, f1, (0, ang, 0), "LINEAR")
    m = H["mota"]
    from . import contexto
    if contexto.TOMA.get("mota", True) is False:   # t22 y t93: línea sin mota; vuelve a verse en la toma siguiente
        bt.salto(m, "scale", f0, (0.0, 0.0, 0.0))
        bt.salto(m, "scale", f1 + 1, (1.0, 1.0, 1.0))
        return
    bt.salto(m, "location", f0, (-1.2 - d * 0.55, 0.35, 1.85))
    bt.anim(m, "location", f0 + 1, f1, (-1.2 - d * 0.55 + d, 0.35, 1.85), "LINEAR")
    bt.anim(m, "@calor", f0, f0 + int(n * 0.6), 0.0)
    bt.anim(m, "@calor", f0 + int(n * 0.6), f1, 0.75)


def _a_soldar(H, f0, f1):
    """t88: el cabezal baja sobre la pestaña, chispa, sube y deja la soldadura con un pico naranja."""
    n = f1 - f0
    fps = bpy.context.scene.render.fps
    cab, pico, huella = H["cabezal"], H["pico"], H["huella"]
    z0 = 1.27 + 4.0
    bt.salto(cab, "location", f0, (SOLD_X + 1.6, 0, z0))
    t_a, t_b, t_c = f0 + int(n * 0.35), f0 + int(n * 0.65), f1
    bt.anim(cab, "location", f0 + 1, t_a, (SOLD_X + 1.6, 0, 1.27), "BEZIER")
    bt.anim(cab, "location", t_a, t_b, (SOLD_X + 1.6, 0.0, 1.27), "LINEAR")
    bt.anim(cab, "location", t_b, t_c, (SOLD_X + 1.6, 0, 1.27 + 2.2), "BEZIER")
    bt.salto(huella, "scale", t_a, (1, 1, 1))
    bt.salto(pico, "scale", t_b - 3, (1, 1, 1))
    bt.anim(pico, "@calor", t_b - 3, t_b, 1.0)
    bt.anim(pico, "@calor", t_b, f1, 0.7)
    rnd = random.Random(8)
    bt._animar_chispas(H["chispas"], (SOLD_X + 1.6, 0, 1.4), t_a, t_b, fps, rnd, vel=2.4, g=6.0, ciclo_s=0.45)


# ===============================================================================================
#  INTERIOR: dentro del teléfono cerrado a escala hormiga (la bolsa es el piso, la placa el techo)
# ===============================================================================================
CORN = (11.0, -4.0)       # esquina de la pila que aprieta la tapa
ZB = 0.45                 # alto de la superficie de la bolsa


def _mat_bolsa_brillo(nombre):
    """Aluminio laminado con arruga y un brillo azul de adentro (propiedad 'brillo')."""
    m = bt._mat_capa(nombre, (0.80, 0.82, 0.88), 0.9, 0.32, fuerza=0.0, rug_var=0.06, arruga=0.35)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    br = bt._attr(nt, "brillo")
    tc = bt._nodo(nt, "ShaderNodeTexCoord")
    ru = bt._nodo(nt, "ShaderNodeTexNoise")
    ru.inputs["Scale"].default_value = 0.35
    nt.links.new(tc.outputs["Object"], ru.inputs["Vector"])
    var = bt._math(nt, "ADD", bt._math(nt, "MULTIPLY", ru.outputs["Fac"], 0.8).outputs[0], 0.5)
    b.inputs["Emission Color"].default_value = (0.08, 0.30, 1.0, 1)
    nt.links.new(bt._math(nt, "MULTIPLY", var.outputs[0], bt._math(nt, "MULTIPLY", br.outputs["Fac"], 3.0).outputs[0]).outputs[0],
                 b.inputs["Emission Strength"])
    return m


def _interior(col, raiz, H):
    from . import bateria_micro as bm_
    rnd = random.Random(21)
    acero = _mat_rugosa("in_marco", (0.66, 0.69, 0.76), 1.0, 0.30, 70, 0.08)
    acero_o = _mat_rugosa("in_acero_o", (0.30, 0.33, 0.40), 1.0, 0.34, 90, 0.08)
    folio = _mat_bolsa_brillo("in_bolsa")
    cobre = bt._mat("in_cobre", (0.95, 0.42, 0.24), 1.0, 0.2)
    graf = bt._mat("in_grafito", (0.025, 0.027, 0.034), 0.5, 0.45)
    sep = bt._mat("in_sep", (0.55, 0.72, 1.0), 0.0, 0.25, emi=(0.2, 0.5, 1.0), emi_f=0.8)
    alu = bt._mat("in_alu", (0.78, 0.82, 0.90), 1.0, 0.18)
    cat = bt._mat("in_catodo", (0.012, 0.012, 0.016), 0.1, 0.7)
    piel = bt._emisivo("in_mejilla", (1.0, 0.52, 0.40), 1.1)
    mota_m = bt._emisivo("in_mota", (0.5, 0.75, 1.0), 2.5)
    # bolsa (piso)
    bm = bmesh.new()
    bt._bm_caja(bm, (-1.5, 0, ZB / 2 - 0.05), (28.0, 13.0, ZB), 0, 0.12)
    for k in range(-3, 4):   # costura / nervaduras de la bolsa
        bt._bm_caja(bm, (-1.5, k * 1.6, ZB + 0.01), (27.0, 0.05, 0.03), 0)
    bt._objeto("in_bolsa", col, bm, [folio])
    # marco: paredes a los lados con refuerzos, y postes de tornillo hasta la placa
    bm = bmesh.new()
    for s in (-1, 1):
        bt._bm_caja(bm, (0, s * 8.4, 3.8), (36, 1.4, 7.6), 0, 0.1)
        bt._bm_caja(bm, (0, s * 7.5, 4.0), (36, 0.5, 0.5), 0, 0.05)
    for s in (-1, 1):
        bt._bm_caja(bm, (s * 16.7, 0, 3.8), (1.4, 17.2, 7.6), 0, 0.1)
    bt._objeto("in_marco", col, bm, [acero])
    bm = bmesh.new()
    for x, y in ((-12, -6), (-12, 6), (-2, -6), (-2, 6), (1.5, 0)):
        bt._bm_cil(bm, (x, y, 2.3), 0.55, 3.8, "Z", 20, 0)
        bt._bm_cil(bm, (x, y, 0.5), 0.8, 0.3, "Z", 20, 0)
    bt._objeto("in_postes", col, bm, [acero_o], suave=True)
    # techo: la placa vista desde abajo
    pl = bm_.placa(col, "in_placa", (0, 0), 26, 16, semilla=9, z=0.0, tono=0.75)
    pl.rotation_euler = (math.pi, 0, 0)
    pl.location = (-2.0, 0, 4.6)
    # flex naranja curvo que baja de la placa a la bolsa, y tornillos con cabeza
    flex = bt._mat("in_flex", (0.95, 0.42, 0.06), 0.0, 0.35, emi=(1.0, 0.45, 0.06), emi_f=0.25)
    bm = bmesh.new()
    for k, (x0, y0) in enumerate(((-9, -3), (-6, 3.5), (3, -4), (-13, 1))):
        pts = [(x0 + 0.5 * math.sin(t * 0.9 + k), y0 + 3.0 * (t / 11.0) * (1 if k % 2 else -1) + 0.4 * math.sin(t * 0.6), 4.4 - 3.95 * (t / 11.0) ** 0.7)
               for t in range(12)]
        bt._bm_tubo(bm, pts, 0.28, 8, 0)
    bt._objeto("in_flex", col, bm, [flex], suave=True)
    bm = bmesh.new()
    for x, y in ((-12, -6), (-12, 6), (-2, -6), (-2, 6), (1.5, 0)):
        bt._bm_cil(bm, (x, y, 4.15), 0.95, 0.25, "Z", 20, 0)
        bt._bm_caja(bm, (x, y, 4.0), (1.5, 0.14, 0.1), 0, 0.0)
    bt._objeto("in_tornillos", col, bm, [alu], suave=True)
    # polvo en suspensión (da paralaje y cuadro lleno)
    motas = []
    for k in range(40):
        bm2 = bmesh.new()
        bt._bm_esfera(bm2, (0, 0, 0), rnd.uniform(0.03, 0.09), 0, (6, 4))
        o = bt._objeto(f"in_polvo_{k}", col, bm2, [mota_m], pos=(rnd.uniform(-15, 15), rnd.uniform(-7, 7), rnd.uniform(0.8, 4.0)))
        bt._sin_sombra(o)
        motas.append(o)
    # esquina de la pila: capas finas (cobre, grafito, separador, aluminio, cátodo) y aleta que se dobla
    capas = []
    mats_c = [cobre, graf, sep, alu, cat, sep, cobre, graf, sep, alu, cat]
    hx = CORN[0] - 1.3
    grosor = [0.16, 0.20, 0.07, 0.16, 0.20, 0.07, 0.16, 0.20, 0.07, 0.16, 0.20]
    z = ZB
    for i, (mt, g) in enumerate(zip(mats_c, grosor)):
        bm = bmesh.new()
        bt._bm_caja(bm, (hx - 3.2, CORN[1], z + g / 2), (6.4, 6.0, g), 0, 0.01)
        bt._objeto(f"in_capa_base_{i}", col, bm, [mt])
        hinge = bt._empty(f"in_bisagra_{i}", col, (hx, CORN[1], z + g / 2))
        bm = bmesh.new()
        bt._bm_caja(bm, (1.5, 0, 0), (3.0, 6.0, g), 0, 0.01)
        fl = bt._objeto(f"in_capa_aleta_{i}", col, bm, [mt], hinge)
        capas.append({"h": hinge, "f": fl, "t": mt is sep, "g": g, "z": z})
        z += g
    # la tapa-prensa: bloque de acero con vástago, sobre la esquina
    bm = bmesh.new()
    bt._bm_caja(bm, (0, 0, 0.0), (6.8, 7.2, 1.2), 0, 0.12)
    bt._bm_caja(bm, (0, 0, 1.4), (1.2, 1.2, 4.0), 0, 0.05)
    bt._bm_caja(bm, (0, 0, -0.62), (6.0, 6.4, 0.06), 0)
    bt._bm_caja(bm, (0, 0, -0.45), (7.0, 7.4, 0.12), 0, 0.03)
    prensa = bt._objeto("in_prensa", col, bm, [acero], pos=(CORN[0] + 0.4, CORN[1], 7.4))
    # chispas y destello de cortocircuito
    chisp = bt._chispas("in_chispa", col, raiz, 20, bt._emisivo("in_chispa_m", (0.75, 0.9, 1.0), 40.0), 0.05)
    flash = _luz_p(col, "in_flash", (CORN[0], CORN[1], 1.6), 0.0, (0.55, 0.75, 1.0), corte=40)
    # luces
    _luz_p(col, "in_azul", (-1.5, 0, 1.6), 700, (0.30, 0.55, 1.0), corte=40, apunta=(-1.5, 0, 4.4), tam=(16, 10), forma=True)
    _luz_p(col, "in_azul2", (4.0, 0, 5.2), 900, (0.40, 0.62, 1.0), corte=40, apunta=(4, 0, 0.5), tam=(18, 8), forma=True)
    _luz_p(col, "in_ambar", (13.0, 5.0, 3.0), 2200, (1.0, 0.60, 0.28), corte=30, apunta=(8, -2, 0.5), tam=(5, 5), forma=True)
    _luz_p(col, "in_ambar2", (-14.0, -4.0, 2.0), 900, (1.0, 0.6, 0.3), corte=30, apunta=(-6, 0, 3), tam=(4, 4), forma=True)
    _luz_p(col, "in_mej_l", (9, 1, 9.5), 1800, (1.0, 0.55, 0.42), corte=30, apunta=(9, 1, 0), tam=(10, 8), forma=True)
    _luz_p(col, "in_ceil", (-2, 0, 2.6), 250, (1.0, 0.72, 0.4), corte=22, apunta=(-2, 0, 4.6), tam=(22, 12), forma=True)
    H.update({"capas": capas, "prensa": prensa, "chispas": chisp, "flash": flash, "motas": motas})
    for o in bpy.data.objects:
        if o.name == "in_bolsa":
            o["brillo"] = 0.6
            H["bolsa"] = o


def _a_interior_flota(H, f0, f1):
    """t21: el polvo flota despacio; la bolsa brilla azul tenue."""
    rnd = random.Random(f0)
    for o in H["motas"]:
        p = tuple(o.location)
        bt.salto(o, "location", f0, p)
        bt.anim(o, "location", f0 + 1, f1, (p[0] + rnd.uniform(-1.2, 1.2), p[1] + rnd.uniform(-1.2, 1.2), p[2] + rnd.uniform(0.3, 1.2)), "LINEAR")
    bt.anim(H["bolsa"], "@brillo", f0, f0 + 1, 0.6)
    bt.anim(H["bolsa"], "@brillo", f0 + 1, f1, 0.9)


def _a_prensa_baja(H, f0, f1):
    """t90: la tapa baja como una prensa hasta tocar la esquina; las aletas empiezan a doblarse."""
    n = f1 - f0
    p = H["prensa"]
    bt.salto(p, "location", f0, (CORN[0] + 0.4, CORN[1], 7.4))
    bt.anim(p, "location", f0 + 1, f1, (CORN[0] + 0.4, CORN[1], 2.5), "BEZIER")
    for i, c in enumerate(H["capas"]):
        bt.anim(c["h"], "rotation_euler", f0, f0 + 1, (0, 0, 0))
        bt.anim(c["h"], "rotation_euler", f0 + int(n * 0.5), f1, (0, rad(8 + 2 * i), 0))


def _a_prensa_pliega(H, f0, f1):
    """t91: sigue bajando; las capas se pliegan, el separador se adelgaza y salta una chispa al tocarse ánodo y cátodo."""
    n = f1 - f0
    p = H["prensa"]
    bt.anim(p, "location", f0, f0 + int(n * 0.8), (CORN[0] + 0.4, CORN[1], 1.55), "BEZIER")
    for i, c in enumerate(H["capas"]):
        a = 38 + 3 * (len(H["capas"]) - i)
        bt.anim(c["h"], "rotation_euler", f0, f0 + int(n * 0.8), (0, rad(a), 0))
        if c["t"]:
            bt.anim(c["f"], "scale", f0 + int(n * 0.3), f0 + int(n * 0.8), (1, 1, 0.2))
    t = f0 + int(n * 0.72)
    fl = H["flash"].data
    bt.anim(fl, "energy", t - 1, t, 0.0, "CONSTANT")
    bt.anim(fl, "energy", t, t + 2, 14000.0)
    bt.anim(fl, "energy", t + 2, t + 10, 0.0)
    rnd = random.Random(4)
    fps = bpy.context.scene.render.fps
    bt._animar_chispas(H["chispas"], (CORN[0] - 0.2, CORN[1], 1.0), t, f1, fps, rnd, vel=5.0, g=9.0, ciclo_s=0.5)


def _a_interior_llena(H, f0, f1):
    """t92: la bolsa se ve llena y brillante, apretada."""
    bt.anim(H["bolsa"], "@brillo", f0, f1, 1.1)
    p = H["prensa"]
    bt.anim(p, "location", f0, f0 + 1, (CORN[0] + 0.4, CORN[1], 1.55))


# ===============================================================================================
#  (lo demás se agrega en las partes siguientes)
# ===============================================================================================
# ===============================================================================================
#  DESPIECE: teléfono completo que se separa en capas, dos bolsas (una con defectos) y la caja "que no cabe"
# ===============================================================================================
ESC = 9.0   # el teléfono real mide 0,147 m: lo agrandamos x9 (1,3 unidades)


def _despiece(col, raiz, H):
    sc = bt._empty("ds_esc", col, (0, 0, 0), raiz)
    sc.scale = (ESC, ESC, ESC)
    suelo = bt._mat("ds_suelo", (0.015, 0.02, 0.035), 0.6, 0.38)
    from . import bateria_micro as bm_
    pl = bm_.placa(col, "ds_placa", (0, -1.0), 22, 16, semilla=4, z=0.0, tono=0.9)
    pl.parent = raiz
    pl.location = (0, 0, -2.2)
    P = bt._telefono_v("ds_tel", col, col, sc, (0, 0, 0.0), 0.0, celda="completa", fps=24, conector=False)
    P["R"].location = (0, 0, 0.0)
    # bolsas: A buena y B con defectos
    A = bt._celda_tel("ds_bA", col, col, sc, (0.0, -0.13, 0.0035), 24, completa=True, semilla=3)
    B = bt._celda_tel("ds_bB", col, col, sc, (0.0, -0.26, 0.0035), 24, completa=True, semilla=5)
    A["R"].rotation_euler = (0, 0, math.radians(-90))
    # defectos de B: bordes aplastados (muescas oscuras) y mancha caliente en la lengüeta
    mala = bt._mat("ds_defecto", (0.03, 0.025, 0.02), 0.6, 0.6)
    caliente = bt._emisivo("ds_mancha", (1.0, 0.38, 0.06), 9.0)
    bm = bmesh.new()
    for (x, y, lx, ly) in ((-0.028, 0.0, 0.004, 0.030), (0.020, -0.046, 0.030, 0.004), (0.031, 0.020, 0.004, 0.026)):
        bt._bm_caja(bm, (x, y, 0.0), (lx, ly, 0.0007), 0, 0.0003)
    d = bt._objeto("ds_aplastes", col, bm, [mala], B["R"], pos=(0, 0, 0.0016))
    bm = bmesh.new()
    bt._bm_esfera(bm, (0, 0, 0), 0.0030, 0, (12, 8))
    msh = bt._objeto("ds_mancha", col, bm, [caliente], B["R"], pos=(0.0, 0.054, 0.002))
    # la caja "que no cabe": paredes un poco chicas alrededor de una tercera bolsa
    C = bt._celda_tel("ds_bC", col, col, sc, (0.17, 0.0, 0.052), 24, completa=True, semilla=7)
    acero = _mat_rugosa("ds_caja", (0.66, 0.69, 0.76), 1.0, 0.30, 70, 0.08)
    bm = bmesh.new()
    iw, il = 0.0578, 0.0940   # interior un poco menor que la bolsa (0,062 x 0,098)
    for sx in (-1, 1):
        bt._bm_caja(bm, (sx * (il / 2 + 0.003), 0, 0.012), (0.006, iw + 0.012, 0.024), 0, 0.0008)
    for sy in (-1, 1):
        bt._bm_caja(bm, (0, sy * (iw / 2 + 0.003), 0.012), (il, 0.006, 0.024), 0, 0.0008)
    bt._bm_caja(bm, (0, 0, -0.002), (il + 0.012, iw + 0.012, 0.004), 0, 0.0008)
    caja = bt._objeto("ds_caja", col, bm, [acero], sc, pos=(0.17, 0.0, 0.0))
    roces = []
    rm = bt._emisivo("ds_roce", (1.0, 0.45, 0.08), 12.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            bm = bmesh.new()
            bt._bm_esfera(bm, (0, 0, 0), 0.0016, 0, (10, 6))
            roces.append(bt._objeto(f"ds_roce_{sx}{sy}", col, bm, [rm], sc, pos=(0.17 + sx * il / 2, sy * iw / 2, 0.015)))
    for r in roces:
        r.scale = (0.001, 0.001, 0.001)
    _luz_p(col, "ds_azul", (-4.5, -1.5, 9.0), 9000, (0.30, 0.55, 1.0), corte=60, apunta=(0, 0, 0), tam=(9, 9), forma=True)
    _luz_p(col, "ds_ambar", (-9, 7, 3.0), 4500, (1.0, 0.58, 0.25), corte=40, apunta=(0, -1, 0.3), tam=(2, 2), forma=True)
    _luz_p(col, "ds_azul2", (0, -9, 6), 5000, (0.4, 0.6, 1.0), corte=50, apunta=(0, -2, 0), tam=(8, 4), forma=True)
    H.update({"P": P, "A": A, "B": B, "C": C, "caja": caja, "roces": roces, "mancha": msh, "esc": sc})
    H["base"] = {k: tuple(P[k].location) for k in ("bis", "interior", "trasera")}
    H["base"]["cel"] = tuple(P["cel"]["R"].location)
    H["base"]["C"] = tuple(C["R"].location)


def _partes(H):
    P = H["P"]
    return [("bis", P["bis"], 0.075), ("cel", P["cel"]["R"], 0.040), ("interior", P["interior"], 0.0), ("trasera", P["trasera"], -0.04)]


def _a_despiece_abre(H, f0, f1):
    """t89 / t93: las capas se separan hacia arriba y abajo."""
    n = f1 - f0
    for k, o, dz in _partes(H):
        b = H["base"][k]
        bt.salto(o, "location", f0, b)
        bt.anim(o, "location", f0 + 1, f0 + int(n * 0.55), (b[0], b[1], b[2] + dz), "BEZIER")
    return n


def _a_despiece_cierra(H, f0, f1):
    """t93: las piezas vuelven y el teléfono se cierra."""
    n = f1 - f0
    for k, o, dz in _partes(H):
        b = H["base"][k]
        bt.salto(o, "location", f0, (b[0], b[1], b[2] + dz))
        bt.anim(o, "location", f0 + 1, f0 + int(n * 0.6), b, "BEZIER")


def _a_despiece_ciclo(H, f0, f1):
    """t93 y t89 de apoyo: se separa en el primer tercio y vuelve a cerrarse en el último."""
    n = f1 - f0
    for k, o, dz in _partes(H):
        b = H["base"][k]
        up = (b[0], b[1], b[2] + dz)
        bt.salto(o, "location", f0, b)
        bt.anim(o, "location", f0 + 1, f0 + int(n * 0.35), up, "BEZIER")
        bt.anim(o, "location", f0 + int(n * 0.35), f0 + int(n * 0.55), up, "LINEAR")
        bt.anim(o, "location", f0 + int(n * 0.55), f0 + int(n * 0.9), b, "BEZIER")


def _a_no_cabe(H, f0, f1):
    """t89: la bolsa baja a una caja un poco chica y las esquinas rozan, con brasas naranjas."""
    n = f1 - f0
    C = H["C"]["R"]
    b = H["base"]["C"]
    bt.salto(C, "location", f0, (b[0], b[1], b[2] + 0.06))
    bt.anim(C, "location", f0 + 1, f0 + int(n * 0.6), (b[0], b[1], 0.0125), "BEZIER")
    for r in H["roces"]:
        bt.salto(r, "scale", f0, (0.001, 0.001, 0.001))
        bt.anim(r, "scale", f0 + int(n * 0.5), f0 + int(n * 0.65), (1, 1, 1))


# ===============================================================================================
#  PUERTA DE EMBARQUE Y VUELO: avión de turbofan.py en la manga de noche, terminal, siluetas; el mismo avión sobre nubes
# ===============================================================================================
DZ = -1.6                      # baja el avión para que la panza quede a 1,7 sobre el suelo
AYZ = 9.5                      # eje y del fuselaje (turbofan.AV_Y)
AZ = 5.7 + DZ                  # eje z del fuselaje en el lugar
PUERTA_X, PUERTA_Y = -15.0, 9.5 - 2.38


def _sil_malla(bm, ox=0.0, oy=0.0, oz=0.0, esc=1.0, bolso=False):
    """Silueta blanda (cuerpo y cabeza ovalados), pensada para verse muy desenfocada o a contraluz."""
    e = esc
    bt._bm_esfera(bm, (ox, oy, oz + 1.05 * e), 0.26 * e, 0, (12, 8), (1.0, 0.75, 2.1))
    bt._bm_esfera(bm, (ox, oy, oz + 1.96 * e), 0.15 * e, 0, (10, 6))
    if bolso:
        bt._bm_esfera(bm, (ox + 0.26 * e, oy, oz + 0.85 * e), 0.16 * e, 0, (8, 6), (0.7, 1.0, 1.3))


def _avion(col, raiz, H, tren=True):
    """Fuselaje, alas, cola y tren de aterrizaje del avión del video 02, con ventanillas encendidas y luces de posición."""
    from . import turbofan as tf
    blanco = tf._metal("av_piel", (0.74, 0.77, 0.82), 0.32)       # mismo metal "real" del video 02
    gris = tf._metal("av_ala", (0.74, 0.77, 0.82), 0.32)
    fv, fc, wv, wc = tf._fuselaje_geo()
    plane = bt._empty("av_raiz", col, (0, 0, DZ), raiz)
    o = tf._obj("av_fuselaje", col, (fv, fc), [blanco], plane, suave=True)
    for nombre, geo in tf._avion_geo().items():
        tf._obj("av_" + nombre, col, geo, [gris], plane, suave=True)
    # motor simple colgado de cada ala (góndola cilíndrica con boca oscura)
    gm = tf._metal("av_gondola", (0.62, 0.65, 0.70), 0.35)
    boca = bt._mat("av_boca", (0.005, 0.005, 0.008), 0.0, 0.5)
    for sy in (-1, 1):
        bm = bmesh.new()
        bt._bm_cil(bm, (-4.6, 0, 0), 1.15, 4.2, "X", 28, 0)
        bt._bm_cil(bm, (-6.69, 0, 0), 0.95, 0.05, "X", 28, 1)
        bt._objeto(f"av_motor_{sy}", col, bm, [gm, boca], plane, suave=True, pos=(-4.0, AYZ + sy * 6.1, 5.7 - 1.4))
    # ventanillas encendidas en el costado -Y (hacia el terminal) y +Y
    vent = bt._emisivo("av_ventana", (1.0, 0.74, 0.40), 1.6)
    marco = bt._mat("av_marco_v", (0.04, 0.045, 0.05), 0.0, 0.4)
    bm = bmesh.new(); bm2 = bmesh.new()
    xs = [-12.2 + 1.05 * k for k in range(18)]
    for sg in (-1, 1):
        for x in xs:
            y = AYZ + sg * 2.296
            bt._bm_caja(bm2, (x, y, 5.7 + 0.70), (0.52, 0.06, 0.62), 0, 0.02)
            bt._bm_caja(bm, (x, y + sg * 0.02, 5.7 + 0.70), (0.40, 0.06, 0.50), 0, 0.01)
    bt._objeto("av_ventanas", col, bm, [vent], plane)
    bt._objeto("av_marcos", col, bm2, [marco], plane)
    # luces de posición y estroboscópica
    rojo = bt._emisivo("av_pos_roja", (1.0, 0.04, 0.03), 14.0)
    verde = bt._emisivo("av_pos_verde", (0.05, 1.0, 0.2), 14.0)
    blancoe = bt._emisivo("av_strobo", (1.0, 1.0, 1.0), 0.0)
    for sy, m, nm in ((-1, rojo, "r"), (1, verde, "v")):
        bm = bmesh.new()
        bt._bm_esfera(bm, (0, 0, 0), 0.22, 0, (10, 6))
        bt._objeto("av_luz_" + nm, col, bm, [m], plane, pos=(-4.6, AYZ + sy * 17.2, 5.7 + 1.4))
    bm = bmesh.new()
    bt._bm_esfera(bm, (0, 0, 0), 0.2, 0, (10, 6))
    H["strobo"] = bt._objeto("av_strobo", col, bm, [blancoe], plane, pos=(11, AYZ, 5.7 + 2.9))
    # tren de aterrizaje
    neg = bt._mat("av_goma", (0.012, 0.012, 0.014), 0.0, 0.7)
    met = bt._mat("av_pata", (0.55, 0.58, 0.64), 1.0, 0.3)
    bm = bmesh.new()
    for x, y in ((-13.0, AYZ), (-1.0, AYZ - 2.4), (-1.0, AYZ + 2.4)):
        zz = 0.9
        bt._bm_cil(bm, (x, y, zz + 1.1), 0.11, 1.4, "Z", 10, 1)
        bt._bm_cil(bm, (x, y - 0.22, 0.58), 0.58, 0.28, "Y", 18, 0)
        bt._bm_cil(bm, (x, y + 0.22, 0.58), 0.58, 0.28, "Y", 18, 0)
    if tren:
        bt._objeto("av_tren", col, bm, [neg, met], raiz, suave=True)
    else:
        bm.free()
    return plane


def _puerta(col, raiz, H):
    asfalto = bt._mat("pu_asfalto", (0.018, 0.02, 0.026), 0.0, 0.16)
    bm = bmesh.new()
    bt._bm_caja(bm, (0, 18, -0.05), (190, 90, 0.1), 0)
    bt._objeto("pu_suelo", col, bm, [asfalto], raiz)
    _avion(col, raiz, H)
    # puerta del avión abierta: marco oscuro + interior cálido
    calido = bt._emisivo("pu_calido", (1.0, 0.70, 0.36), 2.0)
    oscuro = bt._mat("pu_oscuro", (0.03, 0.033, 0.04), 0.4, 0.4)
    bm = bmesh.new()
    bt._bm_caja(bm, (PUERTA_X, PUERTA_Y, 3.8), (1.5, 0.12, 2.3), 0, 0.05)
    bt._objeto("pu_puerta_marco", col, bm, [oscuro], raiz)
    bm = bmesh.new()
    bt._bm_caja(bm, (PUERTA_X, PUERTA_Y - 0.08, 3.8), (1.3, 0.04, 2.1), 0, 0.04)
    bt._objeto("pu_puerta_luz", col, bm, [calido], raiz)
    # manga: túnel acanalado desde el terminal hasta la puerta, con ventana larga iluminada
    metal = _mat_rugosa("pu_manga", (0.42, 0.50, 0.60), 0.8, 0.40, 40, 0.06)
    Y0, Y1 = -9.5, PUERTA_Y - 0.1
    L = Y1 - Y0
    bm = bmesh.new()
    bt._bm_caja(bm, (PUERTA_X, (Y0 + Y1) / 2, 2.55), (3.2, L, 0.3), 0, 0.05)      # piso
    bt._bm_caja(bm, (PUERTA_X, (Y0 + Y1) / 2, 5.55), (3.2, L, 0.3), 0, 0.05)       # techo
    for sx in (-1, 1):
        for (zc, hh) in ((2.95, 0.5), (5.15, 0.5)):
            bt._bm_caja(bm, (PUERTA_X + sx * 1.55, (Y0 + Y1) / 2, zc), (0.1, L, hh), 0, 0.03)
    for k in range(int(L / 1.0)):         # costillas
        yy = Y0 + 0.5 + k * 1.0
        for sx in (-1, 1):
            bt._bm_caja(bm, (PUERTA_X + sx * 1.65, yy, 4.05), (0.12, 0.10, 3.4), 0, 0.02)
        bt._bm_caja(bm, (PUERTA_X, yy, 2.45), (3.4, 0.10, 0.12), 0, 0.02)
        bt._bm_caja(bm, (PUERTA_X, yy, 5.65), (3.4, 0.10, 0.12), 0, 0.02)
    bt._objeto("pu_manga", col, bm, [metal], raiz)
    interior = bt._emisivo("pu_manga_pared", (1.0, 0.66, 0.34), 1.0)
    bm = bmesh.new()
    bt._bm_caja(bm, (PUERTA_X + 1.35, (Y0 + Y1) / 2, 4.05), (0.04, L - 0.5, 1.8), 0)
    bt._objeto("pu_manga_luz", col, bm, [interior], raiz)
    # rotonda y fachada del terminal con ventanales encendidos
    bm = bmesh.new()
    bt._bm_cil(bm, (PUERTA_X, Y0, 4.05), 2.6, 3.4, "Z", 24, 0)
    bt._objeto("pu_rotonda", col, bm, [metal], raiz, suave=True)
    fach = bt._mat("pu_fachada", (0.035, 0.04, 0.05), 0.2, 0.5)
    vid = bt._emisivo("pu_vidrio", (1.0, 0.78, 0.5), 1.0)
    azulv = bt._emisivo("pu_vidrio_f", (0.35, 0.55, 1.0), 1.4)
    bm = bmesh.new(); bv = bmesh.new()
    bt._bm_caja(bm, (0, -11.5, 6.5), (150, 1.2, 13), 0)
    rnd = random.Random(7)
    for k in range(-16, 17):
        x = k * 4.4
        for fila in (0, 1):
            bt._bm_caja(bv, (x, -10.82, 2.6 + fila * 4.6), (4.0, 0.06, 4.0), 1 if rnd.random() < 0.18 else 0)
    bt._objeto("pu_fachada", col, bm, [fach], raiz)
    bt._objeto("pu_ventanales", col, bv, [vid, azulv], raiz)
    # luminarias de sodio y su reflejo en el asfalto mojado
    sod = bt._emisivo("pu_sodio", (1.0, 0.56, 0.18), 30.0)
    bm = bmesh.new(); br = bmesh.new()
    rflj = bt._emisivo("pu_reflejo", (1.0, 0.50, 0.16), 1.4)
    for x in (-42, -14, 14, 42):
        bt._bm_cil(bm, (x, 26, 7.0), 0.18, 14.0, "Z", 8, 0)
        bt._bm_caja(bm, (x - 0.9, 26, 14.1), (2.2, 0.5, 0.22), 1)
        _luz_p(col, f"pu_sodio_{x}", (x - 0.9, 26, 13.9), 14000, (1.0, 0.56, 0.22), corte=44, apunta=(x - 2, 20, 0), tam=(2.0, 0.8))
        bt._bm_caja(br, (x - 1.3, 24.5, 0.01), (0.9, 12.0, 0.01), 1)
    bt._objeto("pu_postes", col, bm, [bt._mat("pu_poste", (0.05, 0.05, 0.06), 0.6, 0.5), sod], raiz)
    bt._objeto("pu_reflejos", col, br, [rflj, rflj], raiz)
    # reflejos largos de las ventanillas y de los ventanales en el piso mojado
    bm = bmesh.new()
    for k in range(18):
        bt._bm_caja(bm, (-12.2 + 1.05 * k, AYZ - 6.2, 0.012), (0.34, 7.4, 0.01), 0)
    bt._objeto("pu_reflejo_vent", col, bm, [bt._emisivo("pu_reflejo_v", (1.0, 0.66, 0.34), 0.9)], raiz)
    # luces locales
    _luz_p(col, "pu_manga_l", (PUERTA_X - 3, 1.5, 6.0), 1500, (1.0, 0.64, 0.30), corte=26, apunta=(PUERTA_X + 6, 4, 2), tam=(1.5, 1.5))
    _luz_p(col, "pu_azul_fr", (-4, -14, 9), 12000, (0.34, 0.52, 1.0), corte=55, apunta=(-4, 8, 3), tam=(16, 3), forma=True)
    _luz_p(col, "pu_azul_alta", (-6, 36, 22), 22000, (0.34, 0.5, 0.95), corte=70, apunta=(-6, 9, 4), tam=(14, 14))
    _luz_p(col, "pu_cabina", (PUERTA_X + 1.8, PUERTA_Y - 5, 4.5), 1800, (1.0, 0.66, 0.34), corte=14, apunta=(PUERTA_X, PUERTA_Y, 3.5), tam=(1.2, 1.2))
    # pasajeros en las ventanillas (siluetas pegadas al vidrio; algunos con la luz azul del teléfono)
    sil = bt._mat("pu_sil", (0.004, 0.004, 0.006), 0.0, 0.8)
    azulf = bt._emisivo("pu_tel_azul", (0.35, 0.6, 1.0), 14.0)
    bm = bmesh.new(); bf = bmesh.new()
    for k in range(18):
        x = -12.2 + 1.05 * k
        if k % 5 == 2:
            continue
        y = AYZ - 2.296 - 0.045
        h = rnd.uniform(0.0, 0.08)
        bt._bm_esfera(bm, (x, y, 5.7 + 0.82 + h), 0.12, 0, (10, 6), (1.0, 0.25, 1.0))
        bt._bm_caja(bm, (x, y, 5.7 + 0.40 + h), (0.30, 0.04, 0.16), 0, 0.06)
        if k % 3 == 0:
            bt._bm_caja(bf, (x + 0.04, y - 0.025, 5.7 + 0.50 + h), (0.10, 0.012, 0.15), 0)
    bt._objeto("pu_pasajeros", col, bm, [sil], plane_root(raiz))
    bt._objeto("pu_telefonos", col, bf, [azulf], plane_root(raiz))
    # personas caminando por la manga: tras la ventana larga, de a una, en una fila
    cam = []
    for k in range(0):          # sin figuras bloque: las personas quedan solo como sombras tras las ventanillas
        bm = bmesh.new()
        _sil_malla(bm, 0, 0, 0, 0.95 + 0.1 * (k % 3), bolso=(k % 2 == 0))
        o = bt._objeto(f"pu_viajero_{k}", col, bm, [sil], raiz, suave=True, pos=(PUERTA_X, Y0 + 1.5 + k * 2.2, 2.7))
        cam.append(o)
    # hilo de humo en la puerta
    hum = bt._mat("pu_humo", (0.5, 0.55, 0.62), 0.0, 1.0, alfa=0.22)
    bm = bmesh.new()
    pts = [(PUERTA_X + 0.35 * math.sin(k * 0.7), PUERTA_Y - 0.3 - 0.06 * k, 4.9 + 0.55 * k) for k in range(14)]
    bt._bm_tubo(bm, pts, 0.05, 6)
    hu = bt._objeto("pu_humo", col, bm, [hum], raiz, suave=True)
    H.update({"viajeros": cam, "humo": hu, "Y0": Y0, "Y1": Y1})


def plane_root(raiz):
    return bpy.data.objects["av_raiz"] if "av_raiz" in bpy.data.objects else raiz


def _a_puente_camina(H, f0, f1):
    """t81 / t12: los viajeros caminan por la manga hacia el avión, con el balanceo del paso."""
    fps = bpy.context.scene.render.fps
    n = f1 - f0
    for k, o in enumerate(H["viajeros"]):
        p = o.location
        y0 = p[1]
        d = 1.4 * n / fps          # 1,4 unidades por segundo
        bt.salto(o, "location", f0, (p[0], y0, p[2]))
        bt.anim(o, "location", f0 + 1, f1, (p[0], min(y0 + d, H["Y1"] - 1.2), p[2]), "LINEAR")
        for j in range(0, n, 12):
            bt.salto(o, "location", f0 + j, (p[0], y0 + d * j / max(n, 1), p[2] + (0.0 if (j // 12) % 2 == 0 else 0.05)))


def _a_estrobo(H, f0, f1):
    """destello de la luz blanca del avión cada 1,2 s."""
    fps = bpy.context.scene.render.fps
    m = H["strobo"].data.materials[0]
    nt = m.node_tree
    e = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED" or n.type == "EMISSION")
    inp = e.inputs["Emission Strength"] if "Emission Strength" in e.inputs else e.inputs["Strength"]
    f = f0
    while f < f1:
        inp.default_value = 60.0
        inp.keyframe_insert("default_value", frame=f)
        inp.default_value = 0.0
        inp.keyframe_insert("default_value", frame=f + 2)
        f += int(1.2 * fps)


def _vuelo(col, raiz, H):
    _avion(col, raiz, H, tren=False)
    rnd = random.Random(5)
    tierra = bt._mat("vu_tierra", (0.006, 0.008, 0.014), 0.0, 0.9)
    bm = bmesh.new()
    bt._bm_caja(bm, (0, 0, -42), (700, 700, 0.5), 0)
    bt._objeto("vu_tierra", col, bm, [tierra], raiz)
    luzc = bt._emisivo("vu_ciudad", (1.0, 0.66, 0.30), 9.0)
    luzb = bt._emisivo("vu_ciudad_b", (0.8, 0.88, 1.0), 7.0)
    bm = bmesh.new(); bm2 = bmesh.new()
    for c in range(9):                              # barrios: retículas de calles con luces
        cx, cy = rnd.uniform(-160, 160), rnd.uniform(-160, 200)
        ang = rnd.uniform(0, math.pi)
        for k in range(260):
            u, v = rnd.gauss(0, 22), rnd.gauss(0, 22)
            u, v = round(u / 3.0) * 3.0, v
            if rnd.random() < 0.5:
                u, v = u, round(v / 3.0) * 3.0
            x, y = cx + u * math.cos(ang) - v * math.sin(ang), cy + u * math.sin(ang) + v * math.cos(ang)
            bt._bm_caja(bm if rnd.random() < 0.8 else bm2, (x, y, -41.6), (0.7, 0.7, 0.4), 0)
    bt._objeto("vu_ciudad", col, bm, [luzc], raiz)
    bt._objeto("vu_ciudad_b", col, bm2, [luzb], raiz)
    for k in range(5):                              # avenidas largas
        bm = bmesh.new()
        x0, y0 = rnd.uniform(-150, 150), rnd.uniform(-150, 150)
        a = rnd.uniform(0, math.pi)
        for t in range(90):
            bt._bm_caja(bm, (x0 + t * 2.2 * math.cos(a) - 100, y0 + t * 2.2 * math.sin(a) - 100, -41.7), (0.5, 0.5, 0.3), 0)
        bt._objeto(f"vu_avenida_{k}", col, bm, [luzc], raiz)
    # luna azul y estrellas
    luna = bt._emisivo("vu_luna", (0.62, 0.78, 1.0), 14.0)
    bm = bmesh.new()
    bt._bm_esfera(bm, (-60, 130, 62), 11.0, 0, (24, 14))
    bt._objeto("vu_luna", col, bm, [luna], raiz)
    est = bt._emisivo("vu_estrella", (0.8, 0.9, 1.0), 8.0)
    bm = bmesh.new()
    for k in range(140):
        th, ph = rnd.uniform(0, math.tau), rnd.uniform(0.15, 1.4)
        R = 150
        bt._bm_esfera(bm, (R * math.cos(th) * math.cos(ph), R * math.sin(th) * math.cos(ph), R * math.sin(ph)), rnd.uniform(0.18, 0.45), 0, (4, 3))
    bt._objeto("vu_estrellas", col, bm, [est], raiz)
    _luz_p(col, "vu_luna_l", (-40, 80, 50), 90000, (0.45, 0.62, 1.0), corte=160, apunta=(0, 9.5, 4), tam=(60, 60))
    _luz_p(col, "vu_rim", (30, -30, 12), 20000, (0.7, 0.8, 1.0), corte=90, apunta=(0, 9.5, 4), tam=(14, 14))
    _luz_p(col, "vu_ambar", (-20, -10, -8), 9000, (1.0, 0.55, 0.3), corte=70, apunta=(0, 9.5, 4), tam=(20, 6))


def _a_vuelo(H, f0, f1):
    """t83: el avión se balancea apenas y su luz blanca destella; la cámara hace el recorrido."""
    pl = bpy.data.objects["av_raiz"]
    bt.salto(pl, "rotation_euler", f0, (rad(-1.5), rad(0.5), 0))
    bt.anim(pl, "rotation_euler", f0 + 1, f1, (rad(1.5), rad(-0.5), 0), "BEZIER")
    _a_estrobo(H, f0, f1)


# ===============================================================================================
#  DETALLES: pelo sobre la tela de la almohada (t10) y el teléfono que cae de la mesa (t41)
# ===============================================================================================
def _detalles(col, raiz, H):
    rnd = random.Random(10)
    tela = bt._mat("de_tela", (0.34, 0.38, 0.52), 0.0, 0.9)
    # almohada: malla densa con pliegues suaves hechos a mano
    bm = bmesh.new()
    n = 70
    vs = [[bm.verts.new((-14 + 28 * i / n, -8 + 16 * j / n,
                         0.35 * math.sin(i * 0.23 + j * 0.05) + 0.18 * math.sin(j * 0.41 + i * 0.11) + 0.05 * math.sin(i * 1.7 + j * 1.3)))
           for j in range(n + 1)] for i in range(n + 1)]
    for i in range(n):
        for j in range(n):
            bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    bt._objeto("de_almohada", col, bm, [tela], raiz, suave=True)
    # pelos: tubos finos y curvos sobre la tela
    pelo = bt._mat_pelo("de_pelo")
    bm = bmesh.new()
    for k in range(90):
        x0, y0 = rnd.uniform(-10, 8), rnd.uniform(-5, 5)
        ang = rnd.uniform(-0.35, 0.35) + (0.0 if k % 9 else 1.2)
        L = rnd.uniform(5, 11)
        pts = []
        for t in range(28):
            u = t / 27
            x = x0 + L * u * math.cos(ang) + 0.6 * math.sin(u * 5 + k)
            y = y0 + L * u * math.sin(ang) + 0.5 * math.sin(u * 3 + k * 1.7)
            z = 0.35 * math.sin((x + 14) * 0.23 + (y + 8) * 0.05) + 0.18 * math.sin((y + 8) * 0.41 + (x + 14) * 0.11) + 0.09
            pts.append((x, y, z))
        bt._bm_tubo(bm, pts, 0.075, 6)
    bt._objeto("de_pelos", col, bm, [pelo], raiz, suave=True)
    # el teléfono, desenfocado y lejos, con su luz azul
    sc = bt._empty("de_esc", col, (0, 0, 0), raiz)
    sc.scale = (ESC, ESC, ESC)
    P = bt._telefono_v("de_tel", col, col, sc, (0.0, 0.0, 0.0), 20.0, celda=None, conector=False)
    P["R"].location = (1.9, 0.1, 0.045)
    _luz_p(col, "de_azul", (14, 8, 6), 5000, (0.32, 0.55, 1.0), corte=40, apunta=(0, 0, 0), tam=(6, 6))
    _luz_p(col, "de_ambar", (-12, -9, 5), 3200, (1.0, 0.58, 0.28), corte=40, apunta=(0, 0, 0.5), tam=(5, 5))
    _luz_p(col, "de_rim", (0, 12, 4), 1500, (0.4, 0.6, 1.0), corte=40, apunta=(0, 0, 0.5), tam=(8, 3), forma=True)
    # mesa con borde y suelo de madera oscura (caída t41), 60 unidades al lado
    madera = _mat_rugosa("de_madera", (0.20, 0.11, 0.06), 0.0, 0.45, 40, 0.1)
    suelo = bt._mat("de_suelo", (0.10, 0.07, 0.05), 0.0, 0.32)
    mx = 100.0
    bm = bmesh.new()
    bt._bm_caja(bm, (mx, 0, 0), (14, 16, 0.5), 0, 0.05)
    for sx in (-1, 1):
        for sy in (-1, 1):
            bt._bm_caja(bm, (mx + sx * 6.5, sy * 7.5, -5.0), (0.6, 0.6, 10), 0, 0.03)
    bt._objeto("de_mesa", col, bm, [madera], raiz)
    bm = bmesh.new()
    bt._bm_caja(bm, (mx, 0, -10.3), (80, 60, 0.3), 0, 0)
    bt._objeto("de_piso", col, bm, [suelo], raiz)
    F = bt._telefono_v("de_cae", col, col, sc, (0, 0, 0), 0.0, celda=None, conector=False)
    F["R"].location = ((mx - 6.4) / ESC, 0.0, 0.0006 + 0.25 / ESC)
    _luz_p(col, "de_lampara", (mx - 6, 3, 6), 4500, (1.0, 0.6, 0.3), corte=40, apunta=(mx, 0, -4), tam=(3, 3))
    _luz_p(col, "de_az2", (mx + 8, -6, -2), 3500, (0.35, 0.55, 1.0), corte=40, apunta=(mx - 2, 0, -9), tam=(4, 4))
    chi = bt._chispas("de_polvo", col, raiz, 10, bt._emisivo("de_polvo_m", (1.0, 0.8, 0.5), 6.0), 0.05)
    H.update({"cae": F["R"], "mx": mx, "polvo": chi})


def _a_cae(H, f0, f1):
    """t41: el teléfono resbala del borde, gira en el aire y golpea el piso (golpe al 40 % de la toma)."""
    n = f1 - f0
    R = H["cae"]
    mx = H["mx"]
    x0 = (mx - 6.4) / ESC
    zt = 0.25 / ESC + 0.0006
    zf = (-10.15 + 0.0004) / ESC + 0.0
    bt.salto(R, "location", f0, (x0, 0.0, zt))
    bt.anim(R, "location", f0 + 1, f0 + int(n * 0.18), (x0 - 1.6 / ESC, 0.0, zt), "BEZIER")
    tc = f0 + int(n * 0.40)
    bt.anim(R, "location", f0 + int(n * 0.18), tc, ((mx - 9.2) / ESC, 0.0, zf + 0.0005), "BEZIER")
    bt.salto(R, "rotation_euler", f0, (0, 0, 0))
    bt.anim(R, "rotation_euler", f0 + int(n * 0.18), tc, (0, rad(-200), rad(25)), "BEZIER")
    bt.anim(R, "location", tc, tc + 3, ((mx - 9.2) / ESC - 0.004, 0.0, zf + 0.012), "BEZIER")
    bt.anim(R, "location", tc + 3, tc + 8, ((mx - 9.2) / ESC - 0.006, 0.0, zf + 0.0005), "BEZIER")
    fps = bpy.context.scene.render.fps
    bt._animar_chispas(H["polvo"], (mx - 9.2, 0, -10.0), tc, f1, fps, random.Random(2), vel=2.5, g=6.0, ciclo_s=0.6)


ANCLAS = {   # nombre -> (lugar, posición local del objetivo)
    "macro_cable": ("cable", (-2.0, 0, 0)),
    "macro_cable_interior": ("cable", (4.0, 0, 0)),
    "macro_puerto": ("cable", (15.0, 0, 0.0)),
    "macro_cable_pulso": ("cable", (X_CABLE0 + 2, 0, 0)),
    "macro_corte": ("cable", (X_CABLE0, 0, 0)),
    "macro_pistas": ("cable", (X_PUERTO1 + 8, 0, PCB_Z)),
}
ANCLAS.update({
    "macro_chip": ("compuerta", (0, 0, 2.6)),
    "macro_compuerta": ("compuerta", (16, 0, 1.6)),
    "macro_conector": ("compuerta", (25.5, 0, 1.3)),
    "macro_rodillos": ("fabrica", (0.5, 0, 1.8)),
    "macro_soldadora": ("fabrica", (SOLD_X + 1.6, 0, 1.4)),
    "macro_interior": ("interior", (-1.0, 0, 1.2)),
    "macro_techo": ("interior", (-0.5, 0, 4.4)),
    "macro_borde": ("interior", (3.0, 0, 6.5)),
    "macro_esquina": ("interior", (CORN[0] - 0.8, CORN[1], 0.9)),
    "macro_despiece": ("despiece", (0, -0.1 * ESC, 0.2)),
    "macro_bolsas": ("despiece", (0, -0.2 * ESC, 0.3)),
    "macro_nocabe": ("despiece", (0.17 * ESC, 0, 0.3)),
    "macro_avion": ("puerta", (-4.0, AYZ, 4.4)),
    "macro_puerta_avion": ("puerta", (PUERTA_X, PUERTA_Y, 3.8)),
    "macro_ventanillas": ("puerta", (-3.0, AYZ - 2.3, AZ + 0.75)),
    "macro_manga": ("puerta", (PUERTA_X, -2.0, 4.0)),
    "macro_humo": ("puerta", (PUERTA_X, PUERTA_Y - 0.5, 5.0)),
    "macro_vuelo": ("vuelo", (-4.0, AYZ, 4.4)),
    "macro_pelo": ("detalles", (0, 0, 0.3)),
    "macro_cae": ("detalles", (91.5, 0, -3.0)),
    "macro_pico": ("fabrica", (SOLD_X + 2.7, 0.3, 1.45)),
})
_CONSTRUCTORES.update({"cable": _cable, "compuerta": _compuerta, "fabrica": _fabrica, "interior": _interior, "despiece": _despiece, "puerta": _puerta, "vuelo": _vuelo, "detalles": _detalles})
ACCIONES = {
    "macro_cable_pulsos": ("cable", _a_cable_corre),
    "macro_cable_sigue": ("cable", _a_cable_pulso),
    "macro_cable_puerto": ("cable", _a_cable_inicio),
    "macro_chip_enciende": ("compuerta", _a_chip_enciende),
    "macro_compuerta_cierra": ("compuerta", _a_compuerta_cierra),
    "macro_conector_rebote": ("compuerta", _a_conector_rebote),
    "macro_laminar": ("fabrica", _a_laminar),
    "macro_soldar": ("fabrica", _a_soldar),
    "macro_cae_telefono": ("detalles", _a_cae),
    "macro_pelo_flota": ("detalles", lambda H, f0, f1: None),
    "macro_puente_camina": ("puerta", _a_puente_camina),
    "macro_estrobo": ("puerta", _a_estrobo),
    "macro_vuelo_viaja": ("vuelo", _a_vuelo),
    "macro_despiece_abre": ("despiece", _a_despiece_abre),
    "macro_despiece_cierra": ("despiece", _a_despiece_cierra),
    "macro_no_cabe": ("despiece", _a_no_cabe),
    "macro_despiece_ciclo": ("despiece", _a_despiece_ciclo),
    "macro_interior_flota": ("interior", _a_interior_flota),
    "macro_prensa_baja": ("interior", _a_prensa_baja),
    "macro_prensa_pliega": ("interior", _a_prensa_pliega),
    "macro_interior_llena": ("interior", _a_interior_llena),
}


def construir(assets, col):
    _RAIZ.clear()
    _HECHO.clear()
    _ANCLA.clear()
    for lugar, org in ORG.items():
        r = bpy.data.objects.new("macro_" + lugar, None)
        col.objects.link(r)
        r.location = org
        _RAIZ[lugar] = r
    anclas = {}
    for nombre, (lugar, loc) in ANCLAS.items():
        a = bpy.data.objects.new("ancla_" + nombre, None)
        col.objects.link(a)
        a.parent = _RAIZ[lugar]
        a.location = loc
        anclas[nombre] = a
        _ANCLA[nombre] = a
    acciones = {k: _accion(lg, fn) for k, (lg, fn) in ACCIONES.items()}
    zonas = {"ancla": {n: "macro:" + lg for n, (lg, _) in ANCLAS.items()},
             "accion": {k: "macro:" + lg for k, (lg, _) in ACCIONES.items()}}
    return {"anclas": anclas, "acciones": acciones, "resaltar": [], "zonas": zonas}
