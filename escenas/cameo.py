"""Cameo recurrente del canal: "el Vecino" (MPFB2, CC0). Ver videos/04_choque_auto/cameo.md.

Señor mayor, pelón, barba (pintada en la piel), panzón, playera interior vieja y manchada.
Mira a cámara con una sonrisa fija. Dos caras: "tonto" y "malvado".

Foto de prueba (sin pantalla, un proceso por foto):
    blender-launcher -b -P cameo.py -- CARA CARPETA [plano|cuerpo]
"""
import math
import os
import sys

import bpy

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

MACRO = {"gender": 1.0, "age": 0.9, "muscle": 0.2, "weight": 0.9, "height": 0.35}

# objetivos de forma: (carpeta, archivo, peso)
FORMA = [
    ("stomach", "stomach-pregnant-incr", 0.8),
    ("head", "head-fat-incr", 0.8),
    ("head", "head-round", 0.5),
    ("nose", "nose-volume-incr", 0.7),
    ("nose", "nose-hump-incr", 0.6),
    ("nose", "nose-point-down", 0.5),
    ("eyes", "l-eye-scale-decr", 0.5), ("eyes", "r-eye-scale-decr", 0.5),
    ("eyes", "l-eye-bag-incr", 0.9), ("eyes", "r-eye-bag-incr", 0.9),
    ("ears", "l-ear-scale-incr", 0.6), ("ears", "r-ear-scale-incr", 0.6),
    ("ears", "l-ear-wing-incr", 0.6), ("ears", "r-ear-wing-incr", 0.6),
    ("mouth", "mouth-lowerlip-volume-incr", 0.6),
    ("chin", "chin-prominent-decr", 0.5),
    ("cheek", "l-cheek-volume-incr", 0.6), ("cheek", "r-cheek-volume-incr", 0.6),
]

EQUIPO = [
    ("Eyes", "eyes", "high-poly"),
    ("Eyebrows", "eyebrows", "eyebrow010"),
    ("Eyelashes", "eyelashes", "eyelashes01"),
    ("Teeth", "teeth", "teeth_base"),
    ("Tongue", "tongue", "tongue01"),
    ("Clothes", "clothes", "male_casualsuit02"),
    ("Clothes", "clothes", "shoes01"),
]

CARAS = {
    "tonto": {
        "mouth-corner-puller": 0.9, "mouth-open": 0.35, "mouth-upward-retraction": 0.4,
        "eyebrows-left-up": 1.3, "eyebrows-right-up": 1.3,
        "eye-left-opened-up": 0.8, "eye-right-opened-up": 0.8,
    },
    "malvado": {
        "mouth-corner-puller": 1.3, "mouth-compression": 0.3, "mouth-upward-retraction": 0.3,
        "eye-left-opened-up": 0.35, "eye-right-opened-up": 0.35,
        "eyebrows-left-down": 1.6, "eyebrows-right-down": 1.6,
        "eyebrows-left-extern-up": 0.6, "eyebrows-right-extern-up": 0.6,
    },
}

PLAYERA = (0.78, 0.74, 0.6, 1.0)  # blanco viejo, amarillento


