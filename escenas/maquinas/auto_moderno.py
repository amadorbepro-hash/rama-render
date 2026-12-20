"""El auto del espectador (video 04): sedán compacto genérico, sin marcas, azul noche metálico.

4.70 x 1.80 x 1.45 m, mira hacia -Y (frente en y = -2.38), conductor en x = -0.37. Todo en metros, piso z = 0.

Qué lo hace reconocible (fotos de referencia: "compact sedan front three quarter", "car dashboard analog speedometer",
"crash test dummy airbag"): faros afilados con tira de LED, parrilla negra de panal sin emblema, toma de aire baja,
cintura alta, rines de aleación de cinco rayos dobles, espejos negros, pintura azul noche con barniz, vidrios oscuros
y pilares negros. Por dentro: tablero oscuro con cuadro de instrumentos y velocímetro analógico (0-220 km/h, escala
interior en mph), volante de tres brazos, asientos de tela, consola.

Aquí solo la geometría y su deformación (`deformar`). El reloj del choque (estado por ms) vive en choque_auto.py.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from maquinas import choque_comun as C

NARIZ, COLA = -2.38, 2.32
EJE_D, EJE_T, R_RUEDA = -1.46, 1.28, 0.33
Y_FUEGO = -0.60          # a partir de aquí hacia atrás la carrocería no se arruga
PASOS = (0.15, 0.30, 0.45, 0.60)   # aplastamiento de las cuatro claves de forma (m)

AZUL = (0.014, 0.030, 0.095)


# ======================================================================================== deformación
def _tienda(u, c, w):
    """Pico en V (arista viva) centrado en c con ancho w: 1 en c, 0 a w de distancia."""
    return max(0.0, 1.0 - abs(u - c) / w)


def _tri(t):
    """Onda triangular 0..1 (aristas vivas, sin redondeo)."""
    t = t - math.floor(t)
    return 1.0 - abs(2.0 * t - 1.0)


def deformar(p, c):
    """Posición de un punto del frente (reposo p) cuando el frente se ha aplastado c metros (0..0.60).
    Acordeón con aristas: el morro retrocede c y se arruga en pliegues rectos (ondas triangulares), el capó se dobla
    en V hacia arriba sobre dos pliegues, el parachoques se hunde y los guardafangos se corrugan; el cortafuegos no se mueve."""
    x, y, z = p
    if c <= 0 or y >= Y_FUEGO:
        return Vector(p)
    u = (y - NARIZ) / (Y_FUEGO - NARIZ)          # 0 en el morro, 1 en el cortafuegos
    f = min(c / 0.60, 1.0)
    # acortamiento no uniforme: las zonas de pliegue (u ~ 0.30, 0.55 y 0.80) se comprimen más que el resto
    k = (1 - u) ** 1.2
    nuevo_y = y + c * k
    lado = math.copysign(1.0, x if x else 1.0)
    if z > 0.80:      # capó: V hacia arriba con dos pliegues vivos y una arruga fina
        dz = f * (0.36 * _tienda(u, 0.50, 0.46) + 0.10 * _tienda(u, 0.80, 0.14) - 0.07 * _tienda(u, 0.20, 0.12)
                  + 0.035 * _tri(u * 5.0 + 0.2) * (1 - u))
        # el borde del capó se arruga un poco hacia adentro al subir (aristas diagonales)
        dx = -x * 0.10 * f * _tienda(u, 0.5, 0.46)
    else:             # costados y parachoques: el parachoques se hunde; los guardafangos se corrugan en ondas rectas
        hund = _tienda(u, 0.06, 0.16) if z < 0.62 else 0.0
        dz = -0.07 * f * hund - 0.04 * f * (1 - u) * (1 if z > 0.62 else 0.5)
        dx = lado * 0.075 * f * (0.5 * _tienda(u, 0.45, 0.5) + 0.5 * (_tri(u * 4.0 + 0.1) - 0.5)) * (1 - 0.5 * u)
    # desorden fino: mismo patrón de ruido en las dos mitades para que no parezca simétrico de fábrica
    ruido = math.sin(7.3 * x + 11.1 * z + 3.7 * y) * 0.010 * f
    return Vector((x + dx + ruido, nuevo_y, z + dz + ruido * 0.7))


# ======================================================================================== perfil del casco
def _interp(tabla, y):
    """Interpolación suave (coseno) por tramos de una tabla [(y, valor), ...]."""
    if y <= tabla[0][0]:
        return tabla[0][1]
    for (a, va), (b, vb) in zip(tabla, tabla[1:]):
        if y <= b:
            t = (y - a) / (b - a)
            t = (1 - math.cos(math.pi * t)) / 2
            return va + (vb - va) * t
    return tabla[-1][1]


SEMIANCHO = [(-2.38, 0.82), (-2.05, 0.87), (-1.6, 0.895), (-0.8, 0.90), (0.6, 0.90), (1.6, 0.89), (2.05, 0.855), (2.32, 0.80)]
TECHO_BAJO = [(-2.38, 0.735), (-2.25, 0.79), (-2.05, 0.84), (-1.5, 0.885), (-1.0, 0.925), (-0.80, 0.975), (-0.68, 1.00),
              (1.7, 1.00), (1.95, 1.04), (2.15, 1.04), (2.32, 0.99)]
PISO = [(-2.38, 0.36), (-2.2, 0.28), (-1.9, 0.215), (1.9, 0.215), (2.2, 0.29), (2.32, 0.38)]
R_ARCO = 0.395


def _arco(y, eje):
    """Altura del techo del paso de rueda (o 0 si fuera del arco)."""
    d = y - eje
    if abs(d) >= R_ARCO:
        return 0.0
    return R_RUEDA + math.sqrt(R_ARCO ** 2 - d ** 2) * 0.93


def _anillo_casco(y):
    """Sección transversal del casco inferior en y: lista de (x, z), 64 puntos, empieza en el centro del piso y sube por +x."""
    hs = _interp(SEMIANCHO, y)
    ztop = _interp(TECHO_BAJO, y)
    zf = _interp(PISO, y)
    za = max(_arco(y, EJE_D), _arco(y, EJE_T))
    zr = za if za > zf + 0.02 else zf + 0.006
    # redondeo en planta del morro y la cola (la cara plana queda angosta)
    for lim, signo in ((NARIZ, 1), (COLA, -1)):
        d = (y - lim) * signo
        R = 0.50
        if d < R:
            s = (R - d) / R
            fw = 0.60
            hs *= fw + (1 - fw) * math.sqrt(max(0.0, 1 - s * s))
    hin = min(0.60, hs - 0.2)
    crown = 0.022
    hc = hs - 0.15
    pts = [(0, zf), (hin, zf), (hin, zr), (hs - 0.05, zr), (hs - 0.005, zr + 0.07), (hs, ztop - 0.15),
           (hs - 0.035, ztop - 0.04), (hc, ztop), (0, ztop + crown)]
    mitad = pts[1:-1]
    todo = [pts[0]] + mitad + [pts[-1]] + [(-x, z) for x, z in reversed(mitad)]
    return chaikin_ring(todo)


def chaikin_ring(pts):
    return C.chaikin(pts, vueltas=2, cerrado=True)


def _estaciones():
    ys = []
    for d in (0.0, 0.012, 0.03, 0.055, 0.09):
        ys.append(NARIZ + d)
    y = NARIZ + 0.14
    while y < COLA - 0.14:
        ys.append(y)
        y += 0.05
    for d in (0.09, 0.055, 0.03, 0.012, 0.0):
        ys.append(COLA - d)
    for eje in (EJE_D, EJE_T):
        for s in (-1, 1):
            ys.append(eje + s * (R_ARCO - 0.004))
            ys.append(eje + s * (R_ARCO + 0.004))
    for s in (-1, 1):
        for q in (0.12, 0.2, 0.28, 0.34, 0.37):
            ys.append(EJE_D + s * q)
            ys.append(EJE_T + s * q)
    return sorted(set(round(v, 4) for v in ys))


def _inset(anillo, y):
    """Redondea la arista del morro y de la cola: los anillos de las puntas se encogen hacia su centro."""
    r = 0.07
    for lim, signo in ((NARIZ, 1), (COLA, -1)):
        d = (y - lim) * signo
        if d < r:
            s = (r - d) / r
            ins = 0.045 * (1 - math.sqrt(max(0.0, 1 - s * s)))
            ins = 0.045 - ins + 0.0
            ins = 0.045 * (1 - math.sqrt(max(0.0, 1 - s * s))) if False else 0.045 * (1 - math.sqrt(max(0.0, 1 - s * s)))
            xs = [p[0] for p in anillo]
            zs = [p[1] for p in anillo]
            cx, cz = 0.0, (min(zs) + max(zs)) / 2
            hx = max(abs(v) for v in xs)
            hz = (max(zs) - min(zs)) / 2
            fx = max(0.0, (hx - 0.045 + ins) / hx) if hx else 1
            fz = max(0.0, (hz - 0.045 + ins) / hz) if hz else 1
            anillo = [(cx + (p[0] - cx) * fx, cz + (p[1] - cz) * fz) for p in anillo]
    return anillo


# ======================================================================================== materiales
def materiales():
    M = {}
    pintura = C.mat("auto_pintura", AZUL, metal=0.55, rug=0.36, coat=1.0, coat_rug=0.015)
    C.ruido_bump(pintura, escala=900.0, fuerza=0.04)
    M["pintura"] = _con_interior(pintura, (0.03, 0.03, 0.035))
    M["vidrio"] = C.mat("auto_vidrio", (0.004, 0.006, 0.010), metal=0.0, rug=0.02, alfa=0.90, ior=1.5)
    M["negro_brillo"] = _con_interior(C.mat("auto_negro_brillo", (0.006, 0.006, 0.008), rug=0.18, coat=1.0, coat_rug=0.05),
                                      (0.02, 0.02, 0.025))
    M["plastico"] = C.mat("auto_plastico", (0.018, 0.018, 0.02), rug=0.55)
    C.ruido_bump(M["plastico"], escala=700.0, fuerza=0.12)
    M["cromo"] = C.mat("auto_cromo", (0.85, 0.87, 0.9), metal=1.0, rug=0.08)
    M["llanta_cara"] = C.mat("auto_llanta", (0.30, 0.31, 0.34), metal=0.7, rug=0.30)
    M["llanta_fondo"] = C.mat("auto_llanta_fondo", (0.012, 0.012, 0.015), metal=0.2, rug=0.6)
    M["goma"] = C.mat("auto_goma", (0.012, 0.012, 0.013), rug=0.78)
    C.ruido_bump(M["goma"], escala=450.0, fuerza=0.25)
    M["freno"] = C.mat("auto_freno", (0.10, 0.10, 0.11), metal=0.8, rug=0.55)
    M["pinza"] = C.mat("auto_pinza", (0.45, 0.02, 0.02), metal=0.4, rug=0.35, coat=0.6)
    M["luz_led"] = C.emisivo("auto_led", (0.9, 0.95, 1.0), 9.0)
    M["luz_roja"] = C.emisivo("auto_led_rojo", (1.0, 0.05, 0.02), 6.0)
    M["lente"] = C.mat("auto_lente_faro", (0.03, 0.035, 0.045), metal=0.3, rug=0.05, coat=1.0, coat_rug=0.02)
    M["lente_roja"] = C.mat("auto_lente_roja", (0.35, 0.01, 0.008), rug=0.08, coat=1.0, coat_rug=0.02,
                            emision=(0.9, 0.03, 0.01), fuerza=0.7)
    M["panal"] = C.mat("auto_panal", (0.008, 0.008, 0.01), rug=0.4)
    _panal(M["panal"])
    M["tela"] = C.mat("auto_tela", (0.035, 0.037, 0.042), rug=0.95, sheen=0.4)
    C.ruido_bump(M["tela"], escala=900.0, fuerza=0.35)
    M["tablero"] = C.mat("auto_tablero", (0.02, 0.02, 0.024), rug=0.5)
    C.ruido_bump(M["tablero"], escala=500.0, fuerza=0.2)
    M["placa"] = C.mat("auto_placa", (0.8, 0.8, 0.78), rug=0.3)
    return M


def _con_interior(m, color_interior):
    """Las caras vistas desde dentro (puertas, piso, techo) usan una tela/plástico oscuro: el casco no es doble."""
    nt = m.node_tree
    sal = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    original = sal.inputs["Surface"].links[0].from_socket
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    dentro = nt.nodes.new("ShaderNodeBsdfPrincipled")
    dentro.inputs["Base Color"].default_value = (*color_interior, 1)
    dentro.inputs["Roughness"].default_value = 0.85
    mz = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geo.outputs["Backfacing"], mz.inputs[0])
    nt.links.new(original, mz.inputs[1])
    nt.links.new(dentro.outputs[0], mz.inputs[2])
    nt.links.new(mz.outputs[0], sal.inputs["Surface"])
    return m


def _panal(m):
    """Parrilla de panal: relieve por celdas (Voronoi) sobre la superficie."""
    nt = m.node_tree
    b = C._bsdf(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    v = nt.nodes.new("ShaderNodeTexVoronoi")
    v.feature = "DISTANCE_TO_EDGE"
    v.inputs["Scale"].default_value = 140.0
    nt.links.new(tc.outputs["Object"], v.inputs["Vector"])
    rampa = nt.nodes.new("ShaderNodeMapRange")
    rampa.inputs["From Min"].default_value = 0.0
    rampa.inputs["From Max"].default_value = 0.09
    nt.links.new(v.outputs["Distance"], rampa.inputs["Value"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(rampa.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = 0.6


# ======================================================================================== casco
def construir_casco(col, raiz, M, ruta_bvh=None):
    """Casco inferior (capó, salpicaderos, puertas, cajuela) y cabina. Devuelve (casco, cabina, bvh, rejilla)."""
    ys = _estaciones()
    anillos3d = []
    for y in ys:
        a = _inset(_anillo_casco(y), y)
        anillos3d.append([(x, y, z) for x, z in a])
    V, F = C.loft(anillos3d, tapa_ini=True, tapa_fin=True)
    n = len(anillos3d[0])
    # quita la tapa de la cabina (el hueco que cubre la cabina) para ver el interior
    borra = set()
    for fi, f in enumerate(F[:-2]):
        pts = [Vector(V[i]) for i in f]
        cx = sum(p.x for p in pts) / 4
        cy = sum(p.y for p in pts) / 4
        cz = sum(p.z for p in pts) / 4
        hs = _interp(SEMIANCHO, cy)
        if -0.62 < cy < 1.70 and cz > 0.985 and abs(cx) < hs - 0.045:
            borra.add(fi)
    F2 = [tuple(reversed(f)) for i, f in enumerate(F) if i not in borra]   # el anillo va de +x a -x: normales hacia fuera
    casco = C.objeto("carroceria", V, F2, col, [M["pintura"]], padre=raiz)
    C.ruido_bump  # (nada)
    cabina = _construir_cabina(col, raiz, M)
    bm = bmesh.new()
    bm.from_mesh(casco.data)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return casco, cabina, bvh


CT_PTS = [(-0.80, 0.0), (-0.12, 0.43), (0.02, 0.45), (1.12, 0.45), (1.28, 0.42), (1.86, 0.045), (1.90, 0.0)]
# altura de la cabina sobre la cintura (m): parabrisas (rampa de ~32 grados), techo plano, luneta inclinada


def _ct(y):
    """Perfil de la cabina: tramos rectos con las esquinas redondeadas (Chaikin), no la curva en S del coseno."""
    global _CT_LISTA
    if _CT_LISTA is None:
        _CT_LISTA = C.chaikin(CT_PTS, vueltas=3, cerrado=False)
    t = _CT_LISTA
    if y <= t[0][0]:
        return t[0][1]
    for (a, va), (b, vb) in zip(t, t[1:]):
        if y <= b:
            return va + (vb - va) * ((y - a) / (b - a) if b > a else 0.0)
    return t[-1][1]


_CT_LISTA = None


def _anillo_cabina(y):
    zb = 0.97
    h = _ct(y)
    hb = 0.835
    hr = 0.60 - 0.04 * (1 - min(1.0, h / 0.45))
    hr = hb - 0.16 * min(1.0, h / 0.30)
    zt = zb + h
    crown = 0.02 * min(1.0, h / 0.35)
    if h < 0.02:
        hr = hb
    pts = [(-hb, zb), (-hb + 0.01, zb + h * 0.45), (-hr - 0.02, zt - 0.05), (-hr * 0.7, zt - 0.004 + crown * 0.5),
           (0, zt + crown), (hr * 0.7, zt - 0.004 + crown * 0.5), (hr + 0.02, zt - 0.05), (hb - 0.01, zb + h * 0.45),
           (hb, zb)]
    return C.chaikin(pts, vueltas=3, cerrado=False)


def _construir_cabina(col, raiz, M):
    ys = [-0.80 + i * 0.03 for i in range(0, 91)]
    anillos = [[(x, y, z) for x, z in _anillo_cabina(y)] for y in ys]
    V, F = C.loft(anillos, cerrado=False)
    n = len(anillos[0])
    idx = []
    for fi, f in enumerate(F):
        pts = [Vector(V[i]) for i in f]
        c = sum(pts, Vector()) / 4
        nrm = (pts[1] - pts[0]).cross(pts[3] - pts[0]).normalized()
        xmax = max(abs(p.x) for p in pts)
        h = _ct(c.y)
        m = 2   # negro brillante (marcos y pilares)
        ancho_techo = 0.835 - 0.16 * min(1.0, h / 0.30)
        zt = 0.97 + h
        if h < 0.03:
            m = 3   # base de la cabina: se descarta (queda dentro del cortafuegos y la cajuela)
        elif nrm.z > 0.93 and abs(c.x) < ancho_techo - 0.02 and 0.02 <= c.y <= 1.14:
            m = 0   # techo pintado
        elif nrm.z > 0.18 and c.y < 0.02 and abs(c.x) < ancho_techo - 0.05:
            m = 1   # parabrisas
        elif nrm.z > 0.18 and c.y > 1.12 and abs(c.x) < ancho_techo - 0.07:
            m = 1   # luneta
        elif abs(nrm.x) > 0.3 and c.z > 1.045 and c.z < zt - 0.075:
            if -0.72 < c.y < 0.50 or 0.63 < c.y < 1.40:
                m = 1   # ventanillas laterales
        idx.append(m)
    F = [f for f, m in zip(F, idx) if m != 3]
    idx = [m for m in idx if m != 3]
    cab = C.objeto("cabina_cristales", V, F, col, [M["pintura"], M["vidrio"], M["negro_brillo"]], idx=idx, padre=raiz)
    return cab


# ======================================================================================== parches proyectados
def _proyectar(bvh, uv_a_plano, nu, nv, plano, desplaza=0.003):
    """Parche que copia la superficie del casco: rejilla (u, v) -> punto del plano de proyección -> rayo al casco."""
    if plano == "frente":
        orig = lambda a, b: (Vector((a, -6.0, b)), Vector((0, 1, 0)))
    elif plano == "atras":
        orig = lambda a, b: (Vector((a, 6.0, b)), Vector((0, -1, 0)))
    elif plano == "izq":
        orig = lambda a, b: (Vector((-6.0, a, b)), Vector((1, 0, 0)))
    elif plano == "der":
        orig = lambda a, b: (Vector((6.0, a, b)), Vector((-1, 0, 0)))
    elif plano == "arriba":
        orig = lambda a, b: (Vector((a, b, 6.0)), Vector((0, 0, -1)))
    puntos = {}
    for i in range(nu + 1):
        for j in range(nv + 1):
            a, b = uv_a_plano(i / nu, j / nv)
            o, d = orig(a, b)
            hit = bvh.ray_cast(o, d)
            if hit[0] is None:
                continue
            puntos[(i, j)] = Vector(hit[0]) + Vector(hit[1]).normalized() * desplaza
    V, F, mapa = [], [], {}
    for k, p in puntos.items():
        mapa[k] = len(V)
        V.append(tuple(p))
    for i in range(nu):
        for j in range(nv):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if all(k in mapa for k in q):
                F.append(tuple(mapa[k] for k in q))
    return V, F


def _lado(V, F, flip_x):
    return [(-x, y, z) for x, y, z in V], [tuple(reversed(f)) for f in F]


def _lineas(bvh, caminos, plano, ancho=0.011, desplaza=0.0016, n=40):
    """Tira fina (junta de paneles) a lo largo de caminos [(a, b), ...] en el plano de proyección."""
    V, F = [], []
    for camino in caminos:
        def f(u, v, camino=camino):
            t = u * (len(camino) - 1)
            i = min(int(t), len(camino) - 2)
            s = t - i
            a = camino[i][0] + (camino[i + 1][0] - camino[i][0]) * s
            b = camino[i][1] + (camino[i + 1][1] - camino[i][1]) * s
            da = camino[i + 1][0] - camino[i][0]
            db = camino[i + 1][1] - camino[i][1]
            L = math.hypot(da, db) or 1
            return a + (-db / L) * ancho * (v - 0.5), b + (da / L) * ancho * (v - 0.5)
        v, ff = _proyectar(bvh, f, n, 1, plano, desplaza)
        base = len(V)
        V += v
        F += [tuple(i + base for i in q) for q in ff]
    return V, F


def construir_detalles(col, raiz, casco, bvh, M):
    """Faros, parrilla, tomas de aire, juntas, manijas, luces traseras, placa. Devuelve dict de objetos y la lista de los
    que se aplastan con el frente."""
    obj, front = {}, []

    def poner(nombre, V, F, mats, deforma=False, **kw):
        if not F:
            return None
        o = C.objeto(nombre, V, F, col, mats, padre=raiz, suave=False if kw.pop("plano", False) else True)
        obj[nombre] = o
        if deforma:
            front.append(o)
        return o

    # --- faros (vista de frente): lente oscura + tira de LED + proyector
    Vl, Fl, Vt, Ft, Vp, Fp = [], [], [], [], [], []
    for s in (1, -1):
        def faro(u, v, s=s):
            x0 = 0.40 + u * 0.46
            zb = 0.625 + 0.06 * u * 0.4 + 0.02 * math.sin(math.pi * u)
            zt = 0.725 + 0.09 * u
            return x0 * s, zb + (zt - zb) * v
        V, F = _proyectar(bvh, faro, 28, 8, "frente", 0.0035)
        if s < 0:
            F = [tuple(reversed(f)) for f in F]
        b = len(Vl)
        Vl += V
        Fl += [tuple(i + b for i in f) for f in F]

        def tira(u, v, s=s):
            x0 = 0.43 + u * 0.40
            zt = 0.725 + 0.09 * u
            return x0 * s, zt - 0.012 - 0.012 * v - 0.002
        V, F = _proyectar(bvh, tira, 28, 1, "frente", 0.0055)
        if s < 0:
            F = [tuple(reversed(f)) for f in F]
        b = len(Vt)
        Vt += V
        Ft += [tuple(i + b for i in f) for f in F]

        def proy(u, v, s=s):
            a = u * math.tau
            return (0.58 + 0.045 * math.cos(a) * (v)) * s, 0.668 + 0.036 * math.sin(a) * (v)
        V, F = _proyectar(bvh, proy, 20, 3, "frente", 0.0045)
        if s < 0:
            F = [tuple(reversed(f)) for f in F]
        b = len(Vp)
        Vp += V
        Fp += [tuple(i + b for i in f) for f in F]
    poner("faros_lente", Vl, Fl, [M["lente"]], True)
    poner("faros_led", Vt, Ft, [M["luz_led"]], True)
    poner("faros_proy", Vp, Fp, [M["cromo"]], True)

    # --- parrilla superior (panal) y toma de aire baja
    def parrilla(u, v):
        hw = 0.36 + 0.06 * v
        return (u * 2 - 1) * hw, 0.50 + 0.115 * v
    V, F = _proyectar(bvh, parrilla, 40, 6, "frente", 0.003)
    poner("parrilla", V, F, [M["panal"]], True)

    def marco(u, v):
        hw = 0.385 + 0.06 * v
        return (u * 2 - 1) * hw, 0.62 + 0.012 * v
    V, F = _proyectar(bvh, marco, 40, 1, "frente", 0.0045)
    poner("parrilla_cromo", V, F, [M["cromo"]], True)

    def toma(u, v):
        hw = 0.62 - 0.07 * (1 - v)
        return (u * 2 - 1) * hw, 0.345 + 0.12 * v
    V, F = _proyectar(bvh, toma, 40, 6, "frente", 0.003)
    poner("toma_baja", V, F, [M["panal"]], True)
    for s in (1, -1):
        def anti(u, v, s=s):
            a = u * math.tau
            return (0.72 + 0.055 * math.cos(a) * v) * s, 0.40 + 0.04 * math.sin(a) * v
        V, F = _proyectar(bvh, anti, 20, 3, "frente", 0.003)
        if s < 0:
            F = [tuple(reversed(f)) for f in F]
        poner("antiniebla_" + ("d" if s > 0 else "i"), V, F, [M["lente"]], True)

    # --- labio inferior negro (spoiler del parachoques)
    def labio(u, v):
        hw = 0.66 + 0.1 * v
        return (u * 2 - 1) * hw, 0.295 + 0.045 * v
    V, F = _proyectar(bvh, labio, 40, 2, "frente", 0.004)
    poner("labio", V, F, [M["plastico"]], True)

    # --- juntas de paneles (capó, puertas, cajuela)
    capo = [[(-0.69, -2.08), (-0.71, -1.5), (-0.72, -0.9), (-0.72, -0.64)],
            [(0.69, -2.08), (0.71, -1.5), (0.72, -0.9), (0.72, -0.64)],
            [(-0.72, -0.64), (-0.3, -0.645), (0.3, -0.645), (0.72, -0.64)],
            [(-0.60, -2.12), (-0.30, -2.17), (0.30, -2.17), (0.60, -2.12)]]
    V, F = _lineas(bvh, capo, "arriba", 0.010)
    poner("juntas_frente", V, F, [M["plastico"]], True, plano=True)
    puertas_i, puertas_d = [], []
    for caminos, plano in ((puertas_i, "izq"), (puertas_d, "der")):
        caminos += [[(-0.40, 0.31), (-0.40, 0.7), (-0.40, 1.0)],
                    [(0.50, 0.28), (0.50, 0.7), (0.50, 1.0)],
                    [(1.34, 0.30), (1.33, 0.7), (1.30, 1.0)],
                    [(-0.40, 0.31), (0.50, 0.28), (1.34, 0.30)],
                    [(-0.40, 1.0), (0.50, 1.0), (1.30, 1.0)]]
        V, F = _lineas(bvh, caminos, plano, 0.009)
        poner("juntas_puertas_" + plano, V, F, [M["plastico"]], False, plano=True)
    V, F = _lineas(bvh, [[(-0.66, 1.64), (0.0, 1.65), (0.66, 1.64)], [(-0.66, 1.64), (-0.68, 2.0), (-0.66, 2.28)],
                         [(0.66, 1.64), (0.68, 2.0), (0.66, 2.28)]], "arriba", 0.010)
    poner("juntas_cajuela", V, F, [M["plastico"]], False, plano=True)

    # --- manijas y moldura cromada de las ventanas
    for plano, s in (("izq", -1), ("der", 1)):
        caminos = [[(-0.05, 0.89), (0.18, 0.895)], [(0.80, 0.89), (1.03, 0.895)]]
        V, F = _lineas(bvh, caminos, plano, 0.028, 0.004, 8)
        poner("manijas_" + plano, V, F, [M["cromo"]], False, plano=True)
        V, F = _lineas(bvh, [[(-0.35, 0.995), (0.5, 0.995), (1.30, 0.995)]], plano, 0.012, 0.003)
        poner("moldura_" + plano, V, F, [M["cromo"]], False, plano=True)

    # --- luces traseras (se ven de atrás) y placa lisa
    Vr, Fr, Vq, Fq = [], [], [], []
    for s in (1, -1):
        def cola(u, v, s=s):
            x0 = 0.38 + u * 0.46
            zb = 0.80 + 0.03 * u
            zt = 0.93 + 0.0 * u
            return x0 * s, zb + (zt - zb) * v
        V, F = _proyectar(bvh, cola, 24, 6, "atras", 0.003)
        if s > 0:
            F = [tuple(reversed(f)) for f in F]
        b = len(Vr)
        Vr += V
        Fr += [tuple(i + b for i in f) for f in F]

        def colaled(u, v, s=s):
            x0 = 0.42 + u * 0.40
            return x0 * s, 0.86 + 0.012 * v + 0.012
        V, F = _proyectar(bvh, colaled, 24, 1, "atras", 0.0045)
        if s > 0:
            F = [tuple(reversed(f)) for f in F]
        b = len(Vq)
        Vq += V
        Fq += [tuple(i + b for i in f) for f in F]
    poner("luces_traseras", Vr, Fr, [M["lente_roja"]], False)
    poner("luces_traseras_led", Vq, Fq, [M["luz_roja"]], False)

    def placa(u, v):
        return (u * 2 - 1) * 0.26, 0.72 + 0.12 * v
    V, F = _proyectar(bvh, placa, 6, 2, "atras", 0.003)
    F = [tuple(reversed(f)) for f in F]
    poner("placa", V, F, [M["placa"]], False, plano=True)
    return obj, front


# ======================================================================================== ruedas y espejos
def _rueda(col, M, nombre):
    """Neumático + rin de aleación (cinco rayos dobles) + disco y pinza. Eje en X, cara hacia +X."""
    obj = []
    perfil = [(0.205, 0.075), (0.222, 0.098), (0.255, 0.108), (0.292, 0.112), (0.320, 0.100), (0.331, 0.075), (0.333, 0.03),
              (0.333, -0.03), (0.331, -0.075), (0.320, -0.100), (0.292, -0.112), (0.255, -0.108), (0.222, -0.098), (0.205, -0.075)]
    seg = 48
    anillos = []
    for k in range(seg):
        a = math.tau * k / seg
        c, s = math.cos(a), math.sin(a)
        anillos.append([(ax, r * c, r * s) for r, ax in perfil])
    anillos.append(anillos[0])   # cierra el giro (sin esto falta una rebanada del neumático)
    V, F = C.loft(anillos, cerrado=True)
    V2, F2 = [], []
    n = len(perfil)
    for i in range(seg):
        for j in range(n):
            pass
    neu = C.objeto(nombre + "_neumatico", V, F, col, [M["goma"]], suave=True, angulo_filo=60)
    obj.append(neu)
    # rin: barril oscuro + cara de aleación con rayos
    bm = bmesh.new()
    cil = C.bm_cilindro((0.0, 0, 0), 0.208, 0.17, eje="X", lados=40, tapas=False)
    C.poner_material(cil, 0)
    # rayos: barras cónicas hechas a mano (radial, tangencial, eje X); 10 en pares ligeramente abiertos
    rayos_bm = []
    for i in range(10):
        a = math.tau * i / 10 + (0.10 if i % 2 else -0.10)
        rad = Vector((0, math.cos(a), math.sin(a)))
        tan = Vector((0, -math.sin(a), math.cos(a)))
        ax = Vector((1, 0, 0))
        bm = bmesh.new()
        r0, r1 = 0.05, 0.198
        vs = []
        for r, w, g in ((r0, 0.030, 0.026), (r1, 0.020, 0.014)):
            for sw, sg in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                vs.append(bm.verts.new(rad * r + tan * sw * w + ax * (0.074 + sg * g * 0.5)))
        for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
            bm.faces.new([vs[k] for k in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        C.poner_material(bm, 1)
        rayos_bm.append(bm)
    buje = C.bm_cilindro((0.082, 0, 0), 0.052, 0.03, eje="X", lados=24)
    C.poner_material(buje, 1)
    labio = C.bm_cilindro((0.088, 0, 0), 0.212, 0.014, eje="X", lados=40, radio2=0.200, tapas=False)
    C.poner_material(labio, 1)
    plato = C.bm_cilindro((0.060, 0, 0), 0.196, 0.012, eje="X", lados=40)
    C.poner_material(plato, 0)
    uno = C.unir(cil, buje, labio, plato, *rayos_bm)
    rin = C.desde_bmesh(nombre + "_rin", uno, col, [M["llanta_fondo"], M["llanta_cara"]], angulo_filo=50)
    obj.append(rin)
    disco = C.bm_cilindro((0.045, 0, 0), 0.155, 0.016, eje="X", lados=36)
    fondo = C.bm_cilindro((0.0, 0, 0), 0.20, 0.01, eje="X", lados=36)
    pinza = C.bm_caja((0.045, 0.0, 0.135), (0.05, 0.07, 0.10), bisel=0.01, seg=2)
    C.poner_material(pinza, 1)
    d2 = C.unir(disco, pinza, fondo)
    fre = C.desde_bmesh(nombre + "_freno", d2, col, [M["freno"], M["pinza"]])
    obj.append(fre)
    return obj


def construir_ruedas(col, raiz, M):
    """Cuatro ruedas, cada una hija de un pivote en el eje (para girar con rotation_euler[0] y para el aplastamiento)."""
    ruedas = {}
    for nombre, (x, y) in (("rd_d", (0.775, EJE_D)), ("rd_i", (-0.775, EJE_D)), ("rt_d", (0.775, EJE_T)), ("rt_i", (-0.775, EJE_T))):
        piv = bpy.data.objects.new("pivote_" + nombre, None)
        col.objects.link(piv)
        piv.parent = raiz
        piv.location = (x, y, R_RUEDA)
        partes = _rueda(col, M, nombre)
        for o in partes:
            o.parent = piv
            if x < 0:
                o.rotation_euler = (0, 0, math.pi)
        ruedas[nombre] = piv
    return ruedas


def construir_espejos(col, raiz, M, bvh):
    obj = []
    for s in (-1, 1):
        bm = C.bm_esfera((0, 0, 0), 0.5, esc=(0.07, 0.11, 0.07), seg=16, anillos=10)
        bmesh.ops.translate(bm, verts=bm.verts[:], vec=(s * 0.995, -0.30, 1.075))
        C.poner_material(bm, 0)
        brazo = C.bm_caja((s * 0.93, -0.28, 1.04), (0.09, 0.05, 0.02), bisel=0.005, seg=1)
        C.poner_material(brazo, 0)
        m = C.desde_bmesh("espejo_" + ("d" if s > 0 else "i"), C.unir(bm, brazo), col, [M["negro_brillo"]], padre=raiz)
        obj.append(m)
    return obj
