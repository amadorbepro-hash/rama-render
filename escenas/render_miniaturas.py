"""Fotos para miniaturas, de cualquier video: su escena congelada en un momento, con cámaras de foto.

No son cuadros del video: cada toma tiene su propia cámara, su perfil de luz y, si va sobre un fondo
diseñado, fondo transparente. Las letras y el fondo se ponen después (render/scripts/miniaturas.py).

    blender -b --python-exit-code 1 -P escenas/render_miniaturas.py -- \
        --assets assets --config miniaturas/video01_camion.json --salida out/fotos --tomas "A1 B1"

Cada video tiene su archivo en render/miniaturas/<video>.json (no hay nada del video en este código):

    {
      "escena": "camion_v2",            módulo de escenas/ con armar(assets) -> scene
      "fps": 24,
      "sujeto": {"colecciones": ["camion", "bolsas"], "prefijos": ["pala"]},
                                        lo que la miniatura no debe tapar. Si la escena ya trae una
                                        colección llamada "sujeto", se usa esa y esto sobra.
                                        El personaje (la armadura y sus hijos) entra solo, si hay.
      "foco": "obj_cabeza",             objeto al que apuntan la flecha y el círculo (opcional; cada toma
                                        puede traer el suyo con "foco"; sin
                                        foco, el centro del personaje o, si no hay, del sujeto)
      "brillo_maximo": 1.8,             tope de las emisiones fuertes en fotos sin fondo (opcional)
      "tomas": {
        "A1": {"t": 171.5, "perfil": "estudio", "transparente": true, "rayos": 1,
               "encuadre": "sujeto", "vista": [1, 0.55, 0.32], "lente": 50,
               "ancho": 0.8, "centro_x": 0.6, "centro_y": 0.64},
        "C5": {"t": 87.0, "perfil": "base", "transparente": false,
               "encuadre": "foco", "desde": [3.2, 3.6, -0.6], "mira": [-1, -1.2, 0.4], "lente": 26,
               "cara": ["terror", 0.85], "mirada": [16, 0]}
      }
    }

  encuadre "sujeto": la cámara se aleja en la dirección `vista` hasta que el sujeto ocupa `ancho` del
                     cuadro sin pasar de `alto` (0.85 si no se dice), y se corre para que su centro caiga en (centro_x, centro_y). Sirve igual para
                     un camión que para una licuadora.
  encuadre "foco":   la cámara se pone a `desde` metros del foco y mira a foco + `mira`.
                     Opcional: `pos_foco` [x, y] (0..1 desde arriba a la izquierda) pone el foco ahí en la foto
                     sin cambiar el ángulo; `inclinar` (grados) gira la cámara sobre su eje.
  marca:             objeto al que apuntan flecha y círculo (si no, el foco de la toma).
  perfil: "base" (la escena como está) o uno de render_camion_30s.PERFILES ("estudio": fondo liso).
  rayos: fuerza la propiedad de objeto "rayos" en ese cuadro (si la escena la usa).
  cara / mirada: solo si hay personaje MPFB (escenas/personaje.py).

Cada toma deja: NOMBRE.png (la foto), NOMBRE_mascara.png (silueta exacta del sujeto) y NOMBRE.json
(dónde caen el foco y el personaje en la foto, de 0 a 1 desde arriba a la izquierda).
"""
import argparse
import importlib
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Euler, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--assets", required=True)
    p.add_argument("--config", required=True, help="render/miniaturas/<video>.json")
    p.add_argument("--salida", default="out/fotos")
    p.add_argument("--tomas", default="", help="nombres separados por espacio (vacío = todas)")
    p.add_argument("--muestras", type=int, default=64)
    p.add_argument("--porcentaje", type=int, default=100)
    p.add_argument("--log", default="", help="archivo de log (termina en FIN OK / FIN ERROR; el Blender de la Store no devuelve salida)")
    return p.parse_args(argv)


# ---------------------------------------------------------------- sujeto, personaje y foco
def personaje_objs():
    return [o for rig in bpy.data.objects if rig.type == "ARMATURE"
            for o in rig.children_recursive if o.type == "MESH" and o.visible_get()]


