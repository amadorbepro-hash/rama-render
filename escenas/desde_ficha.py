"""Arma una escena 3D a partir de una ficha corta (JSON), con las piezas probadas del video 01.

La ficha la escribe el director (ver produccion/fichas/2_escenas.md); nadie programa Blender
salvo para una máquina nueva (escenas/maquinas/).

    {"nombre": "video02", "fps": 24, "maquina": "licuadora",
     "personaje": {"pos": [0, 0, 1.0], "giro": 0},          // o null
     "tomas": [{"id": "t1", "dur": 3.0, "tipo": "acercar", "objetivo": "cabeza",
                "cara": "miedo", "luz": "azul", "rayos_x": false, "golpes": [1.2],
                "acciones": ["girar"]}]}

Una toma con "video" (un inserto 2D ya hecho) no se arma en 3D, pero sí ocupa sus cuadros.
Lo usan render_camion_30s.py (--escena ficha:NOMBRE) y hoja_ficha.py.
"""
import importlib
import json
import math
import os
import sys

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(AQUI)

from tomas import cuadros_de_tomas  # noqa: E402

FPS = 24
FICHA = None  # ruta del JSON; la pone quien llama

# Cada tipo de toma: distancia, ángulo (0 = de frente, desde -Y) y altura sobre el objetivo,
# al principio y al final; y la lente en mm. La ficha puede cambiar cualquiera.
TIPOS = {
    "general": dict(dist=(7.0, 6.6), angulo=(25, 18), altura=(2.0, 1.8), lente=35),
    "fija": dict(dist=(4.0, 4.0), angulo=(15, 15), altura=(0.5, 0.5), lente=45),
    "acercar": dict(dist=(5.0, 2.4), angulo=(15, 10), altura=(0.8, 0.2), lente=50),
    "alejar": dict(dist=(2.2, 6.5), angulo=(10, 20), altura=(0.2, 1.8), lente=40),
    "orbitar": dict(dist=(5.0, 5.0), angulo=(-35, 55), altura=(1.2, 1.2), lente=40),
    "subir": dict(dist=(4.5, 4.5), angulo=(20, 20), altura=(-0.6, 2.6), lente=40),
    "cara": dict(dist=(1.5, 1.2), angulo=(8, 4), altura=(0.0, 0.0), lente=65),
    "desde_arriba": dict(dist=(1.5, 1.2), angulo=(0, 25), altura=(5.0, 4.0), lente=35),
}
LUCES = {"neutra": (1.0, 0.96, 0.92), "azul": (0.45, 0.65, 1.0), "calida": (1.0, 0.72, 0.45),
         "roja": (1.0, 0.22, 0.12)}
FONDO = (0.03, 0.05, 0.09, 1)


def s(seg):
    return int(round(seg * FPS)) + 1


def leer(ruta):
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh)


def _empty(nombre, pos=(0, 0, 0)):
    o = bpy.data.objects.new(nombre, None)
    bpy.context.scene.collection.objects.link(o)
    o.location = pos
    return o


def _llaves(obj, prop, claves):
    for cuadro, valor in claves:
        setattr(obj, prop, valor)
        obj.keyframe_insert(prop, frame=cuadro)


