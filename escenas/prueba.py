"""Escena de prueba de render (pieza 1 del Proyecto Rama).

Una maquina simple (dos engranes que engranan, una biela que mueve un piston),
un muneco liso que camina y senala, camara en movimiento, luz de area y fondo
HDRI de Poly Haven, mas dos modelos de Poly Haven (barril y caja de
herramientas). Todo se construye desde cero con este script: no hay .blend.

Uso (sin pantalla):
    blender -b --factory-startup --python-exit-code 1 -P escenas/prueba.py -- \
        --motor eevee|cycles --inicio 1 --fin 1350 \
        --salida out/frames --assets assets --tiempos out/tiempos.json

La animacion es analitica (cada valor sale de una formula del tiempo), asi que
cualquier tramo de cuadros se puede renderizar por separado y los tramos pegan
exactos: el cuadro N es identico lo renderice el trabajo que lo renderice.
"""
import argparse
import json
import math
import os
import sys
import time

import bmesh
import bpy
import mathutils

FPS = 30


# ----------------------------------------------------------------- argumentos
def leer_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--motor", choices=["eevee", "cycles"], default="eevee")
    p.add_argument("--inicio", type=int, default=1)
    p.add_argument("--fin", type=int, default=30)
    p.add_argument("--segundos", type=float, default=45.0)
    p.add_argument("--salida", default="out/frames")
    p.add_argument("--assets", default="assets")
    p.add_argument("--tiempos", default="out/tiempos.json")
    p.add_argument("--muestras-cycles", type=int, default=24)
    p.add_argument("--muestras-eevee", type=int, default=16)
    return p.parse_args(argv)


# ------------------------------------------------------------------ utilidades
def material(nombre, color, metal=0.0, rugosidad=0.5):
    m = bpy.data.materials.new(nombre)
    if hasattr(m, "use_nodes") and not m.use_nodes:
        try:
            m.use_nodes = True
        except Exception:
            pass
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rugosidad
    m.diffuse_color = (*color, 1.0)
    return m