def sujeto(cfg):
    """Lo que la miniatura no debe tapar."""
    col = bpy.data.collections.get("sujeto")
    if col and not cfg.get("sujeto", {}).get("forzar"):   # "forzar": la regla manda aunque exista la colección
        objs = set(col.all_objects)
    else:
        regla = cfg.get("sujeto", {})
        objs = set()
        for nombre in regla.get("colecciones", []):
            c = bpy.data.collections.get(nombre)
            if c:
                objs |= set(c.all_objects)
            else:
                print(f"aviso: no existe la colección {nombre!r}", flush=True)
        prefijos = tuple(regla.get("prefijos", []))
        if prefijos:
            objs |= {o for o in bpy.data.objects if o.name.startswith(prefijos)}
        objs |= {bpy.data.objects[n] for n in regla.get("objetos", []) if n in bpy.data.objects}
        for n in regla.get("hijos_de", []):   # un objeto raíz y todo lo que cuelga de él (un auto entero)
            if n in bpy.data.objects:
                objs |= {bpy.data.objects[n], *bpy.data.objects[n].children_recursive}
            else:
                print(f"aviso: no existe el objeto {n!r}", flush=True)
    for rig in (o for o in bpy.data.objects if o.type == "ARMATURE"):
        objs |= {rig, *rig.children_recursive}
    objs = {o for o in objs if not o.name.startswith("telon")}  # el telón negro es fondo, no sujeto
    if not any(o.type == "MESH" for o in objs):
        raise SystemExit("El sujeto está vacío: pon los objetos en una colección 'sujeto' o llena "
                         "\"sujeto\" en la configuración del video.")
    return objs


def caja(objs):
    """Esquinas min/max del conjunto, en coordenadas del mundo."""
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" and o.visible_get()
           for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def punto_foco(cfg):
    """El objeto 'foco' de la configuración; si no hay, el centro del personaje; si no, el del sujeto."""
    nombre = cfg.get("foco")
    if nombre and nombre in bpy.data.objects:
        return bpy.data.objects[nombre].matrix_world.translation.copy()
    gente = personaje_objs()
    lo, hi = caja(gente) if gente else caja(sujeto(cfg))
    return (lo + hi) / 2


# ---------------------------------------------------------------- cámara
def mirar(cam, objetivo):
    d = Vector(objetivo) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camara_foto(sc):
    datos = bpy.data.cameras.new("cam_foto")
    cam = bpy.data.objects.new("cam_foto", datos)
    sc.collection.objects.link(cam)
    datos.sensor_width = 36
    datos.clip_start = 0.02
    datos.clip_end = 1000
    return cam


def _proyectar(cam, pts):
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    return [world_to_camera_view(bpy.context.scene, cam, p) for p in pts]


def encuadrar_sujeto(cam, toma, cfg):
    """Distancia y corrimiento medidos proyectando la caja del sujeto en la cámara (cualquier objeto)."""
    lo, hi = caja(sujeto(cfg))
    centro = (lo + hi) / 2
    esquinas = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    direccion = Vector(toma["vista"]).normalized()
    cam.data.shift_x = cam.data.shift_y = 0.0
    tam = (hi - lo).length
    cerca, lejos = tam * 0.05, tam * 50
    # objetos anchos (camión) los limita `ancho`; objetos altos (licuadora) los limita `alto`
    for _ in range(40):  # búsqueda binaria de la distancia que da el tamaño pedido
        dist = (cerca + lejos) / 2
        cam.location = centro + direccion * dist
        mirar(cam, centro)
        pr = _proyectar(cam, esquinas)
        xs, ys = [p.x for p in pr], [p.y for p in pr]
        if max(xs) - min(xs) > toma.get("ancho", 0.7) or max(ys) - min(ys) > toma.get("alto", 0.85):
            cerca = dist
        else:
            lejos = dist
    pr = _proyectar(cam, esquinas)
    cx = (max(p.x for p in pr) + min(p.x for p in pr)) / 2
    cy = (max(p.y for p in pr) + min(p.y for p in pr)) / 2
    cam.data.shift_x = cx - toma.get("centro_x", 0.5)
    cam.data.shift_y = (cy - (1 - toma.get("centro_y", 0.5))) * 9 / 16  # shift en unidades del ancho


def encuadrar_foco(cam, toma, cfg):
    foco = punto_foco(cfg)
    cam.location = foco + Vector(toma["desde"])
    mirar(cam, foco + Vector(toma.get("mira", (0, 0, 0))))
    cam.data.shift_x = cam.data.shift_y = 0.0
    if toma.get("pos_foco"):  # dónde cae el foco en la foto, (x, y) de 0 a 1 desde arriba a la izquierda
        cam.data.shift_x = 0.5 - toma["pos_foco"][0]
        cam.data.shift_y = (toma["pos_foco"][1] - 0.5) * 9 / 16
    if toma.get("inclinar"):  # giro de la cámara sobre su eje, en grados (fotos en diagonal)
        cam.rotation_euler = (cam.rotation_euler.to_quaternion()
                              @ Euler((0, 0, math.radians(toma["inclinar"]))).to_quaternion()).to_euler()


# ---------------------------------------------------------------- ajustes de la escena
def forzar_rayos(valor, cuadro):
    """Deja la propiedad 'rayos' en `valor` justo en este cuadro (llave encima de la animación)."""
    for o in bpy.data.objects:
        if "rayos" in o.keys():
            o["rayos"] = float(valor)
            o.keyframe_insert('["rayos"]', frame=cuadro)


