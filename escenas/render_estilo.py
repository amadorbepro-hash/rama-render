"""Renderiza una toma de una ficha en local: un cuadro fijo o el clip entero, con el tiempo de cada cuadro.

    blender -b -P escenas/render_estilo.py -- FICHA TOMA SALIDA [--cuadro 0.5] [--ancho 1920 --alto 1080]
                                              [--muestras 16] [--clip]

Sin --clip: un PNG en SALIDA (ruta del archivo) del cuadro a la fracción --cuadro de la toma.
Con --clip: SALIDA es el .mp4 (todos los cuadros de la toma). El log queda en SALIDA + ".log"
(la Blender de la Store no muestra consola). Un proceso por foto: la GPU local tiene 512 MB.
"""
import argparse
import os
import sys
import time
import traceback

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("ficha")
    p.add_argument("toma")
    p.add_argument("salida")
    p.add_argument("--cuadro", type=float, default=0.5)
    p.add_argument("--ancho", type=int, default=1920)
    p.add_argument("--alto", type=int, default=1080)
    p.add_argument("--muestras", type=int, default=16)
    p.add_argument("--clip", action="store_true")
    p.add_argument("--frames", type=int, default=0, help="con --clip: solo los primeros N cuadros")
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    salida = os.path.abspath(a.salida)
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    log = open(salida + ".log", "w", encoding="utf-8")

    def anota(*t):
        print(*t, file=log, flush=True)

    try:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        import desde_ficha

        t0 = time.perf_counter()
        ficha = desde_ficha.leer(a.ficha)
        desde_ficha.FPS = ficha.get("fps", 24)
        sc = desde_ficha.armar(os.path.join(AQUI, "..", "assets"), ficha)
        sc.eevee.taa_render_samples = a.muestras
        sc.render.resolution_x, sc.render.resolution_y = a.ancho, a.alto
        sc.render.resolution_percentage = 100
        anota(f"escena lista en {time.perf_counter() - t0:.1f} s; motor {sc.render.engine}")
        marcas = {m.name: m for m in sc.timeline_markers if m.camera}
        toma, f0, f1 = next(t for t in desde_ficha.cuadros_de_tomas(ficha, desde_ficha.FPS) if t[0]["id"] == a.toma)
        sc.camera = marcas[a.toma].camera
        tiempos = []
        bpy.app.handlers.render_pre.append(lambda *_: tiempos.append(-time.perf_counter()))
        bpy.app.handlers.render_post.append(lambda *_: tiempos.__setitem__(-1, tiempos[-1] + time.perf_counter()))
        if a.clip:
            sc.frame_start, sc.frame_end = f0, (f0 + a.frames - 1 if a.frames else f1)
            try:  # Blender 5: el video es un tipo de medio aparte
                sc.render.image_settings.media_type = "VIDEO"
            except (AttributeError, TypeError):
                pass
            sc.render.image_settings.file_format = "FFMPEG"
            sc.render.ffmpeg.format, sc.render.ffmpeg.codec = "MPEG4", "H264"
            sc.render.ffmpeg.constant_rate_factor = "HIGH"
            sc.render.filepath = salida
            bpy.ops.render.render(animation=True)
        else:
            f = f0 + int(round((f1 - f0) * a.cuadro))
            sc.frame_set(f)
            sc.render.image_settings.file_format = "PNG"
            sc.render.filepath = salida
            bpy.ops.render.render(write_still=True)
            anota(f"cuadro {f}")
        anota("tiempos por cuadro (s):", [round(t, 2) for t in tiempos])
        anota("FIN OK")
    except Exception:
        anota(traceback.format_exc())


main()
