"""Actuación del personaje en la prueba de 30 s (v3).

- El cuerpo se anima por "poses" en segundos: cada pose guarda TODOS los huesos animados, así
  que entre dos poses el cuerpo se mueve con suavidad y nunca se queda a medias.
- Las manos que tocan algo (piso, borde, cara, rodillas) usan cinemática inversa (IK): un
  objetivo fijo en el mundo y el brazo se acomoda solo. Los dedos se cierran al agarrar.
- Caras del arco aprobado (personaje.CARAS) con transiciones, parpadeos irregulares, mirada
  que se adelanta a la cabeza, respiración y un temblor mínimo para que nunca esté congelado.

Medidas de la tolva (rayos sobre el camión agrandado, metros de la escena):
  piso de basura z~1.0-1.2 entre y=2.3 y 3.4; paredes x=+-1.39; borde trasero arriba
  z~1.75 en y~3.84; pared del frente (panel) en y~1.8-2.2. El personaje mira hacia +Y.
"""
import math

import bpy
from mathutils import Vector

import personaje

FPS = 24
BORDE = (3.84, 1.76)  # (y, z) de donde se agarra el borde trasero
PIVOTE_PALA = Vector((0.0, 2.47, 3.32))

HUESOS = ["spine03", "spine02", "spine01", "neck02", "head", "clavicle.L", "clavicle.R",
          "upperarm01.L", "upperarm01.R", "lowerarm01.L", "lowerarm01.R", "wrist.L", "wrist.R",
          "upperleg01.L", "upperleg01.R", "lowerleg01.L", "lowerleg01.R", "foot.L", "foot.R"]
DEDOS = [f"finger{d}-{f}" for d in range(1, 6) for f in (1, 2, 3)]


def s(seg):
    return int(round(seg * FPS)) + 1


