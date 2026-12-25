"""Extra del video 05, solo para las miniaturas: la cabina del hueco abierta por el frente (corte estilo
Jared Owen) con Betty Lou dentro, flotando mientras cae.

Va en la ficha como "maquinas_extra": ["elevador_miniatura"] y suma una acción:
  "cabina_abierta": esconde el cuerpo cerrado de la cabina del hueco y muestra la cabina abierta con su interior
                    de nogal, la luz del techo y a Betty Lou dentro, de frente a la cámara (-Y).
                    Opcional en la toma: "flotar_z" (m sobre el piso, 0.18), "brazos" (grados, 30), "giro" (grados),
                    "manos_cabeza": true (se agarra la cabeza: IK de la muñeca a las sienes, codos afuera),
                    "sin_techo": true (abierta también por arriba), "adelante": m hacia el frente abierto, "gorra_vuela": [subida m, giro grados].
Suma también la cara "grito" (boca muy abierta, ojos y cejas de terror) a personaje.CARAS.
No toca elevador.py (las firmas del video 5 no cambian).
"""
import math

from mathutils import Vector

from maquinas import contexto
from maquinas import elevador as EL
from maquinas import elevador_comun as E
from maquinas import elevador_hueco as HM
from maquinas import elevador_piso80 as PM

S = {}

import personaje  # noqa: E402  (antes de que desde_ficha arme al personaje: la cara nueva carga sus formas)
personaje.CARAS.setdefault("grito", {
    "eye-left-opened-up": 1.8, "eye-right-opened-up": 1.8,
    "eyebrows-left-inner-up": 1.9, "eyebrows-right-inner-up": 1.9, "eyebrows-left-down": 0.6, "eyebrows-right-down": 0.6,
    "mouth-open": 1.1, "mouth-depression-retraction": 0.6, "neck-platysma": 1.0,
    "nose-left-dilatation": 1.0, "nose-right-dilatation": 1.0})
CABEZA = (0.0, -0.038, 1.353)   # base del hueso head en ejes del rig (medido en la variante mujer_1945)


def _manos_a_la_cabeza(rig):
    """IK de la muñeca (lowerarm02, cadena de 4) a las sienes; el polo saca los codos hacia afuera y adelante."""
    import bpy
    if S.get("ik"):
        return
    col = rig.users_collection[0]
    for lado, sx in (("L", 1), ("R", -1)):
        obj = bpy.data.objects.new("hm_ik_" + lado, None)
        polo = bpy.data.objects.new("hm_polo_" + lado, None)
        for e, off in ((obj, (sx * 0.10, -0.05, 0.05)), (polo, (sx * 0.7, -0.25, -0.1))):
            col.objects.link(e)
            e.parent = rig
            e.location = Vector(CABEZA) + Vector(off)
        ik = rig.pose.bones["lowerarm02." + lado].constraints.new("IK")
        ik.target, ik.pole_target, ik.chain_count, ik.pole_angle = obj, polo, 4, math.radians(-90)
    S["ik"] = True


