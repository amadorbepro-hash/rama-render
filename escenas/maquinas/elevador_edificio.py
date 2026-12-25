"""Lugar EDIFICIO del video 05 (origen 3000, 0, 0, a escala 1:10): el Empire State en la niebla del 28 de julio de 1945
y el bombardero B-25.

Qué lo hace reconocible (fotos de 1945 y datos de Wikipedia): torre de piedra caliza pálida con retranqueos escalonados
(pisos 6, 21, 25, 30, 72, 81, 85), pilastras verticales con franjas de ventanas y antepechos de aluminio, el mástil
arriba; la base de 5 pisos ocupa toda la manzana. B-25 Mitchell: dos motores radiales en góndolas, ala de gaviota,
cola doble con dos derivas, nariz de vidrio, pintura verde oliva por arriba y gris por abajo (16.1 m × 20.6 m).
Niebla barata: cada material se mezcla con el color de la niebla según la distancia a la cámara (elevador_comun.niebla).
Si está bajado el modelo de Sketchfab del B-25 (render/assets/sketchfab/<uid>/), se usa ese; si no, el propio.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from maquinas import choque_comun as C
from maquinas import elevador_comun as E

ESC = 0.1                     # 1:10
PISO = 3.75 * ESC             # alto de un piso
NIEBLA = (0.33, 0.42, 0.52)   # azul petróleo claro: niebla fría, nunca gris
NIEBLA_D = 22.0               # m (escala 1:10 → ~220 m reales de visibilidad)
B25_UID = "b248ea9697c34aeeaa3a94e31ba0cd51"   # "North American B-25J Mitchell" de Spark_Customs, CC BY (85 K caras)
B25_CREDITO = '"North American B-25J Mitchell" by Spark_Customs (CC BY 4.0), https://sketchfab.com/3d-models/' + B25_UID
# (cuerpo, pisos desde-hasta, ancho x, fondo y): retranqueos simplificados
CUERPOS = [(0, 5, 12.9, 5.7), (5, 21, 8.4, 5.0), (21, 25, 7.8, 4.6), (25, 30, 7.0, 4.2), (30, 72, 5.8, 3.6),
           (72, 81, 4.7, 3.0), (81, 85, 3.8, 2.5), (85, 102, 2.6, 1.9)]
IMPACTO_PISO = 79


def _fachada(nombre, escala_bahia=0.15, lit=0.12):
    """Piedra caliza con pilastras, columnas de ventanas y antepechos; algunas ventanas encendidas (cálidas)."""
    m = E.mat(nombre, (0.55, 0.50, 0.42), rug=0.75)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    # coordenada horizontal = x + y (sirve para caras en X y en Y), vertical = z
    h = nt.nodes.new("ShaderNodeMath")
    h.operation = "ADD"
    nt.links.new(sep.outputs["X"], h.inputs[0])
    nt.links.new(sep.outputs["Y"], h.inputs[1])

    def fr(val, per):
        d = nt.nodes.new("ShaderNodeMath")
        d.operation = "DIVIDE"
        d.inputs[1].default_value = per
        nt.links.new(val, d.inputs[0])
        f = nt.nodes.new("ShaderNodeMath")
        f.operation = "FRACT"
        nt.links.new(d.outputs[0], f.inputs[0])
        fl = nt.nodes.new("ShaderNodeMath")
        fl.operation = "FLOOR"
        nt.links.new(d.outputs[0], fl.inputs[0])
        return f.outputs[0], fl.outputs[0]

    fx, cx = fr(h.outputs[0], escala_bahia)
    fz, cz = fr(sep.outputs["Z"], PISO)

    def banda(v, a, b_):
        g1 = nt.nodes.new("ShaderNodeMath")
        g1.operation = "GREATER_THAN"
        g1.inputs[1].default_value = a
        nt.links.new(v, g1.inputs[0])
        g2 = nt.nodes.new("ShaderNodeMath")
        g2.operation = "LESS_THAN"
        g2.inputs[1].default_value = b_
        nt.links.new(v, g2.inputs[0])
        mm = nt.nodes.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        nt.links.new(g1.outputs[0], mm.inputs[0])
        nt.links.new(g2.outputs[0], mm.inputs[1])
        return mm.outputs[0]

    ven = nt.nodes.new("ShaderNodeMath")
    ven.operation = "MULTIPLY"
    nt.links.new(banda(fx, 0.28, 0.72), ven.inputs[0])
    nt.links.new(banda(fz, 0.25, 0.85), ven.inputs[1])
    # celda aleatoria encendida
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(cx, comb.inputs["X"])
    nt.links.new(cz, comb.inputs["Y"])
    wn = nt.nodes.new("ShaderNodeTexWhiteNoise")
    wn.noise_dimensions = "2D"
    nt.links.new(comb.outputs[0], wn.inputs["Vector"])
    enc = nt.nodes.new("ShaderNodeMath")
    enc.operation = "LESS_THAN"
    enc.inputs[1].default_value = lit
    nt.links.new(wn.outputs["Value"], enc.inputs[0])
    col_v = E._mix_color(nt, enc.outputs[0], (0.02, 0.03, 0.04), (0.9, 0.62, 0.3))
    piedra_ruido = E._ruido(nt, tc.outputs["Object"], 3.0, 5.0)
    piedra = E._mix_color(nt, piedra_ruido, (0.42, 0.38, 0.31), (0.6, 0.55, 0.46))
    colr = E._mix_color(nt, ven.outputs[0], piedra, col_v)
    nt.links.new(colr, b.inputs["Base Color"])
    em = nt.nodes.new("ShaderNodeMath")
    em.operation = "MULTIPLY"
    nt.links.new(ven.outputs[0], em.inputs[0])
    nt.links.new(enc.outputs[0], em.inputs[1])
    em2 = nt.nodes.new("ShaderNodeMath")
    em2.operation = "MULTIPLY"
    em2.inputs[1].default_value = 3.0
    nt.links.new(em.outputs[0], em2.inputs[0])
    nt.links.new(col_v, b.inputs["Emission Color"])
    nt.links.new(em2.outputs[0], b.inputs["Emission Strength"])
    nt.links.new(ven.outputs[0], b.inputs["Metallic"])
    # relieve: ventanas hundidas
    E._bump(nt, b, ven.outputs[0], 0.6, 0.02)
    return m


def _mat_fuego():
    """Fuego con humo: ruido -> humo oscuro donde es bajo, naranja y amarillo que brilla donde es alto."""
    m = bpy.data.materials.new("e_fuego")
    nt = m.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    r = nt.nodes.new("ShaderNodeTexNoise")
    r.inputs["Scale"].default_value = 2.2
    r.inputs["Detail"].default_value = 8.0
    r.inputs["Roughness"].default_value = 0.6
    nt.links.new(tc.outputs["Object"], r.inputs["Vector"])
    humo = nt.nodes.new("ShaderNodeMapRange")
    humo.inputs["From Min"].default_value = 0.42
    humo.inputs["From Max"].default_value = 0.5
    nt.links.new(r.outputs["Fac"], humo.inputs["Value"])
    calor = nt.nodes.new("ShaderNodeMapRange")
    calor.inputs["From Min"].default_value = 0.5
    calor.inputs["From Max"].default_value = 0.72
    nt.links.new(r.outputs["Fac"], calor.inputs["Value"])
    color = E._mix_color(nt, calor.outputs[0], (0.9, 0.16, 0.02), (1.0, 0.72, 0.25))
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(color, em.inputs["Color"])
    fuerza = nt.nodes.new("ShaderNodeMapRange")
    fuerza.inputs["To Min"].default_value = 6.0
    fuerza.inputs["To Max"].default_value = 45.0
    nt.links.new(calor.outputs[0], fuerza.inputs["Value"])
    nt.links.new(fuerza.outputs[0], em.inputs["Strength"])
    d = nt.nodes.new("ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value = (0.02, 0.016, 0.014, 1)
    mz = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(humo.outputs[0], mz.inputs[0])
    nt.links.new(d.outputs[0], mz.inputs[1])
    nt.links.new(em.outputs[0], mz.inputs[2])
    nt.links.new(mz.outputs[0], sal.inputs["Surface"])
    return m


def _torre(col, raiz, M):
    objs = []
    for i, (p0, p1, ax, ay) in enumerate(CUERPOS):
        z0, z1 = p0 * PISO, p1 * PISO
        bm = E.bm_caja((0, 0, (z0 + z1) / 2), (ax, ay, z1 - z0), bisel=0.02, seg=1)
        o = E.desde_bmesh(f"e_cuerpo_{i}", bm, col, [M["fachada"]], padre=raiz, suave=False)
        o.location = (0, 0, 0)
        objs.append(o)
        # cornisa en cada retranqueo
        o2 = E.desde_bmesh(f"e_cornisa_{i}", E.bm_caja((0, 0, z1 + 0.03), (ax + 0.06, ay + 0.06, 0.06), bisel=0.01, seg=1),
                           col, [M["piedra"]], padre=raiz, suave=False)
        o2.location = (0, 0, 0)
    # pilastras salientes en las caras largas del fuste (dan relieve a contraluz)
    bms = []
    p0, p1, ax, ay = CUERPOS[4]
    for k in range(-9, 10):
        x = k * ax / 19
        for sy in (-1, 1):
            bms.append(E.bm_caja((x, sy * (ay / 2 + 0.03), (p0 + p1) / 2 * PISO), (0.05, 0.06, (p1 - p0) * PISO)))
    E.desde_bmesh("e_pilastras", E.unir(*bms), col, [M["piedra"]], padre=raiz, suave=False).location = (0, 0, 0)
    # mástil
    zt = 102 * PISO
    bms = [C.bm_cilindro((0, 0, zt + 0.9), 0.55, 1.8, lados=8, radio2=0.42), C.bm_cilindro((0, 0, zt + 2.6), 0.32, 1.6, lados=8,
                                                                                          radio2=0.12),
           C.bm_cilindro((0, 0, zt + 4.2), 0.06, 1.8, lados=8, radio2=0.02)]
    E.desde_bmesh("e_mastil", E.unir(*bms), col, [M["piedra"]], padre=raiz).location = (0, 0, 0)
    return objs


def _ciudad(col, raiz, M):
    rnd = random.Random(4)
    bms = []
    for i in range(70):
        x = rnd.uniform(-60, 60)
        y = rnd.uniform(-60, 60)
        if abs(x) < 10 and abs(y) < 7:
            continue
        w, d = rnd.uniform(2.5, 6.0), rnd.uniform(2.5, 6.0)
        h = rnd.uniform(2.0, 12.0) * (1.6 if rnd.random() < 0.15 else 1.0)
        bms.append(E.bm_caja((x, y, h / 2), (w, d, h)))
    E.desde_bmesh("e_ciudad", E.unir(*bms), col, [M["ciudad"]], padre=raiz, suave=False).location = (0, 0, 0)
    # calles: piso
    o = E.objeto("e_suelo", [(-90, -90, 0), (90, -90, 0), (90, 90, 0), (-90, 90, 0)], [(0, 1, 2, 3)], col, [M["suelo"]],
                 suave=False, padre=raiz)
    o.location = (0, 0, 0)
    # faroles de calle (1:10) en la acera norte, con luz cálida que la niebla agranda
    bms_p, bms_l = [], []
    for x in (-5.5, -2.0, 1.5, 5.0):
        y = -3.6
        bms_p += [C.bm_cilindro((x, y, 0.22), 0.012, 0.44, lados=6)]
        bms_l.append(C.bm_esfera((x, y, 0.46), 0.03, seg=10, anillos=6))
    E.desde_bmesh("e_faroles", E.unir(*bms_p), col, [M["hierro"]], padre=raiz).location = (0, 0, 0)
    E.desde_bmesh("e_farol_luz", E.unir(*bms_l), col, [M["farol"]], padre=raiz).location = (0, 0, 0)


# ------------------------------------------------------------------------------------------------ B-25
def _seccion(c, rx, rz, n=14, z_off=0.0):
    return [Vector((rx * math.cos(a), c, rz * math.sin(a) + z_off)) for a in [i * math.tau / n for i in range(n)]]


def _b25_propio(col, M):
    """B-25 a escala 1:10, morro hacia -Y. Fuselaje por secciones, ala de gaviota, góndolas, hélices, cola doble."""
    raiz = bpy.data.objects.new("e_b25", None)
    col.objects.link(raiz)
    L = 16.1 * ESC
    # fuselaje: (y, rx, rz, z)
    perfil = [(-0.80, 0.02, 0.02, 0.0), (-0.76, 0.06, 0.07, 0.0), (-0.68, 0.085, 0.10, 0.0), (-0.55, 0.095, 0.115, 0.01),
              (-0.35, 0.10, 0.125, 0.015), (0.0, 0.10, 0.12, 0.01), (0.35, 0.085, 0.10, 0.02), (0.6, 0.06, 0.07, 0.03),
              (0.78, 0.035, 0.04, 0.04), (0.82, 0.01, 0.01, 0.045)]
    anillos = [_seccion(y, rx, rz, 16, z) for y, rx, rz, z in perfil]
    V, F = C.loft([[tuple(p) for p in a] for a in anillos], tapa_ini=True, tapa_fin=True)
    fus = E.objeto("e_b25_fuselaje", V, F, col, [M["oliva"]], padre=raiz)
    fus.location = (0, 0, 0)
    # nariz de vidrio
    anillos = [_seccion(y, rx * 1.01, rz * 1.01, 16, z) for y, rx, rz, z in perfil[:3]]
    V, F = C.loft([[tuple(p) for p in a] for a in anillos], tapa_ini=True)
    E.objeto("e_b25_nariz", V, F, col, [M["vidrio_avion"]], padre=raiz).location = (0, 0, 0)
    # cabina (burbuja)
    cab = C.bm_esfera((0, -0.5, 0.11), 0.07, esc=(1.0, 1.8, 0.6), seg=14, anillos=8)
    E.desde_bmesh("e_b25_cabina", cab, col, [M["vidrio_avion"]], padre=raiz).location = (0, 0, 0)
    # ala de gaviota: tramo interior con diedro, exterior plano; perfil fino
    def ala(x0, x1, z0, z1, cuerda0, cuerda1, y_borde=-0.12):
        bm = bmesh.new()
        pts = []
        for x, z, c in ((x0, z0, cuerda0), (x1, z1, cuerda1)):
            for (u, t) in ((0.0, 0.0), (0.25, 0.012), (1.0, 0.0), (0.25, -0.006)):
                pts.append(bm.verts.new((x, y_borde + u * c, z + t)))
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new([pts[i], pts[j], pts[4 + j], pts[4 + i]])
        bm.faces.new(pts[0:4][::-1])
        bm.faces.new(pts[4:8])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return bm
    bms = []
    for s in (-1, 1):
        bms.append(ala(0.0, s * 0.33, 0.0, 0.05, 0.36, 0.30))
        bms.append(ala(s * 0.33, s * 1.03, 0.05, 0.06, 0.30, 0.13, y_borde=-0.10))
    E.desde_bmesh("e_b25_alas", E.unir(*bms), col, [M["oliva"]], padre=raiz, suave=False).location = (0, 0, 0)
    # góndolas y hélices
    helices = []
    for s in (-1, 1):
        x = s * 0.33
        perfil_g = [(-0.3, 0.06, 0.06, 0.04), (-0.27, 0.075, 0.075, 0.04), (-0.1, 0.07, 0.075, 0.035),
                    (0.15, 0.045, 0.05, 0.03), (0.28, 0.01, 0.01, 0.03)]
        anillos = [[tuple(p + Vector((x, 0, 0))) for p in _seccion(y, rx, rz, 14, z)] for y, rx, rz, z in perfil_g]
        V, F = C.loft(anillos, tapa_ini=True, tapa_fin=True)
        E.objeto(f"e_b25_gondola_{s}", V, F, col, [M["oliva"]], padre=raiz).location = (0, 0, 0)
        E.desde_bmesh(f"e_b25_cubo_{s}", C.bm_esfera((x, -0.32, 0.04), 0.025, esc=(1, 1.4, 1)), col, [M["metal_avion"]],
                      padre=raiz).location = (0, 0, 0)
        disco = E.desde_bmesh(f"e_b25_helice_{s}", C.bm_cilindro((0, 0, 0), 0.19, 0.003, eje="Y", lados=32), col,
                              [M["helice"]], padre=raiz)
        disco.location = (x, -0.335, 0.04)
        helices.append(disco)
    # cola: estabilizador horizontal con dos derivas cuadradas en las puntas
    bms = [ala(-0.35, 0.35, 0.05, 0.05, 0.16, 0.16, y_borde=0.62)]
    for s in (-1, 1):
        bm = E.bm_caja((s * 0.35, 0.72, 0.13), (0.012, 0.16, 0.2), bisel=0.004, seg=1)
        bms.append(bm)
    E.desde_bmesh("e_b25_cola", E.unir(*bms), col, [M["oliva"]], padre=raiz, suave=False).location = (0, 0, 0)
    # estrella blanca en las alas (insignia), sin texto
    for s in (-1, 1):
        E.desde_bmesh(f"e_b25_insignia_{s}", C.bm_cilindro((s * 0.75, -0.04, 0.072), 0.045, 0.002, lados=20), col,
                      [M["insignia"]], padre=raiz).location = (0, 0, 0)
    return raiz, helices


def _b25_sketchfab(col, M):
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "sketchfab", B25_UID, "scene.gltf")
    if not os.path.isfile(ruta):
        return None
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=ruta)
    nuevos = [o for o in bpy.data.objects if o not in antes]
    mallas = [o for o in nuevos if o.type == "MESH"]
    raiz = bpy.data.objects.new("e_b25", None)
    col.objects.link(raiz)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in mallas for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    tam = hi - lo
    centro = (lo + hi) / 2
    esc = 20.6 * ESC / max(tam.x, tam.y)   # la envergadura es la medida mayor
    for o in mallas:
        me = o.data.copy() if o.data.users > 1 else o.data
        o.data = me
        me.transform(Matrix.Scale(esc, 4) @ Matrix.Translation(-centro) @ o.matrix_world)
        o.parent = raiz
        o.matrix_parent_inverse.identity()
        o.matrix_basis.identity()
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    for o in nuevos:
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    return raiz, []


def construir(col, origen):
    M = {}
    M["fachada"] = E.niebla(_fachada("e_fachada"), NIEBLA, NIEBLA_D)
    M["piedra"] = E.niebla(E.mat("e_piedra", (0.5, 0.45, 0.37), rug=0.8), NIEBLA, NIEBLA_D)
    M["ciudad"] = E.niebla(_fachada("e_ciudad_fachada", escala_bahia=0.2, lit=0.08), NIEBLA, NIEBLA_D * 0.8)
    M["suelo"] = E.niebla(E.mat("e_suelo", (0.03, 0.03, 0.035), rug=0.4, coat=0.5), NIEBLA, NIEBLA_D)
    M["hierro"] = E.niebla(E.mat("e_hierro", (0.02, 0.02, 0.02), rug=0.5), NIEBLA, NIEBLA_D)
    M["farol"] = E.emisivo("e_farol", E.kelvin(2400), 18.0)
    M["oliva"] = E.niebla(E.acero_pintado("e_oliva", (0.11, 0.12, 0.06), rug=0.6, gastado=0.15, coat=0.1), NIEBLA, NIEBLA_D)
    M["vidrio_avion"] = E.niebla(E.mat("e_vidrio_avion", (0.15, 0.2, 0.22), metal=0.3, rug=0.08), NIEBLA, NIEBLA_D)
    M["metal_avion"] = E.niebla(E.acero("e_metal_avion"), NIEBLA, NIEBLA_D)
    M["helice"] = E.mat("e_helice", (0.02, 0.02, 0.02), rug=0.5, alfa=0.18)
    M["insignia"] = E.niebla(E.mat("e_insignia", (0.75, 0.75, 0.72), rug=0.6), NIEBLA, NIEBLA_D)
    M["fuego"] = _mat_fuego()
    ox, oy, oz = origen
    raiz = bpy.data.objects.new("e_raiz", None)
    col.objects.link(raiz)
    raiz.location = origen
    _torre(col, raiz, M)
    _ciudad(col, raiz, M)
    b = _b25_sketchfab(col, M)
    sketchfab = b is not None
    avion, helices = b if b else _b25_propio(col, M)
    avion.parent = raiz
    avion.location = (0, -30, 29)
    # bola de fuego del impacto (crece con la propiedad de escala)
    zi = IMPACTO_PISO * PISO
    rf = random.Random(8)
    bolas = [C.bm_esfera((0, 0, 0), 0.7, seg=20, anillos=12)]
    for i in range(7):   # racimo de bolas: la bola de fuego no es una esfera
        c = (rf.uniform(-0.7, 0.7), rf.uniform(-0.6, 0.1), rf.uniform(-0.4, 0.6))
        bolas.append(C.bm_esfera(c, rf.uniform(0.3, 0.6), seg=16, anillos=10))
    fuego = E.desde_bmesh("e_bola_fuego", E.unir(*bolas), col, [M["fuego"]], padre=raiz)
    fuego.location = (0.4, -CUERPOS[5][3] / 2 - 0.05, zi)
    fuego.scale = (0.001, 0.001, 0.001)
    luces = {
        "e_sol_niebla": E.luz(col, "e_sol_niebla", "SUN", (ox, oy, oz + 50), 1.4, (0.75, 0.85, 1.0), tam=25,
                              mira=(ox + 10, oy + 25, oz)),
        "e_relleno": E.luz(col, "e_relleno", "SUN", (ox, oy, oz + 50), 0.5, E.kelvin(3800), tam=40,
                           mira=(ox - 20, oy - 10, oz)),
    }
    luz_fuego = E.luz(col, "e_luz_fuego", "POINT", (ox + 0.4, oy - CUERPOS[5][3] / 2 - 0.6, oz + zi), 0.0, (1.0, 0.45, 0.12),
                      tam=0.5)
    return dict(M=M, raiz=raiz, avion=avion, helices=helices, fuego=fuego, luz_fuego=luz_fuego, luces=luces, origen=origen,
                sketchfab=sketchfab, z_impacto=zi)
