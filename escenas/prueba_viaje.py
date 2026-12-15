"""Prueba del "viaje hacia dentro" (video 03, tomas t25 a t31): una toma por proceso de Blender.

    blender -b -P escenas/prueba_viaje.py -- TOMA SALIDA [--pct 33.3] [--muestras 16] [--medio] [--cuadros a,b]

TOMA = t25 t26 t27 t28 t30 t31 (t29 es un gráfico 2D: render/scripts/grafico_viaje_t29.py).
Cada proceso arma solo lo que esa toma necesita (la PC tiene 512 MB de video) y guarda f_0001.png... en SALIDA.
--medio: solo el cuadro del medio. Todo queda en SALIDA/toma.log. No toca la ficha del video ni sus 95 tomas.
"""
import argparse
import math
import os
import random
import sys
import time
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)

FPS = 24
DUR = {"t25": 2.08, "t26": 2.64, "t27": 2.66, "t28": 2.98, "t30": 4.57, "t31": 3.79}


_LOG = [None, 0.0]


def marca(txt):
    """Tiempo desde el inicio, en el log de la toma (para ver qué parte del armado tarda)."""
    import time as _t
    if _LOG[0]:
        print("  [armado]", txt, round(_t.time() - _LOG[1], 1), "s", file=_LOG[0], flush=True)


def rad(g):
    return math.radians(g)


def nuevo_col(sc, nombre="viaje"):
    col = bpy.data.collections.new(nombre)
    sc.collection.children.link(col)
    return col


# ======================================================================================
def t25(sc, col, N):
    """Del cuarto de noche al interior del teléfono abierto: la bolsa se levanta; chips y cables, desenfocados, llenan el primer plano."""
    from maquinas import bateria_telefono as bt
    from maquinas import bateria_micro as bm
    import maquinas.bateria_telefono as _b  # noqa: F401

    mundo = bpy.data.worlds.new("w_cuarto")
    sc.world = mundo
    fondo = next(n for n in mundo.node_tree.nodes if n.type == "BACKGROUND")
    fondo.inputs["Color"].default_value = (0.03, 0.045, 0.08, 1)
    fondo.inputs["Strength"].default_value = 0.15
    bt._ST.clear()
    ef = bpy.data.collections.new("bateria_efectos")
    sc.collection.children.link(ef)
    bt._luz_cine(sc)
    z = bt._cuarto(col, ef, FPS)
    ac = z["acciones"]
    # estado de partida: teléfono abierto (como al final de t23), bolsa dentro; la bolsa sube durante la toma
    ac["abrir_tapa"](1, 2)
    ac["sacar_bolsa"](round(N * 0.18), round(N * 0.82))
    sc.frame_set(1)
    bpy.context.view_layer.update()
    tel = bpy.data.objects["telefono"]
    P = lambda x, y, zz: tel.matrix_world @ Vector((x, y, zz))  # noqa: E731
    # el lado de la placa (x local +) queda hacia la cámara y la bolsa al fondo; empieza abierto en el cuarto y entra
    bm.camara(sc, [
        (1, P(0.05, -0.04, 0.0) + Vector((0.55, -0.85, 0.40)), P(0.0, 0.0, 0.0)),
        (round(N * 0.55), P(0.26, -0.10, 0.10), P(-0.005, -0.01, 0.01)),
        (N, P(0.17, -0.05, 0.055), P(0.03, -0.01, 0.005)),
    ], lente=35, fstop=5.0, clip=0.004, nombre="cam_t25")
    # el foco va de la bolsa de lejos a la bolsa de cerca
    return bm


