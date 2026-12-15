"""Renderiza un rango de cuadros de la prueba de 30 s en GitHub Actions.

    blender -b --python-exit-code 1 -P escenas/render_camion_30s.py -- \
        --assets assets --inicio 1 --fin 60 --salida out/frames --tiempos out/tiempos.json

Escribe tiempos.json con el mismo formato que escenas/prueba.py, para que
scripts/unir_y_revisar.py una los pedazos.
"""
import argparse
import math
import json
import os
import sys
import time

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)


# Perfiles de calidad para medir costo contra calidad (se aplican encima de ambiente.eevee_calidad).
PERFILES = {
    "base": {},
    # neblina más gruesa y con menos pasos (lo que más pesa en GPU)
    "neblina": {"volumetric_tile_size": "16", "volumetric_samples": 24, "volumetric_shadow_samples": 6},
    # + sombras suaves con menos rayos y reflejos a media resolución
    "ligero": {"volumetric_tile_size": "16", "volumetric_samples": 24, "volumetric_shadow_samples": 6,
               "shadow_ray_count": 1, "shadow_step_count": 6, "rt_escala": "2"},
    # + aún menos neblina y sin rebote global rápido
    "minimo": {"volumetric_tile_size": "16", "volumetric_samples": 16, "volumetric_shadow_samples": 4,
               "shadow_ray_count": 1, "shadow_step_count": 4, "rt_escala": "2", "use_fast_gi": False},
    # 3D ligero estilo explicación: sin calle ni neblina, fondo liso; el HDRI sigue iluminando
    "estudio": {"estudio": True},
}


def _estudio(sc):
    calle = bpy.data.collections.get("calle")
    if calle:
        calle.hide_render = True
    nt = sc.world.node_tree
    salida = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    for enlace in list(salida.inputs["Volume"].links):  # sin neblina
        nt.links.remove(enlace)
    # Fondo liso: un domo que solo ve la cámara. Antes era un nodo "Is Camera Ray" en el mundo, pero en
    # las GPU de Modal ese mundo a veces se dibujaba encima de todo (cuadros tapados con el color del fondo).
    # El mundo queda con la foto 360° para la luz y los reflejos.
    color = (0.03, 0.05, 0.09, 1)  # azul muy oscuro, como de estudio
    _domo_estudio(color)
    _piso_estudio(color)
    # Sombra suave, como en los videos de estudio de Jared Owen (en la calle sigue nítida).
    sol = bpy.data.objects.get("sol")
    if sol:
        sol.data.angle = math.radians(7)
    # La bruma del compositor aclara el fondo pero no el piso cercano: dejaría un horizonte marcado.
    arbol = getattr(sc, "compositing_node_group", None)
    if arbol:
        for n in arbol.nodes:
            if n.type == "MAP_RANGE" and any(l.from_socket.name == "Mist" for l in n.inputs["Value"].links):
                n.inputs["To Max"].default_value = 0.0


