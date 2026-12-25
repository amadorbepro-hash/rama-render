"""Lugares HUECO y FOSA del video 05: el hueco del elevador de 1945 con la cabina, los 6 cables, el cable del
gobernador, los rieles y el número de piso pintado en la pared; y el fondo del hueco con los cables enrollados.

HUECO (origen 0,0,0): la cabina se queda quieta y el hueco (paredes, rieles, puertas de piso, números) se mueve hacia
arriba con la velocidad de la toma ("vel": [v0, v1] en m/s): así la caída de 300 m cabe en una escena chica.
FOSA (origen 60,0,0): el fondo; la cabina baja de verdad hasta los cables enrollados.

Qué lo hace reconocible (fotos de huecos de tracción de los años 30-40 y de cabinas Otis de la época):
- hueco angosto de ladrillo con hollín, viga de concreto en cada piso, el dorso de cada puerta de piso con su riel
  colgante y una rendija de luz cálida, rieles guía en T de acero aceitado con ménsulas atornilladas;
- la cabina cuelga de un bastidor de acero (travesaño arriba, largueros a los lados, tablón de seguridad abajo) con
  las zapatas guía abrazando los rieles y las cuñas del freno de seguridad junto a los rieles;
- 6 cables de acero trenzado salen de los amarres con resorte del travesaño; un cable más delgado va al gobernador;
- en el techo de la cabina, una bombilla en su jaula y una caja de conexiones.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

from maquinas import elevador_comun as E

PISO = 3.8                 # m entre pisos
K_MIN, K_MAX = -20, 24     # pisos que existen alrededor de la cabina (en el hueco móvil)
ANCHO_X, FONDO_Y0, FONDO_Y1 = 1.15, -1.05, 1.45   # interior del hueco
CAB = dict(x=0.82, y0=-0.85, y1=0.75, z0=0.0, z1=2.35)
AMARRES = [(-0.105, -0.045), (0.0, -0.045), (0.105, -0.045), (-0.105, 0.045), (0.0, 0.045), (0.105, 0.045)]
GOB_XY = (0.66, 0.30)
R_CABLE = 0.011
FPS = 24


# =============================================================================================== materiales
def _materiales():
    M = {}
    M["ladrillo"] = E.cull(E.ladrillo("h_ladrillo"))
    M["ladrillo_x"] = E.cull(E.ladrillo("h_ladrillo_x", eje="X"))
    M["concreto"] = E.cull(E.concreto("h_concreto", (0.13, 0.13, 0.135)))
    M["riel"] = E.acero("h_riel", (0.50, 0.50, 0.52), rug=0.28, aceite=0.6)
    M["mensula"] = E.acero_pintado("h_mensula", (0.03, 0.03, 0.032), gastado=0.4)
    M["puerta"] = E.acero_pintado("h_puerta_dorso", (0.07, 0.085, 0.075), gastado=0.35, rug=0.6)
    M["rendija"] = E.emisivo("h_rendija", E.kelvin(2600), 9.0)
    M["numero"] = E.mat("h_numero", (0.75, 0.73, 0.68), rug=0.8)
    M["carro"] = E.acero_pintado("h_carro", (0.022, 0.04, 0.034), rug=0.38, gastado=0.18, coat=0.5)
    M["bastidor"] = E.acero_pintado("h_bastidor", (0.025, 0.025, 0.028), rug=0.5, gastado=0.35)
    M["zapata"] = E.acero("h_zapata", (0.35, 0.33, 0.30), rug=0.4)
    M["freno"] = E.mat("h_freno", (0.55, 0.28, 0.12), metal=1.0, rug=0.35)     # caras de cobre de las cuñas
    M["cable"] = E.cable_acero("h_cable")
    M["resorte"] = E.acero_pintado("h_resorte", (0.20, 0.04, 0.03), gastado=0.3)
    M["bombilla"] = E.emisivo("h_bombilla", E.kelvin(2400), 30.0)
    M["jaula"] = E.acero("h_jaula", (0.2, 0.2, 0.2), rug=0.5)
    M["caja"] = E.acero_pintado("h_caja", (0.05, 0.05, 0.05))
    M["laton"] = E.laton("h_laton")
    M["motor"] = E.acero("h_motor", (0.18, 0.18, 0.18), rug=0.55, aceite=0.7)
    M["fuego"] = E.emisivo("h_fuego", (1.0, 0.38, 0.06), 14.0)
    M["aire"] = _mat_aire()
    return M


def _mat_aire():
    """Aire atrapado bajo la cabina: niebla que brilla, de azul a naranja según la propiedad 'presion' (0..1)."""
    m = bpy.data.materials.new("h_aire")
    nt = m.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type, a.attribute_name = "OBJECT", "presion"
    col = nt.nodes.new("ShaderNodeMix")
    col.data_type = "RGBA"
    col.inputs["A"].default_value = (0.03, 0.32, 1.0, 1)
    col.inputs["B"].default_value = (1.0, 0.3, 0.02, 1)
    nt.links.new(a.outputs["Fac"], col.inputs["Factor"])
    e = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(col.outputs["Result"], e.inputs["Color"])
    fuerza = nt.nodes.new("ShaderNodeMath")
    fuerza.operation = "MULTIPLY_ADD"
    fuerza.inputs[1].default_value = 1.4
    fuerza.inputs[2].default_value = 0.25
    nt.links.new(a.outputs["Fac"], fuerza.inputs[0])
    # más denso arriba (contra la cabina): gradiente en Z local
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.5
    nt.links.new(sep.outputs["Z"], pw.inputs[0])
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], ruido.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(pw.outputs[0], mul.inputs[0])
    nt.links.new(ruido.outputs["Fac"], mul.inputs[1])
    mul2 = nt.nodes.new("ShaderNodeMath")
    mul2.operation = "MULTIPLY"
    nt.links.new(mul.outputs[0], mul2.inputs[0])
    nt.links.new(fuerza.outputs[0], mul2.inputs[1])
    nt.links.new(mul2.outputs[0], e.inputs["Strength"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(e.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], sal.inputs["Surface"])
    for at, v in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        try:
            setattr(m, at, v)
        except (TypeError, AttributeError):
            pass
    return m


# =============================================================================================== piezas
def _riel_t(x, signo, z0, z1, y=-0.05):
    """Riel guía en T: patín contra la pared y alma hacia la cabina."""
    patin = E.bm_caja((x, y, (z0 + z1) / 2), (0.014, 0.13, z1 - z0), bisel=0.003, seg=1)
    alma_x = x - signo * 0.06
    alma = E.bm_caja((alma_x, y, (z0 + z1) / 2), (0.105, 0.017, z1 - z0), bisel=0.003, seg=1)
    return E.unir(patin, alma)


def _hueco_movil(col, M, origen):
    """Paredes, vigas de piso, puertas de piso (dorso) con rendija de luz, rieles y ménsulas: todo hijo de 'mov'.
    Separado por lado (frente, izq, der, fondo) para quitar el lado de la cámara en cada toma (corte estilo Jared Owen)."""
    mov = bpy.data.objects.new("h_mov", None)
    col.objects.link(mov)
    mov.location = origen
    z0, z1 = K_MIN * PISO - 2, K_MAX * PISO + 4
    alto = z1 - z0
    zc = (z0 + z1) / 2
    lados = {"frente": [], "izq": [], "der": [], "fondo": []}
    pared = lambda n, V, F, lado: lados[lado].append(E.objeto(n, V, F, col, [M["ladrillo_x" if lado in ("izq", "der") else "ladrillo"]],
                                                              suave=False, padre=mov))
    pared("h_pared_izq", [(-ANCHO_X, FONDO_Y0, z0), (-ANCHO_X, FONDO_Y1, z0), (-ANCHO_X, FONDO_Y1, z1), (-ANCHO_X, FONDO_Y0, z1)],
          [(0, 1, 2, 3)], "izq")
    pared("h_pared_der", [(ANCHO_X, FONDO_Y1, z0), (ANCHO_X, FONDO_Y0, z0), (ANCHO_X, FONDO_Y0, z1), (ANCHO_X, FONDO_Y1, z1)],
          [(0, 1, 2, 3)], "der")
    pared("h_pared_fondo", [(ANCHO_X, FONDO_Y1, z0), (-ANCHO_X, FONDO_Y1, z0), (-ANCHO_X, FONDO_Y1, z1), (ANCHO_X, FONDO_Y1, z1)],
          [(0, 1, 2, 3)], "fondo")
    V, F = [], []
    for k in range(K_MIN, K_MAX + 1):
        zb = k * PISO
        for (xa, xb, za, zb2) in ((-ANCHO_X, -0.56, zb, zb + PISO), (0.56, ANCHO_X, zb, zb + PISO),
                                  (-0.56, 0.56, zb + 2.25, zb + PISO)):
            n = len(V)
            V += [(xa, FONDO_Y0, za), (xb, FONDO_Y0, za), (xb, FONDO_Y0, zb2), (xa, FONDO_Y0, zb2)]
            F.append((n, n + 1, n + 2, n + 3))
    pared("h_pared_frente", V, F, "frente")

    B = {(l, t): [] for l in lados for t in ("conc", "puerta", "rend", "riel", "mens")}
    for k in range(K_MIN, K_MAX + 1):
        zb = k * PISO
        B["izq", "conc"].append(E.bm_caja((-ANCHO_X + 0.03, 0.2, zb - 0.15), (0.06, FONDO_Y1 - FONDO_Y0, 0.42), bisel=0.01, seg=1))
        B["der", "conc"].append(E.bm_caja((ANCHO_X - 0.03, 0.2, zb - 0.15), (0.06, FONDO_Y1 - FONDO_Y0, 0.42), bisel=0.01, seg=1))
        B["fondo", "conc"].append(E.bm_caja((0, FONDO_Y1 - 0.03, zb - 0.15), (2 * ANCHO_X, 0.06, 0.42), bisel=0.01, seg=1))
        B["frente", "conc"].append(E.bm_caja((0, FONDO_Y0 + 0.05, zb - 0.04), (1.2, 0.1, 0.08), bisel=0.01, seg=1))
        for sx in (-1, 1):
            B["frente", "puerta"].append(E.bm_caja((sx * 0.275, FONDO_Y0 - 0.01, zb + 1.08), (0.53, 0.03, 2.14), bisel=0.008, seg=1))
            for zz in (zb + 0.5, zb + 1.6):
                B["frente", "puerta"].append(E.bm_caja((sx * 0.275, FONDO_Y0 + 0.012, zz), (0.5, 0.02, 0.05), bisel=0.004, seg=1))
        B["frente", "mens"].append(E.bm_caja((0, FONDO_Y0 + 0.04, zb + 2.3), (1.5, 0.05, 0.1), bisel=0.008, seg=1))
        for sx in (-0.55, 0.55):
            B["frente", "mens"].append(E.bm_cilindro((sx * 0.5, FONDO_Y0 + 0.08, zb + 2.22), 0.035, 0.03, eje="Y", lados=12))
        B["frente", "rend"].append(E.bm_caja((0, FONDO_Y0 - 0.01, zb + 1.08), (0.02, 0.031, 2.12)))
        B["frente", "rend"].append(E.bm_caja((0, FONDO_Y0 - 0.01, zb + 0.004), (1.06, 0.031, 0.012)))
        for sx, l in ((-1, "izq"), (1, "der")):
            B[l, "mens"].append(E.bm_caja((sx * (ANCHO_X - 0.03), -0.05, zb + 1.9), (0.06, 0.22, 0.09), bisel=0.005, seg=1))
            for dy in (-0.07, 0.07):
                B[l, "mens"].append(E.bm_cilindro((sx * (ANCHO_X - 0.075), -0.05 + dy, zb + 1.9), 0.012, 0.02, eje="X", lados=8))
            B["fondo", "mens"].append(E.bm_caja((sx * 0.42, FONDO_Y1 - 0.08, zb + 1.9), (0.1, 0.14, 0.07), bisel=0.005, seg=1))
    for sx, l in ((-1, "izq"), (1, "der")):
        B[l, "riel"].append(_riel_t(sx * (ANCHO_X - 0.065), sx, z0, z1))
        B["fondo", "riel"].append(E.bm_caja((sx * 0.42, FONDO_Y1 - 0.17, zc), (0.012, 0.1, alto), bisel=0.002, seg=1))
    mats = {"conc": M["concreto"], "puerta": M["puerta"], "rend": M["rendija"], "riel": M["riel"], "mens": M["mensula"]}
    for (l, t), bms in B.items():
        if bms:
            lados[l].append(E.desde_bmesh(f"h_{t}_{l}", E.unir(*bms), col, [mats[t]], padre=mov, suave=False))
    piezas = [o for v in lados.values() for o in v]
    for o in piezas:
        o.location = (0, 0, 0)
    return mov, piezas, lados


def construir_cabina(col, M, origen, prefijo="h"):
    """Cabina por fuera con su bastidor. Devuelve (raíz, dict de partes)."""
    raiz = bpy.data.objects.new(prefijo + "_cabina", None)
    col.objects.link(raiz)
    raiz.location = origen
    P = {}
    x, y0, y1, z0, z1 = CAB["x"], CAB["y0"], CAB["y1"], CAB["z0"], CAB["z1"]
    # cuerpo con costillas verticales
    bms = [E.bm_caja((0, (y0 + y1) / 2, (z0 + z1) / 2 + 0.05), (2 * x, y1 - y0, z1 - z0 - 0.1), bisel=0.02, seg=2)]
    for i in range(5):
        xx = -x + 0.12 + i * (2 * x - 0.24) / 4
        for yy in (y0 - 0.012, y1 + 0.012):
            bms.append(E.bm_caja((xx, yy, (z0 + z1) / 2), (0.05, 0.03, z1 - z0 - 0.12), bisel=0.006, seg=1))
    for j in range(4):
        yy = y0 + 0.15 + j * (y1 - y0 - 0.3) / 3
        for xx in (-x - 0.012, x + 0.012):
            bms.append(E.bm_caja((xx, yy, (z0 + z1) / 2), (0.03, 0.05, z1 - z0 - 0.12), bisel=0.006, seg=1))
    # techo con borde y piso con vigas
    bms.append(E.bm_caja((0, (y0 + y1) / 2, z1 + 0.02), (2 * x + 0.04, y1 - y0 + 0.04, 0.05), bisel=0.012, seg=1))
    bms.append(E.bm_caja((0, (y0 + y1) / 2, z0 + 0.03), (2 * x + 0.04, y1 - y0 + 0.04, 0.07), bisel=0.01, seg=1))
    for xx in (-0.5, 0, 0.5):
        bms.append(E.bm_caja((xx, (y0 + y1) / 2, z0 - 0.04), (0.08, y1 - y0, 0.09), bisel=0.008, seg=1))
    # puerta de la cabina (frente) con su marco
    bms.append(E.bm_caja((0, y0 - 0.03, 1.1), (1.0, 0.02, 2.1), bisel=0.006, seg=1))
    P["cuerpo"] = E.desde_bmesh(prefijo + "_cuerpo", E.unir(*bms), col, [M["carro"]], padre=raiz, suave=False)
    # remaches en las costillas
    bms = []
    for i in range(5):
        xx = -x + 0.12 + i * (2 * x - 0.24) / 4
        for zz in [0.2 + 0.25 * n for n in range(9)]:
            bms.append(E.bm_cilindro((xx, y0 - 0.03, zz), 0.008, 0.008, eje="Y", lados=6))
    P["remaches"] = E.desde_bmesh(prefijo + "_remaches", E.unir(*bms), col, [M["bastidor"]], padre=raiz, suave=False)
    # bastidor: largueros, travesaño, tablón de seguridad
    bms = []
    for sx in (-1, 1):
        bms.append(E.bm_caja((sx * 0.875, -0.05, 1.25), (0.05, 0.13, 3.0), bisel=0.006, seg=1))
    for dy in (-0.07, 0.07):
        bms.append(E.bm_caja((0, -0.05 + dy, 2.65), (1.82, 0.05, 0.2), bisel=0.008, seg=1))
        bms.append(E.bm_caja((0, -0.05 + dy, -0.15), (1.82, 0.05, 0.18), bisel=0.008, seg=1))
    # placa de amarre
    bms.append(E.bm_caja((0, -0.05, 2.77), (0.36, 0.22, 0.03), bisel=0.005, seg=1))
    P["bastidor"] = E.desde_bmesh(prefijo + "_bastidor", E.unir(*bms), col, [M["bastidor"]], padre=raiz, suave=False)
    # zapatas guía (arriba y abajo de cada larguero, abrazando el alma del riel)
    bms = []
    for sx in (-1, 1):
        for zz in (2.62, -0.12):
            for dy in (-0.035, 0.035):
                bms.append(E.bm_caja((sx * 0.955, -0.05 + dy, zz), (0.08, 0.03, 0.16), bisel=0.005, seg=1))
    P["zapatas"] = E.desde_bmesh(prefijo + "_zapatas", E.unir(*bms), col, [M["zapata"]], padre=raiz, suave=False)
    # cuñas del freno de seguridad (los "dientes" de Otis): caja y cara de cobre junto al riel
    bms, bmc = [], []
    for sx in (-1, 1):
        bms.append(E.bm_caja((sx * 0.92, -0.05, -0.32), (0.13, 0.2, 0.16), bisel=0.01, seg=1))
        for dy in (-0.03, 0.03):
            bmc.append(E.bm_caja((sx * 0.975, -0.05 + dy * 1.6, -0.32), (0.04, 0.02, 0.13), bisel=0.003, seg=1))
    P["freno_caja"] = E.desde_bmesh(prefijo + "_freno_caja", E.unir(*bms), col, [M["bastidor"]], padre=raiz, suave=False)
    P["freno_cunas"] = E.desde_bmesh(prefijo + "_freno_cunas", E.unir(*bmc), col, [M["freno"]], padre=raiz, suave=False)
    # varillación del freno: barra a lo largo del tablón y brazo hacia el cable del gobernador
    bms = [E.bm_cilindro((0, 0.08, -0.25), 0.012, 1.75, eje="X", lados=10),
           E.bm_cilindro((GOB_XY[0], GOB_XY[1], 1.25), 0.01, 2.9, eje="Z", lados=8),
           E.bm_caja((GOB_XY[0], GOB_XY[1] - 0.1, 2.72), (0.06, 0.25, 0.04), bisel=0.005, seg=1)]
    P["varilla"] = E.desde_bmesh(prefijo + "_varilla", E.unir(*bms), col, [M["zapata"]], padre=raiz, suave=False)
    # amarres con resorte y casquillos de los 6 cables
    bms_r, bms_c = [], []
    for ax, ay in AMARRES:
        bms_c.append(E.bm_cilindro((ax, ay - 0.05, 2.9), 0.008, 0.3, lados=8))
        V, F, _ = E.tubo([(ax + 0.022 * math.cos(t), ay - 0.05 + 0.022 * math.sin(t), 2.8 + 0.18 * t / (math.tau * 6))
                          for t in [i * 0.35 for i in range(int(math.tau * 6 / 0.35))]], 0.005, lados=6)
        bm = bmesh.new()
        for v in V:
            bm.verts.new(v)
        bm.verts.ensure_lookup_table()
        for f in F:
            try:
                bm.faces.new([bm.verts[i] for i in f])
            except ValueError:
                pass
        bms_r.append(bm)
        bms_c.append(E.bm_cilindro((ax, ay - 0.05, 3.12), 0.016, 0.16, radio2=0.012, lados=12))
    P["resortes"] = E.desde_bmesh(prefijo + "_resortes", E.unir(*bms_r), col, [M["resorte"]], padre=raiz)
    P["casquillos"] = E.desde_bmesh(prefijo + "_casquillos", E.unir(*bms_c), col, [M["zapata"]], padre=raiz)
    # techo: bombilla en su jaula y caja de conexiones
    P["bombilla"] = E.desde_bmesh(prefijo + "_bombilla", _esfera((-0.45, 0.35, 2.52), 0.045), col, [M["bombilla"]], padre=raiz)
    bms = [E.bm_cilindro((-0.45, 0.35, 2.43), 0.03, 0.05, lados=12)]
    for i in range(6):
        a = i * math.tau / 6
        bms.append(E.bm_cilindro((-0.45 + 0.06 * math.cos(a), 0.35 + 0.06 * math.sin(a), 2.53), 0.004, 0.18, lados=5))
    P["jaula"] = E.desde_bmesh(prefijo + "_jaula", E.unir(*bms), col, [M["jaula"]], padre=raiz)
    P["caja"] = E.desde_bmesh(prefijo + "_caja", E.bm_caja((0.35, -0.5, 2.45), (0.3, 0.2, 0.16), bisel=0.01, seg=1),
                              col, [M["caja"]], padre=raiz)
    for o in P.values():
        o.location = (0, 0, 0)
    return raiz, P


def _esfera(c, r):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r)
    bmesh.ops.translate(bm, verts=bm.verts[:], vec=c)
    return bm



def _curva(nombre, col, puntos, radio, material, padre=None):
    cu = bpy.data.curves.new(nombre, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radio
    cu.bevel_resolution = 2
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(puntos) - 1)
    for p, c in zip(sp.points, puntos):
        p.co = (*c, 1.0)
    cu.materials.append(material)
    o = bpy.data.objects.new(nombre, cu)
    col.objects.link(o)
    if padre is not None:
        o.parent = padre
    return o


def _cables(col, M, cab):
    """Cables enteros (rectos hasta arriba) y cables cortados (curvas que se sacuden, con la punta deshilachada)."""
    enteros, cortados = [], []
    for i, (ax, ay) in enumerate(AMARRES):
        p0 = (ax, ay - 0.05, 3.2)
        o = _curva(f"h_cable_entero_{i}", col, [p0, (ax, ay - 0.05, 90.0)], R_CABLE, M["cable"], padre=cab)
        enteros.append(o)
        largo = 2.6 + 0.7 * ((i * 37) % 5)
        pts = [(ax, ay - 0.05, 3.2 + largo * j / 15) for j in range(16)]
        c = _curva(f"h_cable_cortado_{i}", col, pts, R_CABLE, M["cable"], padre=cab)
        c["largo"] = largo
        # punta deshilachada: alambres sueltos (hijos del último punto vía 'gancho' simple: se mueven con la curva)
        cortados.append(c)
    gob_ent = _curva("h_gob_entero", col, [(GOB_XY[0], GOB_XY[1], 2.74), (GOB_XY[0], GOB_XY[1], 90.0)], 0.0055,
                     M["cable"], padre=cab)
    pts = [(GOB_XY[0], GOB_XY[1], 2.74 + 1.9 * j / 11) for j in range(12)]
    gob_cort = _curva("h_gob_cortado", col, pts, 0.0055, M["cable"], padre=cab)
    gob_cort["largo"] = 1.9
    return enteros, cortados, gob_ent, gob_cort


def _motor_avion(col, M, origen):
    """Motor radial (Wright R-2600, 14 cilindros en dos coronas) ardiendo."""
    raiz = bpy.data.objects.new("h_motor_raiz", None)
    col.objects.link(raiz)
    raiz.location = origen
    bms = [E.bm_cilindro((0, 0, 0), 0.3, 0.55, eje="Y", lados=24),
           E.bm_cilindro((0, -0.38, 0), 0.16, 0.25, eje="Y", lados=16, radio2=0.1)]
    for fila, dy in ((0, -0.12), (1, 0.12)):
        for i in range(7):
            a = (i + 0.5 * fila) * math.tau / 7
            d = Vector((math.cos(a), 0, math.sin(a)))
            c = d * 0.46 + Vector((0, dy, 0))
            cil = E.bm_cilindro((0, 0, 0), 0.09, 0.34, lados=12)
            for v in cil.verts:   # orientar el cilindro sobre su radio
                v.co = (Vector((0, 0, 1)).rotation_difference(d)) @ v.co
            bmesh.ops.translate(cil, verts=cil.verts[:], vec=c)
            bms.append(cil)
            for j in range(5):   # aletas
                al = E.bm_cilindro((0, 0, 0), 0.115, 0.012, lados=12)
                for v in al.verts:
                    v.co = (Vector((0, 0, 1)).rotation_difference(d)) @ v.co
                bmesh.ops.translate(al, verts=al.verts[:], vec=d * (0.34 + 0.05 * j) + Vector((0, dy, 0)))
                bms.append(al)
    o = E.desde_bmesh("h_motor", E.unir(*bms), col, [M["motor"]], padre=raiz)
    o.location = (0, 0, 0)
    # llamas: lenguas emisivas detrás (arriba, porque cae)
    llamas = []
    rnd = random.Random(5)
    for i in range(9):
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(0.1, 0.45)
        cono = E.bm_cilindro((r * math.cos(a), r * math.sin(a), 0.5 + rnd.uniform(0, 0.3)), 0.12, 0.9 + rnd.uniform(0, 0.6),
                             lados=8, radio2=0.0)
        llamas.append(cono)
    ll = E.desde_bmesh("h_llamas", E.unir(*llamas), col, [M["fuego"]], padre=raiz)
    ll.location = (0, 0, 0)
    luz = E.luz(col, "h_luz_motor", "POINT", (0, 0, 0.4), 0.0, color=(1.0, 0.45, 0.12), tam=0.3)
    luz.parent = raiz
    luz.location = (0, 0, 0.4)
    return raiz, [o, ll], luz


# =============================================================================================== construcción
def construir(col, origen=(0.0, 0.0, 0.0)):
    M = _materiales()
    ox, oy, oz = origen
    mov, paredes, lados = _hueco_movil(col, M, origen)
    cab, P = construir_cabina(col, M, origen)
    enteros, cortados, gob_ent, gob_cort = _cables(col, M, cab)
    motor, motor_partes, luz_motor = _motor_avion(col, M, (ox, oy - 0.1, oz + 40))
    # aire bajo la cabina
    bm = E.bm_caja((0, -0.05, -3.6), (2 * ANCHO_X - 0.05, FONDO_Y1 - FONDO_Y0 - 0.05, 6.4))
    aire = E.desde_bmesh("h_aire", bm, col, [M["aire"]], padre=cab, suave=False)
    aire.location = (0, 0, 0)
    aire["presion"] = 0.0
    luces = {
        "h_bombilla": E.luz(col, "h_luz_bombilla", "POINT", (ox - 0.45, oy + 0.35, oz + 2.62), 40.0, E.kelvin(2400), tam=0.04),
        "h_llave": E.luz(col, "h_llave", "AREA", (ox - 0.95, oy - 0.9, oz + 3.2), 90.0, E.kelvin(2800), tam=0.35,
                         mira=(ox, oy, oz + 1.6)),
        "h_cenital": E.luz(col, "h_cenital", "SPOT", (ox + 0.4, oy + 0.6, oz + 14), 2200.0, (0.45, 0.62, 1.0), tam=0.4,
                           mira=(ox, oy, oz), cono=22),
        "h_bajo": E.luz(col, "h_bajo", "AREA", (ox + 0.9, oy - 0.9, oz - 1.6), 45.0, (0.4, 0.6, 1.0), tam=0.4,
                        mira=(ox, oy, oz + 0.5)),
    }
    luces["h_bombilla"].parent = cab
    luces["h_bombilla"].location = (-0.45, 0.35, 2.62)
    return dict(M=M, mov=mov, paredes=paredes, lados=lados, cab=cab, P=P, enteros=enteros, cortados=cortados, gob_ent=gob_ent,
                gob_cort=gob_cort, motor=motor, motor_partes=motor_partes, luz_motor=luz_motor, aire=aire, luces=luces,
                origen=origen, numeros={})


# =============================================================================================== números de piso
_MALLAS_NUM = {}


def _malla_numero(n, M, col):
    if n in _MALLAS_NUM:
        return _MALLAS_NUM[n]
    t = E.texto(f"h_num_tmp_{n}", str(n), col, 0.55, (0, 0, 0), rot=(0, 0, 0), material=M["numero"])
    t.data.font = _fuente()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(dg))
    me.name = f"h_num_{n}"
    bpy.data.objects.remove(t, do_unlink=True)
    _MALLAS_NUM[n] = me
    return me


def _fuente():
    """Letra condensada de plantilla si está en el repositorio; si no, la de Blender (igual en la nube y en la PC)."""
    import os
    for ruta in (os.path.join(os.path.dirname(__file__), "..", "texturas", "Anton-Regular.ttf"),):
        if os.path.isfile(ruta):
            return bpy.data.fonts.load(ruta, check_existing=True)
    return bpy.data.fonts.get("Bfont Regular") or bpy.data.fonts.load("<builtin>")


def numeros_para_toma(H, col, piso, k_lo, k_hi, f0, f1, todas_paredes=True, corte=(), dz=0.0):
    """Crea los números pintados de los pisos k_lo..k_hi (número = piso + k), visibles solo entre f0 y f1."""
    M = H["M"]
    objs = []
    for k in range(k_lo, k_hi + 1):
        n = piso + k
        if n < 1:
            continue
        me = _malla_numero(n, M, col)
        zb = k * PISO + 1.55 + dz
        lugares = [(-ANCHO_X + 0.004, -0.62, (math.radians(90), 0, math.radians(90))),
                   (ANCHO_X - 0.004, -0.62, (math.radians(90), 0, math.radians(-90))),
                   (-ANCHO_X + 0.004, 1.05, (math.radians(90), 0, math.radians(90))),
                   (ANCHO_X - 0.004, 1.05, (math.radians(90), 0, math.radians(-90)))]
        for j, (x, y, rot) in enumerate(lugares if todas_paredes else lugares[:2]):
            if ("izq" if x < 0 else "der") in corte:
                continue
            o = bpy.data.objects.new(f"h_n{n}_{f0}_{j}", me)
            col.objects.link(o)
            o.parent = H["mov"]
            o.location = (x, y, zb)
            o.rotation_euler = rot
            objs.append(o)
    E.ocultar(objs, 1, True)
    E.ocultar(objs, f0, False)
    E.ocultar(objs, f1 + 1, True)
    return objs