# ======================================================================================
def t26(sc, col, N):
    """Despiece: la bolsa se abre y salen dos láminas, ánodo (cobre + grafito) y cátodo (aluminio + negro). Placa borrosa detrás."""
    from maquinas import bateria_micro as bm
    from maquinas import bateria_telefono as bt

    M = bm.mats()
    bm.mundo(sc)
    # placa de fondo: de pie, detrás, inclinada, desenfocada
    pl = bm.placa(col, "fondo", (0, 0), 20, 12, semilla=7)
    pl.location = (0, 6.5, 1.4)
    pl.rotation_euler = (rad(78), 0, rad(-8))
    # bolsa: base + tapa con bisagra
    base = bt._cajas("bolsa_base", col, [M["plata"], mat_negro(M)], [((0, 0, -0.55), (1.9, 2.3, 0.09), 0, 0.02),
                                                                        ((0.0, -0.2, -0.50), (0.7, 0.4, 0.004), 1)])
    bis = bt._empty("bisagra", col, (-0.95, 0, -0.50))
    bt._cajas("bolsa_tapa", col, [M["plata"]], [((0.95, 0, 0.0), (1.9, 2.3, 0.05), 0, 0.02)], bis)
    bis.rotation_euler = (0, 0, 0)
    bis.keyframe_insert("rotation_euler", frame=1)
    bis.keyframe_insert("rotation_euler", frame=round(N * 0.12))
    bis.rotation_euler = (0, rad(-118), 0)
    bis.keyframe_insert("rotation_euler", frame=round(N * 0.55))
    # láminas
    ano = bm.lamina("anodo", col, M, "anodo", 1.5, 2.1, (-0.2, 0, -0.35), curva=14)
    cat = bm.lamina("catodo", col, M, "catodo", 1.5, 2.1, (0.2, 0, -0.30), curva=-12)
    for o, p0, p1, r1 in ((ano, (-0.2, 0, -0.35), (-1.0, -0.15, 0.55), (rad(90), 0, rad(18))),
                          (cat, (0.2, 0, -0.30), (1.0, 0.15, 0.62), (rad(90), 0, rad(-18)))):
        o.location, o.rotation_euler = p0, (0, 0, 0)
        o.keyframe_insert("location", frame=1)
        o.keyframe_insert("rotation_euler", frame=1)
        o.keyframe_insert("location", frame=round(N * 0.25))
        o.keyframe_insert("rotation_euler", frame=round(N * 0.25))
        o.location, o.rotation_euler = p1, r1
        o.keyframe_insert("location", frame=round(N * 0.85))
        o.keyframe_insert("rotation_euler", frame=round(N * 0.85))
    # luz: llave ámbar de lado, contraluz azul, relleno cian bajo
    bm.luz(col, "llave", (-6.5, -3.5, 0.8), 450, (1.0, 0.58, 0.28), (0, 0, 0.3), 2.0)
    bm.luz(col, "contra", (2.5, 3.5, 3.5), 1800, (0.4, 0.62, 1.0), (0, 0, 0.3), 1.2)
    bm.luz(col, "contra2", (-3.5, 2.5, 3.0), 900, (0.6, 0.8, 1.0), (0, 0, 0.3), 0.8)
    bm.luz(col, "relleno", (4.5, -4.5, 0.2), 180, (0.3, 0.8, 1.0), (0, 0, 0.3), 3.0)
    bm.camara(sc, [(1, (-1.4, -9.5, 1.5), (0, 0, 0.1)), (N, (1.2, -8.6, 0.9), (0, 0, 0.45))], lente=50, fstop=0.12, nombre="cam_t26")


def mat_negro(M):
    from maquinas import bateria_micro as bm
    return bm.mat("m_etiqueta", (0.02, 0.025, 0.04), 0.2, 0.4)