def construir(nombre="Vecino"):
    from bl_ext.user_default.mpfb.services.humanservice import HumanService as H
    from bl_ext.user_default.mpfb.services.locationservice import LocationService as L
    from bl_ext.user_default.mpfb.services.targetservice import TargetService as T
    import personaje as P

    humano = H.create_human(macro_detail_dict={**T.get_default_macro_info_dict(), **MACRO})
    humano.name = nombre
    rig = H.add_builtin_rig(humano, "default")
    rig.name = nombre + ".rig"
    H.set_character_skin(P._archivo("skins", "jartur69_old_slavic_male_with_genitals_and_beard",
                                    ext=".mhmat"), humano)
    for tipo, carpeta, item in EQUIPO:
        H.add_mhclo_asset(P._archivo(carpeta, item), humano, asset_type=tipo)

    objetivos = os.path.join(L.get_mpfb_data(), "targets")
    for carpeta, archivo, peso in FORMA:
        T.load_target(humano, os.path.join(objetivos, carpeta, archivo + ".target.gz"),
                      weight=peso, name="f_" + archivo)
    unidades = os.path.join(objetivos, "expression", "units", "caucasian")
    for objetivo in sorted({o for c in CARAS.values() for o in c}):
        T.load_target(humano, os.path.join(unidades, objetivo + ".target.gz"), weight=0.0,
                      name="x_" + objetivo)
        humano.data.shape_keys.key_blocks["x_" + objetivo].slider_max = 3.0
    H.refit(humano)

    # playera: blanco viejo con manchas (ruido), sin tocar el pantalón (mitad baja de la textura)
    ropa = next(o for o in rig.children_recursive if o.name.endswith("male_casualsuit02"))
    for mat in ropa.data.materials:
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        enl = bsdf.inputs["Base Color"].links
        if not enl:
            continue
        origen = enl[0].from_socket
        ruido = nt.nodes.new("ShaderNodeTexNoise")
        ruido.inputs["Scale"].default_value = 9.0
        rampa = nt.nodes.new("ShaderNodeValToRGB")
        rampa.color_ramp.elements[0].position = 0.55
        rampa.color_ramp.elements[0].color = PLAYERA
        rampa.color_ramp.elements[1].position = 0.7
        rampa.color_ramp.elements[1].color = (0.45, 0.38, 0.22, 1.0)  # mancha
        nt.links.new(ruido.outputs["Fac"], rampa.inputs["Fac"])
        uv = nt.nodes.new("ShaderNodeTexCoord")
        xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(uv.outputs["UV"], xyz.inputs[0])
        corte = nt.nodes.new("ShaderNodeMapRange")
        corte.inputs["From Min"].default_value = 0.585
        corte.inputs["From Max"].default_value = 0.6
        nt.links.new(xyz.outputs["Y"], corte.inputs["Value"])
        # la otra manga está abajo a la derecha de la textura (u > 0.73, v < 0.43)
        u_ok = nt.nodes.new("ShaderNodeMath"); u_ok.operation = "GREATER_THAN"
        u_ok.inputs[1].default_value = 0.73
        nt.links.new(xyz.outputs["X"], u_ok.inputs[0])
        v_ok = nt.nodes.new("ShaderNodeMath"); v_ok.operation = "LESS_THAN"
        v_ok.inputs[1].default_value = 0.43
        nt.links.new(xyz.outputs["Y"], v_ok.inputs[0])
        manga = nt.nodes.new("ShaderNodeMath"); manga.operation = "MULTIPLY"
        nt.links.new(u_ok.outputs[0], manga.inputs[0]); nt.links.new(v_ok.outputs[0], manga.inputs[1])
        juntos = nt.nodes.new("ShaderNodeMath"); juntos.operation = "MAXIMUM"
        nt.links.new(corte.outputs[0], juntos.inputs[0]); nt.links.new(manga.outputs[0], juntos.inputs[1])
        mezcla = nt.nodes.new("ShaderNodeMix"); mezcla.data_type = "RGBA"
        nt.links.new(juntos.outputs[0], mezcla.inputs["Factor"])
        nt.links.new(origen, mezcla.inputs["A"])
        nt.links.new(rampa.outputs["Color"], mezcla.inputs["B"])
        nt.links.new(mezcla.outputs["Result"], bsdf.inputs["Base Color"])

    zap = next((o for o in rig.children_recursive if o.name.endswith("shoes01")), None)
    if zap is not None:    # zapatos viejos de cuero oscuro
        for mat in zap.data.materials:
            b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b is not None:
                for l in list(b.inputs["Base Color"].links):
                    mat.node_tree.links.remove(l)
                b.inputs["Base Color"].default_value = (0.045, 0.03, 0.022, 1.0)
                b.inputs["Roughness"].default_value = 0.55

    pb = rig.pose.bones
    pb["head"].scale = (1.12,) * 3  # un poco grande, como el personaje del canal
    for lado, signo in (("L", 1), ("R", -1)):
        b = pb["upperarm01." + lado]
        b.rotation_mode = "XYZ"
        b.rotation_euler = (math.radians(19), signo * math.radians(72), 0)   # brazos caidos y relajados (X baja el brazo; Y es solo el giro del antebrazo)
    return rig


