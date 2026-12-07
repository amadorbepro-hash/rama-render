"""Video 01, versión 2 (la que se sube) · escena 3D completa, en los tiempos de la voz v2.

Tiempos: tiempos_v2.json (lo escribe render/scripts/tiempos_escena_v2.py): las líneas de la voz v2 y los
pares (segundo del borrador de 7 min -> segundo de la v2).

Cómo se arma:
- camion_7min (camión, pala, rayos X, luces, cuerpo, descarga) se reusa TAL CUAL, recorriendo sus tiempos:
  su s() se cambia por uno que pasa del tiempo del borrador al de la v2. Así lo que ya estaba
  renderizado en el borrador cae exacto con la voz nueva (y se reusa sin volver a renderizar).
- 30.4-79.1 s: la prueba v2 (actuación y cámaras); lo que va después del inserto se corrió +4.1 s.
- Tomas nuevas (lo que en el borrador era 2D o no existía): cámaras nuevas, y el personaje actúa
  copiando tramos del gancho ya aprobados (mirar a cámara, pararse, ir al borde, agarrarlo).
- Ambientes nuevos para el bloque serio, en el mismo estudio: contenedor de noche y amanecer.
- anclas(): posición en pantalla de cada pieza, cuadro por cuadro, para poner los rótulos junto a ella.
"""
import bisect
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)
import actuacion as A  # noqa: E402
import camion_30s as C  # noqa: E402
import camion_7min as M  # noqa: E402
import personaje  # noqa: E402
import planos as P  # noqa: E402

FPS = 24
_T = json.load(open(os.path.join(AQUI, "tiempos_v2.json"), encoding="utf-8"))
_PV = [a for a, _ in _T["pares"]]
_PN = [b for _, b in _T["pares"]]
FIN_VOZ = max(x["fin"] for x in _T["lineas"])
FIN_3D = FIN_VOZ + 0.6 + 20.0 - 4.4 + 0.5     # pantalla final de 20 s
D = 4.1                                       # lo que se corrió la prueba v2 después del inserto


def s(t):
    return int(round(t * FPS)) + 1


def L(prefijo):
    return next(x["t"] for x in _T["lineas"] if x["texto"].startswith(prefijo))


def R(t):
    """Segundo del borrador de 7 min -> segundo de la v2 (lineal por tramos entre líneas)."""
    if t <= _PV[0]:
        return t
    if t >= _PV[-1]:
        return t + _PN[-1] - _PV[-1]
    i = bisect.bisect_right(_PV, t) - 1
    a0, a1, b0, b1 = _PV[i], _PV[i + 1], _PN[i], _PN[i + 1]
    return b0 + (t - a0) * (b1 - b0) / (a1 - a0)


# ---------------------------------------------------------------- camion_7min con tiempos recorridos
M.s = lambda t: int(round(R(t) * M.FPS)) + 1
M.POSES = [(30.4, 69.25, 11.0, False)] + [p for p in M.POSES if p[0] >= 69.25]
M.FIN_3D = 400.0
_borr = [(79.68, 108.83), (144.45, 155.1), (192.15, 195.48), (205.89, 223.75)]
RAYOS = ([(58.74 + D, 69.71 + D)] + [(R(a), R(b)) for a, b in _borr] +
         [(L("Which is a problem"), L("But first")), (L("Inside the truck, that same"), L("That's our math")),
          (L("Not strength"), L("What helps is being"))])
_junta = []
for a, b in sorted(RAYOS):                  # ventanas pegadas se juntan (si no, la que cierra apaga a la otra)
    if _junta and a <= _junta[-1][1] + 0.1:
        _junta[-1] = (_junta[-1][0], max(b, _junta[-1][1]))
    else:
        _junta.append((a, b))
RAYOS = _junta
M.RAYOS_NUEVOS = RAYOS                      # van a camion_30s, que usa segundos de la v2 (sin recorrer)

# tramos (v2) que salen del render del borrador: ahí van sus cámaras, recorridas
TRAMOS_BORRADOR = [(L("Behind you, the opening"), L("A full packing cycle")), (L("Move one"), L("Some safety rules")),
                   (L("And notice the floor"), L("Which is a problem")), (L("Let's say you missed"), L("It's pushed by")),
                   (L("As the body fills"), L("If you're still in there")), (L("The tailgate unlocks"), L("At the landfill"))]