# ======================================================================================
def t27(sc, col, N):
    """Grafito a escala atómica: hojas de panal apiladas, litio azul entrando entre ellas, electrones corriendo por el cobre."""
    from maquinas import bateria_micro as bm
    from maquinas import bateria_telefono as bt

    M = bm.mats()
    bm.mundo(sc, base=(0.006, 0.012, 0.03))
    d = 0.24
    zs = [0.0, 0.56, 1.12, 1.68]
    for k, z in enumerate(zs):
        bm.hexa_capa(col, f"hoja{k}", d, 11.0, 6.4, z, M["carbono"], M["enlace"], desfase=(d if k % 2 else 0.0, 0.0), centro=(0.0, 0.8))
    marca("hojas")
    # lámina de cobre debajo, que asoma por delante: ahí corren los electrones
    bt._cajas("cobre", col, [M["cobre"]], [((0, 0.1, -0.62), (13.0, 8.8, 0.12), 0, 0.01)])
    rnd = random.Random(4)
    # iones de litio: entran por la izquierda y se meten entre las hojas
    li = []
    for i in range(30):
        gap = rnd.randrange(3)
        z = zs[gap] + 0.28
        y = rnd.uniform(-2.0, 3.4)
        t0 = rnd.uniform(1, N * 0.35)
        x_fin = rnd.uniform(-2.4, 2.8)
        x_ini = x_fin - rnd.uniform(5.0, 7.0)
        for k, (rr, dx) in enumerate(((0.16, 0.0), (0.11, -0.45), (0.07, -0.85), (0.04, -1.2))):   # cabeza y estela
            o = bm.esfera(f"li_{i}_{k}", col, rr, M["li"], (14, 8) if k == 0 else (8, 5))
            o.location = (x_ini + dx, y, z + 0.9)
            o.keyframe_insert("location", frame=1)
            o.location = (x_ini + 1.2 + dx, y, z)
            o.keyframe_insert("location", frame=round(t0 + N * 0.15))
            o.location = (x_fin + dx * (0.5 if k else 0.0), y, z)
            o.keyframe_insert("location", frame=N)
            li.append(o)
    marca("litio")
    # electrones: muchos, pequeños, en flujo por el cobre (y por la parte que asoma)
    rutas, puntos = [], []
    for r in range(13):
        y = -4.1 + r * 0.55
        z = -0.40
        rutas.append([(-6.5, y, z), (6.5, y, z)])
        for q in range(16):
            puntos.append((0, len(rutas) - 1, q))
    sp = 13.0 / 16.0
    for i, (_, ruta, q) in enumerate(puntos):
        o = bm.esfera(f"e_{i}", col, 0.085, M["e"], (8, 5))
        x0 = -6.5 + (q + rnd.uniform(0.0, 0.8)) * sp
        paso = 7.5 / (N / FPS)    # unidades por segundo
        for f, x in ((1, x0), (N, x0 + paso * (N / FPS))):
            o.location = (x, rutas[ruta][0][1], rutas[ruta][0][2])
            o.keyframe_insert("location", frame=f)
        bm.lineal(o)
    marca("electrones")
    # luces: llave ámbar de lado, contraluz azul, relleno frío bajo
    bm.luz(col, "llave", (-5.0, -4.0, 4.0), 1100, (1.0, 0.65, 0.35), (0, 0, 0.6), 2.5)
    bm.luz(col, "contra", (4.0, 4.5, 3.5), 1800, (0.4, 0.65, 1.0), (0, 0, 0.6), 2.5)
    bm.luz(col, "rel", (0.0, -4.0, 0.2), 250, (0.3, 0.8, 1.0), (0, 0, 0.6), 3.0)
    bm.camara(sc, [(1, (-3.2, -3.4, 0.8), (0.0, 0.5, 0.5)), (N, (2.0, -3.0, 2.6), (0.2, 0.8, 0.4))],
              lente=30, fstop=1.6, nombre="cam_t27")


