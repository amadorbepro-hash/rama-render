"""Lugar FOSA del video 05: el fondo del hueco (origen 600, 0, 0).

Qué lo hace reconocible: piso de concreto manchado de aceite, el amortiguador de resorte al centro bajo la cabina,
las paredes de ladrillo del hueco subiendo hacia la oscuridad con la rendija de luz de cada puerta, y —en la historia—
los seis cables cortados que llegaron primero y quedaron enrollados como un resorte gigante.
El hueco es el mismo de elevador_hueco (quieto, con el piso más bajo 1.6 m arriba del fondo).
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

from maquinas import elevador_comun as E
from maquinas import elevador_hueco as HM

FPS = 24
ESPIRAL_R = [0.30, 0.38, 0.46, 0.54, 0.62, 0.70]
ESPIRAL_VUELTAS = 6
ESPIRAL_ALTO = 0.55
Z_REPOSO_SOBRE_PILA = 0.32 + ESPIRAL_ALTO + 0.06      # raíz de la cabina cuando el tablón toca la pila
Z_APLASTADA = 0.32 + 0.22


def _mat_piso():
    """Concreto con manchas de aceite; con la propiedad 'grietas' (0..1) aparece roto como cáscara de huevo."""
    m = E.concreto("f_piso", (0.12, 0.12, 0.125), escala=5.0, manchas=0.6, rug=0.75)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 3.5
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    grieta = nt.nodes.new("ShaderNodeMapRange")
    grieta.inputs["From Min"].default_value = 0.0
    grieta.inputs["From Max"].default_value = 0.035
    grieta.inputs["To Min"].default_value = 1.0
    grieta.inputs["To Max"].default_value = 0.0
    nt.links.new(vor.outputs["Distance"], grieta.inputs["Value"])
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type, a.attribute_name = "OBJECT", "grietas"
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(grieta.outputs["Result"], mul.inputs[0])
    nt.links.new(a.outputs["Fac"], mul.inputs[1])
    previo = b.inputs["Base Color"].links[0].from_socket
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    nt.links.new(mul.outputs[0], mx.inputs["Factor"])
    nt.links.new(previo, mx.inputs["A"])
    mx.inputs["B"].default_value = (0.005, 0.005, 0.005, 1)
    nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    return m


def _helice(r, vueltas, alto, z0, n, fase, rnd):
    pts = []
    for i in range(n):
        u = i / (n - 1)
        a = fase + u * vueltas * math.tau
        rr = r + rnd.uniform(-0.02, 0.02)
        pts.append(Vector((rr * math.cos(a), -0.05 + rr * math.sin(a), z0 + alto * u + rnd.uniform(-0.01, 0.01))))
    return pts


def _curva(nombre, col, pts, radio, m, padre):
    cu = bpy.data.curves.new(nombre, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radio
    cu.bevel_resolution = 2
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (*c, 1.0)
    cu.materials.append(m)
    o = bpy.data.objects.new(nombre, cu)
    col.objects.link(o)
    o.parent = padre
    return o


def construir(col, origen):
    M = HM._materiales()
    ox, oy, oz = origen
    raiz = bpy.data.objects.new("f_raiz", None)
    col.objects.link(raiz)
    raiz.location = origen
    mov, piezas, lados = HM._hueco_movil(col, M, (ox, oy, oz + 1.6))
    # piso del fondo
    piso_m = _mat_piso()
    piso = E.desde_bmesh("f_piso", E.bm_caja((0, 0.2, -0.1), (2 * HM.ANCHO_X, HM.FONDO_Y1 - HM.FONDO_Y0, 0.2), cortes=6),
                         col, [piso_m], padre=raiz, suave=False)
    piso["grietas"] = 0.0
    # tapa negra debajo (para que la parte del hueco bajo el piso no se vea)
    E.desde_bmesh("f_bajo", E.bm_caja((0, 0.2, -3.0), (2.4, 2.6, 5.6)), col,
                  [E.mat("f_negro", (0.002, 0.002, 0.002), rug=1.0)], padre=raiz, suave=False)
    # amortiguador de resorte
    bms = [E.bm_caja((0, -0.05, 0.03), (0.5, 0.5, 0.06), bisel=0.01, seg=1),
           E.bm_cilindro((0, -0.05, 0.36), 0.13, 0.04, lados=20)]
    base = E.desde_bmesh("f_amort_base", E.unir(*bms), col, [M["bastidor"]], padre=raiz)
    pts = [(0.11 * math.cos(t), -0.05 + 0.11 * math.sin(t), 0.06 + 0.28 * t / (math.tau * 7)) for t in
           [i * 0.25 for i in range(int(math.tau * 7 / 0.25) + 1)]]
    V, F, _ = E.tubo(pts, 0.018, lados=8)
    resorte = E.objeto("f_amort_resorte", V, F, col, [M["resorte"]], padre=raiz)
    # la pila de cables (6 hélices): curvas, para poder animar su caída
    rnd = random.Random(7)
    espiral, pilas_fin = [], []
    for i, r in enumerate(ESPIRAL_R):
        pts = _helice(r, ESPIRAL_VUELTAS - i * 0.4, ESPIRAL_ALTO * (0.8 + 0.04 * i), 0.02, 90, i * 1.1, rnd)
        o = _curva(f"f_espiral_{i}", col, pts, HM.R_CABLE * 1.15, M["cable"], raiz)
        o["pila"] = [tuple(p) for p in pts]
        espiral.append(o)
    # cabina (sin cables) que baja
    cab, P = HM.construir_cabina(col, M, (ox, oy, oz + 30.0), prefijo="f")
    # chispas del soplete (rescate)
    chispas = []
    rnd = random.Random(3)
    for i in range(26):
        d = Vector((rnd.uniform(-0.3, 0.3), rnd.uniform(-1.0, -0.2), rnd.uniform(-0.6, 0.2))).normalized()
        a = Vector((0.83, -0.35, 1.05))
        b = a + d * rnd.uniform(0.08, 0.35)
        V, F, _ = E.tubo([a, b], 0.0035, lados=4)
        chispas.append(E.objeto(f"f_chispa_{i}", V, F, col, [E.emisivo("f_chispa", (1.0, 0.55, 0.15), 40.0)], padre=raiz))
    luces = {
        "f_cenital": E.luz(col, "f_cenital", "SPOT", (ox + 0.3, oy + 0.5, oz + 16), 2600.0, (0.45, 0.62, 1.0), tam=0.5,
                           mira=(ox, oy, oz), cono=24),
        "f_calida": E.luz(col, "f_calida", "AREA", (ox - 0.9, oy - 0.95, oz + 2.4), 70.0, E.kelvin(2600), tam=0.5,
                          mira=(ox, oy, oz + 0.3)),
        "f_relleno": E.luz(col, "f_relleno", "AREA", (ox + 2.4, oy - 2.4, oz + 1.6), 60.0, (0.7, 0.82, 1.0), tam=1.2,
                           mira=(ox, oy, oz + 0.5)),
    }
    soplete = E.luz(col, "f_soplete", "POINT", (ox + 0.95, oy - 0.5, oz + 1.05), 0.0, (1.0, 0.6, 0.25), tam=0.05)
    return dict(M=M, raiz=raiz, mov=mov, lados=lados, piso=piso, espiral=espiral, resorte=resorte, base=base,
                cab=cab, P=P, chispas=chispas, luces=luces, soplete=soplete, origen=origen)


# =============================================================================================== estados
def poner_pila(F, f, estado):
    """estado: 'vacia' (sin cables), 'pila' (enrollados), 'aplastada' (pila comprimida bajo la cabina)."""
    E.ocultar(F["espiral"], f, estado == "vacia")
    esc = 0.45 if estado == "aplastada" else 1.0
    for o in F["espiral"]:
        pts = o.data.splines[0].points
        for p, c in zip(pts, o["pila"]):
            p.co = (c[0], c[1], c[2] * esc, 1.0)
            p.keyframe_insert("co", frame=f)
    F["resorte"].scale = (1, 1, 0.55 if estado == "aplastada" else 1.0)
    E.clave(F["resorte"], "scale", -1, f, "CONSTANT")


def cuerdas_caen(F, f0, f1):
    """Los cables caen desde arriba y se van enrollando sobre la pila (arco por arco)."""
    E.ocultar(F["espiral"], f0, False)
    for i, o in enumerate(F["espiral"]):
        pila = [Vector(c) for c in o["pila"]]
        n = len(pila)
        seg = [(pila[j + 1] - pila[j]).length for j in range(n - 1)]
        largo = sum(seg)
        pts = o.data.splines[0].points
        for f in range(f0, f1 + 1, 2):
            u = (f - f0) / max(1, f1 - f0)
            u = min(1.0, max(0.0, (u - 0.06 * i) / 0.75))
            hecho = largo * u          # cuánto cable ya está en la pila
            acum, k_lleno = 0.0, 0
            for j, s in enumerate(seg):
                if acum + s > hecho:
                    break
                acum += s
                k_lleno = j + 1
            top = pila[k_lleno]
            for j, p in enumerate(pts):
                if j <= k_lleno:
                    c = pila[j]
                else:   # lo que falta cuelga recto encima del último punto apilado, con un leve vaivén
                    alto = sum(seg[k_lleno:j])
                    c = top + Vector((0.03 * math.sin(f * 0.4 + j * 0.3 + i), 0.0, alto))
                p.co = (c.x, c.y, c.z, 1.0)
                p.keyframe_insert("co", frame=f)