def tope_de_brillo(tope):
    """Una emisión fuerte sobre fondo oscuro se ve de color; en una foto sin fondo sale casi blanca."""
    for m in bpy.data.materials:
        if m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "EMISSION" and n.inputs["Strength"].default_value > tope * 1.5:
                    n.inputs["Strength"].default_value = tope


def poner_cara(toma, cuadro):
    if not toma.get("cara"):
        return
    rig = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    if rig is None:
        print("aviso: la toma pide cara pero la escena no tiene personaje", flush=True)
        return
    import personaje
    personaje.cara(rig, toma["cara"][0], toma["cara"][1], cuadro=cuadro, ojos=False)
    personaje.mirar(rig, *toma.get("mirada", (0, 0)), cuadro=cuadro)


# ---------------------------------------------------------------- salidas extra
def mascara(sc, cfg, ruta):
    """Silueta exacta del sujeto (render rápido de Workbench con fondo transparente)."""
    r = sc.render
    antes = dict(engine=r.engine, film=r.film_transparent, pct=r.resolution_percentage,
                 modo=r.image_settings.color_mode, ruta=r.filepath)
    mios = sujeto(cfg)
    # un telón oscuro de fondo tapa lo que hay detrás: se deja visible, pintado de negro, y se borra de la máscara
    telones = [o for o in bpy.data.objects if o.name.startswith("telon") and not o.hide_render]
    ocultos = [o for o in bpy.data.objects if o not in mios and o not in telones and not o.hide_render
               and o.type != "CAMERA"]
    colores = {o: tuple(o.color) for o in list(mios) + telones}
    for o in mios:
        o.color = (1, 1, 1, 1)
    for o in telones:
        o.color = (0, 0, 0, 1)
    sh = sc.display.shading
    shading = (sh.light, sh.color_type)
    sh.light, sh.color_type = "FLAT", "OBJECT"
    acciones = {}
    for o in ocultos:  # la animación (ocultar/mostrar piezas) pisaría hide_render: se quita un momento
        if o.animation_data and o.animation_data.action:
            acciones[o] = o.animation_data.action
            o.animation_data.action = None
        o.hide_render = True
    comp = r.use_compositing  # el brillo (bloom) del compositor ensucia el alfa de la máscara
    r.use_compositing = False
    r.engine = "BLENDER_WORKBENCH"
    r.film_transparent = True
    r.resolution_percentage = 50
    r.image_settings.color_mode = "RGBA"
    r.filepath = ruta
    bpy.ops.render.render(write_still=True)
    sh.light, sh.color_type = shading
    for o, c in colores.items():
        o.color = c
    if telones:
        img = bpy.data.images.load(ruta)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)
        px[:, 3] *= px[:, 0] > 0.5
        img.pixels = px.ravel().tolist()
        img.filepath_raw, img.file_format = ruta, "PNG"
        img.save()
        bpy.data.images.remove(img)
    for o in ocultos:
        o.hide_render = False
        if o in acciones:
            o.animation_data.action = acciones[o]
    sc.frame_set(sc.frame_current)
    r.engine, r.film_transparent, r.resolution_percentage = antes["engine"], antes["film"], antes["pct"]
    r.use_compositing = comp
    r.image_settings.color_mode, r.filepath = antes["modo"], antes["ruta"]


def datos_toma(cam, cfg, ruta, sin_personaje=False):
    """Dónde caen el foco y el personaje en la foto (0..1, desde arriba a la izquierda)."""
    f = _proyectar(cam, [punto_foco(cfg)])[0]
    datos = dict(foco=[round(f.x, 4), round(1 - f.y, 4)],
                 foco_visible=bool(0 <= f.x <= 1 and 0 <= f.y <= 1 and f.z > 0))
    gente = personaje_objs()
    if gente and not sin_personaje:   # "sin_personaje": la miniatura apunta al foco, no al cuerpo entero
        pr = _proyectar(cam, [o.matrix_world @ Vector(c) for o in gente for c in o.bound_box])
        datos["personaje"] = [round(min(p.x for p in pr), 4), round(1 - max(p.y for p in pr), 4),
                              round(max(p.x for p in pr), 4), round(1 - min(p.y for p in pr), 4)]
    # nombres de antes (fotos del video 01)
    datos["cabeza"], datos["cabeza_visible"] = datos["foco"], datos["foco_visible"]
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(datos, fh)