class Actor:
    def __init__(self, rig):
        self.rig = rig
        self.pb = rig.pose.bones
        for b in self.pb:
            b.rotation_mode = "XYZ"
        sc = bpy.context.scene
        self.raiz = bpy.data.objects.new("tipo_cadera", None)
        sc.collection.objects.link(self.raiz)
        rig.parent = self.raiz
        rig.location = (0, 0, -0.9)
        rig.rotation_euler = (0, 0, math.pi)  # MPFB mira a -Y; así mira a +Y (hacia la salida)
        # brazos abajo, como en personaje.construir (pose base)
        self.estado = {h: (0.0, 0.0, 0.0) for h in HUESOS}
        self.estado["upperarm01.L"] = (0.0, 70.0, 0.0)
        self.estado["upperarm01.R"] = (0.0, -70.0, 0.0)
        self.objetivos, self.ik = {}, {}
        for lado in "LR":
            self._preparar_ik(lado)

    # ------------------------------------------------------------ cuerpo
    def pose(self, t, cambios=None, raiz=None, giro=None):
        """Clave de cuerpo en el segundo t. `cambios`: {hueso: (x,y,z) grados}."""
        if cambios:
            self.estado.update(cambios)
        f = s(t)
        for h, (x, y, z) in self.estado.items():
            b = self.pb[h]
            b.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
            b.keyframe_insert("rotation_euler", frame=f)
        if raiz is not None:
            self.raiz.location = raiz
        if giro is not None:
            self.raiz.rotation_euler = tuple(math.radians(v) for v in giro)
        self.raiz.keyframe_insert("location", frame=f)
        self.raiz.keyframe_insert("rotation_euler", frame=f)

    # ------------------------------------------------------------ manos
    def _preparar_ik(self, lado):
        sc = bpy.context.scene
        obj = bpy.data.objects.new(f"mano_obj_{lado}", None)
        obj.empty_display_size = 0.05
        sc.collection.objects.link(obj)
        polo = bpy.data.objects.new(f"codo_polo_{lado}", None)
        sc.collection.objects.link(polo)
        polo.parent = self.raiz
        signo = 1 if lado == "L" else -1
        # El personaje mira a +Y de la raíz; su izquierda (.L) queda en -X de la raíz.
        polo.location = (-signo * 0.8, -0.6, 0.4)
        c = self.pb[f"lowerarm02.{lado}"].constraints.new("IK")
        c.target = obj
        c.pole_target = polo
        c.pole_angle = math.radians(-90)
        c.chain_count = 4
        c.influence = 0.0
        self.objetivos[lado], self.ik[lado] = obj, c

    def agarra(self, lado, t0, t1, punto, entra=0.25, sale=0.3, cerrar=1.0):
        """La mano `lado` llega a `punto` en t0, se queda hasta t1 y se suelta."""
        obj, c = self.objetivos[lado], self.ik[lado]
        obj.location = punto
        for t in (t0 - entra, t0, t1, t1 + sale):
            obj.keyframe_insert("location", frame=s(t))
        for t, v in ((t0 - entra - 0.01, 0.0), (t0, 1.0), (t1, 1.0), (t1 + sale, 0.0)):
            c.influence = v
            c.keyframe_insert("influence", frame=s(t))
        self.dedos(lado, t0 - entra, 0.15)
        self.dedos(lado, t0, cerrar)
        self.dedos(lado, t1, cerrar)
        self.dedos(lado, t1 + sale, 0.15)

    def dedos(self, lado, t, cierre):
        """Cierra los dedos (0 abierta, 1 puño). El pulgar se cierra menos."""
        for d in DEDOS:
            b = self.pb.get(f"{d}.{lado}")
            if b is None:
                continue
            ang = math.radians(75 if not d.startswith("finger1") else 35) * cierre
            if d.endswith("-1"):
                ang *= 0.7
            b.rotation_euler = (ang * SIGNO_DEDOS, 0, 0)
            b.keyframe_insert("rotation_euler", frame=s(t))

    def mano_libre(self, lado, t):
        c = self.ik[lado]
        c.influence = 0.0
        c.keyframe_insert("influence", frame=s(t))

    # ------------------------------------------------------------ cara y ojos
    def caras(self, arco):
        """arco: [(t, cara, fuerza, transición_s)]. Cada cara se sostiene hasta la siguiente."""
        previa = None
        for t, nombre, fuerza, trans in arco:
            if previa:
                personaje.cara(self.rig, previa[0], previa[1], cuadro=s(t - trans), ojos=False)
            personaje.cara(self.rig, nombre, fuerza, cuadro=s(t), ojos=False)
            previa = (nombre, fuerza)

    def mirada(self, claves):
        """claves: [(t, arriba°, lado°)] — los ojos, que van ~3 cuadros antes que la cabeza."""
        for t, arriba, lado in claves:
            personaje.mirar(self.rig, arriba, lado, cuadro=s(t))

    def parpadeos(self, tiempos):
        """Parpadeo: se cierra en 2 cuadros y abre en 3, sobre la cara que haya en ese momento."""
        m = next(o for o in self.rig.children if o.type == "MESH" and o.data.shape_keys)
        claves = m.data.shape_keys.key_blocks
        accion = m.data.shape_keys.animation_data.action
        curvas = {fc.data_path: fc for fc in _curvas(accion)}
        for nombre in ("x_eye-left-closure", "x_eye-right-closure"):
            k = claves[nombre]
            ruta = f'key_blocks["{nombre}"].value'
            fc = curvas.get(ruta)
            base = (lambda f: fc.evaluate(f)) if fc else (lambda f: 0.0)
            puntos = []
            for t in tiempos:
                f = s(t)
                puntos += [(f - 1, base(f - 1)), (f + 1, 1.0), (f + 4, base(f + 4))]
            for f, v in puntos:
                k.value = v
                k.keyframe_insert("value", frame=f)

    # ------------------------------------------------------------ vida
    def respiracion(self, tramos):
        """tramos: [(t0, t1, respiraciones_por_minuto, amplitud°)] sobre el pecho."""
        fc = self._curva(self.pb["spine02"], 0)
        for t0, t1, rpm, amp in tramos:
            g = fc.modifiers.new("FNGENERATOR")
            g.function_type = "SIN"
            g.amplitude = math.radians(amp)
            g.phase_multiplier = 2 * math.pi * rpm / 60 / FPS
            g.use_additive = True
            g.use_restricted_range = True
            g.frame_start, g.frame_end = s(t0), s(t1)
            g.blend_in = g.blend_out = 6

    def temblor(self, fuerza=1.0):
        """Micro-movimiento de la cabeza y el cuello: nunca queda como estatua."""
        for h, amp in (("head", 0.6), ("neck02", 0.4)):
            for eje in range(3):
                n = self._curva(self.pb[h], eje).modifiers.new("NOISE")
                n.scale = 18
                n.strength = math.radians(amp) * fuerza * 2
                n.phase = 7 * eje + len(h)
                n.blend_type = "ADD"

    def _curva(self, b, eje):
        ruta = f'pose.bones["{b.name}"].rotation_euler'
        accion = self.rig.animation_data.action
        for fc in _curvas(accion):
            if fc.data_path == ruta and fc.array_index == eje:
                return fc
        raise KeyError(ruta)

    # ------------------------------------------------------------ medir
    def punto_hueso(self, t, hueso, cabeza=True, adelante=0.0):
        """Posición en el mundo de un hueso en el segundo t (para poner objetivos)."""
        sc = bpy.context.scene
        sc.frame_set(s(t))
        b = self.pb[hueso]
        p = self.rig.matrix_world @ (b.head if cabeza else b.tail)
        if adelante:
            frente = self.rig.matrix_world.to_3x3() @ Vector((0, -1, 0))
            p = p + frente.normalized() * adelante
        return p