# ======================================================================================
def t28(sc, col, N):
    """Uso: el litio cruza los poros de la membrana hacia los cristales del cátodo; los electrones salen por la pestaña de cobre y
    la cámara los sigue por la pista de la placa hasta un chip que se enciende."""
    from maquinas import bateria_micro as bm
    from maquinas import bateria_telefono as bt

    M = bm.mats()
    bm.mundo(sc, base=(0.006, 0.012, 0.03))
    d = 0.20
    zs = [0.0, 0.47, 0.94]
    for k, z in enumerate(zs):
        bm.hexa_capa(col, f"hoja{k}", d, 3.8, 5.2, z, M["carbono"], M["enlace"], desfase=(d if k % 2 else 0.0, 0.0), centro=(-3.3, 0.0))
    # cobre bajo el ánodo y pestaña que se estrecha hacia la placa
    cu = bmesh.new()
    pts = [(-5.4, -2.9), (-1.4, -2.9), (-1.4, 2.9), (-5.4, 2.9), (-5.4, 0.4), (-8.0, 0.35), (-8.0, -0.35), (-5.4, -0.4)]
    # polígono simple: lámina rectangular + cuello en pestaña
    bt._bm_caja(cu, (-3.4, 0, -0.55), (4.0, 5.8, 0.10), 0, 0.008)
    bt._bm_caja(cu, (-6.0, 0, -0.55), (2.6, 0.80, 0.10), 0, 0.008)
    bt._objeto("cobre", col, cu, [M["cobre"]])
    # membrana con poros alineados con los huecos entre hojas
    mem_b = bmesh.new()
    bt._bm_caja(mem_b, (-1.0, 0.0, 0.55), (0.05, 5.8, 2.6), 0, 0.004)
    mem = bt._objeto("membrana", col, mem_b, [M["sep"]])
    huecos = bmesh.new()
    for z in (-0.05, 0.235, 0.47, 0.705, 0.94, 1.175, 1.45):
        for y in (-2.4, -1.8, -1.2, -0.6, 0.0, 0.6, 1.2, 1.8, 2.4):
            bt._bm_cil(huecos, (-1.0, y, z), 0.10, 0.6, eje="X", lados=16)
    hobj = bt._objeto("poros", col, huecos, [M["sep"]])
    hobj.hide_render = True
    hobj.hide_viewport = True
    bo = mem.modifiers.new("poros", "BOOLEAN")
    bo.operation, bo.object, bo.solver = "DIFFERENCE", hobj, "EXACT"
    bo.use_self = True
    # cristales del cátodo, con canales entre filas
    rnd = random.Random(9)
    cr = bmesh.new()
    for i in range(5):
        for j in range(8):
            for k in range(3):
                ang = rnd.uniform(-10, 10)
                for q in range(5):   # cristal en laminas apiladas, no un cubo
                    bt._bm_caja(cr, (-0.55 + i * 0.66, -2.45 + j * 0.70, k * 0.47 + 0.03 + q * 0.062),
                                (0.50, 0.52, 0.036), 0, 0.006, ang + q * 1.5)
    bt._objeto("cristales", col, cr, [M["oxido"]])
    # iones de litio: salen del grafito, cruzan los poros, llegan a los canales del cátodo
    for i in range(30):
        gap = rnd.randrange(3)
        z = zs[gap] + 0.235
        y = rnd.choice((-2.2, -1.1, 0.0, 1.1, 2.2))
        o = bm.esfera(f"li_{i}", col, 0.085, M["li"], (14, 8))
        t0 = 1 + (i % 10) * N * 0.045 + rnd.uniform(0, 3)
        xs = rnd.uniform(-4.4, -2.2)
        for f, x in ((1, xs), (round(t0 + 6), xs + 0.2), (round(t0 + N * 0.45), -0.2), (round(t0 + N * 0.7), 0.6 + rnd.uniform(0.2, 2.4))):
            o.location = (x, y, z)
            o.keyframe_insert("location", frame=min(N, f))
        bm.lineal(o)
    # electrones: bajan por el cobre hacia la pestaña y siguen por la pista hasta el chip (a la izquierda)
    v = 8.5
    for i in range(44):
        y0 = rnd.uniform(-2.6, 2.6)
        xs = rnd.uniform(-4.8, -2.0)
        ruta = [(xs, y0, -0.47), (-5.4, y0 * 0.15 if abs(y0) > 0.3 else y0, -0.47), (-6.4, 0.0, -0.47), (-9.6, 0.0, -0.58)]
        t = rnd.uniform(0, N * 0.35)
        o = bm.esfera(f"e_{i}", col, 0.036, M["e"], (8, 5))
        o.location = ruta[0]
        o.keyframe_insert("location", frame=1)
        o.location = ruta[0]
        o.keyframe_insert("location", frame=max(2, round(t)))
        tt = t
        for a, b in zip(ruta, ruta[1:]):
            tt += (Vector(b) - Vector(a)).length / v * FPS
            o.location = b
            o.keyframe_insert("location", frame=max(3, min(N + 40, round(tt))))
        bm.lineal(o)
    # placa con la pista de cobre hasta el chip que se enciende
    pl = bm.placa(col, "placa", (-11.0, 0.0), 10.0, 8.0, semilla=3, z=-0.78)
    traza = bmesh.new()
    bt._bm_caja(traza, (-8.8, 0.0, -0.66), (3.6, 0.42, 0.08), 0, 0.01)
    bt._objeto("pista", col, traza, [M["cobre"]])
    chipb = bmesh.new()
    bt._bm_caja(chipb, (-10.8, 0, -0.45), (1.9, 1.9, 0.34), 0, 0.04)
    for k in range(7):
        for s in (-1, 1):
            bt._bm_caja(chipb, (-10.8 + (k - 3) * 0.26, s * 1.04, -0.62), (0.12, 0.28, 0.05), 1)
            bt._bm_caja(chipb, (-10.8 + s * 1.04, (k - 3) * 0.26, -0.62), (0.28, 0.12, 0.05), 1)
    chipm = bm.mat("m_chip_g", (0.012, 0.014, 0.02), 0.5, 0.25)
    oro = bm.mat("m_pata", (0.9, 0.7, 0.3), 1.0, 0.25)
    bt._objeto("chip_grande", col, chipb, [chipm, oro])
    glow = bpy.data.materials.new("m_chip_glow")
    glow.use_nodes = True
    nt = glow.node_tree
    nt.nodes.clear()
    so = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.45, 0.85, 1.0, 1)
    em.inputs["Strength"].default_value = 0.2
    nt.links.new(em.outputs[0], so.inputs["Surface"])
    die = bmesh.new()
    bt._bm_caja(die, (-10.8, 0, -0.275), (1.25, 1.25, 0.012), 0, 0.005)
    for k in range(-3, 4):
        bt._bm_caja(die, (-10.8, k * 0.17, -0.268), (1.25, 0.012, 0.004), 0)
        bt._bm_caja(die, (-10.8 + k * 0.17, 0, -0.268), (0.012, 1.25, 0.004), 0)
    bt._objeto("die", col, die, [glow])
    f_on = round(N * 0.62)
    em.inputs["Strength"].default_value = 0.2
    em.inputs["Strength"].keyframe_insert("default_value", frame=1)
    em.inputs["Strength"].keyframe_insert("default_value", frame=f_on)
    em.inputs["Strength"].default_value = 0.45
    em.inputs["Strength"].keyframe_insert("default_value", frame=f_on + 8)
    # luces
    bm.luz(col, "llave", (-1.0, -5.0, 4.0), 1500, (1.0, 0.65, 0.35), (-3, 0, 0.4), 3.0)
    bm.luz(col, "contra", (-2.0, 5.0, 3.5), 2200, (0.4, 0.65, 1.0), (-3, 0, 0.4), 3.0)
    bm.luz(col, "llave2", (-9.0, -4.0, 3.0), 260, (1.0, 0.7, 0.45), (-9, 0, -0.4), 2.5)
    bm.luz(col, "contra2", (-12.0, 3.5, 3.0), 500, (0.45, 0.7, 1.0), (-10, 0, -0.4), 2.5)
    luz_chip = bpy.data.lights.new("luz_chip", "POINT")
    luz_chip.energy, luz_chip.color, luz_chip.shadow_soft_size = 0.0, (0.5, 0.85, 1.0), 0.4
    lo = bpy.data.objects.new("luz_chip", luz_chip)
    sc.collection.objects.link(lo)
    lo.location = (-10.8, 0, 0.5)
    luz_chip.keyframe_insert("energy", frame=f_on)
    luz_chip.energy = 250
    luz_chip.keyframe_insert("energy", frame=f_on + 8)
    bm.camara(sc, [(1, (1.0, -6.6, 1.6), (-1.0, 0, 0.55)),
                   (round(N * 0.38), (-3.4, -5.6, 1.3), (-4.4, 0, 0.1)),
                   (round(N * 0.72), (-7.4, -3.8, 1.1), (-8.8, 0, -0.5)),
                   (N, (-8.4, -3.2, 0.95), (-10.6, 0.0, -0.4))], lente=36, fstop=1.2, nombre="cam_t28")