# ---------------------------------------------------------------- actuación
class Actor2(A.Actor):
    """Actor sobre el personaje que ya armó el gancho (no crea objetos nuevos)."""

    def __init__(self, rig, t_base):
        self.rig = rig
        self.pb = rig.pose.bones
        self.raiz = bpy.data.objects["tipo_cadera"]
        self.objetivos = {l: bpy.data.objects[f"mano_obj_{l}"] for l in "LR"}
        self.ik = {l: next(c for c in self.pb[f"lowerarm02.{l}"].constraints if c.type == "IK") for l in "LR"}
        self.desde(t_base)

    def desde(self, t):
        """Toma como punto de partida la pose que ya hay en el segundo t."""
        curvas = {(fc.data_path, fc.array_index): fc for fc in A._curvas(self.rig.animation_data.action)}
        self.estado = {}
        for h in A.HUESOS:
            ruta = f'pose.bones["{h}"].rotation_euler'
            self.estado[h] = tuple(math.degrees(curvas[(ruta, i)].evaluate(s(t))) if (ruta, i) in curvas
                                   else 0.0 for i in range(3))
        self.base = dict(self.estado)

    def pose(self, t, cambios=None, raiz=None, giro=None):
        if cambios:
            self.estado.update(cambios)
        f = s(t)
        for h, (x, y, z) in self.estado.items():
            b = self.pb[h]
            b.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
            b.keyframe_insert("rotation_euler", frame=f)


def _acciones_personaje(rig):
    ids = [rig, bpy.data.objects["tipo_cadera"], bpy.data.objects["mano_obj_L"], bpy.data.objects["mano_obj_R"]]
    acc = [i.animation_data.action for i in ids if i.animation_data and i.animation_data.action]
    for m in rig.children:
        if m.type == "MESH" and m.data.shape_keys and m.data.shape_keys.animation_data:
            acc.append(m.data.shape_keys.animation_data.action)
    return acc


def copiar(acciones, src0, src1, dst0, sostener=None):
    """Copia (horneado cuadro por cuadro) lo que pasa en [src0, src1] del gancho a partir de dst0.
    Las llaves que ya había en ese tramo se quitan; la última se sostiene hasta `sostener` (s, v2)."""
    n = s(src1) - s(src0)
    f0 = s(dst0)
    fin = s(sostener) if sostener else f0 + n
    for acc in acciones:
        for fc in A._curvas(acc):
            vals = [fc.evaluate(s(src0) + i) for i in range(n + 1)]
            antes, despues = fc.evaluate(f0 - 1), fc.evaluate(fin + 1)
            for k in [k for k in fc.keyframe_points if f0 - 1.5 <= k.co.x <= fin + 1.5][::-1]:
                fc.keyframe_points.remove(k)
            # lo de antes y lo de después se quedan como estaban (el cambio cae justo en el corte)
            fc.keyframe_points.insert(f0 - 1, antes, options={"FAST"}).interpolation = "CONSTANT"
            for i, v in enumerate(vals):
                k = fc.keyframe_points.insert(f0 + i, v, options={"FAST"})
                k.interpolation = "LINEAR"
            fc.keyframe_points.insert(fin, vals[-1], options={"FAST"}).interpolation = "CONSTANT"
            fc.keyframe_points.insert(fin + 1, despues, options={"FAST"}).interpolation = "LINEAR"
            fc.update()


def respirar(rig, tramos, rpm=26, amp=1.6):
    ruta = 'pose.bones["spine02"].rotation_euler'
    fc = next(f for f in A._curvas(rig.animation_data.action) if f.data_path == ruta and f.array_index == 0)
    for t0, t1 in tramos:
        g = fc.modifiers.new("FNGENERATOR")
        g.function_type = "SIN"
        g.amplitude = math.radians(amp)
        g.phase_multiplier = 2 * math.pi * rpm / 60 / FPS
        g.use_additive = True
        g.use_restricted_range = True
        g.frame_start, g.frame_end = s(t0), s(t1)
        g.blend_in = g.blend_out = 6