def _abierta(col, H):
    cab, M = H["cab"], H["M"]
    x, y0, y1, z0, z1 = HM.CAB["x"], HM.CAB["y0"], HM.CAB["y1"], HM.CAB["z0"], HM.CAB["z1"]
    g = 0.045                       # grueso de la pared
    # cuerpo por fuera sin el frente: fondo, lados, techo, piso y el canto del corte
    bms = [E.bm_caja((0, y1 - g / 2, (z0 + z1) / 2), (2 * x, g, z1 - z0), bisel=0.006, seg=1)]
    for sx in (-1, 1):
        bms.append(E.bm_caja((sx * (x - g / 2), (y0 + y1) / 2, (z0 + z1) / 2), (g, y1 - y0, z1 - z0), bisel=0.006, seg=1))
        for j in range(4):   # costillas de los lados, como la cabina cerrada
            yy = y0 + 0.15 + j * (y1 - y0 - 0.3) / 3
            bms.append(E.bm_caja((sx * (x + 0.012), yy, (z0 + z1) / 2), (0.03, 0.05, z1 - z0 - 0.12), bisel=0.006, seg=1))
    bms.append(E.bm_caja((0, (y0 + y1) / 2, z0 + 0.03), (2 * x + 0.04, y1 - y0 + 0.04, 0.07), bisel=0.01, seg=1))
    for xx in (-0.5, 0, 0.5):
        bms.append(E.bm_caja((xx, (y0 + y1) / 2, z0 - 0.04), (0.08, y1 - y0, 0.09), bisel=0.008, seg=1))
    cuerpo = E.desde_bmesh("hm_cuerpo_abierto", E.unir(*bms), col, [M["carro"]], padre=cab, suave=False)
    cuerpo.location = (0, 0, 0)
    techo_ext = PM._caja("hm_techo_ext", col, (0, (y0 + y1) / 2, z1 + 0.02), (2 * x + 0.04, y1 - y0 + 0.04, 0.05),
                         M["carro"], cab, bisel=0.012)
    # canto del corte en naranja suave: se lee como "corte" y separa la cabina del hueco oscuro
    m_canto = E.emisivo("hm_canto", (1.0, 0.45, 0.12), 2.5)
    bms = [E.bm_caja((sx * (x - g / 2), y0, (z0 + z1) / 2), (g + 0.01, 0.012, z1 - z0 + 0.1), seg=1) for sx in (-1, 1)]
    bms += [E.bm_caja((0, y0, zz), (2 * x + 0.04, 0.012, 0.05), seg=1) for zz in (z0 + 0.03, z1 + 0.02)]
    canto = E.desde_bmesh("hm_canto", E.unir(*bms), col, [m_canto], padre=cab, suave=False)
    canto.location = (0, 0, 0)
    # interior de nogal (normales hacia dentro), piso de linóleo, techo con panel de luz
    nogal, nogal_h = E.madera("hm_nogal"), E.madera("hm_nogal_h", eje="X")
    lin = E.mat("hm_linoleo", (0.035, 0.02, 0.015), rug=0.55, coat=0.2)
    yeso = E.mat("hm_yeso", (0.30, 0.26, 0.21), rug=0.9)
    luzm = E.emisivo("hm_techo_luz", E.kelvin(3000), 2.5)
    laton = E.laton("hm_laton", rug=0.2)
    a0, a1, b0, b1, c0, c1 = -(x - g), x - g, y0 + 0.01, y1 - g, z0 + 0.066, z1 - 0.03
    objs = [cuerpo, canto, techo_ext,
            PM._caja("hm_fondo", col, (0, b1 - 0.006, (c0 + c1) / 2), (2 * a1, 0.012, c1 - c0), nogal, cab, bisel=0.0),
            PM._caja("hm_izq", col, (a0 + 0.006, (b0 + b1) / 2, (c0 + c1) / 2), (0.012, b1 - b0, c1 - c0), nogal_h, cab, bisel=0.0),
            PM._caja("hm_der", col, (a1 - 0.006, (b0 + b1) / 2, (c0 + c1) / 2), (0.012, b1 - b0, c1 - c0), nogal_h, cab, bisel=0.0),
            PM._caja("hm_piso", col, (0, (b0 + b1) / 2, c0 + 0.006), (2 * a1, b1 - b0, 0.012), lin, cab, bisel=0.0),
            PM._caja("hm_techo", col, (0, (b0 + b1) / 2, c1 - 0.006), (2 * a1, b1 - b0, 0.012), yeso, cab, bisel=0.0),
            PM._caja("hm_luz_panel", col, (0, (b0 + b1) / 2, c1 - 0.015), (1.0, 0.8, 0.02), luzm, cab, bisel=0.0)]
    bms = [E.bm_cilindro((0, b1 - 0.07, 0.95), 0.02, 1.5, eje="X", lados=16)]
    for sx in (-1, 1):
        bms.append(E.bm_cilindro((sx * (a1 - 0.07), (b0 + b1) / 2 + 0.1, 0.95), 0.02, 1.1, eje="Y", lados=16))
    for zz in (0.12, 0.98, 2.15):   # filetes de latón
        bms.append(E.bm_caja((0, b1 - 0.008, zz), (2 * a1, 0.012, 0.025), bisel=0.003, seg=1))
        for sx in (-1, 1):
            bms.append(E.bm_caja((sx * (a1 - 0.008), (b0 + b1) / 2, zz), (0.012, b1 - b0, 0.025), bisel=0.003, seg=1))
    lat = E.desde_bmesh("hm_laton", E.unir(*bms), col, [laton], padre=cab, suave=False)
    lat.location = (0, 0, 0)
    objs.append(lat)
    # luces: la del techo y un relleno de frente a la cara (la gorra la deja en sombra)
    luces = [E.luz(col, "hm_luz_techo", "AREA", (0, (b0 + b1) / 2, c1 - 0.05), 90.0, E.kelvin(3000), tam=0.9,
                   mira=(0, (b0 + b1) / 2, 0)),
             E.luz(col, "hm_luz_cara", "AREA", (0.0, y0 - 1.4, 1.9), 120.0, E.kelvin(3400), tam=0.8,
                   mira=(0, 0, 1.6))]
    for l in luces:   # posiciones dadas en ejes de la cabina (la cabina no gira)
        l.parent = cab
    return objs, luces


