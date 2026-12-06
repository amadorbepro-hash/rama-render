"""Cámaras y cortes de la prueba de 30 s (v3), según videos/01_camion_basura/planos_v3.md.

Cada plano tiene su propia cámara montada en un "trípode" (empty) que se mueve con suavidad y
apunta a un objetivo (la cabeza del personaje o un punto fijo). La cámara cuelga del trípode y
lleva el temblor: uno mínimo siempre (cámara en mano) y uno fuerte en cada golpe.
Los cortes son marcadores de la línea de tiempo. Primeros planos con fondo borroso (DOF).
Medidas en metros de la escena (camión ya agrandado).
"""
import math

import bpy
from mathutils import Vector

FPS = 24
GOLPES = [(4.6, 1.0), (6.0, 0.35), (17.6, 0.8), (21.6, 0.5), (25.0, 1.0), (29.4, 1.2)]


def s(seg):
    return int(round(seg * FPS)) + 1


def _empty(nombre, pos=(0, 0, 0)):
    o = bpy.data.objects.new(nombre, None)
    o.empty_display_size = 0.1
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    return o


def _llaves(obj, prop, claves):
    for t, v in claves:
        setattr(obj, prop, v)
        obj.keyframe_insert(prop, frame=s(t))


def _cabeza(rig):
    """Punto entre los ojos que sigue al personaje (para apuntar y enfocar)."""
    c = _empty("obj_cabeza")
    k = c.constraints.new("COPY_LOCATION")
    k.target, k.subtarget, k.head_tail = rig, "head", 0.3
    return c


def _cilindro():
    """Centro del cilindro hidráulico principal del camión (para el plano 7)."""
    cand = [o for o in bpy.data.objects if o.type == "MESH" and o.parent
            and "cilindro h" in o.parent.name]
    if not cand:
        return Vector((1.1, 2.6, 2.4))
    o = max(cand, key=lambda o: o.dimensions.length)
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return sum(bb, Vector()) / 8


def _camara(nombre, t0, t1, desde, hasta, objetivo, lente, f=4.0, enfocar=True):
    tripode = _empty("tripode_" + nombre)
    _llaves(tripode, "location", [(t0, Vector(desde)), (t1, Vector(hasta))])
    tr = tripode.constraints.new("TRACK_TO")
    tr.target = objetivo
    tr.track_axis, tr.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    datos = bpy.data.cameras.new("cam_" + nombre)
    datos.lens = lente
    datos.clip_start = 0.03
    datos.dof.use_dof = enfocar
    datos.dof.focus_object = objetivo
    datos.dof.aperture_fstop = f
    cam = bpy.data.objects.new("cam_" + nombre, datos)
    bpy.context.scene.collection.objects.link(cam)
    cam.parent = tripode
    _temblor(cam)
    return cam


def _temblor(cam):
    cam.rotation_mode = "XYZ"
    cam.rotation_euler = (0, 0, 0)
    cam.keyframe_insert("rotation_euler", frame=1)
    accion = cam.animation_data.action
    curvas = [fc for fc in _curvas(accion) if fc.data_path == "rotation_euler"]
    for fc in curvas:
        n = fc.modifiers.new("NOISE")  # cámara en mano, casi imperceptible
        n.scale, n.strength, n.phase = 45, math.radians(0.35), 3 + fc.array_index * 11
        for t, fuerza in GOLPES:  # sacudida que se apaga sola
            g = fc.modifiers.new("NOISE")
            g.scale, g.strength, g.phase = 2.5, math.radians(2.2) * fuerza, t * 7 + fc.array_index
            g.use_restricted_range = True
            g.frame_start, g.frame_end = s(t) - 1, s(t) + 14
            g.blend_in, g.blend_out = 1, 11


def _curvas(accion):
    if hasattr(accion, "fcurves") and len(accion.fcurves):
        return list(accion.fcurves)
    curvas = []
    for capa in getattr(accion, "layers", []):
        for tira in capa.strips:
            for bolsa in tira.channelbags:
                curvas.extend(bolsa.fcurves)
    return curvas


def _pov(nombre, t0, t1, cabeza, miradas, lente):
    """Primera persona: la cámara va en los ojos del personaje y mira a un punto animado."""
    tripode = _empty("tripode_" + nombre)
    cl = tripode.constraints.new("COPY_LOCATION")
    cl.target = cabeza
    mira = _empty("mira_" + nombre)
    _llaves(mira, "location", [(t, Vector(p)) for t, p in miradas])
    tr = tripode.constraints.new("TRACK_TO")
    tr.target = mira
    tr.track_axis, tr.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    datos = bpy.data.cameras.new("cam_" + nombre)
    datos.lens = lente
    datos.clip_start = 0.03
    cam = bpy.data.objects.new("cam_" + nombre, datos)
    bpy.context.scene.collection.objects.link(cam)
    cam.parent = tripode
    cam.location = (0, 0, -0.16)  # 16 cm adelante de los ojos, hacia donde mira: fuera de la cabeza
    _temblor(cam)
    return cam