# ---------------------------------------------------------------- principal
def main():
    a = args()
    with open(a.config, encoding="utf-8") as fh:
        cfg = json.load(fh)
    tomas = cfg["tomas"]
    pedidas = a.tomas.split() or list(tomas)
    faltan = [n for n in pedidas if n not in tomas]
    if faltan:
        raise SystemExit(f"Tomas que no están en {a.config}: {faltan}")
    t0 = time.perf_counter()
    try:
        import addon_utils
        addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    except Exception as e:  # escenas sin personaje no lo necesitan
        print("MPFB no disponible:", e, flush=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    if cfg["escena"].startswith("ficha:"):
        escena = importlib.import_module("desde_ficha")
        escena.FICHA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fichas",
                                    cfg["escena"][6:] + ".json")
    else:
        escena = importlib.import_module(cfg["escena"])
    fps = cfg.get("fps", getattr(escena, "FPS", 24))
    escena.FPS = fps
    sc = escena.armar(os.path.abspath(a.assets))
    a_cuadro = getattr(escena, "s", None) or (lambda t: int(round(t * fps)) + 1)
    for m in sc.timeline_markers:  # la cámara la ponemos nosotros, no los marcadores
        m.camera = None
    if cfg.get("brillo_maximo"):
        tope_de_brillo(cfg["brillo_maximo"])
    cam = camara_foto(sc)
    sc.camera = cam
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 2560, 1440, a.porcentaje
    sc.eevee.taa_render_samples = a.muestras
    r.image_settings.file_format = "PNG"
    r.image_settings.compression = 15
    os.makedirs(a.salida, exist_ok=True)
    # los perfiles cambian la escena sin vuelta atrás: primero las tomas "base"
    pedidas.sort(key=lambda n: tomas[n].get("perfil", "base") != "base")
    perfil_puesto = "base"
    print(f"Escena {cfg['escena']} lista en {time.perf_counter() - t0:.1f} s", flush=True)
    for nombre in pedidas:
        toma = tomas[nombre]
        perfil = toma.get("perfil", "base")
        if perfil != perfil_puesto:
            import render_camion_30s as R
            R.aplicar_perfil(sc, perfil)
            perfil_puesto = perfil
        cuadro = a_cuadro(toma.get("t", 0.0))
        if toma.get("rayos") is not None:
            forzar_rayos(toma["rayos"], cuadro)
        poner_cara(toma, cuadro)
        sc.frame_set(cuadro)
        trans = bool(toma.get("transparente", False))
        r.film_transparent = trans
        r.image_settings.color_mode = "RGBA" if trans else "RGB"
        for nombre_obj in ("domo_estudio", "piso_estudio"):
            o = bpy.data.objects.get(nombre_obj)
            if o and toma.get("estudio", True):   # "estudio": false = la escena ya trae su propio lugar (no tocar el domo)
                o.hide_render = trans
        if toma.get("brillo_llamas"):  # sube la emisión de las llamas (materiales tf_llama*) solo en esta foto
            for m in bpy.data.materials:
                if m.node_tree and m.name.startswith("tf_llama"):
                    for n in m.node_tree.nodes:
                        if n.type == "EMISSION":
                            n.inputs["Strength"].default_value *= toma["brillo_llamas"]
            toma = {**toma, "brillo_llamas": 0}
        cam.data.lens = toma.get("lente", 35)
        encuadre = toma.get("encuadre", "sujeto")
        cfg_t = {**cfg, "foco": toma.get("foco", cfg.get("foco"))}  # cada toma puede apuntar a otro foco
        cfg_m = {**cfg, "foco": toma.get("marca", cfg_t["foco"])}  # "marca": a qué apuntan flecha y círculo
        cfg_u = cfg
        if toma.get("sujeto"):   # la toma trae su propia regla de sujeto (p. ej. otro lugar de la escena)
            cfg_u = {**cfg, "sujeto": toma["sujeto"]}
            cfg_t, cfg_m = {**cfg_t, "sujeto": toma["sujeto"]}, {**cfg_m, "sujeto": toma["sujeto"]}
        (encuadrar_sujeto if encuadre == "sujeto" else encuadrar_foco)(cam, toma, cfg_t)
        base = os.path.join(os.path.abspath(a.salida), nombre)
        r.filepath = base + ".png"
        t1 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        mascara(sc, cfg_u, base + "_mascara.png")
        datos_toma(cam, cfg_m, base + ".json", toma.get("sin_personaje", False))
        print(f"Toma {nombre}: {time.perf_counter() - t1:.1f} s · cámara {tuple(round(v, 2) for v in cam.location)}",
              flush=True)


def con_log():
    ruta = args().log
    if not ruta:
        return main()
    sys.stdout = sys.stderr = log = open(ruta, "w", encoding="utf-8")
    try:
        main()
        print("FIN OK", flush=True)
    except BaseException:
        import traceback
        traceback.print_exc()
        print("FIN ERROR", flush=True)
    log.close()


if __name__ == "__main__":
    con_log()