# ======================================================================================
def t30(sc, col, N):
    """Una tira de ánodo / separador / cátodo se pliega en zigzag y forma la pila plana; la cámara retrocede; la pila entra en la bolsa."""
    from maquinas import bateria_micro as bm
    from maquinas import bateria_telefono as bt

    M = bm.mats()
    bm.mundo(sc)
    L, W, nP = 1.25, 2.0, 8
    capas = [("cobre", 0.010), ("grafito", 0.034), ("sep", 0.020), ("negro", 0.034), ("alu", 0.010)]
    T = sum(h for _, h in capas)
    dz = T + 0.012
    # una sola malla de panel que se comparte (misma geometría, instancias)
    me_cajas = bmesh.new()
    z = -T / 2
    mls = []
    for i, (nombre, h) in enumerate(capas):
        mls.append(M[nombre])
        bt._bm_caja(me_cajas, (L / 2, 0, z + h / 2), (L - (0.004 if nombre == "sep" else 0.0) - (0.04 if nombre in ("grafito", "negro") else 0.0),
                                                    W - (0.0 if nombre == "sep" else 0.0) - (0.06 if nombre in ("grafito", "negro") else 0.0), h), i, 0.002)
        z += h
    malla = bpy.data.meshes.new("panel")
    me_cajas.to_mesh(malla)
    me_cajas.free()
    for m in mls:
        malla.materials.append(m)
    for p in malla.polygons:
        p.use_smooth = False
    raiz = bt._empty("raiz", col, (0, 0, 0))
    paneles, padre = [], raiz
    for i in range(nP):
        o = bpy.data.objects.new(f"panel{i}", malla)
        col.objects.link(o)
        o.parent = padre
        o.location = (0 if i == 0 else L, 0, 0)
        paneles.append(o)
        padre = o
    # pliegue: del extremo libre hacia la raíz, cada bisagra 16 cuadros, escalonadas
    f_a, dur_f, esc = round(N * 0.06), round(N * 0.16), round(N * 0.085)
    for i in range(1, nP):
        o = paneles[i]
        orden = nP - 1 - i
        f0 = f_a + orden * esc
        f1 = min(N - round(N * 0.25), f0 + dur_f)
        s = -1 if i % 2 else 1
        zz = dz * (1 if i % 2 else -1)
        o.location, o.rotation_euler = (L, 0, 0), (0, 0, 0)
        o.keyframe_insert("location", frame=f0)
        o.keyframe_insert("rotation_euler", frame=f0)
        o.location, o.rotation_euler = (L, 0, zz), (0, s * math.pi, 0)
        o.keyframe_insert("location", frame=f1)
        o.keyframe_insert("rotation_euler", frame=f1)
    # bolsa: dos placas y fondo, abierta hacia +x; la pila entra deslizándose
    pb_x0, pb_x1 = -2.05, -0.30
    zb0 = -T / 2 - 0.05
    zb1 = (nP - 1) * dz + T / 2 + 0.05
    bolsa = bt._cajas("bolsa", col, [M["plata"]], [
        (((pb_x0 + pb_x1) / 2, 0, zb0 - 0.02), (pb_x1 - pb_x0, W + 0.25, 0.04), 0, 0.012),
        (((pb_x0 + pb_x1) / 2, 0, zb1 + 0.02), (pb_x1 - pb_x0, W + 0.25, 0.04), 0, 0.012),
        ((pb_x0 - 0.02, 0, (zb0 + zb1) / 2), (0.04, W + 0.25, zb1 - zb0 + 0.08), 0, 0.012)])
    fd = round(N * 0.74)
    raiz.location = (0, 0, 0)
    raiz.keyframe_insert("location", frame=fd)
    raiz.location = (pb_x0 + 0.12, 0, 0)
    raiz.keyframe_insert("location", frame=N - 3)
    # fondo: placa grande detrás y debajo (lugar), desenfocada
    pl = bm.placa(col, "fondo", (2.0, 0.0), 34, 22, semilla=12, z=-0.9, tono=0.07)
    # luces
    bm.luz(col, "llave", (-4.0, -5.0, 4.5), 380, (1.0, 0.7, 0.5), (0, 0, 0.3), 3.0)
    bm.luz(col, "contra", (3.0, 6.0, 1.8), 1500, (0.4, 0.65, 1.0), (0, 0, 0.3), 3.0)
    bm.luz(col, "relleno", (6.0, -5.0, 1.0), 120, (0.3, 0.8, 1.0), (2, 0, 0.3), 3.0)
    bm.camara(sc, [(1, (7.5, -3.6, 2.6), (6.6, 0, 0.0)),
                   (round(N * 0.6), (3.2, -5.2, 3.2), (2.4, 0, 0.1)),
                   (N, (-0.2, -6.4, 3.4), (-1.0, 0, 0.35))], lente=38, fstop=2.4, nombre="cam_t30")