def planos(rig):
    sc = bpy.context.scene
    cab = _cabeza(rig)
    P = lambda nombre, p: _empty("obj_" + nombre, p)  # noqa: E731
    tolva = P("tolva", (0.13, 3.0, 1.45))
    pala = P("pala", (0.0, 2.35, 2.9))
    lado = P("lado", (0.0, 2.6, 2.0))
    camion = P("camion", (0.0, 0.0, 1.8))
    salida = P("salida", (0.13, 3.84, 1.8))
    caja = P("caja", (0.0, 1.3, 2.47))
    arriba = P("arriba", (0.0, 2.5, 3.2))
    fondo = P("fondo", (0.13, 1.4, 1.7))
    c = _cilindro()
    cil = P("cilindro", c)
    # objetivo que baja de las manos a los pies cuando resbala (plano 13)
    baja = _empty("obj_baja")
    _llaves(baja, "location", [(17.3, Vector((0.13, 3.84, 1.8))), (18.0, Vector((0.13, 3.35, 1.25))),
                               (19.2, Vector((0.13, 3.05, 1.6)))])

    cams = [  # (inicio, cámara)
        (0.0, _camara("cara", 0.0, 1.2, (0.45, 2.62, 2.15), (0.32, 2.5, 1.9), cab, 50, 2.8)),
        (1.2, _pov("pov1", 1.2, 2.2, cab, [(1.2, (0.13, 2.1, 4.0)), (2.2, (0.13, 4.6, 1.6))], 20)),
        (2.2, _camara("grua", 2.2, 3.0, (1.56, 6.5, 2.34), (3.25, 12.35, 5.46), tolva, 28, 8, False)),
        (3.0, _camara("orbita", 3.0, 4.75, (3.6, 7.6, 3.0), (-2.4, 7.9, 3.3), tolva, 35, 8, False)),
        (4.75, _camara("contra_pala", 4.75, 6.2, (0.75, 3.78, 1.9), (0.6, 3.7, 1.85), pala, 22, 5.6)),
        (6.2, _camara("rx_lado", 6.2, 8.3, (7.2, 1.6, 2.9), (6.9, 2.8, 2.6), lado, 30, 8, False)),
        (8.3, _camara("cilindro", 8.3, 10.0, c + Vector((4.6, -1.4, 0.5)), c + Vector((4.3, 1.2, 0.3)),
                      cil, 32, 8, False)),
        (10.0, _camara("rx_orbita", 10.0, 11.95, (7.0, -4.0, 4.2), (6.0, 6.5, 4.0), camion, 26, 8, False)),
        (12.0, _camara("frente", 12.0, 12.8, (0.2, 3.92, 1.8), (0.19, 3.86, 1.79), cab, 60, 2.8)),
        (12.8, _camara("frente2", 12.8, 14.0, (0.18, 3.9, 1.8), (0.16, 3.7, 1.8), cab, 55, 2.8)),
        (14.0, _camara("espalda", 14.0, 16.0, (-0.3, 2.15, 2.55), (-0.25, 2.0, 2.75), salida, 28, 5.6)),
        (16.0, _camara("medio", 16.0, 17.3, (0.95, 5.2, 1.5), (0.8, 4.9, 1.65), cab, 35, 4)),
        (17.3, _camara("baja", 17.3, 19.5, (1.3, 4.7, 2.1), (1.2, 4.6, 1.9), baja, 32, 4)),
        (19.5, _camara("contra", 19.5, 21.5, (2.0, 5.7, 1.0), (1.8, 5.3, 1.15), arriba, 22, 8, False)),
        (21.5, _pov("pov2", 21.5, 23.0, cab, [(21.5, (0.13, 3.3, 4.2)), (23.0, (0.13, 2.4, 4.4))], 18)),
        (23.0, _camara("alto", 23.0, 25.0, (0.95, 4.45, 2.75), (0.7, 4.25, 2.6), cab, 30, 4)),
        (25.0, _camara("rx_final", 25.0, 27.5, (7.15, 1.56, 2.86), (4.42, 2.21, 2.73), caja, 30, 8, False)),
        (27.5, _camara("final", 27.5, 30.0, (-0.35, 4.95, 2.65), (1.05, 4.35, 2.85), fondo, 26, 4)),
        # termina por encima de su hombro derecho: antes la cámara atravesaba al personaje
    ]
    for t, cam in cams:
        m = sc.timeline_markers.new(cam.name[4:] + f"_{t}", frame=s(t))
        m.camera = cam
    sc.camera = cams[0][1]
    return dict((cam.name, cam) for _, cam in cams)