def actuar_prueba(rig):
    """La actuación de la prueba v2 (aprobada), con lo de después del inserto corrido D segundos."""
    a = Actor2(rig, 11.0)
    base = dict(a.estado)
    a.pose(30.6, {})
    a.pose(31.6, {"head": (-12, -28, 0), "neck02": (0, -8, 0)})
    a.pose(33.4, {"head": (-10, 24, 0), "neck02": (0, 8, 0)})
    a.pose(35.2, {"head": base["head"], "neck02": base["neck02"]})
    a.pose(47.9, {})
    a.pose(48.9, {"head": (-32, 35, 0), "neck02": (-10, 15, 0), "spine02": (6, 22, 0), "spine03": (10, 4, 0)})
    a.pose(50.3, {"head": (-38, 40, 0)})
    a.pose(51.1, {"clavicle.L": (0, 0, 16), "clavicle.R": (0, 0, -16), "head": (-24, 28, 0)})  # respingo
    a.pose(52.4, {"clavicle.L": base["clavicle.L"], "clavicle.R": base["clavicle.R"], "head": (-16, 12, 0),
                  "neck02": (-4, 5, 0), "spine02": (12, 8, 0)})
    a.pose(58.9 + D, {})
    a.pose(60.0 + D, {"spine03": (24, 0, 0), "spine02": (20, 0, 0), "head": (-20, -6, 0), "neck02": (-4, 0, 0)})
    a.pose(69.5 + D, {})
    a.pose(70.4 + D, {"head": (-8, 0, 0), "neck02": (0, 0, 0)})
    a.pose(71.6 + D, {"head": (-38, 0, 0), "neck02": (-8, 0, 0)})
    a.pose(72.9 + D, {"neck02": (-2, 0, 0), "head": (-34, 0, 0)})
    a.pose(73.15 + D, {"neck02": (-8, 0, 0), "head": (-38, 0, 0)})
    a.pose(74.2 + D, {})
    a.caras([
        (30.4, "miedo", 0.8, 0.05), (31.6, "confundido", 0.6, 0.4), (35.0, "miedo", 0.8, 0.4),
        (48.9, "alerta", 0.9, 0.25), (50.6, "miedo", 1.0, 0.5), (51.1, "sorpresa", 0.7, 0.08),
        (52.2, "miedo", 1.0, 0.4), (60.0 + D, "terror", 0.7, 0.5), (69.8 + D, "miedo", 0.7, 0.1),
        (71.4 + D, "seco", 1.0, 0.3), (72.6 + D, "miedo_contenido", 1.0, 0.25), (74.2 + D, "miedo_contenido", 1.0, 0.1),
    ])
    a.mirada([
        (30.4, 0, 0), (31.45, 0, -22), (33.25, 0, 20), (35.0, 0, 0), (48.7, 26, 20), (50.1, 28, 24),
        (51.0, 10, 0), (59.8 + D, -6, -4), (69.8 + D, -12, 0), (71.35 + D, 0, 0), (74.2 + D, 0, 0),
    ])


def actuar_nuevo(rig):
    """Tomas nuevas: el personaje mira hacia la caja; ayuda; la respuesta."""
    acc = _acciones_personaje(rig)
    # "That's our math...": voltea por encima del hombro hacia la caja (está atrás de él)
    t = L("That's our math")
    a = Actor2(rig, t - 0.1)
    a.pose(t + 0.2, {})
    a.pose(t + 1.1, {"head": (-8, 62, 0), "neck02": (0, 18, 0), "spine02": (0, 24, 0), "spine03": (4, 8, 0)})
    a.pose(t + 3.6, {"head": (-14, 70, 0)})
    a.pose(L("And the truck itself") - 0.2, {})
    # lo que sí ayuda: "So, back to the hopper" = el "So." del gancho; "Not strength" = el terror del
    # gancho ante la pala; "What helps is being noticed" = se para, va al borde y lo agarra
    copiar(acc, 12.0, 14.0, L("So, back to the hopper"), sostener=L("Not strength") - 0.05)
    copiar(acc, 19.5, 19.5 + (L("What helps is being") - L("Not strength")), L("Not strength"))
    copiar(acc, 14.0, 16.62, L("What helps is being"), sostener=L("Remember: there's a stop") - 0.05)
    # la respuesta: "So." mira a cámara; "In the hopper, about fifteen seconds" se para y va al borde;
    # "After that, it's not up to you anymore": se queda agarrado y la pala baja detrás
    copiar(acc, 12.0, 13.6, L("So. How long would you last"), sostener=L("In the hopper, about") - 0.05)
    copiar(acc, 14.0, 17.3, L("In the hopper, about"), sostener=L("And the man I promised"))
    respirar(rig, [(L("So, back to the hopper"), L("Remember: there's a stop")),
                   (L("So. How long would you last"), L("And the man I promised"))])
    # la pala: en "Not strength" baja como en el gancho; en "After that" baja detrás de él
    piv = bpy.data.objects["pala_pivote"]
    copiar([piv.animation_data.action], 19.5, 19.5 + (L("What helps is being") - L("Not strength")),
           L("Not strength"), sostener=L("What helps is being") - 0.05)
    copiar([piv.animation_data.action], 19.5, 19.5 + (L("And the man I promised") - L("After that, it's")),
           L("After that, it's"), sostener=L("And the man I promised") - 0.05)
    # visible donde actúa (camion_7min lo esconde desde la descarga)
    for o in [o for o in rig.children_recursive if o.type == "MESH"]:
        for t, v in ((L("So, back to the hopper"), False), (L("Remember: there's a stop"), True),
                     (L("So. How long would you last"), False), (L("And the man I promised"), True)):
            o.hide_render = v
            o.keyframe_insert("hide_render", frame=s(t))
        M._constantes(o, "hide_render")