def cara(rig, nombre, fuerza=1.0):
    humano = next(o for o in rig.children if o.type == "MESH" and o.data.shape_keys)
    pesos = CARAS.get(nombre, {})
    for k in humano.data.shape_keys.key_blocks:
        if k.name.startswith("x_"):
            k.value = pesos.get(k.name[2:], 0.0) * fuerza


def _foto(cara_nombre, carpeta, encuadre):
    import addon_utils
    os.makedirs(carpeta, exist_ok=True)
    log = open(os.path.join(carpeta, f"{cara_nombre}_{encuadre}.log"), "w", encoding="utf-8")
    try:
        addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        sc = bpy.context.scene
        rig = construir()
        cara(rig, cara_nombre)
        bpy.context.view_layer.update()
        cabeza = rig.matrix_world @ rig.pose.bones["head"].head
        print("cabeza", tuple(cabeza), file=log, flush=True)

        # cámara: frente, un poco abajo (lo hace más amenazante)
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam); sc.camera = cam
        if encuadre == "plano":
            cam.data.lens = 70
            obj = cabeza + type(cabeza)((0, 0, -0.06))
            cam.location = obj + type(cabeza)((0.12, -1.6, -0.02))
        else:
            cam.data.lens = 50
            obj = type(cabeza)((0, 0, cabeza.z * 0.6))
            cam.location = obj + type(cabeza)((0.35, -3.3, -0.25))
        d = obj - cam.location
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

        # luz de atardecer: clave cálida baja + contra fría, fondo oscuro azulado
        def luz(nombre, tipo, energia, color, loc, tam=1.0):
            l = bpy.data.lights.new(nombre, tipo); l.energy = energia; l.color = color
            if tipo == "AREA":
                l.size = tam
            o = bpy.data.objects.new(nombre, l); sc.collection.objects.link(o)
            o.location = loc
            o.rotation_euler = (obj - o.location).to_track_quat("-Z", "Y").to_euler()
        luz("clave", "AREA", 220, (1.0, 0.62, 0.35), obj + type(obj)((1.4, -1.6, 0.3)), 1.2)
        luz("relleno", "AREA", 35, (0.55, 0.65, 1.0), obj + type(obj)((-1.8, -1.2, 0.4)), 2.0)
        luz("contra", "AREA", 160, (0.6, 0.75, 1.0), obj + type(obj)((-0.6, 1.6, 0.9)), 1.0)
        w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs[0].default_value = (0.03, 0.035, 0.06, 1); bg.inputs[1].default_value = 1.0
        if encuadre == "cuerpo":
            bpy.ops.mesh.primitive_plane_add(size=30)
            piso = bpy.context.active_object
            m = bpy.data.materials.new("piso"); m.use_nodes = True
            next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs[
                "Base Color"].default_value = (0.08, 0.08, 0.09, 1)
            piso.data.materials.append(m)

        for motor in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
            try:
                sc.render.engine = motor
                break
            except TypeError:
                pass
        try:
            sc.eevee.taa_render_samples = 48
        except AttributeError:
            pass
        sc.view_settings.view_transform = "AgX"
        sc.render.resolution_x = 1080
        sc.render.resolution_y = 1080 if encuadre == "plano" else 1350
        sc.render.filepath = os.path.join(carpeta, f"{cara_nombre}_{encuadre}.png")
        bpy.ops.render.render(write_still=True)
        print("ok", sc.render.filepath, file=log, flush=True)
    except Exception:
        import traceback
        traceback.print_exc(file=log)
    finally:
        log.close()


if __name__ == "__main__" and "--" in sys.argv:
    a = sys.argv[sys.argv.index("--") + 1:]
    _foto(a[0], a[1], a[2] if len(a) > 2 else "plano")