def objeto(nombre, malla, mat=None, padre=None, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(nombre, malla)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        ob.data.materials.append(mat)
    ob.parent = padre
    ob.location = loc
    return ob


def vacio(nombre, padre=None, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = padre
    ob.location = loc
    return ob


def malla_desde_bmesh(nombre, bm, suave=False):
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    if suave:
        for p in me.polygons:
            p.use_smooth = True
    return me


def caja(nombre, tam, desplazar=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * tam[0] + desplazar[0]
        v.co.y = v.co.y * tam[1] + desplazar[1]
        v.co.z = v.co.z * tam[2] + desplazar[2]
    return malla_desde_bmesh(nombre, bm)


def cilindro_y(nombre, radio, grosor, lados=48):
    """Cilindro con su eje a lo largo de Y (las piezas giran sobre Y)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=lados, radius1=radio,
                          radius2=radio, depth=grosor)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                     matrix=mathutils.Matrix.Rotation(math.pi / 2, 3, "X"))
    return malla_desde_bmesh(nombre, bm, suave=True)


def cilindro_z(nombre, radio, largo, base_en_origen=False, lados=32):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=lados, radius1=radio,
                          radius2=radio, depth=largo)
    if base_en_origen:
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, largo / 2))
    return malla_desde_bmesh(nombre, bm, suave=True)


def engrane(nombre, radio, dientes, grosor):
    """Perfil de engrane en el plano XZ, extruido a lo largo de Y."""
    mod = radio / dientes
    paso = 2 * math.pi / dientes
    pts = []
    for i in range(dientes):
        a = i * paso
        for frac, r in ((0.0, radio - mod), (0.25, radio + mod),
                        (0.5, radio + mod), (0.75, radio - mod)):
            ang = a + frac * paso
            pts.append((r * math.cos(ang), -grosor / 2, r * math.sin(ang)))
    bm = bmesh.new()
    verts = [bm.verts.new(p) for p in pts]
    cara = bm.faces.new(verts)
    ext = bmesh.ops.extrude_face_region(bm, geom=[cara])
    nuevos = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=nuevos, vec=(0, grosor, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return malla_desde_bmesh(nombre, bm)


def suavizar(ob, niveles=2):
    mod = ob.modifiers.new("Subdiv", "SUBSURF")
    mod.levels = niveles
    mod.render_levels = niveles
    for p in ob.data.polygons:
        p.use_smooth = True


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, x):
    return a + (b - a) * x


# --------------------------------------------------------------- construccion
def limpiar():
    """Quita el cubo, la luz y la camara de la escena de fabrica."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)


def mundo_hdri(ruta_hdr, fuerza=0.8):
    w = bpy.data.worlds.new("Mundo")
    bpy.context.scene.world = w
    if hasattr(w, "use_nodes") and not w.use_nodes:
        try:
            w.use_nodes = True
        except Exception:
            pass
    nt = w.node_tree
    fondo = nt.nodes.get("Background") or nt.nodes.new("ShaderNodeBackground")
    salida = nt.nodes.get("World Output") or nt.nodes.new("ShaderNodeOutputWorld")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(ruta_hdr)
    nt.links.new(env.outputs["Color"], fondo.inputs["Color"])
    nt.links.new(fondo.outputs["Background"], salida.inputs["Surface"])
    fondo.inputs["Strength"].default_value = fuerza


def importar_gltf(ruta, nombre, loc, rot_z=0.0, escala=1.0):
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=ruta)
    nuevos = [o for o in bpy.data.objects if o not in antes]
    raiz = vacio(nombre, loc=loc)
    raiz.rotation_euler[2] = rot_z
    raiz.scale = (escala, escala, escala)
    for o in nuevos:
        if o.parent is None:
            o.parent = raiz
    return raiz


def construir(args):
    limpiar()
    sc = bpy.context.scene

    # Colores pocos y limpios (estilo "3D de pocos colores" de la investigacion)
    m_base = material("Base", (0.08, 0.11, 0.16), 0.2, 0.55)
    m_engA = material("EngraneA", (0.95, 0.45, 0.08), 0.6, 0.35)
    m_engB = material("EngraneB", (0.10, 0.55, 0.60), 0.6, 0.35)
    m_metal = material("Metal", (0.80, 0.80, 0.82), 1.0, 0.25)
    m_piso = material("Piso", (0.35, 0.36, 0.38), 0.0, 0.8)
    m_muneco = material("Muneco", (0.86, 0.84, 0.80), 0.0, 0.45)
    m_acento = material("Acento", (0.90, 0.15, 0.12), 0.0, 0.5)

    # Piso
    objeto("Piso", caja("Piso", (40, 40, 0.1), (0, 0, -0.05)), m_piso)

    # ---- Maquina (todo en el plano XZ, ejes a lo largo de Y)
    maq = vacio("Maquina", loc=(0.6, 0, 0))
    objeto("Base", caja("Base", (3.6, 1.2, 0.4), (0, 0, 0.2)), m_base, maq)
    # postes que sostienen los ejes
    for x in (-0.9, 0.1):
        objeto("Poste", caja("Poste", (0.12, 0.12, 1.0), (x, 0.32, 0.9)), m_base, maq)

    nA, nB, rA, rB = 18, 12, 0.6, 0.4
    gA = objeto("EngraneA", engrane("EngraneA", rA, nA, 0.18), m_engA, maq, (-0.9, 0, 1.4))
    gB = objeto("EngraneB", engrane("EngraneB", rB, nB, 0.18), m_engB, maq, (0.1, 0, 1.4))
    for g in (gA, gB):
        b = g.modifiers.new("Bisel", "BEVEL")
        b.width = 0.008
        b.segments = 2
    objeto("EjeA", cilindro_y("EjeA", 0.07, 0.7), m_metal, maq, (-0.9, 0, 1.4))
    objeto("EjeB", cilindro_y("EjeB", 0.06, 0.8), m_metal, maq, (0.1, 0, 1.4))

    # Manivela (disco coaxial con el engrane B) + perno
    R, L = 0.25, 1.0
    disco = objeto("Disco", cilindro_y("Disco", 0.32, 0.06), m_metal, maq, (0.1, -0.25, 1.4))
    objeto("Perno", cilindro_y("Perno", 0.04, 0.14), m_acento, disco, (R, -0.06, 0))

    # Biela (origen en un extremo, eje local Z)
    biela = objeto("Biela", caja("Biela", (0.07, 0.05, L), (0, 0, L / 2)), m_metal, maq)
    suavizar(biela, 1)

    # Camisa y piston
    objeto("Camisa", cilindro_z("Camisa", 0.17, 0.55, True), m_base, maq, (0.1, -0.32, 2.55))
    objeto("Soporte", caja("Soporte", (0.1, 0.1, 2.6), (0.62, -0.32, 1.7)), m_base, maq)
    objeto("Brazo", caja("BrazoSop", (0.36, 0.08, 0.08), (0.445, -0.32, 2.9)), m_base, maq)
    piston = objeto("Piston", cilindro_z("Piston", 0.14, 0.3), m_engA, maq)

    # ---- Muneco liso
    mun = vacio("Muneco")
    pelvis = objeto("Pelvis", caja("Pelvis", (0.34, 0.22, 0.2)), m_muneco, mun, (0, 0, 0.95))
    torso = objeto("Torso", caja("Torso", (0.4, 0.24, 0.52)), m_muneco, mun, (0, 0, 1.3))
    objeto("Cuello", cilindro_z("Cuello", 0.05, 0.1), m_muneco, mun, (0, 0, 1.6))
    cabeza_piv = vacio("CabezaPivote", mun, (0, 0, 1.62))
    cabeza = objeto("Cabeza", caja("Cabeza", (0.2, 0.22, 0.26), (0, 0, 0.13)), m_muneco, cabeza_piv)
    for o in (pelvis, torso, cabeza):
        suavizar(o, 2)
    brazos, piernas = [], []
    for lado in (-1, 1):
        hombro = vacio("Hombro", mun, (0.26 * lado, 0, 1.5))
        brazo = objeto("Brazo", caja("Brazo", (0.11, 0.11, 0.62), (0, 0, -0.29)), m_muneco, hombro)
        suavizar(brazo, 2)
        brazos.append(hombro)
        cadera = vacio("Cadera", mun, (0.1 * lado, 0, 0.9))
        pierna = objeto("Pierna", caja("Pierna", (0.14, 0.14, 0.9), (0, 0, -0.43)), m_muneco, cadera)
        suavizar(pierna, 2)
        piernas.append(cadera)

    # ---- Poly Haven: barril y caja de herramientas (CC0, bajados en el render)
    a = args.assets
    importar_gltf(os.path.join(a, "barrel_03", "barrel_03.gltf"), "Barril", (2.9, 1.1, 0), 0.4)
    importar_gltf(os.path.join(a, "metal_toolbox", "metal_toolbox.gltf"), "CajaHerr", (-2.2, 0.9, 0), -0.3, 2.0)
    mundo_hdri(os.path.join(a, "studio_small_09", "studio_small_09.hdr"), 0.7)

    # ---- Luz
    luz_d = bpy.data.lights.new("Clave", "AREA")
    luz_d.energy = 900
    luz_d.size = 3.0
    luz = objeto("Clave", luz_d, loc=(-3.0, -4.0, 5.0))
    luz.rotation_euler = (math.radians(50), 0, math.radians(-35))
    rel_d = bpy.data.lights.new("Relleno", "AREA")
    rel_d.energy = 250
    rel_d.size = 4.0
    rel = objeto("Relleno", rel_d, loc=(4.5, 3.0, 3.5))
    rel.rotation_euler = (math.radians(-55), 0, math.radians(125))

    # ---- Camara: pivote que gira + camara hija que se acerca, mira a un objetivo
    objetivo = vacio("Objetivo", loc=(-0.3, 0, 1.25))
    piv = vacio("PivoteCam", loc=(0, 0, 0))
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 32
    cam = objeto("Cam", cam_d, padre=piv)
    c = cam.constraints.new("TRACK_TO")
    c.target = objetivo
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    sc.camera = cam

    return dict(gA=gA, gB=gB, disco=disco, biela=biela, piston=piston, mun=mun,
                cabeza=cabeza_piv, brazos=brazos, piernas=piernas, piv=piv, cam=cam,
                nA=nA, nB=nB, R=R, L=L)


# ------------------------------------------------------------------ animacion
def poner(ob, cuadro, loc=None, rot=None):
    if loc is not None:
        ob.location = loc
        ob.keyframe_insert("location", frame=cuadro)
    if rot is not None:
        ob.rotation_euler = rot
        ob.keyframe_insert("rotation_euler", frame=cuadro)


def animar(o, inicio, fin, T):
    """Pone llaves en cada cuadro del tramo, calculadas desde el tiempo."""
    w = 2 * math.pi / 6.0  # engrane A: una vuelta cada 6 s
    pasoA = 2 * math.pi / o["nA"]
    pasoB = 2 * math.pi / o["nB"]
    bA0 = 0.375 * pasoA
    bB0 = 0.875 * pasoB - math.pi
    R, L = o["R"], o["L"]
    cx, cz = 0.1, 1.4  # centro del engrane B / manivela (en coords de Maquina)

    for f in range(inicio, fin + 1):
        t = (f - 1) / FPS

        # Engranes y manivela
        bA = bA0 + w * t
        bB = bB0 - w * (o["nA"] / o["nB"]) * t
        poner(o["gA"], f, rot=(0, bA, 0))
        poner(o["gB"], f, rot=(0, bB, 0))
        poner(o["disco"], f, rot=(0, bB, 0))
        # El perno esta en (R,0) del disco; tras girar bB su angulo es -bB
        ang = -bB
        px, pz = cx + R * math.cos(ang), cz + R * math.sin(ang)
        dz = math.sqrt(L * L - (px - cx) ** 2)
        piston_z = pz + dz
        poner(o["piston"], f, loc=(cx, -0.32, piston_z))
        poner(o["biela"], f, loc=(px, -0.36, pz),
              rot=(0, math.atan2(cx - px, piston_z - pz), 0))

        # Muneco: camina 0-8 s, gira, senala 10-15 s, camina otra vez 28-34 s
        x = lerp(-4.6, -2.7, smooth(t / 8.0))
        x = lerp(x, -1.6, smooth((t - 28) / 6.0)) if t > 28 else x
        caminando = (t < 8.0) or (28 <= t < 34)
        giro = lerp(math.pi / 2, math.pi, smooth((t - 8.0) / 1.2))
        if t >= 28:
            giro = lerp(math.pi, math.pi / 2, smooth((t - 28) / 0.8))
        if t >= 34:
            giro = lerp(math.pi / 2, math.pi, smooth((t - 34) / 1.0))
        bob = 0.03 * abs(math.sin(2 * math.pi * 0.9 * t)) if caminando else 0.0
        poner(o["mun"], f, loc=(x, -1.4, bob), rot=(0, 0, giro))
        paso = 0.45 * math.sin(2 * math.pi * 0.9 * t) if caminando else 0.0
        poner(o["piernas"][0], f, rot=(paso, 0, 0))
        poner(o["piernas"][1], f, rot=(-paso, 0, 0))
        senala = smooth((t - 10) / 1.0) * (1 - smooth((t - 15) / 1.0))
        brazo_d = lerp(-paso * 0.8, -1.4, senala)
        poner(o["brazos"][0], f, rot=(paso * 0.8, 0, 0))
        poner(o["brazos"][1], f, rot=(brazo_d, 0, 0))
        mira = 0.25 * math.sin(2 * math.pi * t / 7.0) * (0 if caminando else 1)
        poner(o["cabeza"], f, rot=(0.15 * senala, 0, mira))

        # Camara: orbita 100 grados y se acerca
        u = smooth(t / T)
        poner(o["piv"], f, rot=(0, 0, math.radians(lerp(-55, 45, u))))
        poner(o["cam"], f, loc=(0, -lerp(8.5, 5.8, u), lerp(2.9, 1.9, u)))


# ---------------------------------------------------------------------- render
def configurar(args):
    sc = bpy.context.scene
    r = sc.render
    motores = [e.identifier for e in r.bl_rna.properties["engine"].enum_items]
    print("Motores disponibles:", motores, flush=True)
    if args.motor == "cycles":
        r.engine = "CYCLES"
        cy = sc.cycles
        cy.device = "CPU"
        cy.samples = args.muestras_cycles
        cy.use_adaptive_sampling = True
        cy.use_denoising = True
        cy.denoiser = "OPENIMAGEDENOISE"
        cy.max_bounces = 6
        cy.seed = 0
        cy.use_animated_seed = False
        r.use_persistent_data = True
    else:
        r.engine = next(e for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if e in motores)
        sc.eevee.taa_render_samples = args.muestras_eevee
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100
    r.fps, r.fps_base = FPS, 1.0
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.compression = 15
    r.filepath = os.path.join(os.path.abspath(args.salida), "f_####")
    r.use_file_extension = True
    sc.frame_start, sc.frame_end = args.inicio, args.fin


def main():
    args = leer_args()
    t0 = time.perf_counter()
    objs = construir(args)
    animar(objs, args.inicio, args.fin, args.segundos)
    configurar(args)
    preparacion = time.perf_counter() - t0
    print(f"Escena lista en {preparacion:.1f} s; motor {bpy.context.scene.render.engine}", flush=True)

    tiempos, marca = [], {}

    def pre(sc, *_):
        marca["t"] = time.perf_counter()

    def escrito(sc, *_):
        dt = time.perf_counter() - marca["t"]
        tiempos.append(dt)
        print(f"Cuadro {sc.frame_current}: {dt:.2f} s", flush=True)

    bpy.app.handlers.render_pre.append(pre)
    bpy.app.handlers.render_write.append(escrito)

    t1 = time.perf_counter()
    bpy.ops.render.render(animation=True)
    total = time.perf_counter() - t1

    os.makedirs(os.path.dirname(os.path.abspath(args.tiempos)), exist_ok=True)
    with open(args.tiempos, "w") as fh:
        json.dump(dict(motor=args.motor, inicio=args.inicio, fin=args.fin,
                       cuadros=len(tiempos), preparacion_s=preparacion,
                       render_total_s=total, por_cuadro_s=tiempos,
                       version_blender=bpy.app.version_string), fh, indent=1)
    print(f"Render: {len(tiempos)} cuadros en {total:.1f} s", flush=True)
    if len(tiempos) != args.fin - args.inicio + 1:
        raise RuntimeError("Faltan cuadros")


main()