def _domo_estudio(color, radio=80.0):
    """Esfera grande con el color del fondo, visible solo para la cámara (no da luz ni sombra)."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radio, segments=48, ring_count=24, location=(0, 0, 0))
    domo = bpy.context.object
    domo.name = "domo_estudio"
    m = bpy.data.materials.new("domo_estudio")
    domo.data.materials.append(m)
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    luz = nt.nodes.new("ShaderNodeEmission")
    luz.inputs["Color"].default_value = color
    nt.links.new(luz.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    for prop in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter",
                 "visible_shadow"):
        if hasattr(domo, prop):
            setattr(domo, prop, False)
    # que ninguna cámara lo recorte
    for cam in bpy.data.cameras:
        cam.clip_end = max(cam.clip_end, radio * 1.5)


def _piso_estudio(color_fondo, cerca=6.0, lejos=22.0):
    """Piso mate que recibe las sombras y se funde con el color del fondo a lo lejos."""
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))  # no depende del cursor 3D
    piso = bpy.context.object
    piso.name = "piso_estudio"
    m = bpy.data.materials.new("piso_estudio")
    piso.data.materials.append(m)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.09, 0.13, 0.21, 1)
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.inputs["Specular IOR Level"].default_value = 0.1
    salida = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    posicion = nt.nodes.new("ShaderNodeNewGeometry")
    distancia = nt.nodes.new("ShaderNodeVectorMath")
    distancia.operation = "LENGTH"
    nt.links.new(posicion.outputs["Position"], distancia.inputs[0])
    fundido = nt.nodes.new("ShaderNodeMapRange")
    fundido.interpolation_type = "SMOOTHSTEP"
    fundido.inputs["From Min"].default_value = cerca
    fundido.inputs["From Max"].default_value = lejos
    nt.links.new(distancia.outputs["Value"], fundido.inputs["Value"])
    liso = nt.nodes.new("ShaderNodeEmission")
    liso.inputs["Color"].default_value = color_fondo
    mezcla = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fundido.outputs["Result"], mezcla.inputs[0])
    nt.links.new(bsdf.outputs[0], mezcla.inputs[1])
    nt.links.new(liso.outputs[0], mezcla.inputs[2])
    nt.links.new(mezcla.outputs[0], salida.inputs["Surface"])


def aplicar_perfil(sc, nombre):
    e = sc.eevee
    for prop, valor in PERFILES[nombre].items():
        try:
            if prop == "estudio":
                _estudio(sc)
            elif prop == "rt_escala":
                e.ray_tracing_options.resolution_scale = valor
            else:
                setattr(e, prop, valor)
        except (AttributeError, TypeError) as err:
            print("perfil: no se pudo", prop, err, flush=True)


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--assets", required=True)
    p.add_argument("--inicio", type=int, default=0)
    p.add_argument("--fin", type=int, default=0)
    p.add_argument("--rangos", default="", help='varios rangos en una sola armada de la escena: "a-b c-d" (reemplaza a --inicio/--fin)')
    p.add_argument("--salida", default="out/frames")
    p.add_argument("--tiempos", default="out/tiempos.json")
    p.add_argument("--muestras", type=int, default=16)
    p.add_argument("--porcentaje", type=int, default=100)
    p.add_argument("--motor", choices=["eevee", "cycles"], default="eevee")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--perfil", default="base", help="ajustes de calidad: " + ", ".join(PERFILES))
    p.add_argument("--escena", default="camion_30s", help="módulo de escena: camion_30s o camion_7min")
    p.add_argument("--hilos-shader", type=int, default=0, help="hilos para compilar shaders (0 = automático)")
    return p.parse_args(argv)


def _motor(sc, a):
    """Deja el motor pedido y devuelve en qué hardware corre de verdad."""
    if a.motor == "eevee":
        try:
            import gpu
            return f"{gpu.platform.vendor_get()} | {gpu.platform.renderer_get()} | {gpu.platform.backend_type_get()}"
        except Exception as e:  # sin contexto de GPU
            return f"desconocido ({e})"
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for tipo in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = tipo
            prefs.get_devices()
        except TypeError:
            continue
        gpus = [d for d in prefs.devices if d.type == tipo]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == tipo
            sc.cycles.device = "GPU"
            sc.cycles.samples = a.muestras
            sc.cycles.use_denoising = True
            sc.cycles.denoiser = "OPTIX" if tipo == "OPTIX" else "OPENIMAGEDENOISE"
            return f"{tipo} | " + ", ".join(d.name for d in gpus)
    sc.cycles.device = "CPU"
    sc.cycles.samples = a.muestras
    return "CPU (no se encontró GPU)"


def main():
    a = args()
    t0 = time.perf_counter()
    sistema = bpy.context.preferences.system
    if a.hilos_shader:
        sistema.gpu_shader_workers = a.hilos_shader
    print(f"GPU: backend {sistema.gpu_backend}, hilos de shaders {sistema.gpu_shader_workers}", flush=True)
    import addon_utils
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
    # Escena vacía.
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    import importlib
    if a.escena.startswith("ficha:"):  # escena armada desde escenas/fichas/<nombre>.json
        escena = importlib.import_module("desde_ficha")
        escena.FICHA = os.path.join(AQUI, "fichas", a.escena.split(":", 1)[1] + ".json")
    else:
        escena = importlib.import_module(a.escena)
    escena.FPS = a.fps  # todas las llaves y cortes se calculan en segundos con s()
    rangos = [tuple(int(x) for x in r.split("-")) for r in a.rangos.split()] or [(a.inicio, a.fin)]
    if hasattr(escena, "RANGOS") and a.escena.startswith("ficha:"):
        escena.RANGOS = rangos   # desde_ficha arma solo lo que usan las tomas de estos cuadros
    sc = escena.armar(os.path.abspath(a.assets))
    r = sc.render
    sc.eevee.taa_render_samples = a.muestras
    aplicar_perfil(sc, a.perfil)
    dispositivo = _motor(sc, a)
    r.resolution_percentage = a.porcentaje
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.compression = 15
    r.filepath = os.path.join(os.path.abspath(a.salida), "f_####")
    marcas = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    muestras_toma = {}   # "muestras" de la toma en la ficha: se aplican cuadro a cuadro
    if a.escena.startswith("ficha:") and a.motor == "eevee":
        ficha = escena.leer(escena.FICHA)
        for toma, f0, f1 in escena.cuadros_de_tomas(ficha, a.fps):
            if toma.get("muestras"):
                muestras_toma.update({f: int(toma["muestras"]) for f in range(f0, f1 + 1)})
    if muestras_toma:
        bpy.app.handlers.render_pre.append(
            lambda scn, *_: setattr(scn.eevee, "taa_render_samples", muestras_toma.get(scn.frame_current, a.muestras)))
    preparacion = time.perf_counter() - t0
    print(f"Escena lista en {preparacion:.1f} s; motor {r.engine}; dispositivo {dispositivo}", flush=True)

    tiempos, marca = [], {}
    bpy.app.handlers.render_pre.append(lambda *_: marca.__setitem__("t", time.perf_counter()))

    def escrito(scn, *_):
        dt = time.perf_counter() - marca["t"]
        tiempos.append(dt)
        print(f"Cuadro {scn.frame_current}: {dt:.2f} s", flush=True)

    bpy.app.handlers.render_write.append(escrito)
    t1 = time.perf_counter()
    for ini, fin in rangos:   # un solo armado de la escena para todos los rangos del trabajo
        sc.frame_start, sc.frame_end = ini, fin
        previas = [m for m in marcas if m.frame <= ini]   # la cámara activa la eligen los marcadores
        if previas:
            sc.camera = previas[-1].camera
        tiempos_antes = len(tiempos)
        bpy.ops.render.render(animation=True)
        if len(rangos) > 1:   # un tiempos por rango, para que cada trozo conserve su inicio y su fin
            base, ext = os.path.splitext(os.path.abspath(a.tiempos))
            os.makedirs(os.path.dirname(base), exist_ok=True)
            with open(f"{base}_{ini}-{fin}{ext}", "w") as fh:
                json.dump(dict(motor=a.motor, perfil=a.perfil, muestras=a.muestras, fps=a.fps, dispositivo=dispositivo, inicio=ini, fin=fin,
                               cuadros=len(tiempos) - tiempos_antes, por_cuadro_s=tiempos[tiempos_antes:], preparacion_s=preparacion,
                               version_blender=bpy.app.version_string), fh, indent=1)
    total = time.perf_counter() - t1
    if a.motor == "eevee":  # el contexto de GPU ya existe después del primer cuadro
        dispositivo = _motor(sc, a)
        print(f"EEVEE corrió en: {dispositivo}", flush=True)
    os.makedirs(os.path.dirname(os.path.abspath(a.tiempos)), exist_ok=True)
    with open(a.tiempos, "w") as fh:
        json.dump(dict(motor=a.motor, perfil=a.perfil, muestras=a.muestras, fps=a.fps, dispositivo=dispositivo, inicio=rangos[0][0], fin=rangos[-1][1], cuadros=len(tiempos),
                       preparacion_s=preparacion, render_total_s=total, por_cuadro_s=tiempos,
                       version_blender=bpy.app.version_string), fh, indent=1)
    print(f"Render: {len(tiempos)} cuadros en {total:.1f} s", flush=True)
    if len(tiempos) != sum(b - a_ + 1 for a_, b in rangos):
        raise RuntimeError("Faltan cuadros")


if __name__ == "__main__":
    main()