# ======================================================================================
def t31(sc, col, N):
    """Macro de lado: caras de ánodo y cátodo con una rendija finísima entre ellas, brillo azul en la rendija; la cámara se desliza."""
    from maquinas import bateria_micro as bm
    from maquinas import bateria_telefono as bt

    M = bm.mats()
    bm.mundo(sc)
    rnd = random.Random(6)
    cap, foil, gap = 0.14, 0.022, 0.034
    glow = bt._emisivo("m_rendija", (0.05, 0.25, 1.0), 3.5)
    # de abajo hacia arriba: ánodo, rendija, cátodo, rendija... La rendija central (z de -0.034 a 0) queda entre un ánodo y un cátodo
    paso = cap * 2 + foil + gap
    capas = []
    for idx in range(-4, 4):
        capas.append((idx, "anodo" if idx % 2 == 0 else "catodo", idx * paso))
    X0, X1, Y0, Y1 = -5.0, 5.0, -3.0, 3.0
    metal_c = {"anodo": M["cobre"], "catodo": M["alu"]}
    gris = bm.mat("m_grafito_claro", (0.10, 0.105, 0.12), 0.5, 0.55, bump=(500, 0.5))
    capa_c = {"anodo": gris, "catodo": M["negro"]}
    for idx, tipo, zb in capas:
        # zb = parte de abajo de la hoja
        bt._cajas(f"{tipo}{idx}", col, [capa_c[tipo], metal_c[tipo]], [
            (((X0 + X1) / 2, (Y0 + Y1) / 2, zb + cap / 2), (X1 - X0, Y1 - Y0, cap), 0, 0.004),
            (((X0 + X1) / 2, (Y0 + Y1) / 2, zb + cap + foil / 2), (X1 - X0, Y1 - Y0, foil), 1, 0.002),
            (((X0 + X1) / 2, (Y0 + Y1) / 2, zb + cap + foil + cap / 2), (X1 - X0, Y1 - Y0, cap), 0, 0.004)])
        # rendija azul encima de cada hoja
        bt._cajas(f"gap{idx}", col, [glow], [(((X0 + X1) / 2, (Y0 + Y1) / 2, zb + 2 * cap + foil + gap / 2), (X1 - X0, Y1 - Y0 - 0.02, gap * 0.8), 0)])
    # granos del recubrimiento en las caras de delante (la cara que ve la cámara)
    grano_g = bm.mat("m_grano_g", (0.07, 0.072, 0.082), 0.2, 0.8)
    grano_n = bm.mat("m_grano_n", (0.012, 0.013, 0.018), 0.2, 0.75)
    # granos finos y densos pegados a la cara (medio enterrados): un octaedro irregular por grano, una sola malla por cara
    for idx, tipo, zb in capas:
        if abs(idx) > 2:
            continue
        gm = grano_g if tipo == "anodo" else grano_n
        vs, fs = [], []
        for zc, h in ((zb + cap / 2, cap), (zb + cap + foil + cap / 2, cap)):
            for _ in range(5500):
                x, zz = rnd.uniform(-2.7, 2.9), zc + rnd.uniform(-h / 2 + 0.004, h / 2 - 0.004)
                r = rnd.choice((0.004, 0.005, 0.007, 0.010)) * rnd.uniform(0.7, 1.2)
                sx, sz = r * rnd.uniform(0.8, 1.6), r * rnd.uniform(0.7, 1.3)
                base = len(vs)
                cy = Y0 - 0.001
                j = lambda: rnd.uniform(-0.25, 0.25)  # noqa: E731
                vs += [(x + sx * (1 + j()), cy, zz + r * 0.1 * j()), (x - sx * (1 + j()), cy, zz + r * 0.1 * j()),
                       (x + sx * 0.1 * j(), cy, zz + sz * (1 + j())), (x + sx * 0.1 * j(), cy, zz - sz * (1 + j())),
                       (x + sx * 0.2 * j(), cy - r * rnd.uniform(0.15, 0.4), zz + sz * 0.2 * j())]
                fs += [(base + 0, base + 2, base + 4), (base + 2, base + 1, base + 4), (base + 1, base + 3, base + 4), (base + 3, base + 0, base + 4)]
        me = bpy.data.meshes.new(f"granos{idx}_{tipo}")
        me.from_pydata(vs, [], fs)
        me.materials.append(gm)
        for pl in me.polygons:
            pl.use_smooth = False
        go = bpy.data.objects.new(f"granos{idx}_{tipo}", me)
        col.objects.link(go)
    # polvillo azul y cian dentro de la rendija central (energía en movimiento)
    for i in range(26):
        o = bm.esfera(f"p_{i}", col, rnd.uniform(0.006, 0.010), M["li"] if i % 3 else M["e"], (8, 5))
        y = rnd.uniform(Y0 + 0.1, Y0 + 3.2)
        x0 = rnd.uniform(-2.6, 2.6)
        for f, x in ((1, x0), (N, x0 + rnd.uniform(0.6, 1.3))):
            o.location = (x, y, -0.017)
            o.keyframe_insert("location", frame=f)
        bm.lineal(o)
    bm.luz(col, "llave", (-3.5, -4.0, 1.2), 380, (1.0, 0.65, 0.35), (0.0, -3.0, 0.0), 1.2)
    bm.luz(col, "contra", (3.0, 3.0, 2.0), 900, (0.4, 0.65, 1.0), (0.0, 0.0, 0.0), 2.5)
    bm.luz(col, "strip", (0.0, -3.4, 0.0), 40, (0.4, 0.7, 1.0), (0.0, -3.0, 0.0), (6.0, 0.05), forma=True)
    bm.camara(sc, [(1, (-1.4, -4.9, 0.03), (-0.5, -3.0, 0.0)), (N, (1.4, -4.8, -0.02), (1.7, -2.5, 0.0))],
              lente=70, fstop=2.0, nombre="cam_t31")