# ---------------------------------------------------------------- después de la descarga
def regresar_camion():
    """La compuerta baja, el eyector regresa y la masa desaparece antes de 'And the gas it makes'."""
    t = L("And the gas it makes")
    b = bpy.data.objects["bisagra_compuerta"]
    P._llaves(b, "rotation_euler", [(t - 3.0, (math.radians(80), 0, 0)), (t - 0.5, (0, 0, 0))])
    ey = M._raiz_camion("descarga _3")
    fc = ey.animation_data.action
    lejos = ey.location.copy()
    bpy.context.scene.frame_set(s(t - 3.0))
    lejos = ey.location.copy()
    bpy.context.scene.frame_set(s(30.0))
    cerca = ey.location.copy()
    P._llaves(ey, "location", [(t - 3.0, lejos), (t - 0.5, cerca)])
    masa = bpy.data.objects.get("masa_basura")
    if masa:
        masa.hide_render = False
        masa.keyframe_insert("hide_render", frame=s(t - 3.0))
        masa.hide_render = True
        masa.keyframe_insert("hide_render", frame=s(t - 2.9))
        M._constantes(masa, "hide_render")
    del fc


# ---------------------------------------------------------------- ambientes del bloque serio
CONTENEDOR = Vector((-7.0, 6.0, 0.0))


def _material(nombre, color, rugosidad=0.6, metal=0.2):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rugosidad
    bsdf.inputs["Metallic"].default_value = metal
    return m


def contenedor():
    """Contenedor de basura de calle (tipo europeo, 2 tapas), hecho con cajas."""
    verde = _material("contenedor_verde", (0.05, 0.16, 0.09), 0.55, 0.3)
    negro = _material("contenedor_tapa", (0.02, 0.02, 0.022), 0.4, 0.0)
    goma = _material("contenedor_rueda", (0.01, 0.01, 0.01), 0.8, 0.0)
    raiz = bpy.data.objects.new("contenedor", None)
    bpy.context.scene.collection.objects.link(raiz)
    raiz.location = CONTENEDOR
    raiz.rotation_euler = (0, 0, math.radians(25))
    partes = []

    def caja(n, loc, dim, mat, rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
        o = bpy.context.active_object
        o.name = n
        o.scale = dim
        o.data.materials.append(mat)
        bev = o.modifiers.new("bisel", "BEVEL")
        bev.width, bev.segments = 0.025, 2
        o.parent = raiz
        partes.append(o)
        return o

    caja("cont_cuerpo", (0, 0, 0.78), (1.9, 1.15, 1.18), verde)
    caja("cont_borde", (0, 0, 1.38), (1.98, 1.22, 0.06), verde)
    caja("cont_tapa1", (-0.48, 0.02, 1.47), (0.95, 1.24, 0.05), negro, (math.radians(-6), 0, 0))
    caja("cont_tapa2", (0.48, -0.05, 1.5), (0.95, 1.24, 0.05), negro, (math.radians(-14), 0, 0))
    caja("cont_barra", (0, -0.62, 1.05), (1.7, 0.06, 0.06), verde)
    for x in (-0.8, 0.8):
        for y in (-0.45, 0.45):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=0.07, location=(x, y, 0.1),
                                                rotation=(0, math.radians(90), 0))
            o = bpy.context.active_object
            o.data.materials.append(goma)
            o.parent = raiz
    return raiz