SIGNO_DEDOS = 1  # se comprueba en la foto de prueba de manos


def _curvas(accion):
    if hasattr(accion, "fcurves") and len(accion.fcurves):
        return list(accion.fcurves)
    curvas = []
    for capa in getattr(accion, "layers", []):
        for tira in capa.strips:
            for bolsa in tira.channelbags:
                curvas.extend(bolsa.fcurves)
    return curvas


def piso(x, y, defecto=1.1):
    """Altura del piso de basura (rayo hacia abajo), sin contar al personaje."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    o = Vector((x, y, 3.0))
    for _ in range(4):
        hit = sc.ray_cast(dg, o, Vector((0, 0, -1)))
        if not hit[0]:
            return defecto
        if hit[4].name.startswith("Tipo"):
            o = hit[1] - Vector((0, 0, 0.01))
            continue
        return hit[1].z
    return defecto


def alcanzar(a, t, puntos, desfase, vueltas=3):
    """Mueve la raíz en la clave del segundo t para que los hombros queden a distancia de
    brazo de los puntos que agarran las manos (así el brazo llega sin estirarse de más)."""
    f = s(t)
    meta = sum((Vector(p) for p in puntos), Vector()) / len(puntos) + desfase
    curvas = [fc for fc in _curvas(a.raiz.animation_data.action) if fc.data_path == "location"]
    for _ in range(vueltas):
        bpy.context.scene.frame_set(f)
        hombros = (a.rig.matrix_world @ a.pb["upperarm01.L"].head
                   + a.rig.matrix_world @ a.pb["upperarm01.R"].head) / 2
        delta = meta - hombros
        for fc in curvas:
            for k in fc.keyframe_points:
                if int(round(k.co.x)) == f:
                    k.co.y += delta[fc.array_index]
                    k.handle_left.y += delta[fc.array_index]
                    k.handle_right.y += delta[fc.array_index]
            fc.update()


def _solidos():
    """Camión (sin la pala, que se mueve) y bolsas: lo que el cuerpo no debe atravesar."""
    return [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("pala")
            and any(c.name in ("camion", "bolsas") for c in o.users_collection)]


def _arbol(objetos):
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    verts, caras = [], []
    for o in objetos:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        b = len(verts)
        verts += [ev.matrix_world @ v.co for v in me.vertices]
        caras += [[b + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, caras)


# (hueso, punta?, grosor de la piel bajo el hueso en m)
APOYOS = [("foot.L", False, 0.10), ("foot.R", False, 0.10), ("foot.L", True, 0.05), ("foot.R", True, 0.05),
          ("toe1-1.L", True, 0.03), ("toe1-1.R", True, 0.03),
          ("lowerleg01.L", False, 0.06), ("lowerleg01.R", False, 0.06),
          ("lowerleg02.L", False, 0.05), ("lowerleg02.R", False, 0.05),
          ("pelvis.L", False, 0.11), ("pelvis.R", False, 0.11), ("spine04", False, 0.12)]


def despegar(a, holgura=0.015, vueltas=3):
    """Corrige cada clave de la raíz para que piernas y cadera no atraviesen el camión ni las
    bolsas: sube el cuerpo si se hunde en el piso y lo empuja fuera de una pared si la cruza.
    (Hundirse ~1.5 cm en la basura blanda se permite.)"""
    arbol = _arbol(_solidos())
    curvas = [fc for fc in _curvas(a.raiz.animation_data.action) if fc.data_path == "location"]
    # claves extra cada 6 cuadros: entre dos poses el cuerpo también puede cruzar algo
    sc = bpy.context.scene
    for f in range(sc.frame_start, sc.frame_end + 1, 6):
        sc.frame_set(f)
        a.raiz.keyframe_insert("location", frame=f)
    cuadros = sorted({int(round(k.co.x)) for fc in curvas for k in fc.keyframe_points})
    abajo = Vector((0, 0, -1))
    for f in cuadros:
        for _ in range(vueltas):
            bpy.context.scene.frame_set(f)
            mw = a.rig.matrix_world
            centro = mw @ a.pb["spine03"].head
            sube, empuje = 0.0, Vector()
            for h, punta, piel in APOYOS:
                b = a.pb.get(h)
                if b is None:
                    continue
                p = mw @ (b.tail if punta else b.head)
                # piso: rayo hacia abajo desde arriba del punto
                hit = arbol.ray_cast(p + Vector((0, 0, 0.5)), abajo, 0.5 + piel + 0.3)
                if hit[0] is not None:
                    sube = max(sube, hit[0].z - (p.z - piel) - holgura)
                # pared: del pecho al punto, ¿cruza algo?
                d = p - centro
                hit = arbol.ray_cast(centro, d.normalized(), d.length + piel)
                if hit[0] is not None and abs(hit[1].z) < 0.6:  # pared (no piso)
                    fuera = (d.length + piel) - (hit[0] - centro).length
                    n = Vector((hit[1].x, hit[1].y, 0)).normalized()
                    if n.dot(d) > 0:
                        n = -n
                    c = n * fuera
                    if c.length > empuje.length:
                        empuje = c
            delta = Vector((empuje.x, empuje.y, max(sube, 0.0)))
            if delta.length < 0.005:
                break
            delta.z = min(delta.z, 0.3)
            for fc in curvas:
                for k in fc.keyframe_points:
                    if int(round(k.co.x)) == f:
                        k.co.y += delta[fc.array_index]
                        k.handle_left.y += delta[fc.array_index]
                        k.handle_right.y += delta[fc.array_index]
                fc.update()


# ======================================================================== la actuación
ACOSTADO = Vector((0.13, 2.95, 1.2))
SENTADO = Vector((0.13, 2.6, 1.15))


def actuar(rig):
    a = Actor(rig)
    X = 0.13
    yb, zb = BORDE

    # --- 0.0-1.2 dormido / confundido, acostado entre bolsas
    acost = {"upperleg01.L": (-15, 0, 4), "upperleg01.R": (-10, 0, -6),
             "lowerleg01.L": (25, 0, 0), "lowerleg01.R": (15, 0, 0), "head": (0, 20, 0),
             "upperarm01.L": (0, 60, 0), "upperarm01.R": (0, -55, 0)}
    a.pose(0.0, acost, raiz=ACOSTADO, giro=(80, 0, 0))
    a.pose(0.6, {"head": (0, 18, 0)})
    a.pose(0.9, {"head": (-5, -10, 0), "neck02": (-5, 0, 0)})  # abre los ojos y mira
    a.pose(1.2, {"head": (-8, -18, 0)})

    # --- 1.2-2.2 se incorpora de golpe apoyando las manos
    sent = {"upperleg01.L": (-80, 0, 6), "upperleg01.R": (-80, 0, -6),
            "lowerleg01.L": (10, 0, 0), "lowerleg01.R": (18, 0, 0),
            "spine03": (12, 0, 0), "spine02": (8, 0, 0), "head": (0, 10, 0), "neck02": (0, 0, 0)}
    a.pose(1.65, {"spine03": (25, 0, 0), "upperleg01.L": (-50, 0, 6), "upperleg01.R": (-50, 0, -6)},
           raiz=(X, 2.75, 1.17), giro=(40, 0, 0))
    a.pose(2.2, sent, raiz=SENTADO, giro=(0, 0, 0))
    a.pose(2.45, {"spine03": (6, 0, 0), "spine02": (4, 0, 0)})
    a.agarra("L", 1.35, 2.35, (X - 0.36, 2.72, piso(X - 0.36, 2.72) + 0.04), entra=0.15, cerrar=0.3)
    a.agarra("R", 1.35, 2.1, (X + 0.36, 2.72, piso(X + 0.36, 2.72) + 0.04), entra=0.15, sale=0.12, cerrar=0.3)

    # --- 2.2-3.0 asco: se tapa la nariz y echa la cabeza atrás
    a.pose(2.6, {"head": (-10, 15, 0), "neck02": (-6, 0, 0), "spine02": (-4, 0, 0)})
    a.pose(3.0, {"head": (-6, 8, 0)})
    # --- 3.0-4.6 mira alrededor (la cámara está lejos: gestos grandes)
    a.pose(3.4, {"head": (0, -35, 0), "spine02": (0, -10, 0)})
    a.pose(4.0, {"head": (-5, 30, 0), "spine02": (0, 10, 0)})
    a.pose(4.5, {"head": (0, 0, 0), "spine02": (2, 0, 0)})
    # --- 4.6 golpe del hidráulico: brinca y voltea arriba y atrás, hacia la pala
    a.pose(4.72, {"clavicle.L": (0, 0, 12), "clavicle.R": (0, 0, -12), "spine02": (-6, 0, 0)})
    a.pose(5.1, {"head": (-32, 35, 0), "neck02": (-10, 15, 0), "spine02": (-4, 25, 0),
                 "clavicle.L": (0, 0, 6), "clavicle.R": (0, 0, -6)})
    a.pose(6.0, {"head": (-35, 40, 0)})
    # --- 6.2-12 el miedo crece: se encoge y abraza las rodillas
    a.pose(6.8, {"head": (-8, 10, 0), "neck02": (0, 0, 0), "spine02": (8, 0, 0)})
    encog = {"upperleg01.L": (-112, 0, 8), "upperleg01.R": (-112, 0, -8),
             "lowerleg01.L": (115, 0, 0), "lowerleg01.R": (118, 0, 0),
             "spine03": (18, 0, 0), "spine02": (16, 0, 0), "head": (-12, 0, 0),
             "clavicle.L": (0, 0, 10), "clavicle.R": (0, 0, -10)}
    a.pose(9.0, encog)
    a.pose(11.0, {"head": (-14, -6, 0)})
    # --- 12.0-12.8 "So." resignado: mira a cámara y suspira (hombros bajan)
    a.pose(12.0, {"head": (-38, 0, 0), "neck02": (-8, 0, 0)})
    a.pose(12.3, {"clavicle.L": (0, 0, 2), "clavicle.R": (0, 0, -2), "spine02": (12, 0, 0)})
    a.pose(12.8, {"clavicle.L": (0, 0, 8), "clavicle.R": (0, 0, -8)})
    # --- 12.8-14 miedo contenido: traga saliva
    a.pose(13.2, {"neck02": (-2, 0, 0), "head": (-34, 0, 0)})
    a.pose(13.45, {"neck02": (-8, 0, 0), "head": (-38, 0, 0)})
    # --- 14.0-15.2 se para (se apoya en el piso) y ve la salida
    a.pose(13.9, encog)
    agach = {"upperleg01.L": (-95, 0, 8), "upperleg01.R": (-95, 0, -8),
             "lowerleg01.L": (105, 0, 0), "lowerleg01.R": (105, 0, 0),
             "spine03": (30, 0, 0), "spine02": (18, 0, 0), "head": (-20, 0, 0),
             "clavicle.L": (0, 0, 0), "clavicle.R": (0, 0, 0)}
    a.pose(14.5, agach, raiz=(X, 2.8, 1.55), giro=(0, 0, 0))
    a.agarra("L", 14.15, 14.75, (X - 0.3, 2.95, piso(X - 0.3, 2.95) + 0.04), entra=0.2, cerrar=0.3)
    parado = {"upperleg01.L": (-4, 0, 3), "upperleg01.R": (-2, 0, -3),
              "lowerleg01.L": (6, 0, 0), "lowerleg01.R": (4, 0, 0),
              "spine03": (2, 0, 0), "spine02": (0, 0, 0), "head": (-6, 0, 0)}
    a.pose(15.2, parado, raiz=(X, 2.95, 1.98))
    # --- 15.2-16.0 da dos pasos hacia el borde
    a.pose(15.45, {"upperleg01.L": (-35, 0, 3), "lowerleg01.L": (45, 0, 0)}, raiz=(X, 3.08, 2.02))
    a.pose(15.7, {"upperleg01.L": (-8, 0, 3), "lowerleg01.L": (8, 0, 0),
                  "upperleg01.R": (-35, 0, -3), "lowerleg01.R": (45, 0, 0)}, raiz=(X, 3.25, 2.06))
    a.pose(16.0, {"upperleg01.R": (-4, 0, -3), "lowerleg01.R": (6, 0, 0)},
           raiz=(X, 3.38, 2.12))
    # --- 16.0-16.6 "Easy": se inclina y agarra el borde con las dos manos
    a.pose(16.45, {"spine03": (30, 0, 0), "spine02": (24, 0, 0), "head": (-30, 0, 0),
                   "upperleg01.L": (-55, 0, 6), "upperleg01.R": (-55, 0, -6),
                   "lowerleg01.L": (70, 0, 0), "lowerleg01.R": (70, 0, 0)})
    a.agarra("L", 16.4, 17.62, (X - 0.3, yb, zb), entra=0.3, cerrar=1.0)
    a.agarra("R", 16.45, 17.58, (X + 0.3, yb, zb), entra=0.3, cerrar=1.0)
    # --- 16.6-17.3 esfuerzo: jala, sube la rodilla al borde
    a.pose(16.75, {"clavicle.L": (0, 0, 10), "clavicle.R": (0, 0, -10)})
    a.pose(17.25, {"spine03": (30, 0, 0), "spine02": (28, 0, 0), "head": (-26, 0, 0),
                   "upperleg01.R": (-78, 0, -6), "lowerleg01.R": (95, 0, 0)},
           raiz=(X, 3.52, 2.36))
    alcanzar(a, 16.45, [(X - 0.3, yb, zb), (X + 0.3, yb, zb)], Vector((0, -0.25, 0.42)))
    alcanzar(a, 17.25, [(X - 0.3, yb, zb), (X + 0.3, yb, zb)], Vector((0, -0.12, 0.5)))
    # --- 17.3-18.8 resbala: el pie se va, las manos se zafan, cae sentado
    a.pose(17.6, {"upperleg01.L": (28, 0, 3), "lowerleg01.L": (10, 0, 0),
                  "upperleg01.R": (-40, 0, -6), "lowerleg01.R": (40, 0, 0),
                  "spine03": (10, 0, 0), "spine02": (0, 0, 0), "head": (5, 0, 0)},
           raiz=(X, 3.4, 2.02), giro=(-6, 0, 0))
    a.pose(17.95, {"upperarm01.L": (-60, 40, 0), "upperarm01.R": (-60, -40, 0),
                   "upperleg01.L": (-40, 0, 6), "upperleg01.R": (-60, 0, -6),
                   "head": (10, 0, 0), "spine03": (-8, 0, 0)},
           raiz=(X, 3.2, 1.6), giro=(-22, 0, 0))
    caido = {"upperleg01.L": (-78, 0, 6), "upperleg01.R": (-84, 0, -6),
             "lowerleg01.L": (22, 0, 0), "lowerleg01.R": (12, 0, 0),
             "upperarm01.L": (0, 65, 0), "upperarm01.R": (0, -65, 0),
             "spine03": (4, 0, 0), "spine02": (2, 0, 0), "head": (-6, 0, 0)}
    a.pose(18.35, caido, raiz=(X, 3.02, 1.22), giro=(-10, 0, 0))
    a.pose(18.8, {"spine03": (8, 0, 0)}, raiz=(X, 3.0, 1.2), giro=(0, 0, 0))
    # --- 19.5-25 terror: se echa atrás sobre las manos y sigue la pala con la cabeza
    atras = {"spine03": (-12, 0, 0), "spine02": (-6, 0, 0), "head": (-28, 0, 0)}
    a.pose(19.8, atras, giro=(-14, 0, 0))
    yp = 2.7
    a.agarra("L", 19.9, 21.4, (X - 0.32, yp, piso(X - 0.32, yp) + 0.04), entra=0.3, cerrar=0.3)
    a.agarra("R", 19.95, 24.6, (X + 0.32, yp, piso(X + 0.32, yp) + 0.04), entra=0.3, cerrar=0.3)
    a.pose(21.0, {"head": (-45, 0, 0), "neck02": (-12, 0, 0)})
    # se cubre la cabeza con el brazo izquierdo cuando la pala pasa encima (21.5-23)
    a.pose(21.7, {"upperarm01.L": (-150, 30, 0), "lowerarm01.L": (0, 0, 80),
                  "spine02": (14, 0, 0), "spine03": (6, 0, 0), "head": (-10, 0, 0),
                  "neck02": (0, 0, 0)}, giro=(4, 0, 0))
    a.pose(22.9, {"head": (-14, 0, 0)})
    a.pose(23.4, {"upperarm01.L": (-40, 50, 0), "lowerarm01.L": (0, 0, 30),
                  "head": (-30, -25, 0), "spine02": (0, -12, 0)}, giro=(-6, 0, 0))
    a.pose(25.0, {"head": (-25, -35, 0)})
    # --- 25-27.5 rayos X: respira rápido, sin moverse mucho
    a.pose(27.4, {"head": (-20, -30, 0), "upperarm01.L": (0, 65, 0), "lowerarm01.L": (0, 0, 0)})
    # --- 27.5-30 pavor: se congela y voltea despacio hacia la caja (atrás)
    a.pose(29.2, {"head": (-8, 55, 0), "neck02": (0, 15, 0), "spine02": (0, 30, 0),
                  "spine03": (0, 10, 0)}, giro=(0, 0, 0))
    a.pose(30.0, {})

    # --- caras (aprobadas)
    a.caras([
        (0.0, "dormido", 1.0, 0.1), (0.75, "confundido", 1.0, 0.2), (2.25, "asco", 1.0, 0.2),
        (3.2, "confundido", 0.5, 0.3), (4.68, "alerta", 1.0, 0.06), (6.4, "miedo", 0.6, 0.5),
        (10.5, "miedo", 1.0, 1.5), (12.0, "seco", 1.0, 0.15), (12.85, "miedo_contenido", 1.0, 0.2),
        (14.3, "esperanza", 1.0, 0.3), (16.0, "confianza", 1.0, 0.2),
        (16.65, "esfuerzo", 1.0, 0.15), (17.42, "sorpresa", 1.0, 0.06),
        (19.6, "terror", 0.8, 0.35), (21.6, "terror", 1.1, 0.4), (25.0, "terror", 0.85, 0.5),
        (27.6, "pavor", 1.0, 0.6), (30.0, "pavor", 1.0, 0.1),
    ])
    # --- ojos: se adelantan a la cabeza
    a.mirada([
        (0.85, 0, -15), (1.05, 5, 12), (3.3, 0, -25), (3.9, 0, 25), (4.45, 0, 0),
        (4.68, 20, 18), (6.6, 5, 5), (8.0, 0, 0), (12.0, 0, 0), (14.3, 0, 0),
        (16.0, -10, 0), (16.65, 10, 0), (17.4, -15, 0), (19.6, 22, 0), (21.6, 12, 0),
        (23.3, 18, -18), (27.6, -6, 0), (28.6, 0, 22),
    ])
    # parpadeos irregulares; más seguidos con miedo; nunca con los ojos ya cerrados
    a.parpadeos([1.0, 3.6, 6.1, 8.3, 9.9, 11.3, 12.55, 13.6, 15.0, 16.2, 18.9, 20.6, 22.0,
                 23.1, 24.2, 25.6, 26.7, 28.1])
    a.respiracion([(0, 4.6, 14, 1.2), (4.6, 12, 26, 1.6), (12, 16, 20, 1.4),
                   (16, 19.5, 34, 2.0), (19.5, 30, 40, 2.2)])
    a.temblor()
    # nada atraviesa el camión: se corrige la raíz y luego se miden las manos que tocan el cuerpo
    despegar(a)
    rod_L = a.punto_hueso(9.5, "lowerleg01.L") + Vector((-0.09, 0.05, -0.05))
    rod_R = a.punto_hueso(9.5, "lowerleg01.R") + Vector((0.09, 0.05, -0.05))
    a.agarra("L", 9.2, 13.6, rod_L, entra=0.5, sale=0.25, cerrar=0.6)
    a.agarra("R", 9.3, 13.6, rod_R, entra=0.5, sale=0.25, cerrar=0.6)
    # la mano derecha se tapa la nariz (se mide después de mover la cabeza)
    nariz = a.punto_hueso(2.6, "head", adelante=0.11) + Vector((0, 0, 0.0))
    a.agarra("R", 2.45, 2.95, nariz - Vector((0, 0, 0.04)), entra=0.2, cerrar=0.5)
    bpy.context.scene.frame_set(1)
    return a.raiz
