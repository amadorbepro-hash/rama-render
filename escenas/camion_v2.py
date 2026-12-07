"""Video 01, versión 2 (la que se sube) · escena 3D.

Por ahora cubre la PRUEBA de la v2: 30.4-74.3 s (sección "tolva" de guion_v2.json, tiempos en
videos/01_camion_basura/audio_v2/tiempos_en.json). Lo de 53.0-58.74 es un inserto 2D (no se renderiza).

Reusa camion_7min (camión, pala, rayos X, luces, cuerpo) cambiando sus tiempos, y agrega:
- Actuación de verdad en los tramos nuevos (Actor2 sobre el personaje ya armado), no solo poses fijas.
- Tomas de 2-6 s, todas con movimiento.
- anclas(): posición en pantalla de cada pieza, cuadro por cuadro, para poner los rótulos junto a ella.
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import actuacion as A  # noqa: E402
import camion_7min as M  # noqa: E402
import personaje  # noqa: E402
import planos as P  # noqa: E402

FPS = 24
FIN_3D = 74.3
# Tramos que se renderizan en la prueba (el resto es 2D)
TRAMOS_3D = [(30.4, 53.0), (58.74, FIN_3D)]
RAYOS = [(58.74, 69.71)]


def s(t):
    return int(round(t * FPS)) + 1


# ---------------------------------------------------------------- tiempos de camion_7min
M.POSES = [(30.4, FIN_3D, 11.0, False)]   # base: abrazado a las rodillas; encima va la actuación
M.OCULTO = [(FIN_3D, 900.0)]
M.DENTRO = (800.0, 801.0)                  # en la prueba no entra al cuerpo
M.RAYOS_NUEVOS = RAYOS
M.FIN_3D = FIN_3D


# ---------------------------------------------------------------- actuación sobre lo ya armado
class Actor2(A.Actor):
    """Actor sobre el personaje que ya armó el gancho (no crea objetos nuevos)."""

    def __init__(self, rig, t_base):
        self.rig = rig
        self.pb = rig.pose.bones
        self.raiz = bpy.data.objects["tipo_cadera"]
        self.objetivos = {l: bpy.data.objects[f"mano_obj_{l}"] for l in "LR"}
        self.ik = {l: next(c for c in self.pb[f"lowerarm02.{l}"].constraints if c.type == "IK") for l in "LR"}
        acc = rig.animation_data.action
        curvas = {(fc.data_path, fc.array_index): fc for fc in A._curvas(acc)}
        self.estado = {}
        for h in A.HUESOS:
            ruta = f'pose.bones["{h}"].rotation_euler'
            self.estado[h] = tuple(math.degrees(curvas[(ruta, i)].evaluate(s(t_base))) if (ruta, i) in curvas
                                   else 0.0 for i in range(3))

    def pose(self, t, cambios=None, raiz=None, giro=None):
        if cambios:
            self.estado.update(cambios)
        f = s(t)
        for h, (x, y, z) in self.estado.items():
            b = self.pb[h]
            b.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
            b.keyframe_insert("rotation_euler", frame=f)


def actuar_v2(rig):
    a = Actor2(rig, 11.0)
    base = dict(a.estado)
    # 30.4-36.4 (tomas abiertas): mira alrededor, inquieto
    a.pose(30.6, {})
    a.pose(31.6, {"head": (-12, -28, 0), "neck02": (0, -8, 0)})
    a.pose(33.4, {"head": (-10, 24, 0), "neck02": (0, 8, 0)})
    a.pose(35.2, {"head": base["head"], "neck02": base["neck02"]})
    # 36.4-48 (la cámara está en la cabina y la caja): quieto, respira
    a.pose(47.9, {})
    # 48.1-52.6 "where you're sitting... the hopper": levanta la vista hacia el compactador
    # (el compactador está arriba y ATRÁS de él: voltea como en el gancho a los 5.1 s)
    a.pose(48.9, {"head": (-32, 35, 0), "neck02": (-10, 15, 0), "spine02": (6, 22, 0), "spine03": (10, 4, 0)})
    a.pose(50.3, {"head": (-38, 40, 0)})
    a.pose(51.1, {"clavicle.L": (0, 0, 16), "clavicle.R": (0, 0, -16), "head": (-24, 28, 0)})  # respingo
    a.pose(52.4, {"clavicle.L": base["clavicle.L"], "clavicle.R": base["clavicle.R"], "head": (-16, 12, 0),
                  "neck02": (-4, 5, 0), "spine02": (12, 8, 0)})
    # 58.7-63.5 (rayos X del compactador): se encoge
    a.pose(58.9, {})
    a.pose(60.0, {"spine03": (24, 0, 0), "spine02": (20, 0, 0), "head": (-20, -6, 0), "neck02": (-4, 0, 0)})
    a.pose(69.5, {})
    # 69.7-74.2 primer plano: "Every number... You are now one of those things."
    a.pose(70.4, {"head": (-8, 0, 0), "neck02": (0, 0, 0)})            # mira abajo
    a.pose(71.6, {"head": (-38, 0, 0), "neck02": (-8, 0, 0)})          # sube la vista a cámara
    a.pose(72.9, {"neck02": (-2, 0, 0), "head": (-34, 0, 0)})          # traga saliva
    a.pose(73.15, {"neck02": (-8, 0, 0), "head": (-38, 0, 0)})
    a.pose(74.2, {})
    a.caras([
        (30.4, "miedo", 0.8, 0.05), (31.6, "confundido", 0.6, 0.4), (35.0, "miedo", 0.8, 0.4),
        (48.9, "alerta", 0.9, 0.25), (50.6, "miedo", 1.0, 0.5), (51.1, "sorpresa", 0.7, 0.08),
        (52.2, "miedo", 1.0, 0.4), (60.0, "terror", 0.7, 0.5), (69.8, "miedo", 0.7, 0.1),
        (71.4, "seco", 1.0, 0.3), (72.6, "miedo_contenido", 1.0, 0.25), (74.2, "miedo_contenido", 1.0, 0.1),
    ])
    a.mirada([
        (30.4, 0, 0), (31.45, 0, -22), (33.25, 0, 20), (35.0, 0, 0), (48.7, 26, 20), (50.1, 28, 24),
        (51.0, 10, 0), (59.8, -6, -4), (69.8, -12, 0), (71.35, 0, 0), (74.2, 0, 0),
    ])


# ---------------------------------------------------------------- cámaras
def camaras():
    sc = bpy.context.scene
    cab = bpy.data.objects["obj_cabeza"]
    V = Vector
    tolva = (0.13, 3.0, 1.45)
    cil = P._cilindro()
    c = M._cam
    lista = [
        c("v_orbita", 30.4, 32.71, (8.5, 10.5, 3.9), (7.0, 11.4, 3.8), (0, -1.2, 2.0), 28),
        c("v_atras", 32.71, 36.44, (2.6, 13.0, 3.1), (1.9, 10.8, 2.8), (0, 3.4, 1.9), 30),
        c("v_lado", 36.44, 42.63, (10.0, -8.0, 2.7), (10.0, -3.5, 2.9), (0, -3.0, 2.4), 30),
        c("v_caja", 42.63, 48.09, (8.0, -1.8, 7.6), (7.2, -0.6, 7.0), (0, -1.3, 2.8), 26),
        c("v_tolva", 48.09, 53.0, (1.7, 6.0, 4.5), (1.15, 5.3, 4.05), tolva, 30, 5.6, True),
        c("v_inserto", 53.0, 58.74, (8, 8, 4), (8, 8, 4), (0, 0, 2), 30),  # 2D encima: no se renderiza
        c("v_rx_packer", 58.74, 61.1, (9.2, 0.8, 3.7), (8.8, 2.1, 3.55), (0, 2.4, 2.8), 30),
        c("v_rx_cil", 61.1, 63.46, cil + V((6.6, -2.2, 1.0)), cil + V((6.2, -0.3, 0.9)), cil, 32),
        c("v_rx_bomba", 63.46, 69.71, cil + V((-5.6, 1.2, 2.6)), cil + V((-5.0, 3.2, 2.1)), cil, 34),
        c("v_seco", 69.71, FIN_3D, (0.22, 4.02, 1.88), (0.19, 3.86, 1.82), cab, 50, 2.8, True),
    ]
    for t, cam in lista:
        m = sc.timeline_markers.new(cam.name[4:] + f"_{t}", frame=s(t))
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
    ymin, ymax = min(p.y for p in pts), max(p.y for p in pts)
    zmax = max(p.z for p in pts)
    return {
        "cab": Vector((0.0, ymin + 1.1, zmax * 0.62)),
        "body": Vector((0.0, (ymin + 2.4 + 1.8) / 2 + 0.4, zmax * 0.7)),
        "hopper": Vector((0.13, 3.0, 1.6)),
        "packer": A.PIVOTE_PALA.copy(),
        "cylinders": P._cilindro(),
        "exit": Vector((0.13, 3.84, 1.8)),
    }


def anclas(ruta, t0=30.4, t1=FIN_3D):
    """Guarda, por cuadro, dónde cae cada pieza en pantalla (x, y de 0 a 1 desde arriba a la izquierda)."""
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
    actuar_v2(rig)
    _vida_original(rig)


M.vida = _vida_y_actuacion
M.camaras = camaras


def armar(assets):
    sc = M.armar(assets)
    sc.frame_start, sc.frame_end = 1, s(FIN_3D)
    return sc


if __name__ == "__main__" and "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    armar(args[0])
    if len(args) > 1:
        bpy.ops.wm.save_as_mainfile(filepath=args[1])
