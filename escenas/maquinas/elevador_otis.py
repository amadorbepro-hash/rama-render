"""Lugar OTIS del video 05 (origen 2400, 0, 0): la demostración de Elisha Otis en el Crystal Palace de Nueva York, 1854.

Qué lo hace reconocible (el grabado de la época y la patente de 1861): una torre abierta de dos postes de madera con
una tira dentada de hierro por dentro de cada poste; la plataforma subida a lo alto con cajas y barriles; un muelle
de carreta (ballesta curva) encima de la plataforma, de donde sale la cuerda hacia la polea de arriba; Otis de pie en
la plataforma con sombrero de copa; abajo, la multitud mirando. El salón: columnas de hierro fundido, arcos y techo de
vidrio, lámparas de gas.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

from maquinas import choque_comun as C
from maquinas import elevador_comun as E

POSTE_X = 1.05
PLAT_Z = 5.6


def _mats():
    M = {}
    M["madera"] = E.madera("o_madera", c1=(0.22, 0.13, 0.07), c2=(0.12, 0.065, 0.03), escala=2.0, brillo=0.1, eje="Z")
    M["madera_h"] = E.madera("o_madera_h", c1=(0.22, 0.13, 0.07), c2=(0.12, 0.065, 0.03), escala=2.0, brillo=0.1, eje="X")
    M["tablas"] = E.madera("o_tablas", c1=(0.16, 0.09, 0.05), c2=(0.08, 0.045, 0.025), escala=1.5, brillo=0.15, eje="Y")
    M["hierro"] = E.acero_pintado("o_hierro", (0.04, 0.04, 0.045), gastado=0.4)
    M["dientes"] = E.acero("o_dientes", (0.45, 0.43, 0.4), rug=0.4)
    M["columna"] = E.acero_pintado("o_columna", (0.10, 0.18, 0.17), rug=0.4, gastado=0.15)
    M["vidrio"] = E.emisivo("o_vidrio_techo", (0.22, 0.30, 0.46), 0.4)
    M["gas"] = E.emisivo("o_gas", E.kelvin(1900), 30.0)
    M["cuerda"] = E.mat("o_cuerda", (0.32, 0.25, 0.15), rug=0.9)
    M["silueta"] = E.mat("o_silueta", (0.015, 0.013, 0.012), rug=0.75)
    M["silueta2"] = E.mat("o_silueta2", (0.05, 0.02, 0.018), rug=0.8)
    M["piel"] = E.mat("o_piel", (0.45, 0.28, 0.2), rug=0.6)
    M["bandera"] = E.mat("o_bandera", (0.35, 0.03, 0.03), rug=0.9)
    return M


def _persona(col, M, raiz, pos, giro, alto=1.75, sombrero="copa", mujer=False, nombre="o_persona", material=None):
    """Figura de época estilizada (se ve a contraluz o lejos): levita o vestido largo, sombrero de copa o bonete."""
    s = alto / 1.75
    m = material or M["silueta"]
    bms = []
    if mujer:
        bms.append(C.bm_cilindro((0, 0, 0.5 * s), 0.34 * s, 1.0 * s, lados=14, radio2=0.14 * s))   # falda
        bms.append(C.bm_esfera((0, 0, 1.22 * s), 0.17 * s, esc=(1, 0.75, 1.45), seg=12, anillos=8))
    else:
        bms.append(C.bm_cilindro((-0.09 * s, 0, 0.45 * s), 0.07 * s, 0.9 * s, lados=8))
        bms.append(C.bm_cilindro((0.09 * s, 0, 0.45 * s), 0.07 * s, 0.9 * s, lados=8))
        bms.append(C.bm_cilindro((0, 0, 1.05 * s), 0.22 * s, 0.75 * s, lados=12, radio2=0.19 * s))   # levita
    bms.append(C.bm_esfera((0, 0, 1.58 * s), 0.105 * s, seg=12, anillos=8))
    for sx in (-1, 1):
        bms.append(C.bm_cilindro((sx * 0.25 * s, 0, 1.12 * s), 0.05 * s, 0.6 * s, lados=8))
    if sombrero == "copa":
        bms.append(C.bm_cilindro((0, 0, 1.78 * s), 0.09 * s, 0.22 * s, lados=14))
        bms.append(C.bm_cilindro((0, 0, 1.675 * s), 0.15 * s, 0.015 * s, lados=16))
    elif sombrero == "bonete":
        bms.append(C.bm_esfera((0, 0.02, 1.62 * s), 0.13 * s, esc=(1, 1.1, 0.9), seg=12, anillos=8))
    o = E.desde_bmesh(nombre, E.unir(*bms), col, [m], padre=raiz)
    o.location = pos
    o.rotation_euler = (0, 0, math.radians(giro))
    return o


def construir(col, origen):
    M = _mats()
    ox, oy, oz = origen
    raiz = bpy.data.objects.new("o_raiz", None)
    col.objects.link(raiz)
    raiz.location = origen
    # piso de tablas del salón
    o = E.objeto("o_piso", [(-25, -25, 0), (25, -25, 0), (25, 25, 0), (-25, 25, 0)], [(0, 1, 2, 3)], col, [M["tablas"]],
                 suave=False, padre=raiz)
    o.location = (0, 0, 0)
    # columnas de hierro fundido con capitel, arcos y techo de vidrio (bóveda)
    bms = []
    for x in (-9, -4.5, 4.5, 9):
        for y in (-12, -4, 4, 12):
            bms += [C.bm_cilindro((x, y, 4.0), 0.16, 8.0, lados=16), C.bm_cilindro((x, y, 0.2), 0.3, 0.4, lados=16),
                    C.bm_cilindro((x, y, 7.9), 0.32, 0.3, lados=16, radio2=0.18)]
    for y in (-12, -4, 4, 12):
        pts = [(9 * math.cos(a), y, 8.0 + 4.5 * math.sin(a)) for a in [i * math.pi / 20 for i in range(21)]]
        V, F, _ = E.tubo(pts, 0.09, lados=8)
        bm = bmesh.new()
        for v in V:
            bm.verts.new(v)
        bm.verts.ensure_lookup_table()
        for f in F:
            try:
                bm.faces.new([bm.verts[i] for i in f])
            except ValueError:
                pass
        bms.append(bm)
    E.desde_bmesh("o_columnas", E.unir(*bms), col, [M["columna"]], padre=raiz).location = (0, 0, 0)
    # bóveda de vidrio (paneles que brillan fríos) con nervios
    V, F = [], []
    n = 20
    for i in range(n + 1):
        a = i * math.pi / n
        V += [(9 * math.cos(a), -16, 8.0 + 4.5 * math.sin(a)), (9 * math.cos(a), 16, 8.0 + 4.5 * math.sin(a))]
    for i in range(n):
        F.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    E.objeto("o_boveda", V, F, col, [M["vidrio"]], suave=False, padre=raiz).location = (0, 0, 0)
    # torre de dos postes con tiras dentadas
    bms_m, bms_d = [], []
    for sx in (-1, 1):
        bms_m.append(E.bm_caja((sx * POSTE_X, 0, 4.6), (0.22, 0.26, 9.2), bisel=0.015, seg=1))
        for k in range(80):   # dientes de sierra en la cara interior
            z = 0.4 + k * 0.105
            bm = bmesh.new()
            x0 = sx * (POSTE_X - 0.11)
            v = [bm.verts.new((x0, -0.05, z)), bm.verts.new((x0, 0.05, z)), bm.verts.new((x0 - sx * 0.05, 0.05, z + 0.095)),
                 bm.verts.new((x0 - sx * 0.05, -0.05, z + 0.095)), bm.verts.new((x0, -0.05, z + 0.105)),
                 bm.verts.new((x0, 0.05, z + 0.105))]
            for f in ((0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)):
                bm.faces.new([v[i] for i in f])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bms_d.append(bm)
        bms_d.append(E.bm_caja((sx * (POSTE_X - 0.115), 0, 4.6), (0.01, 0.14, 8.6)))
    bms_m.append(E.bm_caja((0, 0, 9.3), (2.7, 0.3, 0.25), bisel=0.02, seg=1))       # travesaño
    for sx in (-1, 1):   # tornapuntas
        bms_m.append(E.bm_caja((sx * (POSTE_X + 0.6), 0, 1.2), (0.12, 0.14, 2.8), bisel=0.01, seg=1,
                               rot=(math.radians(sx * 20), "Y")))
    E.desde_bmesh("o_torre", E.unir(*bms_m), col, [M["madera"]], padre=raiz, suave=False).location = (0, 0, 0)
    E.desde_bmesh("o_dientes", E.unir(*bms_d), col, [M["dientes"]], padre=raiz, suave=False).location = (0, 0, 0)
    polea = E.desde_bmesh("o_polea", C.bm_cilindro((0, 0, 0), 0.22, 0.08, eje="Y", lados=24), col, [M["hierro"]], padre=raiz)
    polea.location = (0, -0.2, 9.0)
    # plataforma (se mueve): tablas, cajas, barril, ballesta y trinquetes
    plat = bpy.data.objects.new("o_plataforma", None)
    col.objects.link(plat)
    plat.parent = raiz
    plat.location = (0, 0, PLAT_Z)
    bms = [E.bm_caja((0, 0, 0), (1.8, 1.5, 0.12), bisel=0.01, seg=1)]
    for xx in (-0.7, 0.0, 0.7):
        bms.append(E.bm_caja((xx, 0, -0.1), (0.1, 1.5, 0.1), bisel=0.008, seg=1))
    for sx in (-1, 1):   # largueros guía que abrazan los postes
        bms.append(E.bm_caja((sx * 0.86, 0, 0.55), (0.08, 0.12, 1.1), bisel=0.008, seg=1))
    bms.append(E.bm_caja((0, 0, 1.12), (1.8, 0.12, 0.1), bisel=0.008, seg=1))
    E.desde_bmesh("o_plat_madera", E.unir(*bms), col, [M["madera_h"]], padre=plat, suave=False).location = (0, 0, 0)
    bms = [E.bm_caja((-0.45, 0.35, 0.3), (0.5, 0.45, 0.48), bisel=0.02, seg=1),
           E.bm_caja((-0.5, 0.33, 0.68), (0.36, 0.34, 0.3), bisel=0.02, seg=1),
           C.bm_cilindro((0.55, 0.4, 0.36), 0.2, 0.6, lados=16)]
    E.desde_bmesh("o_carga", E.unir(*bms), col, [M["madera"]], padre=plat).location = (0, 0, 0)
    # ballesta (muelle de carreta) en arco, sobre el travesaño de la plataforma
    pts = [(0.75 * math.cos(a), 0, 1.2 + 0.25 * math.sin(a)) for a in [i * math.pi / 16 for i in range(17)]]
    hojas = []
    for k in range(3):
        V, F = C.cinta_plana([(p[0] * (1 - 0.12 * k), 0, p[2] - 0.025 * k) for p in pts], 0.07, grosor=0.012,
                             normal_ref=(0, 1, 0))
        hojas.append(E.objeto(f"o_ballesta_{k}", V, F, col, [M["hierro"]], padre=plat))
        hojas[-1].location = (0, 0, 0)
    # trinquetes (los "dientes" de Otis): uñas que salen hacia las tiras dentadas
    unas = []
    for sx in (-1, 1):
        piv = bpy.data.objects.new(f"o_pivote_{sx}", None)
        col.objects.link(piv)
        piv.parent = plat
        piv.location = (sx * 0.7, 0, 1.22)
        u = E.desde_bmesh(f"o_una_{sx}", E.bm_caja((sx * 0.12, 0, 0), (0.26, 0.06, 0.05), bisel=0.008, seg=1), col,
                          [M["dientes"]], padre=piv)
        u.location = (0, 0, 0)
        piv["signo"] = sx
        unas.append(piv)
    # cuerda: de la ballesta a la polea (entera) y su trozo de arriba (cortada)
    V, F, _ = E.tubo([(0, 0, PLAT_Z + 1.45), (0, -0.2, 8.78)], 0.018, lados=8)
    cuerda = E.objeto("o_cuerda", V, F, col, [M["cuerda"]], padre=raiz)
    cuerda.location = (0, 0, 0)
    V, F, _ = E.tubo([(0, 0, 0), (0, -0.05, 1.3)], 0.018, lados=8)
    cuerda_arriba = E.objeto("o_cuerda_arriba", V, F, col, [M["cuerda"]], padre=raiz)
    cuerda_arriba.location = (0, -0.18, 7.5)
    V, F, _ = E.tubo([(0, 0, 0), (0, 0.0, 0.25)], 0.018, lados=8)
    cuerda_abajo = E.objeto("o_cuerda_abajo", V, F, col, [M["cuerda"]], padre=plat)
    cuerda_abajo.location = (0, 0, 1.45)
    # Otis en la plataforma
    otis = _persona(col, M, plat, (0.15, -0.2, 0.06), 0, alto=1.8, sombrero="copa", nombre="o_otis",
                    material=E.mat("o_otis_traje", (0.03, 0.03, 0.035), rug=0.6))
    # multitud
    rnd = random.Random(11)
    gente = []
    for i in range(46):
        x = rnd.uniform(-6.0, 6.0)
        y = rnd.uniform(-9.5, -3.0)
        if abs(x) < 1.6 and y > -4.2:
            continue
        mujer = rnd.random() < 0.35
        som = "bonete" if mujer else ("copa" if rnd.random() < 0.7 else "ninguno")
        gente.append(_persona(col, M, raiz, (x, y, 0), rnd.uniform(-25, 25) + math.degrees(math.atan2(x, -y)) * 0.0 + 180,
                              alto=rnd.uniform(1.6, 1.85), sombrero=som, mujer=mujer, nombre=f"o_gente_{i}",
                              material=M["silueta2"] if rnd.random() < 0.3 else M["silueta"]))
    # lámparas de gas en postes
    bms_p, bms_l = [], []
    for (x, y) in ((-3.5, -2.5), (3.5, -2.5), (-6.5, -8.0), (6.5, -8.0)):
        bms_p += [C.bm_cilindro((x, y, 1.4), 0.05, 2.8, lados=8), C.bm_cilindro((x, y, 2.85), 0.12, 0.08, lados=10)]
        bms_l.append(C.bm_esfera((x, y, 3.05), 0.13, seg=12, anillos=8))
    E.desde_bmesh("o_postes_gas", E.unir(*bms_p), col, [M["hierro"]], padre=raiz).location = (0, 0, 0)
    E.desde_bmesh("o_globos_gas", E.unir(*bms_l), col, [M["gas"]], padre=raiz).location = (0, 0, 0)
    # banderines
    bms = []
    for i in range(14):
        x = -6.5 + i
        bm = bmesh.new()
        v = [bm.verts.new((x, -2.5 - 0.0, 6.2 - 0.25 * math.sin(i * 0.45))), bm.verts.new((x + 0.5, -2.5, 6.2 - 0.25 * math.sin(i * 0.45 + 0.2))),
             bm.verts.new((x + 0.25, -2.5, 5.85 - 0.25 * math.sin(i * 0.45 + 0.1)))]
        bm.faces.new(v)
        bms.append(bm)
    E.desde_bmesh("o_banderines", E.unir(*bms), col, [M["bandera"]], padre=raiz, suave=False).location = (0, 0, 0)
    luces = {
        "o_gas": [E.luz(col, f"o_luz_gas_{i}", "POINT", (ox + x, oy + y, oz + 3.05), 650.0, E.kelvin(1900), tam=0.15)
                  for i, (x, y) in enumerate(((-3.5, -2.5), (3.5, -2.5), (-6.5, -8.0), (6.5, -8.0), (-2.2, -5.6), (2.6, -5.6)))],
        "o_cenital": E.luz(col, "o_cenital", "SPOT", (ox - 1.5, oy - 3.5, oz + 14), 5200.0, (0.55, 0.7, 1.0), tam=0.6,
                           mira=(ox, oy, oz + PLAT_Z), cono=30),
        "o_plat": E.luz(col, "o_luz_plat", "AREA", (ox + 2.5, oy - 3.0, oz + PLAT_Z + 1.5), 1300.0, E.kelvin(2600), tam=1.2,
                        mira=(ox, oy, oz + PLAT_Z + 0.8)),
        "o_contra": E.luz(col, "o_contra", "AREA", (ox - 1.0, oy + 5.0, oz + 6.0), 900.0, (0.5, 0.65, 1.0), tam=3.0,
                          mira=(ox, oy - 5.0, oz + 2.0)),
    }
    return dict(M=M, raiz=raiz, plat=plat, unas=unas, cuerda=cuerda, cuerda_arriba=cuerda_arriba, cuerda_abajo=cuerda_abajo,
                otis=otis, gente=gente, luces=luces, origen=origen)
