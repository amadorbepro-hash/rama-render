"""Fotos para miniaturas: la escena del video (camion_v2) congelada en un momento, con cámaras de foto.

No son cuadros del video: cada toma tiene su propia cámara, su luz de perfil y, si va sobre un fondo
diseñado, fondo transparente. Las letras y el fondo se ponen después (render/scripts/miniaturas.py).

    blender -b --python-exit-code 1 -P escenas/render_miniaturas.py -- \
        --assets assets --salida out/fotos --tomas "A1 A2 B1 B2 C1 C2"

Cada toma deja tres archivos: NOMBRE.png (la foto), NOMBRE_mascara.png (silueta exacta del camión, la pala,
las bolsas y el personaje) y NOMBRE.json (dónde caen la cabeza y el personaje en la foto).

Plantillas (decididas 2026-12-07; ver render/scripts/miniaturas.py):
  A  ficha técnica (tipo The Efficient Engineer): el camión entero en rayos X, a la derecha, sin fondo
  B  corte gigante: el camión enorme en rayos X con el personaje encerrado en la caja, sin fondo
  C  humano contra máquina: cara del personaje desde abajo con la pala encima, en la calle
"""
import argparse
import json
import math
import os
import sys
import time

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)

# t = segundo del video v2 · rayos = forzar rayos X (None: lo que diga el video en ese segundo)
# camion: vista = dirección hacia la cámara, ancho = fracción del cuadro, centro = dónde cae el camión (0..1)
# cabeza: desde = cámara respecto a la cabeza (m), mira = punto respecto a la cabeza
TOMAS = {
    # A: el camión entero de lado, en rayos X, ocupando la parte derecha (ancho = fracción del cuadro)
    "A1": dict(t=171.5, rayos=1, perfil="estudio", transparente=True, sujeto="camion",
               vista=(1.0, 0.55, 0.32), lente=50, ancho=0.8, centro_x=0.6, centro_y=0.64),
    "A2": dict(t=171.5, rayos=1, perfil="estudio", transparente=True, sujeto="camion",
               vista=(1.0, 0.12, 0.2), lente=50, ancho=0.82, centro_x=0.59, centro_y=0.66),
    # B: de cerca a la tolva, desde atrás y arriba: el personaje adentro, el camión se sale del cuadro
    "B1": dict(t=171.5, rayos=1, perfil="estudio", transparente=True, sujeto="cabeza",
               desde=(3.0, 4.0, 2.4), mira=(0.0, -1.2, -0.3), lente=28),
    "B2": dict(t=171.5, rayos=1, perfil="estudio", transparente=True, sujeto="cabeza",
               desde=(4.2, 1.6, 1.6), mira=(0.0, -0.9, -0.2), lente=26),
    # C: la cara desde abajo y de frente, con la máquina encima; cara de miedo mirando hacia arriba
    "C1": dict(t=87.0, rayos=0, perfil="base", transparente=False, sujeto="cabeza",
               desde=(0.15, 0.85, -0.3), mira=(0.0, -0.1, 0.25), lente=22, cara=("terror", 0.85),
               mirada=(18, 0)),
    "C2": dict(t=87.0, rayos=0, perfil="base", transparente=False, sujeto="cabeza",
               desde=(0.45, 0.7, -0.4), mira=(-0.05, -0.2, 0.35), lente=18, cara=("pavor", 1.0),
               mirada=(22, -6)),
    "C3": dict(t=87.0, rayos=0, perfil="base", transparente=False, sujeto="cabeza",
               desde=(0.05, 1.05, 0.0), mira=(0.0, 0.0, 0.12), lente=32, cara=("miedo", 1.0),
               mirada=(12, 0)),
    # C nueva (2026-12-07): el camión desde atrás, en la calle, con el personaje en la tolva y la pala encima.
    # El usuario descartó la cara sola: "no muestra nada del camión y muestra un personaje que nadie conoce".
    "C4": dict(t=87.0, rayos=0, perfil="base", transparente=False, sujeto="cabeza",
               desde=(1.6, 4.6, -0.9), mira=(-0.9, -0.8, 0.35), lente=28, cara=("terror", 0.85),
               mirada=(16, 0)),
    "C5": dict(t=87.0, rayos=0, perfil="base", transparente=False, sujeto="cabeza",
               desde=(3.2, 3.6, -0.6), mira=(-1.0, -1.2, 0.4), lente=26, cara=("terror", 0.85),
               mirada=(16, 0)),
}


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--assets", required=True)
    p.add_argument("--salida", default="out/fotos")
    p.add_argument("--tomas", default=" ".join(TOMAS))
    p.add_argument("--muestras", type=int, default=64)
    p.add_argument("--porcentaje", type=int, default=100)
    return p.parse_args(argv)


