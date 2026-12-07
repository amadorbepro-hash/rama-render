"""Fotos para miniaturas: la escena del video (camion_v2) congelada en un momento, con cámaras de foto.

No son cuadros del video: cada toma tiene su propia cámara, su luz de perfil y, si va sobre un fondo
diseñado, fondo transparente. Las letras y el fondo se ponen después (render/scripts/miniaturas.py).

    blender -b --python-exit-code 1 -P escenas/render_miniaturas.py -- \
        --assets assets --salida out/fotos --tomas "A1 A2 B1 B2 C1 C2"

Plantillas (decididas 2026-12-07; ver render/scripts/miniaturas.py):
  A  ficha técnica (tipo The Efficient Engineer): el camión entero en rayos X, a la derecha, sin fondo
  B  corte gigante: el camión enorme en rayos X con el personaje encerrado en la caja, sin fondo
  C  humano contra máquina: cara del personaje desde abajo con la pala encima, en la calle
"""
import argparse
import math
import os
import sys
import time

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)

# t = segundo del video v2 · rayos = forzar rayos X (None: lo que diga el video en ese segundo)
# vista = dirección desde el sujeto hacia la cámara · margen < 1 recorta el sujeto (más grande)
# corrimiento = shift de la cámara (negativo en x deja el sujeto a la derecha)
TOMAS = {
    "A1": dict(t=171.5, rayos=1, perfil="estudio", transparente=True, sujeto="camion",
               vista=(1.0, 0.75, 0.38), lente=50, margen=1.05, corrimiento=(-0.17, 0.0)),
    "A2": dict(t=171.5, rayos=1, perfil="estudio", transparente=True, sujeto="camion",
               vista=(1.0, -0.25, 0.3), lente=50, margen=1.05, corrimiento=(-0.17, 0.0)),
    "B1": dict(t=220.0, rayos=1, perfil="estudio", transparente=True, sujeto="camion",
               vista=(0.85, 0.95, 0.5), lente=35, margen=0.78, corrimiento=(0.0, 0.04)),
    "B2": dict(t=220.0, rayos=1, perfil="estudio", transparente=True, sujeto="camion",
               vista=(1.0, 0.15, 0.22), lente=35, margen=0.72, corrimiento=(0.0, 0.03)),
    # C: la cámara se pone respecto a la cabeza (metros) y mira entre la cabeza y la pala
    "C1": dict(t=87.0, rayos=0, perfil="base", transparente=False, sujeto="cara",
               desde=(0.12, 0.75, -0.12), mezcla_pala=0.45, lente=24, corrimiento=(0.12, 0.0)),
    "C2": dict(t=87.0, rayos=0, perfil="base", transparente=False, sujeto="cara",
               desde=(-0.35, 0.65, -0.18), mezcla_pala=0.4, lente=20, corrimiento=(0.12, 0.0)),
    "C3": dict(t=87.0, rayos=0, perfil="base", transparente=False, sujeto="cara",
               desde=(0.05, 1.3, 0.05), mezcla_pala=0.35, lente=35, corrimiento=(0.15, 0.0)),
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


def encuadrar_camion(cam, toma):
    lo, hi = caja(bpy.data.collections["camion"].all_objects)
    centro = (lo + hi) / 2
    radio = (hi - lo).length / 2
    fov = 2 * math.atan(18 / toma["lente"])  # sensor 36 mm de ancho
    dist = radio / math.sin(fov / 2) * toma["margen"] * 0.62
    cam.location = centro + Vector(toma["vista"]).normalized() * dist
    mirar(cam, centro)


def encuadrar_cara(cam, toma):
    cabeza = bpy.data.objects["obj_cabeza"].matrix_world.translation.copy()
    pala_lo, pala_hi = caja([o for o in bpy.data.objects if o.name.startswith("pala") and o.type == "MESH"])
    pala = (pala_lo + pala_hi) / 2
    cam.location = cabeza + Vector(toma["desde"])
    mirar(cam, cabeza.lerp(pala, toma["mezcla_pala"]))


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
        sc.frame_set(cuadro)
        trans = toma["transparente"]
        r.film_transparent = trans
        r.image_settings.color_mode = "RGBA" if trans else "RGB"
        for nombre_obj in ("domo_estudio", "piso_estudio"):
            o = bpy.data.objects.get(nombre_obj)
            if o:
                o.hide_render = trans
        cam.data.lens = toma["lente"]
        cam.data.shift_x, cam.data.shift_y = toma["corrimiento"]
        (encuadrar_camion if toma["sujeto"] == "camion" else encuadrar_cara)(cam, toma)
        r.filepath = os.path.join(os.path.abspath(a.salida), f"{nombre}.png")
        t1 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        print(f"Toma {nombre}: {time.perf_counter() - t1:.1f} s · cámara {tuple(round(v, 2) for v in cam.location)}",
              flush=True)


if __name__ == "__main__":
    main()