def _estudio(sc):
    """Fondo azul oscuro, piso que se funde con él y tres luces: el modo estudio del canal."""
    from render_camion_30s import _domo_estudio, _piso_estudio

    mundo = bpy.data.worlds.new("mundo_estudio")
    sc.world = mundo
    fondo = next(n for n in mundo.node_tree.nodes if n.type == "BACKGROUND")
    fondo.inputs["Color"].default_value = (0.05, 0.065, 0.09, 1)
    fondo.inputs["Strength"].default_value = 0.8
    luces = []
    for nombre, pos, energia, tam in (("llave", (3.5, -4.0, 5.0), 350, 2.5),
                                      ("relleno", (-4.5, -2.0, 2.5), 160, 4.0),
                                      ("contra", (-1.5, 4.0, 4.5), 350, 1.5)):
        luz = bpy.data.objects.new(nombre, bpy.data.lights.new(nombre, "AREA"))
        luz.data.energy, luz.data.size = energia, tam
        luz.location = pos
        luz.rotation_euler = (Vector((0, 0, 1)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(luz)
        luces.append(luz)
    # sol suave: ilumina parejo el piso lejano, para que no quede una franja oscura en el horizonte
    sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
    sol.data.energy, sol.data.angle = 1.2, math.radians(7)
    sol.rotation_euler = (math.radians(42), 0, math.radians(28))
    sc.collection.objects.link(sol)
    _domo_estudio(FONDO)
    _piso_estudio(FONDO)
    return luces


def _temblor(cam, golpes, f0, inclinar=0.0):
    """Cámara en mano casi imperceptible, más una sacudida en cada golpe (de planos.py)."""
    from planos import _curvas

    cam.rotation_mode = "XYZ"
    cam.rotation_euler = (0, 0, math.radians(inclinar))  # inclinar: giro de la cámara sobre su eje, en grados
    cam.keyframe_insert("rotation_euler", frame=1)
    for fc in _curvas(cam.animation_data.action):
        n = fc.modifiers.new("NOISE")
        n.scale, n.strength, n.phase = 45, math.radians(0.35), 3 + fc.array_index * 11
        for t in golpes:
            g = fc.modifiers.new("NOISE")
            g.scale, g.strength, g.phase = 2.5, math.radians(2.2), t * 7 + fc.array_index
            g.use_restricted_range = True
            g.frame_start = f0 + int(t * FPS) - 1
            g.frame_end = g.frame_start + 15
            g.blend_in, g.blend_out = 1, 11


def _raiz(objetivo):
    """Raíz de la jerarquía de un ancla (para "seguir"): sigue el padre y, si el ancla va pegada a un hueso por
    restricción (la cabeza), el rig; así la cámara va en la carrocería y no tiembla con el cuerpo."""
    o = objetivo
    if o.parent is None:
        for k in o.constraints:
            if getattr(k, "target", None) is not None:
                o = k.target
                break
    while o.parent is not None:
        o = o.parent
    return o


def _camara(toma, f0, f1, objetivo):
    tipo = dict(TIPOS[toma.get("tipo", "fija")])
    for k in tipo:
        if k in toma:
            v = toma[k]
            tipo[k] = v if k == "lente" or isinstance(v, (list, tuple)) else (v, v)
    if objetivo.parent is not None or len(objetivo.constraints):  # ancla que se mueve con una pieza: su lugar en esta toma
        bpy.context.scene.frame_set(f0)
        bpy.context.view_layer.update()
    centro = objetivo.matrix_world.translation.copy()
    tripode = _empty("tripode_" + toma["id"])
    raiz = _raiz(objetivo) if toma.get("seguir") else None
    if raiz is not None:   # "seguir": el trípode es hijo de la raíz y sus posiciones van en ejes locales
        tripode.parent = raiz
        centro = raiz.matrix_world.inverted() @ centro
    # claves intermedias para que la órbita siga un arco y no una línea recta
    for j in range(5):
        u = j / 4
        a = math.radians(tipo["angulo"][0] + (tipo["angulo"][1] - tipo["angulo"][0]) * u)
        d = tipo["dist"][0] + (tipo["dist"][1] - tipo["dist"][0]) * u
        h = tipo["altura"][0] + (tipo["altura"][1] - tipo["altura"][0]) * u
        tripode.location = centro + Vector((d * math.sin(a), -d * math.cos(a), h))
        tripode.keyframe_insert("location", frame=round(f0 + (f1 - f0) * u))
    mira = tripode.constraints.new("TRACK_TO")
    mira.target = objetivo
    mira.track_axis, mira.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"

    datos = bpy.data.cameras.new("cam_" + toma["id"])
    datos.lens = tipo["lente"]
    datos.clip_start = toma.get("clip", 0.03)
    datos.clip_end = 200
    # "fstop" en la toma: fondo borroso enfocado en el objetivo (tomas de cerca con lente larga, video 03)
    datos.dof.use_dof = toma.get("tipo") == "cara" or "fstop" in toma
    datos.dof.focus_object = objetivo
    datos.dof.aperture_fstop = toma.get("fstop", 2.8)
    cam = bpy.data.objects.new("cam_" + toma["id"], datos)
    bpy.context.scene.collection.objects.link(cam)
    cam.parent = tripode
    _temblor(cam, toma.get("golpes", []), f0, toma.get("inclinar", 0.0))
    return cam


def _focos(toma, f0, f1, cam, objetivo):
    """Luz extra solo durante la toma (ficha: "foco": {"w", "color", "pos", "rel": "cam"|"obj", "tipo", "radio"} o lista).
    rel "cam": pos en ejes de la cámara (x derecha, y arriba, z hacia atrás); rel "obj": desplazamiento desde el objetivo."""
    fo = toma["foco"]
    for j, f in enumerate(fo if isinstance(fo, list) else [fo]):
        ld = bpy.data.lights.new(f"foco_{toma['id']}_{j}", f.get("tipo", "POINT"))
        ld.color = f.get("color", (1, 1, 1))
        ld.shadow_soft_size = f.get("radio", 0.3)
        if ld.type == "SPOT":
            ld.spot_size = math.radians(f.get("cono", 70))
            ld.spot_blend = 0.6
        ob = bpy.data.objects.new(ld.name, ld)
        bpy.context.scene.collection.objects.link(ob)
        pos = Vector(f.get("pos", (0, 0, 0)))
        if f.get("rel", "cam") == "cam":
            ob.parent = cam
            ob.location = pos
        else:
            ob.location = objetivo.matrix_world.translation + pos
        w = f.get("w", 100)
        for cuadro, v in ((max(1, f0 - 1), 0.0), (f0, w), (f1, w), (f1 + 1, 0.0)):
            ld.energy = v
            ld.keyframe_insert("energy", frame=cuadro)
        _constantes(ld)


_FANT = []   # (árbol de nodos, emisión del fantasma): su fuerza cambia por toma ("fantasma": factor)


def _preparar_rayos(col, resaltar, grupos=None):
    """Como camion_30s.rayos_x: cada material se mezcla con un 'fantasma' azul según la propiedad
    de objeto 'rayos'; las piezas a resaltar brillan naranja.
    Con `grupos` (la máquina trae "grupos": {nombre: [objetos]}), el naranja cambia por toma: cada objeto tiene la
    propiedad 'brilla' (0/1, con clave CONSTANT por toma) y el material mezcla fantasma y naranja según ella."""
    hechos = set()
    objetos = [o for o in col.all_objects if o.type == "MESH"]
    en_grupo = {o for g in (grupos or {}).values() for o in g}
    for o in objetos:
        brilla = o in resaltar
        if grupos is not None:
            o["brilla"] = 0.0
        for i, m in enumerate(list(o.data.materials)):
            if not m:
                continue
            if brilla and grupos is None:
                if not m.name.endswith("_res"):
                    copia = bpy.data.materials.get(m.name + "_res") or m.copy()
                    copia.name = m.name + "_res"
                    o.data.materials[i] = m = copia
            if m.name in hechos:
                continue
            hechos.add(m.name)
            nt = m.node_tree
            salida = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            if not salida.inputs["Surface"].links:
                continue
            original = salida.inputs["Surface"].links[0].from_socket
            attr = nt.nodes.new("ShaderNodeAttribute")
            attr.attribute_type = "OBJECT"
            attr.attribute_name = "rayos"
            emi = nt.nodes.new("ShaderNodeEmission")
            if brilla and grupos is None:
                emi.inputs["Color"].default_value = (1.0, 0.35, 0.02, 1)
                emi.inputs["Strength"].default_value = 2.5
                fantasma = emi
            else:
                peso = nt.nodes.new("ShaderNodeLayerWeight")
                peso.inputs["Blend"].default_value = 0.3
                if grupos is not None:   # fantasma oscuro y translúcido (azul acero apagado): el naranja es lo único vivo
                    emi.inputs["Color"].default_value = (0.04, 0.14, 0.28, 1)
                    emi.inputs["Strength"].default_value = 0.22
                    _FANT.append((nt, emi))
                else:
                    emi.inputs["Color"].default_value = (0.25, 0.7, 1.0, 1)
                    emi.inputs["Strength"].default_value = 1.2
                vidrio = nt.nodes.new("ShaderNodeBsdfTransparent")
                fantasma = nt.nodes.new("ShaderNodeMixShader")
                nt.links.new(peso.outputs["Facing"], fantasma.inputs[0])
                nt.links.new(vidrio.outputs[0], fantasma.inputs[1])
                nt.links.new(emi.outputs[0], fantasma.inputs[2])
                if grupos is not None:   # naranja por objeto y por toma
                    ab = nt.nodes.new("ShaderNodeAttribute")
                    ab.attribute_type = "OBJECT"
                    ab.attribute_name = "brilla"
                    nar = nt.nodes.new("ShaderNodeEmission")
                    nar.inputs["Color"].default_value = (1.0, 0.34, 0.02, 1)
                    nar.inputs["Strength"].default_value = 7.0
                    mz = nt.nodes.new("ShaderNodeMixShader")
                    nt.links.new(ab.outputs["Fac"], mz.inputs[0])
                    nt.links.new(fantasma.outputs[0], mz.inputs[1])
                    nt.links.new(nar.outputs[0], mz.inputs[2])
                    fantasma = mz
            mezcla = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(attr.outputs["Fac"], mezcla.inputs[0])
            nt.links.new(original, mezcla.inputs[1])
            nt.links.new(fantasma.outputs[0], mezcla.inputs[2])
            nt.links.new(mezcla.outputs[0], salida.inputs["Surface"])
    return objetos


def _constantes(bloque):
    """Los cambios de toma (rayos X, color de luz) son de golpe, no graduales."""
    from planos import _curvas

    if bloque.animation_data and bloque.animation_data.action:
        for fc in _curvas(bloque.animation_data.action):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


_CONFIG_TOMAS = []   # [(primer cuadro, último cuadro, {"transformacion":..., "exposicion":...})]
_BASE_VISTA = {}


@bpy.app.handlers.persistent
def _aplicar_config(*_):
    """Ajusta la vista (transformación y exposición) según la toma del cuadro actual; las demás usan la base."""
    sc = bpy.context.scene
    if not _BASE_VISTA:
        return
    f = sc.frame_current
    cfg = next((c for a, b, c in _CONFIG_TOMAS if a <= f <= b), {})
    vs = sc.view_settings
    trans = cfg.get("transformacion", _BASE_VISTA["transformacion"])
    if vs.view_transform != trans:
        vs.view_transform = trans
        try:
            vs.look = _BASE_VISTA["look"] if trans == _BASE_VISTA["transformacion"] else "None"
        except TypeError:
            pass
    expo = cfg.get("exposicion", _BASE_VISTA["exposicion"])
    if vs.exposure != expo:
        vs.exposure = expo


def _config_por_toma(sc, tramos):
    """Una toma puede traer "config": {"transformacion": "Standard", "exposicion": -0.5}: vale solo en sus cuadros."""
    _CONFIG_TOMAS.clear()
    _CONFIG_TOMAS.extend((f0, f1, t["config"]) for t, f0, f1 in tramos if t.get("config"))
    vs = sc.view_settings
    _BASE_VISTA.clear()
    _BASE_VISTA.update(transformacion=vs.view_transform, look=vs.look, exposicion=vs.exposure)
    for lista in (bpy.app.handlers.frame_change_pre, bpy.app.handlers.render_pre):
        if _aplicar_config not in lista:
            lista.append(_aplicar_config)


def _ocultar(objs, f, oculto):
    """Muestra u oculta objetos desde el cuadro f (clave CONSTANT en hide_render y hide_viewport)."""
    for o in objs:
        o.hide_render = o.hide_viewport = oculto
        o.keyframe_insert("hide_render", frame=f)
        o.keyframe_insert("hide_viewport", frame=f)


def _cameo_crear():
    """El Vecino (cameo.py, aprobado): se construye una vez, oculto salvo en los cuadros de sus tomas."""
    import cameo

    rig = cameo.construir()
    partes = [rig] + list(rig.children_recursive)
    _ocultar(partes, 1, True)
    return rig, partes


def _cameo_poner(rig, partes, sc, toma, f0, f1, cam, ancla):
    """En esta toma el Vecino está de pie en el ancla, mirando a la cámara, con la cara pedida y sin moverse."""
    import cameo

    cfg = toma["cameo"]
    sc.frame_set((f0 + f1) // 2)
    bpy.context.view_layer.update()
    pos = ancla.matrix_world.translation.copy()
    d = cam.matrix_world.translation - pos
    rig.location = (pos.x, pos.y, 0.0)
    rig.rotation_euler = (0, 0, math.atan2(d.x, -d.y))
    for prop in ("location", "rotation_euler"):
        rig.keyframe_insert(prop, frame=f0)
    cameo.cara(rig, cfg.get("cara", "tonto"))
    humano = next(o for o in rig.children if o.type == "MESH" and o.data.shape_keys)
    for k in humano.data.shape_keys.key_blocks:
        if k.name.startswith("x_"):
            k.keyframe_insert("value", frame=f0)
    _ocultar(partes, f0, False)
    _ocultar(partes, f1 + 1, True)
    if cfg.get("luz", 0) > 0:   # relleno cálido opcional, solo en esta toma (que se reconozca a 20 m)
        ld = bpy.data.lights.new("cameo_luz_" + toma["id"], "AREA")
        ld.size, ld.color = 2.5, (1.0, 0.78, 0.55)
        ob = bpy.data.objects.new(ld.name, ld)
        sc.collection.objects.link(ob)
        u = d.normalized()
        ob.location = pos + Vector((u.x * 2.5, u.y * 2.5, 2.4))
        ob.rotation_euler = (Vector((pos.x, pos.y, 1.2)) - ob.location).to_track_quat("-Z", "Y").to_euler()
        for cuadro, v in ((max(1, f0 - 1), 0.0), (f0, cfg["luz"]), (f1, cfg["luz"]), (f1 + 1, 0.0)):
            ld.energy = v
            ld.keyframe_insert("energy", frame=cuadro)
        _constantes(ld)


RANGOS = None   # [(inicio, fin)] de los cuadros que este trabajo renderiza; None = la ficha entera (lo fija render_camion_30s)


def armar(assets, ficha=None):
    """Espera una escena vacía. Devuelve la escena lista para renderizar, con un marcador por toma."""
    ficha = ficha or leer(FICHA)
    sc = bpy.context.scene
    motores = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in motores else "BLENDER_EEVEE"
    sc.render.fps = FPS
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    import time as _t
    t_ini = _t.perf_counter()
    tiempos = {}

    def _marca(etapa):
        tiempos[etapa] = tiempos.get(etapa, 0.0) + _t.perf_counter() - _marca.t
        _marca.t = _t.perf_counter()
    _marca.t = t_ini
    luces = _estudio(sc)
    _marca("estudio")

    col = bpy.data.collections.new("sujeto")
    sc.collection.children.link(col)
    maquina = {"anclas": {}, "acciones": {}, "resaltar": []}
    from maquinas import contexto
    contexto.FICHA, contexto.RANGOS = ficha, RANGOS   # la máquina decide qué lugares arma (VRAM)
    if ficha.get("maquina"):
        modulo = importlib.import_module("maquinas." + ficha["maquina"])
        if ficha.get("config"):  # ajustes de la máquina (CONFIG de su módulo), p. ej. {"estilo": "real"}
            modulo.CONFIG.update(ficha["config"])
        maquina.update(modulo.construir(assets, col))
    _marca("cuarto_y_telefono")
    for extra in ficha.get("maquinas_extra", []):  # módulos que solo suman anclas y acciones (p. ej. bateria_viaje)
        m2 = importlib.import_module("maquinas." + extra).construir(assets, col)
        maquina["anclas"].update(m2["anclas"])
        maquina["acciones"].update(m2["acciones"])
        maquina["resaltar"] = list(maquina["resaltar"]) + list(m2["resaltar"])
        if m2.get("calor"):
            maquina["calor"] = m2["calor"]
        for k, v in m2.get("zonas", {}).items():   # a qué zona pertenece cada ancla y cada acción (para armar solo las usadas)
            maquina.setdefault("zonas", {}).setdefault(k, {}).update(v)
        _marca("modulo_" + extra)

    anclas = {"centro": _empty("ancla_centro", (0, 0, 1.0))}
    for nombre, valor in maquina["anclas"].items():
        anclas[nombre] = valor if isinstance(valor, bpy.types.Object) else _empty("ancla_" + nombre, valor)

    rig = None
    if ficha.get("personaje") is not None:
        import personaje

        p = ficha["personaje"]
        rig = personaje.construir(variante=p.get("variante"))
        rig.location = p.get("pos", (0, 0, 0))
        rig.rotation_euler = (0, 0, math.radians(p.get("giro", 0)))
        cabeza = _empty("ancla_cabeza")
        k = cabeza.constraints.new("COPY_LOCATION")
        k.target, k.subtarget, k.head_tail = rig, "head", 0.3
        anclas["cabeza"] = cabeza
        anclas["personaje"] = _empty("ancla_personaje", Vector(p.get("pos", (0, 0, 0))) + Vector((0, 0, 0.95)))
        if maquina.get("con_personaje"):   # la máquina sienta al personaje (p. ej. al volante) y puede sumar anclas
            nuevas = maquina["con_personaje"](rig) or {}
            for nombre, valor in nuevas.items():
                anclas[nombre] = valor if isinstance(valor, bpy.types.Object) else _empty("ancla_" + nombre, valor)

    _marca("personaje")
    rayos = []
    if any(t.get("rayos_x") for t in ficha["tomas"]):
        rayos = _preparar_rayos(col, maquina["resaltar"], maquina.get("grupos"))

    bpy.context.view_layer.update()
    tramos = cuadros_de_tomas(ficha, FPS)
    cara_anterior = None
    cameo_rig = cameo_partes = None
    calores = []
    zonas = maquina.get("zonas", {"ancla": {}, "accion": {}})
    en_trabajo = lambda f0, f1: RANGOS is None or any(f0 <= b and f1 >= a_ for a_, b in RANGOS)  # noqa: E731
    pedidas = {zonas["ancla"][t.get("objetivo")] for t, f0, f1 in tramos
               if "video" not in t and en_trabajo(f0, f1) and t.get("objetivo") in zonas["ancla"]}
    for toma, f0, f1 in tramos:
        grupos = maquina.get("grupos")
        pedidos = set(toma.get("resaltar", []))
        if grupos is not None and pedidos - set(grupos):
            raise KeyError(f"toma {toma['id']}: grupos de rayos X inexistentes {sorted(pedidos - set(grupos))}. Hay: {sorted(grupos)}")
        encendidos = {o for g in pedidos for o in grupos[g]} if grupos is not None else set()
        for o in rayos:
            o["rayos"] = 1.0 if toma.get("rayos_x") else 0.0
            o.keyframe_insert('["rayos"]', frame=f0)
            if grupos is not None:
                o["brilla"] = 1.0 if o in encendidos else 0.0
                o.keyframe_insert('["brilla"]', frame=f0)
        for nt, emi in _FANT:
            emi.inputs["Strength"].default_value = 0.22 * float(toma.get("fantasma", 1.0))
            emi.inputs["Strength"].keyframe_insert("default_value", frame=f0)
        for nt in {id(n): n for n, _ in _FANT}.values():
            _constantes(nt)
        for luz in luces[:1] + luces[2:]:
            luz.data.color = LUCES[toma.get("luz", "neutra")]
            luz.data.keyframe_insert("color", frame=f0)
        if "video" in toma:
            continue
        objetivo = toma.get("objetivo", "centro")
        if objetivo not in anclas:
            raise KeyError(f"toma {toma['id']}: no existe el objetivo '{objetivo}'. Hay: {sorted(anclas)}")
        from maquinas import contexto

        contexto.TOMA = toma   # las acciones leen de aquí parámetros de la toma (calor_nivel, mota)
        if (toma.get("calor_nivel") and "telefono_calor" in maquina["acciones"] and "telefono_calor" not in toma.get("acciones", [])
                and objetivo in ("telefono", "mesa")):   # solo el teléfono con calor (antes de las otras acciones: estas mandan)
            maquina["acciones"]["telefono_calor"](f0, f1)
        if maquina.get("al_toma"):   # decorado de la toma (p. ej. "sobre": "almohada")
            maquina["al_toma"](toma, f0)
        activa = en_trabajo(f0, f1)
        for accion in toma.get("acciones", []):  # primero las acciones: la cámara mira donde quedan las piezas
            if accion not in maquina["acciones"]:
                raise KeyError(f"toma {toma['id']}: no existe la acción '{accion}'. "
                               f"Hay: {sorted(maquina['acciones'])}")
            if not activa and zonas["accion"].get(accion) not in pedidas | {None}:
                continue   # toma de otro trabajo cuya zona (micro o macro) este trabajo no mira: no se arma
            _marca("otros")
            maquina["acciones"][accion](f0, f1)
            _marca("accion_" + accion.split("_")[0])
        if not activa:
            continue
        if toma.get("calor_nivel") and maquina.get("calor") and objetivo.startswith("micro_"):  # calor sobre la zona que mira la toma (bateria_viaje)
            calores.append((toma, f0, f1))   # después del bucle: la zona la construye otra toma, que puede venir más tarde
        marca = sc.timeline_markers.new(toma["id"], frame=f0)
        marca.camera = _camara(toma, f0, f1, anclas[objetivo])
        if toma.get("foco"):
            _focos(toma, f0, f1, marca.camera, anclas[objetivo])
        if toma.get("cameo"):   # el Vecino, quieto en el ancla "donde", mirando a la cámara
            donde = toma["cameo"]["donde"]
            if donde not in anclas:
                raise KeyError(f"toma {toma['id']}: cameo en un ancla que no existe '{donde}'. Hay: {sorted(anclas)}")
            if cameo_rig is None:
                cameo_rig, cameo_partes = _cameo_crear()
            _cameo_poner(cameo_rig, cameo_partes, sc, toma, f0, f1, marca.camera, anclas[donde])
        if rig and "cara" in toma:
            import personaje

            if cara_anterior:  # sostiene la cara anterior hasta el corte
                personaje.cara(rig, cara_anterior, cuadro=f0 - 1)
            personaje.cara(rig, toma["cara"], cuadro=f0)
            cara_anterior = toma["cara"]
    for toma, f0, f1 in calores:
        contexto.TOMA = toma
        maquina["calor"](toma, f0, f1)
    _marca("calor")
    _config_por_toma(sc, tramos)
    sc.frame_set(1)
    for o in rayos:
        _constantes(o)
    if cameo_rig is not None:
        _constantes(cameo_rig)
        for o in cameo_rig.children_recursive:
            _constantes(o)
            if getattr(o.data, "shape_keys", None):
                _constantes(o.data.shape_keys)
    for luz in luces:
        _constantes(luz.data)
    sc.frame_start, sc.frame_end = 1, tramos[-1][2]
    _marca("cierre")
    print("[armado] " + ", ".join(f"{k} {v:.1f} s" for k, v in tiempos.items()) + f"; total {_t.perf_counter() - t_ini:.1f} s", flush=True)
    camaras = [m for m in sc.timeline_markers if m.camera]
    if camaras:
        sc.camera = min(camaras, key=lambda m: m.frame).camera
    return sc