def _luz(nombre, tipo, loc, energia, color, rot=(0, 0, 0), tamano=None):
    d = bpy.data.lights.new(nombre, tipo)
    d.color = color
    if tamano and tipo == "SPOT":
        d.spot_size = math.radians(tamano)
        d.spot_blend = 0.6
    o = bpy.data.objects.new(nombre, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    return o, energia


def _ventanas_luz(o, energia, ventanas):
    d = o.data
    claves = [(0.0, 0.0)]
    for a, b in ventanas:
        claves += [(a - 0.05, 0.0), (a, energia), (b, energia), (b + 0.05, 0.0)]
    for t, v in claves:
        d.energy = v
        d.keyframe_insert("energy", frame=s(t))


def _atenuar(ventanas, factor):
    """Baja las luces del estudio (las que no están animadas) dentro de las ventanas."""
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        d = o.data
        if d.animation_data and d.animation_data.action:
            continue
        e = d.energy
        for a, b in ventanas:
            for t, v in ((a - 0.05, e), (a, e * factor), (b, e * factor), (b + 0.05, e)):
                d.energy = v
                d.keyframe_insert("energy", frame=s(t))
        d.energy = e
        if d.animation_data and d.animation_data.action:
            for fc in A._curvas(d.animation_data.action):
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"


_VENTANAS_LUZ = []   # (desde, hasta, factor) para el mundo (foto 360°) y el domo/piso del estudio
_BASE = {}


def _luz_del_mundo(sc, *_):
    """Cada cuadro: baja la luz del mundo y del estudio en la noche, el amanecer y el final.
    (El perfil 'estudio' se aplica después de armar la escena, por eso va en un handler.)"""
    t = (sc.frame_current - 1) / FPS
    f = next((k for a, b, k in _VENTANAS_LUZ if a <= t < b), 1.0)
    nodos = []
    if sc.world and sc.world.node_tree:
        nodos += [("mundo", n) for n in sc.world.node_tree.nodes if n.type == "BACKGROUND"]
    for nombre in ("domo_estudio", "piso_estudio"):
        m = bpy.data.materials.get(nombre)
        if m and m.node_tree:
            nodos += [(nombre, n) for n in m.node_tree.nodes if n.type == "EMISSION"]
    for dueño, n in nodos:
        clave = (dueño, n.name)
        if clave not in _BASE:
            _BASE[clave] = n.inputs["Strength"].default_value
        n.inputs["Strength"].default_value = _BASE[clave] * f


def ambientes():
    noche = [(L("People really do end up"), L("In one year")), (L("So, if you ever need"), L("So. How long would you"))]
    alba = [(L("And between 2012"), L("In California in 2004"))]
    final = [(L("I'm going to go wash"), FIN_3D + 1)]
    # primero se bajan las luces que ya había (las nuevas no se tocan)
    _atenuar(noche, 0.08)
    _atenuar(alba, 0.3)
    _atenuar(final, 0.25)
    _VENTANAS_LUZ[:] = [(a, b, 0.1) for a, b in noche] + [(a, b, 0.4) for a, b in alba] +         [(a, b, 0.3) for a, b in final]
    bpy.app.handlers.frame_change_pre.append(_luz_del_mundo)
    raiz = contenedor()
    for o in raiz.children:
        for t, v in [(0.0, True)] + [x for a, b in noche for x in ((a, False), (b, True))]:
            o.hide_render = v
            o.keyframe_insert("hide_render", frame=s(t))
        M._constantes(o, "hide_render")
    farola, e = _luz("farola", "SPOT", CONTENEDOR + Vector((1.2, 1.0, 5.5)), 4000, (1.0, 0.72, 0.42),
                     rot=(math.radians(14), math.radians(10), 0), tamano=55)
    _ventanas_luz(farola, e, noche)
    luna, e = _luz("luna", "SUN", (0, 0, 10), 0.35, (0.55, 0.65, 1.0), rot=(math.radians(55), 0, math.radians(-30)))
    _ventanas_luz(luna, e, noche)
    sol, e = _luz("amanecer", "SUN", (0, 0, 10), 14.0, (1.0, 0.58, 0.32), rot=(math.radians(80), 0, math.radians(125)))
    _ventanas_luz(sol, e, alba)
    # destello de la pared eyectora (en la oscuridad, sin explicar)
    t = L("Which is a problem") + 2.6
    fl, _ = _luz("destello", "POINT", (0, -3.4, 2.8), 0, (0.6, 0.9, 1.0))
    for tt, v in ((t - 0.1, 0), (t, 4000), (t + 0.25, 600), (t + 0.9, 0)):
        fl.data.energy = v
        fl.data.keyframe_insert("energy", frame=s(tt))


# ---------------------------------------------------------------- cámaras
def camaras():
    sc = bpy.context.scene
    cab = bpy.data.objects["obj_cabeza"]
    V = Vector
    tolva, salida = (0.13, 3.0, 1.45), (0.13, 3.84, 1.8)
    cil = P._cilindro()
    c = M._cam
    k = tuple(CONTENEDOR)
    k = (k[0], k[1], 0.8)
    lista = [
        # 1. la tolva (prueba v2)
        c("v_orbita", 30.4, 32.71, (8.5, 10.5, 3.9), (7.0, 11.4, 3.8), (0, -1.2, 2.0), 28),
        c("v_atras", 32.71, 36.44, (2.6, 13.0, 3.1), (1.9, 10.8, 2.8), (0, 3.4, 1.9), 30),
        c("v_lado", 36.44, 42.63, (10.0, -8.0, 2.7), (10.0, -3.5, 2.9), (0, -3.0, 2.4), 30),
        c("v_caja", 42.63, 48.09, (8.0, -1.8, 7.6), (7.2, -0.6, 7.0), (0, -1.3, 2.8), 26),
        c("v_tolva", 48.09, 53.0, (1.7, 6.0, 4.5), (1.15, 5.3, 4.05), tolva, 30, 5.6, True),
        c("v_inserto", 53.0, 58.74 + D, (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("v_rx_packer", 58.74 + D, 61.1 + D, (9.2, 0.8, 3.7), (8.8, 2.1, 3.55), (0, 2.4, 2.8), 30),
        c("v_rx_cil", 61.1 + D, 63.46 + D, cil + V((6.6, -2.2, 1.0)), cil + V((6.2, -0.3, 0.9)), cil, 32),
        c("v_rx_bomba", 63.46 + D, 69.71 + D, cil + V((-5.6, 1.2, 2.6)), cil + V((-5.0, 3.2, 2.1)), cil, 34),
        c("v_seco", 69.71 + D, 79.09, (0.22, 4.02, 1.88), (0.19, 3.86, 1.82), cab, 50, 2.8, True),
    ]
    # tomas del borrador (recorridas), solo dentro de los tramos que se reusan
    borr = [
        ("e_boca", 69.25, 73.8, (0.9, 8.6, 2.3), (0.6, 6.8, 2.1), salida, 35),
        ("e_boca2", 73.8, 76.37, (0.75, 5.4, 2.45), (0.6, 5.1, 2.4), cab, 40, 4, True),
        ("e_tiempo", 76.37, 79.68, (0.35, 4.25, 2.6), (0.3, 4.1, 2.55), cab, 55, 2.8, True),
        ("c_rx_orbita", 79.68, 85.48, (7.0, 6.5, 3.7), (5.4, 8.5, 3.4), (0, 2.6, 2.2), 30),
        ("c_rx_encima", 85.48, 89.33, (6.6, 3.3, 3.1), (6.3, 2.9, 3.0), (0, 2.6, 2.6), 30),
        ("c_rx_baja", 89.33, 93.87, (9.6, 2.3, 3.0), (9.4, 2.7, 3.0), (0, 2.6, 2.5), 30),
        ("c_rx_barre", 93.87, 99.14, (7.4, 7.6, 4.1), (8.0, 6.6, 4.0), (0, 2.3, 2.5), 28),
        ("c_rx_empuja", 99.14, 104.13, (9.6, 1.3, 3.3), (9.4, 2.0, 3.3), (0, 1.8, 2.8), 30),
        ("c_rx_vuelve", 104.13, 108.83, (7.6, 5.6, 5.6), (7.1, 5.0, 5.4), (0, 2.4, 2.8), 30),
        ("c_controles", 108.83, 115.23, (2.9, 6.0, 1.7), (2.5, 5.6, 1.75), (1.4, 3.6, 1.6), 32),
        ("c_nadie", 115.23, 118.65, (0.22, 3.98, 1.86), (0.19, 3.88, 1.83), cab, 45, 2.8, True),
        ("c_rx_piso", 144.45, 150.05, (7.6, 1.8, 1.7), (7.6, 2.4, 1.7), (0, 2.1, 1.5), 32),
        ("c_rx_piso2", 150.05, 155.1, (5.0, 6.0, 2.3), (4.6, 5.5, 2.1), (0, 2.6, 1.3), 30),
    ]
    h = M._cabeza_en(200.0)
    h2 = M._cabeza_en(240.0)
    borr += [
        ("b_rx_entra", 192.15, 195.48, (6.6, -0.6, 3.1), (6.3, -0.1, 3.0), h, 32),
        ("b_dentro", 195.48, 200.28, (-1.1, h.y + 0.95, 3.15), (-1.0, h.y + 0.8, 3.1), cab, 22, 2.8, True),
        ("b_ola", 200.28, 205.89, (1.1, h.y - 1.9, 3.5), (1.0, h.y - 1.7, 3.4), (0.13, h.y + 0.9, 2.6), 20),
        ("b_rx_eyector", 205.89, 214.84, (8.2, -1.6, 3.3), (8.0, -1.0, 3.3), (0, -1.4, 2.8), 28),
        ("b_rx_cede", 214.84, 223.75, (6.2, -4.8, 6.2), (5.6, -3.6, 5.9), (0, -1.0, 2.6), 30),
        ("b_cara", 223.75, 229.75, h + V((0.15, 0.8, 0.05)), h + V((0.12, 0.66, 0.04)), cab, 45, 2.8, True),
        ("b_medio", 229.75, 238.59, h + V((1.05, 0.85, 0.75)), h + V((0.95, 0.65, 0.6)), cab, 24, 4, True),
        ("b_final", 238.59, 242.93, h2 + V((0.05, 0.95, 0.0)), h2 + V((0.05, 0.8, 0.0)), cab, 50, 2.8, True),
        ("d_lejos", 242.93, 250.47, (10.5, 13.5, 6.0), (9.5, 12.5, 5.6), (0, 1.0, 2.2), 30),
        ("d_lado", 250.47, 256.32, (12.5, 3.5, 3.3), (12.5, 5.5, 3.1), (0, 4.0, 2.0), 28),
        ("d_masa", 256.32, 259.58, (3.6, 11.8, 1.5), (3.1, 10.8, 1.7), (0, 6.2, 1.2), 28),
    ]
    for nombre, t0, t1, *resto in borr:
        a, b = R(t0), R(t1)
        if any(x0 - 0.05 <= a < x1 for x0, x1 in TRAMOS_BORRADOR):
            lista.append(c("r_" + nombre, a, b, *resto))
        else:  # empieza en un inserto: igual se pone para que el tramo reusado tenga su cámara
            for x0, x1 in TRAMOS_BORRADOR:
                if a < x0 < b:
                    lista.append(c("r_" + nombre, x0, b, *resto))
    # tomas nuevas
    est = L("Even the workers'")
    solo = L("You are not on the steps")
    lista += [
        c("n_insertos", L("A full packing cycle"), L("Move one"), (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("n_insertos2", L("Some safety rules"), est, (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("n_estribo", est, solo, (3.4, 7.4, 1.0), (2.6, 6.5, 1.15), (1.0, 4.0, 0.75), 32),
        c("n_solo", solo, L("And notice the floor"), (0.9, 6.2, 3.3), (1.7, 9.6, 4.7), tolva, 35),
        c("n_rx_flash", L("Which is a problem"), L("But first"), (8.2, -1.8, 3.3), (7.7, -0.6, 3.2), (0, -1.6, 2.8), 28),
        c("n_insertos3", L("But first"), L("Inside the truck, that same"), (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("n_rx_caja", L("Inside the truck, that same"), L("Take a twenty"), (7.4, -6.2, 4.6), (7.9, -3.0, 4.2),
          (0, -1.3, 2.4), 30),
        c("n_rx_caja2", L("Take a twenty"), L("That's our math"), (-7.0, -2.4, 5.6), (-6.4, -0.4, 5.0),
          (0, -1.0, 2.4), 30),
        c("n_mira_caja", L("That's our math"), L("And the truck itself"), (1.1, 4.7, 2.6), (-0.7, 4.5, 2.5), cab, 40,
          3, True),
        c("n_insertos4", L("And the truck itself"), L("Let's say you missed"), (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("n_insertos5", L("If you're still in there"), L("The tailgate unlocks"), (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("n_insertos6", L("At the landfill"), L("And the gas it makes"), (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("n_vacio", L("And the gas it makes"), L("And then the truck goes"), (11.5, 12.5, 5.2), (9.0, 14.2, 4.6),
          (0, 0, 2.0), 30),
        c("n_regresa", L("And then the truck goes"), L("So, back to the hopper"), (9.2, -9.0, 1.6), (8.2, -11.2, 1.9),
          (0, -2.0, 1.8), 30),
        c("n_h_cara", L("So, back to the hopper"), L("Not strength"), (0.22, 4.02, 1.88), (0.19, 3.88, 1.83), cab, 50,
          2.8, True),
        c("n_h_rx", L("Not strength"), L("What helps is being"), (9.6, 2.3, 3.0), (9.3, 2.9, 3.0), (0, 2.6, 2.5), 30),
        c("n_h_borde", L("What helps is being"), L("Remember: there's a stop"), (0.7, 7.6, 2.4), (0.45, 6.5, 2.3),
          salida, 35),
        c("n_h_controles", L("Remember: there's a stop"), L("Now, the serious part"), (2.9, 6.0, 1.7),
          (2.5, 5.6, 1.75), (1.4, 3.6, 1.6), 32),
        c("n_negro", L("Now, the serious part"), L("People really do end up"), (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("n_contenedor", L("People really do end up"), L("In one year"), (-3.4, 9.6, 1.7), (-4.1, 8.6, 1.5), k, 35),
        c("n_insertos7", L("In one year"), L("And between 2012"), (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("n_alba", L("And between 2012"), L("Most of those deaths"), (12.5, 9.0, 2.2), (12.0, 9.6, 2.2),
          (0, 0, 1.8), 32),
        c("n_alba2", L("Most of those deaths"), L("In California in 2004"), (-10.0, -6.0, 1.4), (-10.0, -6.8, 1.5),
          (0, -1.0, 2.0), 32),
        c("n_tolva_vacia", L("In California in 2004"), L("The investigators'"), (0.5, 8.6, 2.6), (0.3, 6.4, 2.3),
          tolva, 35),
        c("n_tolva_vacia2", L("The investigators'"), L("So, if you ever need"), (2.8, 5.8, 4.4), (2.4, 5.2, 4.0),
          (0.13, 3.0, 1.3), 30),
        c("n_contenedor2", L("So, if you ever need"), L("So. How long would you"), (-4.6, 7.4, 1.3), (-1.4, 11.6, 2.5),
          k, 35),
        c("n_r_cara", L("So. How long would you"), L("In the hopper, about"), (0.22, 4.02, 1.88), (0.19, 3.86, 1.82),
          cab, 50, 2.8, True),
        c("n_r_sale", L("In the hopper, about"), L("After that, it's"), (0.9, 8.6, 2.3), (0.6, 6.8, 2.1), salida, 35),
        c("n_r_pala", L("After that, it's"), L("And the man I promised"), (3.6, 4.4, 2.6), (3.3, 4.8, 2.4),
          (0.13, 3.3, 2.0), 30),
        c("n_insertos8", L("And the man I promised"), L("I'm going to go wash"), (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),
        c("n_final", L("I'm going to go wash"), FIN_3D, (6.0, 12.0, 3.0), (10.5, 25.0, 6.5), (0, 0, 1.8), 30),
    ]
    for t, cam in lista:
        m = sc.timeline_markers.new(cam.name[4:] + f"_{t:.2f}", frame=s(t))
        m.camera = cam
    sc.frame_set(1)


# ---------------------------------------------------------------- piezas para los rótulos
def _centro(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return sum(pts, Vector()) / len(pts)


def puntos_piezas():
    """Punto 3D de cada pieza que lleva rótulo (se miden sobre el camión ya armado)."""
    mallas = [o for o in bpy.data.collections["camion"].all_objects if o.type == "MESH"]
    pts = [o.matrix_world @ Vector(c) for o in mallas for c in o.bound_box]
    ymin = min(p.y for p in pts)
    zmax = max(p.z for p in pts)
    return {
        "cab": Vector((0.0, ymin + 1.1, zmax * 0.62)),
        "body": Vector((0.0, (ymin + 2.4 + 1.8) / 2 + 0.4, zmax * 0.7)),
        "hopper": Vector((0.13, 3.0, 1.6)),
        "packer": A.PIVOTE_PALA.copy(),
        "cylinders": P._cilindro(),
        "exit": Vector((0.13, 3.84, 1.8)),
        "ejector": Vector((0.0, -1.4, 2.8)),
        "steps": Vector((1.0, 4.0, 0.75)),
        "controls": Vector((1.4, 3.6, 1.6)),
        "container": CONTENEDOR + Vector((0, 0, 1.0)),
    }


def anclas(ruta, t0=30.4, t1=None):
    """Guarda, por cuadro, dónde cae cada pieza en pantalla (x, y de 0 a 1 desde arriba a la izquierda)."""
    t1 = t1 or FIN_3D
    sc = bpy.context.scene
    piezas = puntos_piezas()
    marcas = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    datos = {"fps": FPS, "piezas": {k: list(v) for k, v in piezas.items()}, "cuadros": {}}
    for f in range(s(t0), s(t1) + 1):
        sc.frame_set(f)
        cam = [m for m in marcas if m.frame <= f][-1].camera
        fila = {"cam": cam.name}
        for k, p in piezas.items():
            v = world_to_camera_view(sc, cam, p)
            fila[k] = [round(v.x, 4), round(1 - v.y, 4), round(v.z, 2)]
        datos["cuadros"][f] = fila
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(datos, fh)


# ---------------------------------------------------------------- todo
_vida_original = M.vida


def _vida_y_actuacion(rig):
    actuar_prueba(rig)
    _vida_original(rig)


M.vida = _vida_y_actuacion
M.camaras = lambda: None


def armar(assets):
    sc = M.armar(assets)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    regresar_camion()
    actuar_nuevo(rig)
    ambientes()
    camaras()
    sc.frame_start, sc.frame_end = 1, s(FIN_3D)
    return sc


if __name__ == "__main__" and "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    armar(args[0])
    if len(args) > 1:
        bpy.ops.wm.save_as_mainfile(filepath=args[1])