def caja(objs):
    """Esquinas min/max del conjunto, en coordenadas del mundo."""
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" and o.visible_get()
           for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def mirar(cam, objetivo):
    d = Vector(objetivo) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camara_foto(sc):
    datos = bpy.data.cameras.new("cam_foto")
    cam = bpy.data.objects.new("cam_foto", datos)
    sc.collection.objects.link(cam)
    datos.sensor_width = 36
    datos.clip_start = 0.02
    datos.clip_end = 400
    return cam


def forzar_rayos(valor, cuadro):
    """Deja la propiedad 'rayos' en `valor` justo en este cuadro (llave encima de la animación)."""
    for o in bpy.data.objects:
        if "rayos" in o.keys():
            o["rayos"] = float(valor)
            o.keyframe_insert('["rayos"]', frame=cuadro)


def _proyectar(cam, pts):
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    return [world_to_camera_view(bpy.context.scene, cam, p) for p in pts]


def encuadrar_camion(cam, toma):
    """Distancia y corrimiento medidos proyectando la caja del camión en la cámara."""
    objs = [o for o in bpy.data.collections["camion"].all_objects if o.type == "MESH"]
    lo, hi = caja(objs)
    centro = (lo + hi) / 2
    esquinas = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    direccion = Vector(toma["vista"]).normalized()
    cam.data.shift_x = cam.data.shift_y = 0.0
    cerca, lejos = 2.0, 200.0
    for _ in range(40):  # búsqueda binaria de la distancia que da el ancho pedido
        dist = (cerca + lejos) / 2
        cam.location = centro + direccion * dist
        mirar(cam, centro)
        xs = [p.x for p in _proyectar(cam, esquinas)]
        if max(xs) - min(xs) > toma["ancho"]:
            cerca = dist
        else:
            lejos = dist
    pr = _proyectar(cam, esquinas)
    cx = (max(p.x for p in pr) + min(p.x for p in pr)) / 2
    cy = (max(p.y for p in pr) + min(p.y for p in pr)) / 2
    # shift en unidades del ancho del cuadro; y en unidades del ancho también (cuadro 16:9)
    cam.data.shift_x = cx - toma["centro_x"]
    cam.data.shift_y = (cy - (1 - toma["centro_y"])) * 9 / 16


def encuadrar_cabeza(cam, toma):
    cabeza = bpy.data.objects["obj_cabeza"].matrix_world.translation.copy()
    cam.location = cabeza + Vector(toma["desde"])
    mirar(cam, cabeza + Vector(toma["mira"]))
    cam.data.shift_x = cam.data.shift_y = 0.0


def sujeto():
    """Lo que la miniatura no debe tapar: el camión, la pala, las bolsas y el personaje."""
    objs = set(bpy.data.collections["camion"].all_objects)
    for nombre in ("bolsas",):
        c = bpy.data.collections.get(nombre)
        if c:
            objs |= set(c.all_objects)
    objs |= {o for o in bpy.data.objects if o.name.startswith("pala")}
    for rig in (o for o in bpy.data.objects if o.type == "ARMATURE"):
        objs |= {rig, *rig.children_recursive}
    return objs


def personaje_objs():
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    return [o for o in rig.children_recursive if o.type == "MESH" and o.visible_get()]


def mascara(sc, ruta):
    """Silueta exacta del sujeto (blanco) en un render rápido de Workbench con fondo transparente.
    Sirve para que las letras vayan solo en el espacio vacío (render/scripts/miniaturas.py)."""
    r = sc.render
    antes = dict(engine=r.engine, film=r.film_transparent, pct=r.resolution_percentage,
                 modo=r.image_settings.color_mode, ruta=r.filepath)
    mios = sujeto()
    ocultos = [o for o in bpy.data.objects if o not in mios and not o.hide_render and o.type != "CAMERA"]
    for o in ocultos:
        o.hide_render = True
    r.engine = "BLENDER_WORKBENCH"
    r.film_transparent = True
    r.resolution_percentage = 50
    r.image_settings.color_mode = "RGBA"
    r.filepath = ruta
    bpy.ops.render.render(write_still=True)
    for o in ocultos:
        o.hide_render = False
    r.engine, r.film_transparent, r.resolution_percentage = antes["engine"], antes["film"], antes["pct"]
    r.image_settings.color_mode, r.filepath = antes["modo"], antes["ruta"]


