"""Lugar MAQUINAS del video 05 (origen 1800, 0, 0): el cuarto de máquinas arriba del hueco, con la máquina de tracción
y el gobernador.

Qué lo hace reconocible (fotos de cuartos de máquinas Otis de los años 30): piso pintado, vigas de acero remachadas en
el techo, ventanas altas con vidrio armado, la máquina de tracción (motor verde con aletas, tambor de freno, caja de
engranes y la polea acanalada con los cables que bajan por ranuras del piso) y el gobernador: una polea vertical en un
pedestal de hierro con, encima, dos pesas en brazos que giran sobre un eje (bolas centrífugas); al girar demasiado
rápido las pesas salen hacia fuera, levantan un collar y una mordaza aprieta el cable delgado. Una lámpara de taller
colgada encima da la luz cálida.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from maquinas import choque_comun as C
from maquinas import elevador_comun as E

GOB = Vector((1.5, -0.5, 0.0))      # pie del gobernador (local)
EJE_Z = 1.55                         # cruce de los brazos de las pesas
POLEA_Z = 1.0


def _mats():
    M = {}
    M["piso"] = E.concreto("m_piso", (0.10, 0.05, 0.035), escala=6.0, manchas=0.45, rug=0.55)
    M["pared"] = E.ladrillo("m_pared", c1=(0.16, 0.13, 0.09), c2=(0.12, 0.10, 0.07), mortero=(0.2, 0.18, 0.15), hollin=0.5)
    M["pared_x"] = E.ladrillo("m_pared_x", c1=(0.16, 0.13, 0.09), c2=(0.12, 0.10, 0.07), mortero=(0.2, 0.18, 0.15),
                              hollin=0.5, eje="X")
    M["viga"] = E.acero_pintado("m_viga", (0.03, 0.035, 0.04), gastado=0.3)
    # esmalte verde gris de máquina (Otis, años 30) sobre hierro fundido: viejo, con aceite y bordes gastados
    M["verde"] = E.hierro_fundido("m_verde", pintura=(0.045, 0.062, 0.055), gastado=0.55)
    M["hierro"] = E.hierro_fundido("m_hierro", pintura=(0.03, 0.03, 0.032), gastado=0.6)
    M["hierro_pelado"] = E.hierro_fundido("m_hierro_pelado")
    M["acero"] = E.acero("m_acero", (0.6, 0.6, 0.62), rug=0.25, aceite=0.3)
    M["maquinado"] = E.acero("m_maquinado", (0.75, 0.74, 0.72), rug=0.14, aceite=0.15)   # caras torneadas que brillan
    M["aceite"] = E.mat("m_charco_aceite", (0.006, 0.005, 0.004), rug=0.04, coat=1.0, coat_rug=0.02)
    M["laton"] = E.laton("m_laton", rug=0.18)
    M["cable"] = E.cable_acero("m_cable")
    M["rojo"] = E.hierro_fundido("m_rojo", pintura=(0.13, 0.025, 0.015), gastado=0.5)   # rojo viejo, casi óxido
    M["vidrio"] = E.emisivo("m_vidrio_ventana", (0.42, 0.55, 0.7), 2.2)
    M["foco"] = E.emisivo("m_foco", E.kelvin(2500), 25.0)
    return M


def _caja(n, col, c, d, m, raiz, bisel=0.01, seg=1):
    o = E.desde_bmesh(n, E.bm_caja(c, d, bisel=bisel, seg=seg), col, [m], padre=raiz, suave=False)
    o.location = (0, 0, 0)
    return o


def _polea(radio, ancho, canales, eje="X", lados=40):
    bm = E.bm_cilindro((0, 0, 0), radio, ancho, eje=eje, lados=lados)
    bms = [bm]
    for i in range(canales):   # rebordes entre canales
        off = -ancho / 2 + ancho * (i + 0.5) / canales
        c = (off, 0, 0) if eje == "X" else ((0, off, 0) if eje == "Y" else (0, 0, off))
        bms.append(E.bm_cilindro(c, radio + 0.012, ancho / canales * 0.35, eje=eje, lados=lados))
    for i in range(6):   # rayos
        a = i * math.tau / 6
        b = E.bm_caja((0, 0, 0), (ancho * 0.5, 0.04, radio * 1.7) if eje == "X" else (0.04, ancho * 0.5, radio * 1.7))
        R = Matrix.Rotation(a, 3, eje)
        bmesh.ops.rotate(b, verts=b.verts[:], cent=(0, 0, 0), matrix=R)
        bms.append(b)
    return E.unir(*bms)


def construir(col, origen):
    M = _mats()
    ox, oy, oz = origen
    raiz = bpy.data.objects.new("m_raiz", None)
    col.objects.link(raiz)
    raiz.location = origen
    LX, LY, H = 4.0, 3.0, 3.8
    # cuarto (normales hacia dentro)
    E.cull(M["pared"])
    E.cull(M["pared_x"])
    piezas = {}
    for n, V, m in (("m_piso", [(-LX, -LY, 0), (LX, -LY, 0), (LX, LY, 0), (-LX, LY, 0)], M["piso"]),
                    ("m_pared_n", [(-LX, LY, 0), (LX, LY, 0), (LX, LY, H), (-LX, LY, H)], M["pared"]),
                    ("m_pared_s", [(LX, -LY, 0), (-LX, -LY, 0), (-LX, -LY, H), (LX, -LY, H)], M["pared"]),
                    ("m_pared_o", [(-LX, -LY, 0), (-LX, LY, 0), (-LX, LY, H), (-LX, -LY, H)], M["pared_x"]),
                    ("m_pared_e", [(LX, LY, 0), (LX, -LY, 0), (LX, -LY, H), (LX, LY, H)], M["pared_x"]),
                    ("m_techo", [(-LX, LY, H), (LX, LY, H), (LX, -LY, H), (-LX, -LY, H)], M["pared"])):
        o = E.objeto(n, V, [(0, 1, 2, 3)], col, [m], suave=False, padre=raiz)
        o.location = (0, 0, 0)
        piezas[n] = o
    # vigas remachadas en el techo
    bms = []
    for x in (-2.6, 0.0, 2.6):
        bms += [E.bm_caja((x, 0, H - 0.18), (0.012, 2 * LY, 0.3)), E.bm_caja((x, 0, H - 0.03), (0.16, 2 * LY, 0.015)),
                E.bm_caja((x, 0, H - 0.33), (0.16, 2 * LY, 0.015))]
        for y in [-LY + 0.2 * i for i in range(31)]:
            bms.append(E.bm_cilindro((x - 0.05, y, H - 0.325), 0.01, 0.012, lados=6))
            bms.append(E.bm_cilindro((x + 0.05, y, H - 0.325), 0.01, 0.012, lados=6))
    E.desde_bmesh("m_vigas", E.unir(*bms), col, [M["viga"]], padre=raiz, suave=False).location = (0, 0, 0)
    # ventanas altas (vidrio armado que brilla frío)
    for x in (-2.0, 0.6):
        _caja(f"m_ventana_{x}", col, (x, LY - 0.02, 2.75), (1.2, 0.02, 0.8), M["vidrio"], raiz, bisel=0.0)
        bms = [E.bm_caja((x, LY - 0.04, 2.75), (1.26, 0.04, 0.05)), E.bm_caja((x, LY - 0.04, 3.13), (1.26, 0.04, 0.05)),
               E.bm_caja((x, LY - 0.04, 2.37), (1.26, 0.04, 0.05))]
        for i in range(5):
            bms.append(E.bm_caja((x - 0.6 + i * 0.3, LY - 0.04, 2.75), (0.03, 0.04, 0.8)))
        bms.append(E.bm_caja((x, LY - 0.04, 2.75), (1.26, 0.04, 0.03)))
        E.desde_bmesh(f"m_ventana_marco_{x}", E.unir(*bms), col, [M["viga"]], padre=raiz, suave=False).location = (0, 0, 0)
    # máquina de tracción
    mx = Vector((-1.4, 0.4, 0))
    bms = [E.bm_caja((mx.x, mx.y, 0.12), (2.6, 0.9, 0.24), bisel=0.02, seg=2)]          # bancada
    bms.append(E.bm_cilindro((mx.x - 0.85, mx.y, 0.72), 0.42, 0.95, eje="X", lados=32))  # motor
    for i in range(10):
        bms.append(E.bm_cilindro((mx.x - 1.25 + i * 0.09, mx.y, 0.72), 0.45, 0.025, eje="X", lados=32))
    bms.append(E.bm_caja((mx.x + 0.25, mx.y, 0.62), (0.7, 0.75, 0.75), bisel=0.05, seg=3))   # caja de engranes
    piezas["m_motor"] = E.desde_bmesh("m_motor", E.unir(*bms), col, [M["verde"]], padre=raiz)
    piezas["m_motor"].location = (0, 0, 0)
    tambor = E.desde_bmesh("m_tambor", E.bm_cilindro((mx.x - 0.2, mx.y, 0.72), 0.3, 0.2, eje="X", lados=32), col,
                           [M["acero"]], padre=raiz)
    tambor.location = (0, 0, 0)
    polea_trac = E.desde_bmesh("m_polea_traccion", _polea(0.5, 0.34, 6), col, [M["hierro_pelado"]], padre=raiz)
    polea_trac.location = (mx.x + 0.85, mx.y, 0.78)
    E.desde_bmesh("m_polea_traccion_canales", E.bm_cilindro((0, 0, 0), 0.505, 0.3, eje="X", lados=64), col, [M["maquinado"]],
                  padre=polea_trac).location = (0, 0, 0)
    # tapas torneadas del motor, pernos y placa de latón
    bms = [E.bm_cilindro((mx.x - 1.33, mx.y, 0.72), 0.3, 0.03, eje="X", lados=32)]
    for i in range(12):
        a = i * math.tau / 12
        bms.append(E.bm_cilindro((mx.x - 1.35, mx.y + 0.37 * math.cos(a), 0.72 + 0.37 * math.sin(a)), 0.018, 0.03, eje="X", lados=8))
    for dx in (-1.1, -0.3, 0.5, 1.1):
        for dy in (-0.4, 0.4):
            bms.append(E.bm_cilindro((mx.x + dx, mx.y + dy, 0.25), 0.025, 0.03, lados=8))
    E.desde_bmesh("m_motor_detalles", E.unir(*bms), col, [M["maquinado"]], padre=raiz).location = (0, 0, 0)
    _caja("m_placa", col, (mx.x - 0.85, mx.y - 0.425, 0.85), (0.22, 0.004, 0.11), M["laton"], raiz, bisel=0.002)
    # cables de tracción que pasan POR ENCIMA de la polea (arco) antes de bajar
    for i in range(6):
        x = mx.x + 0.85 - 0.14 + i * 0.056
        arco_t = [(x, mx.y + 0.5 * math.cos(a), 0.78 + 0.5 * math.sin(a)) for a in [k * math.pi / 20 for k in range(21)]]
        V, F, _ = E.tubo(arco_t, 0.011, lados=8, tapas=False)
        E.objeto(f"m_cable_arco_{i}", V, F, col, [M["cable"]], padre=raiz).location = (0, 0, 0)
    # charcos de aceite bajo la máquina y el gobernador
    for (px, py, rx, ry) in ((mx.x - 0.6, mx.y - 0.65, 0.35, 0.18), (mx.x + 0.6, mx.y + 0.7, 0.22, 0.12),
                             (GOB.x + 0.25, GOB.y - 0.35, 0.18, 0.1)):
        o = E.desde_bmesh(f"m_aceite_{px:.1f}", C.bm_esfera((0, 0, 0), 1.0, esc=(rx, ry, 0.002), seg=20, anillos=6), col,
                          [M["aceite"]], padre=raiz)
        o.location = (px, py, 0.001)
    E.desde_bmesh("m_freno_brazos", E.unir(E.bm_caja((mx.x - 0.2, mx.y - 0.34, 0.85), (0.08, 0.06, 0.7), bisel=0.01),
                                          E.bm_caja((mx.x - 0.2, mx.y + 0.34, 0.85), (0.08, 0.06, 0.7), bisel=0.01),
                                          E.bm_cilindro((mx.x - 0.2, mx.y, 1.25), 0.07, 0.5, eje="Y", lados=16)),
                  col, [M["rojo"]], padre=raiz).location = (0, 0, 0)
    # 6 cables de tracción bajando por las ranuras del piso
    for i in range(6):
        x = mx.x + 0.85 - 0.14 + i * 0.056
        for y in (mx.y - 0.5, mx.y + 0.5):
            V, F, _ = E.tubo([(x, y, 0.78), (x, y, -0.5)], 0.011, lados=8)
            E.objeto(f"m_cable_{i}_{y:.1f}", V, F, col, [M["cable"]], padre=raiz).location = (0, 0, 0)
    _caja("m_ranura", col, (mx.x + 0.85, mx.y, 0.002), (0.5, 1.2, 0.004), E.mat("m_negro", (0.005, 0.005, 0.005)), raiz, bisel=0)
    # ------------------------------------------------------------------ gobernador
    g = GOB
    bms = [E.bm_caja((g.x, g.y, 0.06), (0.55, 0.45, 0.12), bisel=0.015, seg=2),
           E.bm_caja((g.x, g.y - 0.12, 0.55), (0.12, 0.08, 0.9), bisel=0.02, seg=2),
           E.bm_caja((g.x, g.y + 0.12, 0.55), (0.12, 0.08, 0.9), bisel=0.02, seg=2),
           E.bm_cilindro((g.x, g.y, POLEA_Z), 0.06, 0.34, eje="Y", lados=16),
           E.bm_caja((g.x, g.y, POLEA_Z + 0.15), (0.12, 0.3, 0.06), bisel=0.01, seg=1),
           E.bm_cilindro((g.x, g.y, POLEA_Z + 0.27), 0.05, 0.18, lados=16)]   # caja del engrane cónico
    piezas["m_gob_pedestal"] = E.desde_bmesh("m_gob_pedestal", E.unir(*bms), col, [M["hierro"]], padre=raiz)
    piezas["m_gob_pedestal"].location = (0, 0, 0)
    polea = E.desde_bmesh("m_gob_polea", _polea(0.3, 0.06, 1, eje="Y", lados=36), col, [M["hierro_pelado"]], padre=raiz)
    polea.location = (g.x, g.y, POLEA_Z)
    llanta = E.desde_bmesh("m_gob_llanta", E.bm_cilindro((0, 0, 0), 0.316, 0.072, eje="Y", lados=48), col, [M["maquinado"]],
                           padre=polea)   # canal torneado: el borde brilla y lee "metal" a 320 px
    llanta.location = (0, 0, 0)
    # eje vertical que gira, con collar y dos brazos con pesas (bolas)
    giro = bpy.data.objects.new("m_gob_giro", None)
    col.objects.link(giro)
    giro.parent = raiz
    giro.location = (g.x, g.y, POLEA_Z + 0.36)
    eje = E.desde_bmesh("m_gob_eje", E.unir(E.bm_cilindro((0, 0, 0.32), 0.018, 0.64, lados=12),
                                           E.bm_cilindro((0, 0, 0.66), 0.04, 0.05, lados=16)), col, [M["acero"]], padre=giro)
    eje.location = (0, 0, 0)
    brazos, bolas = [], []
    for s in (-1, 1):
        piv = bpy.data.objects.new(f"m_gob_pivote_{s}", None)
        col.objects.link(piv)
        piv.parent = giro
        piv.location = (s * 0.03, 0, 0.62)
        br = E.desde_bmesh(f"m_gob_brazo_{s}", E.bm_caja((0, 0, -0.17), (0.02, 0.025, 0.34), bisel=0.004), col, [M["acero"]],
                           padre=piv)
        br.location = (0, 0, 0)
        bola = E.desde_bmesh(f"m_gob_bola_{s}", C.bm_esfera((0, 0, -0.36), 0.075, seg=20, anillos=12), col, [M["laton"]],
                             padre=piv)
        bola.location = (0, 0, 0)
        piv["signo"] = s
        brazos.append(piv)
        bolas += [br, bola]
    collar = E.desde_bmesh("m_gob_collar", E.bm_cilindro((0, 0, 0), 0.045, 0.06, lados=16), col, [M["acero"]], padre=giro)
    collar.location = (0, 0, 0.28)
    # mordaza que aprieta el cable
    mordaza = E.desde_bmesh("m_gob_mordaza", E.unir(E.bm_caja((0, 0, 0), (0.06, 0.1, 0.12), bisel=0.01)), col, [M["rojo"]],
                            padre=raiz)
    mordaza.location = (g.x + 0.36, g.y, POLEA_Z + 0.05)
    # cable del gobernador: dos tramos que bajan desde la polea al agujero del piso (entero) o uno flojo (cortado)
    cab_ent = []
    for dx in (-0.3, 0.3):
        V, F, _ = E.tubo([(g.x + dx, g.y, POLEA_Z), (g.x + dx, g.y, -0.6)], 0.0065, lados=8)
        cab_ent.append(E.objeto(f"m_gob_cable_{dx}", V, F, col, [M["cable"]], padre=raiz))
        cab_ent[-1].location = (0, 0, 0)
    arco = [(g.x + 0.3 * math.cos(a), g.y, POLEA_Z + 0.3 * math.sin(a)) for a in [i * math.pi / 16 for i in range(17)]]
    V, F, _ = E.tubo(arco, 0.0065, lados=8, tapas=False)
    cab_ent.append(E.objeto("m_gob_cable_arco", V, F, col, [M["cable"]], padre=raiz))
    cab_ent[-1].location = (0, 0, 0)
    # cortado: cuelga flojo de la polea y termina deshilachado sobre el piso, cerca del agujero
    flojo = arco + [(g.x - 0.32, g.y, 0.75), (g.x - 0.36, g.y + 0.02, 0.4), (g.x - 0.33, g.y + 0.06, 0.12),
                    (g.x - 0.18, g.y + 0.14, 0.02), (g.x + 0.05, g.y + 0.2, 0.012)]
    V, F, _ = E.tubo(flojo, 0.0065, lados=8)
    cab_cort = [E.objeto("m_gob_cable_cortado", V, F, col, [M["cable"]], padre=raiz)]
    cab_cort[0].location = (0, 0, 0)
    _caja("m_gob_agujero", col, (g.x, g.y, 0.002), (0.75, 0.12, 0.004), E.mat("m_negro2", (0.004, 0.004, 0.004)), raiz, bisel=0)
    # lámpara de taller colgada encima del gobernador
    bms = [E.bm_cilindro((g.x - 0.2, g.y, 2.3), 0.2, 0.14, lados=24, radio2=0.05)]
    E.desde_bmesh("m_pantalla", E.unir(*bms), col, [M["verde"]], padre=raiz).location = (0, 0, 0)
    E.desde_bmesh("m_foco", C.bm_esfera((g.x - 0.2, g.y, 2.22), 0.045), col, [M["foco"]], padre=raiz).location = (0, 0, 0)
    V, F, _ = E.tubo([(g.x - 0.2, g.y, 2.37), (g.x - 0.2, g.y, H)], 0.006, lados=6)
    E.objeto("m_cordon", V, F, col, [M["viga"]], padre=raiz).location = (0, 0, 0)
    luces = {
        "m_lampara": E.luz(col, "m_luz_lampara", "SPOT", (ox + g.x - 0.2, oy + g.y, oz + 2.2), 260.0, E.kelvin(2500), tam=0.05,
                           mira=(ox + g.x - 0.2, oy + g.y, oz), cono=95),
        "m_ventana": E.luz(col, "m_luz_ventana", "AREA", (ox - 0.7, oy + 2.6, oz + 2.8), 260.0, (0.5, 0.65, 0.95), tam=2.5,
                           mira=(ox + 0.5, oy - 1.0, oz)),
        "m_contra": E.luz(col, "m_luz_contra", "SPOT", (ox + 3.4, oy + 2.4, oz + 3.2), 500.0, (0.55, 0.7, 1.0), tam=0.2,
                          mira=(ox + g.x, oy + g.y, oz + 1.2), cono=35),
        "m_relleno": E.luz(col, "m_luz_relleno", "AREA", (ox + 1.0, oy - 2.6, oz + 1.8), 50.0, E.kelvin(3200), tam=1.5,
                           mira=(ox + g.x, oy + g.y, oz + 1.0)),
    }
    return dict(M=M, raiz=raiz, giro=giro, brazos=brazos, bolas=bolas, collar=collar, polea=polea, polea_trac=polea_trac,
                mordaza=mordaza, cab_ent=cab_ent, cab_cort=cab_cort, piezas=piezas, luces=luces, origen=origen)


def angulo_bolas(rpm_rel):
    """0 = quieto (brazos casi colgando), 1 = disparo (pesas hacia fuera)."""
    return math.radians(12 + 48 * max(0.0, min(1.2, rpm_rel)))


def girar(G, f0, f1, vel0, vel1, abre0, abre1, mordaza=False):
    """Gira el gobernador entre f0 y f1 (vueltas por segundo de vel0 a vel1) y abre las pesas de abre0 a abre1."""
    ang = 0.0
    for f in range(f0, f1 + 1):
        u = (f - f0) / max(1, f1 - f0)
        v = vel0 + (vel1 - vel0) * u
        ang += v * math.tau / 24
        if (f - f0) % 2 == 0 or f == f1:
            G["giro"].rotation_euler = (0, 0, ang)
            E.clave(G["giro"], "rotation_euler", 2, f)
            G["polea"].rotation_euler = (0, ang * 0.6, 0)
            E.clave(G["polea"], "rotation_euler", 1, f)
            G["polea_trac"].rotation_euler = (ang * 0.2, 0, 0)
            E.clave(G["polea_trac"], "rotation_euler", 0, f)
            a = angulo_bolas(abre0 + (abre1 - abre0) * u)
            for piv in G["brazos"]:
                piv.rotation_euler = (0, -piv["signo"] * a, 0)
                E.clave(piv, "rotation_euler", 1, f)
            G["collar"].location = (0, 0, 0.28 + 0.12 * (abre0 + (abre1 - abre0) * u))
            E.clave(G["collar"], "location", 2, f)
            cierra = mordaza and u > 0.55
            G["mordaza"].location = (GOB.x + (0.31 if cierra else 0.36), GOB.y, POLEA_Z + 0.05)
            E.clave(G["mordaza"], "location", 0, f, "CONSTANT")