def _acc_cabina_abierta(f0, f1):
    H = EL.S["hueco"]
    toma = contexto.TOMA or {}
    E.ocultar([H["P"]["cuerpo"], H["P"]["remaches"], H["rendija"]], f0, True)
    E.ocultar(S["objs"], f0, False)
    for l in S["luces"]:
        EL._k(l.data, "energy", f0, l["energia_base"] * float(toma.get("luz_dentro", 1.0)), "CONSTANT")
    rig = EL.S.get("rig")
    if rig is None:
        return
    pos = H["cab"].matrix_world.translation + Vector((0.05, -float(toma.get("adelante", 0.0)), float(toma.get("flotar_z", 0.18))))
    EL._k(rig, "location", f0, pos, "CONSTANT")
    EL._k(rig, "rotation_euler", f0, (0, 0, math.radians(float(toma.get("giro", 0)))), "CONSTANT")
    EL._brazos(rig, f0, float(toma.get("brazos", 30)))
    if toma.get("manos_cabeza"):
        _manos_a_la_cabeza(rig)
    # "sin_techo": la cabina abierta también por arriba (se ven los cables cortados justo sobre ella)
    techo = [o for o in S["objs"] if o.name.startswith(("hm_techo", "hm_luz_panel"))]
    techo += [H["P"][k] for k in ("bombilla", "jaula", "caja") if k in H["P"]]
    E.ocultar(techo, f0, bool(toma.get("sin_techo")))
    # "gorra_vuela": [subida en m, giro en grados] — la gorra se le sale volando hacia arriba
    g = EL.S.get("gorra")
    if g is not None:
        if "gorra_base" not in S:
            S["gorra_base"] = (g.location.copy(), g.rotation_euler.copy())
        loc, rot = S["gorra_base"]
        sub, gr = toma.get("gorra_vuela", (0.0, 0.0))
        EL._k(g, "location", f0, loc + Vector((0, sub, 0)), "CONSTANT")   # eje Y del hueso head = hacia arriba
        EL._k(g, "rotation_euler", f0, (rot.x + math.radians(gr), rot.y, rot.z + math.radians(gr * 0.6)), "CONSTANT")


def construir(assets, col):
    H = EL.S.get("hueco")
    if H is None:   # contenedor sin hueco
        return {"anclas": {}, "acciones": {"cabina_abierta": EL._nada}, "resaltar": []}
    objs, luces = _abierta(col, H)
    for l in luces:
        l["energia_base"] = l.data.energy
    S["objs"], S["luces"] = objs, luces
    E.ocultar(objs, 1, True)
    for l in luces:
        EL._k(l.data, "energy", 1, 0.0, "CONSTANT")
    return {"anclas": {}, "acciones": {"cabina_abierta": _acc_cabina_abierta}, "resaltar": []}
