"""Auto rígido (video 04, parte 2): la misma silueta del sedán moderno en acero cepillado sin pintar, con costuras de soldadura
y remaches gruesos, y un maniquí de porcelana blanca al volante. No se dobla: se detiene en seco, rebota 0.3 m y el maniquí
se hace añicos contra el volante.

construir(col, E) -> dict(raiz, anclas, grupos, objetos, ver(on, f), estado(ms), canales(f, ms))
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from maquinas import auto_interior as I
from maquinas import auto_moderno as A
from maquinas import auto_sketchfab as AS
from maquinas import choque_comun as C

XD = 0.37 if AS.existe("sedan") else -0.37   # el sedán real tiene el volante a la derecha (+X)
SG = 1 if XD < 0 else -1
DZ = -0.10 if AS.existe("sedan") else 0.0   # el sedán real tiene el techo más bajo que el modelo anterior
V0 = 15.56


def _sm(x):
    return C.suavizar(x)


def _r(x, a, b):
    return C.rampa(x, a, b)


# ---------------------------------------------------------------------------------------------- materiales
def materiales(M):
    M2 = dict(M)
    acero = C.mat("rigido_acero", (0.30, 0.32, 0.36), metal=1.0, rug=0.24)
    C.ruido_bump(acero, escala=1400.0, fuerza=0.10)
    nt = acero.node_tree
    # cepillado: ruido muy estirado en un eje, mezclado en la rugosidad
    b = C._bsdf(acero)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 90.0, 1.0)
    ru = nt.nodes.new("ShaderNodeTexNoise")
    ru.inputs["Scale"].default_value = 60.0
    ru.inputs["Detail"].default_value = 6.0
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.26
    mr.inputs["To Max"].default_value = 0.52
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], ru.inputs["Vector"])
    nt.links.new(ru.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs[0], b.inputs["Roughness"])
    M2["pintura"] = A._con_interior(acero, (0.05, 0.05, 0.055))
    M2["soldadura"] = C.mat("rigido_soldadura", (0.30, 0.27, 0.24), metal=1.0, rug=0.55)
    C.ruido_bump(M2["soldadura"], escala=250.0, fuerza=0.6)
    M2["remache"] = C.mat("rigido_remache", (0.62, 0.64, 0.68), metal=1.0, rug=0.28)
    M2["porcelana"] = C.mat("porcelana", (0.93, 0.93, 0.91), rug=0.07, coat=1.0, coat_rug=0.015)
    M2["porcelana_int"] = C.mat("porcelana_corte", (0.78, 0.77, 0.74), rug=0.55)
    M2["cinturon_m"] = C.mat("rigido_cinturon", (0.012, 0.013, 0.016), rug=0.85, sheen=0.4)
    return M2


def _sedan(col, raiz, M):
    """Sedán genérico real (MMC Works) como 'auto que no se dobla': acero sin pintar, gris oscuro, con óxido.
    Devuelve el dict de pivotes de las ruedas (giran en X)."""
    sd = AS.importar("sedan", col, 4.70, nariz=-2.38, prefijo="sd")
    # acero sin pintar: gris oscuro, brillo metálico cepillado y manchas de óxido
    acero = M["pintura"]
    acero = bpy.data.materials["rigido_acero"]
    b = C._bsdf(acero)
    b.inputs["Base Color"].default_value = (0.065, 0.068, 0.076, 1)
    nt = acero.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ru = nt.nodes.new("ShaderNodeTexNoise")
    ru.inputs["Scale"].default_value = 2.2
    ru.inputs["Detail"].default_value = 9.0
    ru.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], ru.inputs["Vector"])
    cr_ = nt.nodes.new("ShaderNodeValToRGB")
    cr_.color_ramp.elements[0].position = 0.57
    cr_.color_ramp.elements[0].color = (0.065, 0.068, 0.076, 1)
    cr_.color_ramp.elements[1].position = 0.66
    cr_.color_ramp.elements[1].color = (0.17, 0.062, 0.022, 1)
    nt.links.new(ru.outputs["Fac"], cr_.inputs["Fac"])
    nt.links.new(cr_.outputs["Color"], b.inputs["Base Color"])
    for o in sd:
        for i, sl in enumerate(o.material_slots):
            if sl.material and sl.material.name.startswith("Car_Paint"):
                o.material_slots[i].material = acero
    # llantas y neumáticos: pivotes en el eje de cada rueda
    ruedas = {}
    def _es_rueda(o):
        nom = [sl.material.name for sl in o.material_slots if sl.material]
        return any(n.startswith("tire-low") or n.startswith("MetalStainlessSteelBrushed") for n in nom)
    cand = [o for o in sd if _es_rueda(o)]
    centros = {}
    for o in cand:
        vs = [v.co for v in o.data.vertices]
        if not vs:
            continue
        c = Vector(((min(v.x for v in vs) + max(v.x for v in vs)) / 2, (min(v.y for v in vs) + max(v.y for v in vs)) / 2,
                    (min(v.z for v in vs) + max(v.z for v in vs)) / 2))
        o["_c"] = tuple(c)
    esquinas = {}
    for o in cand:
        c = Vector(o["_c"])
        if c.z > 0.55 or abs(c.x) < 0.4:
            continue
        esquinas.setdefault(("D" if c.x > 0 else "I") + ("T" if c.y > -0.1 else "F"), []).append(o)
    for nom, grupo in esquinas.items():
        neu = max(grupo, key=lambda o: max(v.co.y for v in o.data.vertices) - min(v.co.y for v in o.data.vertices))
        c = Vector(neu["_c"])
        piv = bpy.data.objects.new("pivote_" + nom, None)
        col.objects.link(piv)
        piv.parent = raiz
        piv.location = c
        for o in grupo:
            o.data.transform(Matrix.Translation(-c))
            o.parent = piv
        ruedas[nom] = piv
    for o in sd:
        if o.parent is None:
            o.parent = raiz
    return ruedas



# ---------------------------------------------------------------------------------------------- maniquí
def _bm_vf(V, F):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V]
    for f in F:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _capsula(a, b, r, lados=28, r2=None):
    """Miembro cónico con extremos esféricos (r en a, r2 en b): pulido, sin facetas visibles."""
    r2 = r if r2 is None else r2
    V, F, _ = C.tubo([a, b], r, lados=lados, tapas=False, radio_fin=r2)
    return C.unir(_bm_vf(V, F), C.bm_esfera(a, r, seg=lados, anillos=14), C.bm_esfera(b, r2, seg=lados, anillos=14))


def _partes_maniqui(x0=XD):
    """Lista de (nombre, bmesh) del maniquí sentado (cadera en (x0, 0.34, 0.55), manos en el volante)."""
    X = x0
    P = []
    P.append(("pelvis", C.bm_esfera((X, 0.34, 0.55), 1.0, esc=(0.17, 0.15, 0.11), seg=32, anillos=18)))
    P.append(("abdomen", C.bm_esfera((X, 0.35, 0.70), 1.0, esc=(0.14, 0.11, 0.12), seg=32, anillos=18)))
    P.append(("torso", C.bm_esfera((X, 0.36, 0.95), 1.0, esc=(0.20, 0.12, 0.22), seg=36, anillos=22)))
    P.append(("cuello", _capsula((X, 0.35, 1.14), (X, 0.33, 1.22), 0.045)))
    P.append(("cabeza", C.bm_esfera((X, 0.30, 1.35), 1.0, esc=(0.095, 0.11, 0.125), seg=36, anillos=24)))
    for s in (-1, 1):
        sh = (X + s * 0.22, 0.36, 1.08)
        co = (X + s * 0.27, 0.12, 0.88)
        ma = (X + s * 0.19, -0.30, 0.99)
        P.append((f"hombro_{s}", C.bm_esfera(sh, 0.062, seg=28, anillos=16)))
        P.append((f"brazo_{s}", _capsula(sh, co, 0.052, r2=0.044)))
        P.append((f"codo_{s}", C.bm_esfera(co, 0.050, seg=28, anillos=16)))
        P.append((f"antebrazo_{s}", _capsula(co, ma, 0.044, r2=0.034)))
        P.append((f"mano_{s}", C.bm_esfera(ma, 1.0, esc=(0.045, 0.05, 0.045), seg=20, anillos=12)))
        ca = (X + s * 0.10, 0.30, 0.54)
        ro = (X + s * 0.11, -0.12, 0.53)
        to = (X + s * 0.11, -0.38, 0.28)
        P.append((f"muslo_{s}", _capsula(ca, ro, 0.080, r2=0.062)))
        P.append((f"rodilla_{s}", C.bm_esfera(ro, 0.064, seg=28, anillos=16)))
        P.append((f"pierna_{s}", _capsula(ro, to, 0.058, r2=0.042)))
        P.append((f"pie_{s}", C.bm_esfera((X + s * 0.11, -0.45, 0.24), 1.0, esc=(0.055, 0.12, 0.05), seg=20, anillos=12)))
    if DZ:
        for nom, b in P:
            if nom.startswith("pie_"):
                continue
            bmesh.ops.translate(b, verts=b.verts[:], vec=(0, 0, DZ))
    return P


def _trozos(bm_base, n, semilla, mats_idx=(0, 1)):
    """Fractura tipo Voronoi: n celdas dentro de la caja de la malla. Devuelve [(bmesh, centroide)]."""
    rnd = random.Random(semilla)
    lo = Vector((min(v.co.x for v in bm_base.verts), min(v.co.y for v in bm_base.verts), min(v.co.z for v in bm_base.verts)))
    hi = Vector((max(v.co.x for v in bm_base.verts), max(v.co.y for v in bm_base.verts), max(v.co.z for v in bm_base.verts)))
    sitios = [Vector((rnd.uniform(lo.x, hi.x), rnd.uniform(lo.y, hi.y), rnd.uniform(lo.z, hi.z))) for _ in range(n)]
    salida = []
    for i, si in enumerate(sitios):
        bm = bm_base.copy()
        for j, sj in enumerate(sitios):
            if j == i or not bm.faces:
                continue
            n_ = (sj - si)
            if n_.length < 1e-6:
                continue
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(si + sj) / 2, plane_no=n_.normalized(), clear_outer=True)
            borde = [e for e in bm.edges if e.is_boundary]
            if borde:
                try:
                    bmesh.ops.holes_fill(bm, edges=borde, sides=0)
                except Exception:
                    pass
        if len(bm.faces) < 4:
            bm.free()
            continue
        # cara de corte: material 1 (porcelana mate); lo demás, material 0
        for f in bm.faces:
            f.material_index = 0
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        c = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
        bmesh.ops.translate(bm, verts=bm.verts[:], vec=-c)
        salida.append((bm, c))
    return salida


# ---------------------------------------------------------------------------------------------- construcción
def construir(col, E):
    sc = bpy.context.scene
    cr = bpy.data.collections.new("auto_rigido")
    col.children.link(cr)
    raiz = bpy.data.objects.new("rigido_raiz", None)
    cr.objects.link(raiz)
    M = materiales(E["M"])
    N = E["N"]
    objs = []

    if AS.existe("sedan"):
        ruedas = _sedan(cr, raiz, M)
    else:
        casco, cabina, bvh = A.construir_casco(cr, raiz, M)
        detalles, delanteros = A.construir_detalles(cr, raiz, casco, bvh, M)
        ruedas = A.construir_ruedas(cr, raiz, M)
        espejos = A.construir_espejos(cr, raiz, M, bvh)
        cab_int = I.construir_cabina(cr, raiz, N, M)
        vol = I.construir_volante(cr, raiz, N)
        objs += [casco] + list(delanteros) + list(espejos)

        # viga del parachoques de acero macizo y remaches gruesos
        bm = C.bm_caja((0, -2.40, 0.50), (1.66, 0.10, 0.22), bisel=0.035, seg=3)
        C.poner_material(bm, 0)
        viga = C.desde_bmesh("rigido_viga", bm, cr, [M["pintura"]], padre=raiz)
        # remaches: dos filas en la viga y tres filas en el capó, en el frente
        rem = []
        for fila_z in (0.45, 0.55):
            for k in range(-7, 8):
                rem.append(C.bm_esfera((k * 0.105, -2.455, fila_z), 0.020, esc=(1, 0.55, 1), seg=10, anillos=6))
        for y in (-2.15, -1.80, -1.45, -1.10):
            z = A._interp(A.TECHO_BAJO, y) + 0.002
            for k in range(-5, 6):
                rem.append(C.bm_esfera((k * 0.105, y, z), 0.018, esc=(1, 1, 0.55), seg=10, anillos=6))
        bmr = C.unir(*rem)
        C.poner_material(bmr, 0)
        remaches = C.desde_bmesh("rigido_remaches", bmr, cr, [M["remache"]], padre=raiz, suave=True)
        # cordones de soldadura: sobre las juntas del capó y de los guardafangos (tubos finos y rugosos)
        cord = []
        for sx in (-1, 1):
            for xs in (0.60, 0.88):
                pts = []
                for y in [(-2.2 + 0.1 * i) for i in range(18)]:
                    z = A._interp(A.TECHO_BAJO, y) - (0.0 if xs < 0.7 else 0.17) + 0.004
                    pts.append((sx * xs, y, z))
                V, F, _ = C.tubo(pts, 0.011, lados=8, tapas=False)
                cord.append(_bm_vf(V, F))
        pts = [(-0.80 + 0.1 * i, -2.37, A._interp(A.TECHO_BAJO, -2.2) + 0.0) for i in range(17)]
        V, F, _ = C.tubo(pts, 0.012, lados=8, tapas=False)
        cord.append(_bm_vf(V, F))
        bmc = C.unir(*cord)
        C.poner_material(bmc, 0)
        soldadura = C.desde_bmesh("rigido_soldadura", bmc, cr, [M["soldadura"]], padre=raiz)
        objs += [viga, remaches, soldadura]


    # maniquí de porcelana (un solo objeto mientras está entero)
    partes = _partes_maniqui()
    bm_t = C.unir(*[bmesh_copia for _, bmesh_copia in [(n, b.copy()) for n, b in partes]])
    C.poner_material(bm_t, 0)
    mani = C.desde_bmesh("maniqui_porcelana", bm_t, cr, [M["porcelana"], M["porcelana_int"]], padre=raiz)
    # cinturón
    V, F = C.cinta_plana([(XD - SG * 0.24, 0.43, 1.14 + DZ), (XD - SG * 0.08, 0.40, 0.95 + DZ), (XD + SG * 0.05, 0.37, 0.76 + DZ), (XD + SG * 0.15, 0.30, 0.60 + DZ)],
                         0.05, 0.006, normal_ref=(0, 1, 0))
    cin = C.objeto("rigido_cinturon", V, F, cr, [M["cinturon_m"]], padre=raiz)
    # trozos
    trozos = []
    fracturas = {"cabeza": 14, "torso": 22, "pelvis": 10, "abdomen": 6, "brazo_-1": 3, "brazo_1": 3, "antebrazo_-1": 3,
                 "antebrazo_1": 3, "muslo_-1": 3, "muslo_1": 3, "pierna_-1": 3, "pierna_1": 3, "cuello": 2}
    rnd = random.Random(7)
    sem = 100
    for nom, bmp in partes:
        n = fracturas.get(nom)
        if not n:
            continue
        sem += 1
        for k, (b, c) in enumerate(_trozos(bmp, n, sem)):
            o = C.desde_bmesh(f"trozo_{nom}_{k}", b, cr, [M["porcelana"], M["porcelana_int"]], suave=True)
            o.parent = raiz
            o.location = c
            o["p0"] = tuple(c)
            d = Vector(c) - Vector((XD, 0.34, 1.0))
            o["v"] = (d.x * 6 + rnd.uniform(-1.4, 1.4), -rnd.uniform(3.0, 9.0) + d.y * 4, rnd.uniform(0.0, 3.8) + d.z * 3)
            o["w"] = tuple(rnd.uniform(-14, 14) for _ in range(3))
            o.scale = (0.0, 0.0, 0.0)
            trozos.append(o)
    # esquirlas finas que brillan
    esq = []
    for i in range(70):
        L = rnd.uniform(0.012, 0.035)
        V = [(0, 0, 0), (L, 0.2 * L, 0), (0.3 * L, -0.25 * L, 0.004), (0.3 * L, 0.0, 0.01)]
        F = [(0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)]
        o = C.objeto(f"esquirla_porc_{i}", V, F, cr, [M["porcelana"]], suave=False, padre=raiz)
        c = Vector((XD + rnd.uniform(-0.15, 0.15), -0.1 + rnd.uniform(-0.1, 0.1), 1.0 + rnd.uniform(-0.2, 0.2)))
        o.location = c
        o["p0"] = tuple(c)
        o["v"] = (rnd.uniform(-2.5, 2.5), -rnd.uniform(1.0, 5.0), rnd.uniform(0.5, 4.0))
        o["w"] = tuple(rnd.uniform(-20, 20) for _ in range(3))
        o.scale = (0.0, 0.0, 0.0)
        esq.append(o)

    # luz suave de relleno dentro de la cabina (como el moderno)
    luz = bpy.data.lights.new("luz_cabina_rigido", "POINT")
    luz.energy = 18.0
    luz.color = (1.0, 0.85, 0.7)
    luz.shadow_soft_size = 0.25
    lo = bpy.data.objects.new("luz_cabina_rigido", luz)
    cr.objects.link(lo)
    lo.parent = raiz
    lo.location = (0.0, 0.35, 1.30)
    # luz de recorte para la porcelana: panel dentro de la cabina, desde el lado del pasajero (no se escapa a la carretera)
    lp = bpy.data.lights.new("luz_porcelana", "AREA")
    lp.shape = "RECTANGLE"
    lp.size, lp.size_y = 0.5, 0.5
    lp.energy = 45.0
    lp.color = (1.0, 0.98, 0.95)
    lpo = bpy.data.objects.new("luz_porcelana", lp)
    cr.objects.link(lpo)
    lpo.parent = raiz
    lpo.location = (-XD * 1.2, -0.05, 1.28)
    lpo.rotation_euler = (Vector((XD, 0.34, 1.1)) - Vector((-XD * 1.2, -0.05, 1.28))).to_track_quat("-Z", "Y").to_euler()

    def anc(nombre, pos):
        e = bpy.data.objects.new("ancla_" + nombre, None)
        cr.objects.link(e)
        e.parent = raiz
        e.location = pos
        return e
    anclas = {"rigido": anc("rigido", (0, 0, 0.7)), "porcelana": anc("porcelana", (XD, 0.25, 0.95))}

    todos = [o for o in cr.all_objects]
    R = dict(raiz=raiz, col=cr, objetos=todos, mani=[mani, cin], trozos=trozos + esq, luz=lo, anclas=anclas, ruedas=ruedas,
             grupos={})
    R["estado"] = estado
    return R


# ---------------------------------------------------------------------------------------------- movimiento
def estado(ms):
    """Estado completo del auto rígido a ms (puro): y de la raíz, temblor, giro de ruedas, maniquí y trozos."""
    s = {"ms": ms}
    if ms < 0:
        y = V0 * (-ms / 1000.0)
        s["y"] = y
        s["rueda"] = -y / A.R_RUEDA
        temblor = 0.0
    else:
        reb = 0.30 * _sm(_r(ms, 10, 150))
        temblor = 0.012 * math.exp(-ms / 12.0) * math.sin(ms * 0.9)
        s["y"] = reb + temblor
        s["rueda"] = 0.0
    s["z"] = 0.0
    s["cabeceo"] = 0.0 if ms < 0 else -0.006 * math.exp(-ms / 25.0)
    s["entero"] = 1.0 if ms < 20 else 0.0
    # el maniquí se va hacia adelante (cinturón estirado) hasta chocar con el volante a los 20 ms
    s["avance"] = 0.0 if ms < 0 else -0.30 * _sm(_r(ms, 0, 20))
    s["inclina"] = 0.0 if ms < 0 else 0.45 * _sm(_r(ms, 0, 20))
    return s


def canales(R, f, s, interp="LINEAR"):
    """Escribe el estado s en claves en el cuadro f."""
    ms = s["ms"]
    raiz = R["raiz"]
    raiz.location = (0.0, s["y"], s["z"])
    raiz.rotation_euler = (s["cabeceo"], 0, 0)
    C.clave(raiz, "location", 1, f, interp)
    C.clave(raiz, "location", 2, f, interp)
    C.clave(raiz, "rotation_euler", 0, f, interp)
    for nombre, piv in R["ruedas"].items():
        piv.rotation_euler[0] = s["rueda"]
        C.clave(piv, "rotation_euler", 0, f, interp)
    ent = 1.0 if s["entero"] > 0.5 else 0.0
    for o in R["mani"]:
        o.scale = (ent, ent, ent) if ent else (0.0, 0.0, 0.0)
        o.location = (0.0, s["avance"], 0.0)
        C.clave(o, "scale", -1, f, "CONSTANT")
        C.clave(o, "location", 1, f, interp)
    tt = max(ms - 20.0, 0.0) / 1000.0
    vis = 0.0 if ms < 20 else 1.0
    for o in R["trozos"]:
        p0 = Vector(o["p0"])
        v = Vector(o["v"])
        w = Vector(o["w"])
        pos = p0 + Vector((0, -0.30, 0)) + v * tt + Vector((0, 0, -4.9 * tt * tt))
        pos.y = max(pos.y, -0.85)
        pos.z = max(min(pos.z, 1.28), 0.30)
        o.location = pos
        o.rotation_euler = (w.x * tt, w.y * tt, w.z * tt)
        o.scale = (vis, vis, vis)
        C.clave(o, "location", -1, f, interp)
        C.clave(o, "rotation_euler", -1, f, interp)
        C.clave(o, "scale", -1, f, "CONSTANT")


def ver(R, visible, f):
    C.ocultar(R["objetos"], f, not visible)