def datos_toma(cam, ruta):
    """Dónde caen la cabeza y el personaje en la foto (0..1, desde arriba a la izquierda)."""
    pts = [o.matrix_world @ Vector(c) for o in personaje_objs() for c in o.bound_box]
    pr = _proyectar(cam, pts)
    cab = _proyectar(cam, [bpy.data.objects["obj_cabeza"].matrix_world.translation])[0]
    datos = dict(cabeza=[round(cab.x, 4), round(1 - cab.y, 4)],
                 personaje=[round(min(p.x for p in pr), 4), round(1 - max(p.y for p in pr), 4),
                            round(max(p.x for p in pr), 4), round(1 - min(p.y for p in pr), 4)],
                 cabeza_visible=bool(0 <= cab.x <= 1 and 0 <= cab.y <= 1 and cab.z > 0))
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(datos, fh)


def hidraulico_naranja(fuerza=1.8):
    """En el video brilla con fuerza 6 sobre fondo oscuro; en una foto sin fondo eso sale casi blanco.
    Con menos fuerza queda el naranja de firma del canal."""
    for m in bpy.data.materials:
        if m.node_tree and m.name.endswith("_hid"):
            for n in m.node_tree.nodes:
                if n.type == "EMISSION" and n.inputs["Strength"].default_value > 3:
                    n.inputs["Strength"].default_value = fuerza


def poner_cara(toma, cuadro):
    if not toma.get("cara"):
        return
    import personaje
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    personaje.cara(rig, toma["cara"][0], toma["cara"][1], cuadro=cuadro, ojos=False)
    personaje.mirar(rig, *toma.get("mirada", (0, 0)), cuadro=cuadro)


def main():
    a = args()
    t0 = time.perf_counter()
    import addon_utils
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    import camion_v2 as escena
    import render_camion_30s as R
    escena.FPS = 24
    sc = escena.armar(os.path.abspath(a.assets))
    for m in sc.timeline_markers:  # la cámara la ponemos nosotros, no los marcadores
        m.camera = None
    hidraulico_naranja()
    cam = camara_foto(sc)
    sc.camera = cam
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 2560, 1440, a.porcentaje
    sc.eevee.taa_render_samples = a.muestras
    r.image_settings.file_format = "PNG"
    r.image_settings.compression = 15
    os.makedirs(a.salida, exist_ok=True)
    pedidas = a.tomas.split()
    # el perfil "estudio" agrega domo y piso y quita la calle: no tiene vuelta atrás en el mismo proceso
    pedidas.sort(key=lambda n: TOMAS[n]["perfil"] == "estudio")
    en_estudio = False
    print(f"Escena lista en {time.perf_counter() - t0:.1f} s", flush=True)
    for nombre in pedidas:
        toma = TOMAS[nombre]
        if toma["perfil"] == "estudio" and not en_estudio:
            R.aplicar_perfil(sc, "estudio")
            en_estudio = True
        cuadro = escena.s(toma["t"])
        if toma["rayos"] is not None:
            forzar_rayos(toma["rayos"], cuadro)
        poner_cara(toma, cuadro)
        sc.frame_set(cuadro)
        trans = toma["transparente"]
        r.film_transparent = trans
        r.image_settings.color_mode = "RGBA" if trans else "RGB"
        for nombre_obj in ("domo_estudio", "piso_estudio"):
            o = bpy.data.objects.get(nombre_obj)
            if o:
                o.hide_render = trans
        cam.data.lens = toma["lente"]
        (encuadrar_camion if toma["sujeto"] == "camion" else encuadrar_cabeza)(cam, toma)
        r.filepath = os.path.join(os.path.abspath(a.salida), f"{nombre}.png")
        t1 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        mascara(sc, os.path.join(os.path.abspath(a.salida), f"{nombre}_mascara.png"))
        datos_toma(cam, os.path.join(os.path.abspath(a.salida), f"{nombre}.json"))
        print(f"Toma {nombre}: {time.perf_counter() - t1:.1f} s · cámara {tuple(round(v, 2) for v in cam.location)}",
              flush=True)


if __name__ == "__main__":
    main()