ESCENAS = {"t25": t25, "t26": t26, "t27": t27, "t28": t28, "t30": t30, "t31": t31}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("toma")
    p.add_argument("salida")
    p.add_argument("--pct", type=float, default=33.333)
    p.add_argument("--muestras", type=int, default=16)
    p.add_argument("--medio", action="store_true")
    p.add_argument("--cuadros", default="")
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    os.makedirs(a.salida, exist_ok=True)
    log = open(os.path.join(a.salida, "toma.log"), "w", encoding="utf-8")

    def anota(*t):
        print(*t, file=log, flush=True)
    _LOG[0], _LOG[1] = log, time.time()
    try:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        from maquinas import bateria_micro as bm
        sc = bpy.context.scene
        N = round(DUR[a.toma] * FPS)
        bm.preparar(sc, a.pct, a.muestras, FPS)
        col = nuevo_col(sc)
        ESCENAS[a.toma](sc, col, N)
        if a.toma != "t25":
            bm.acabado(sc)
        sc.frame_start, sc.frame_end = 1, N
        if a.cuadros:
            lista = [int(x) for x in a.cuadros.split(",")]
        else:
            lista = [N // 2] if a.medio else list(range(1, N + 1))
        anota("escena lista", a.toma, "cuadros", len(lista), "armado", round(time.time() - _LOG[1], 1), "s")
        t_ini = time.time()
        for f in lista:
            sc.frame_set(f)
            sc.render.filepath = os.path.join(os.path.abspath(a.salida), f"f_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            anota("lista", f, round(time.time() - t_ini, 1), "s")
        anota("FIN OK", round((time.time() - t_ini) / max(1, len(lista)), 2), "s por cuadro")
    except Exception:
        anota(traceback.format_exc())
        anota("FIN ERROR")
        sys.exit(1)


if __name__ == "__main__":
    main()
