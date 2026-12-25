"""Personaje fijo del canal "Inside, Unfortunately", armado con MPFB2 (CC0).

Siempre el mismo: hombre joven, playera naranja lisa, jeans, tenis, pelo corto.
Cabeza y ojos un poco más grandes para que las caras se lean en un celular.

Uso dentro de Blender (con la extensión MPFB y los paquetes CC0
makehuman_system_assets y skins02 instalados):

    import personaje
    rig = personaje.construir(nombre="Tipo")
    personaje.cara(rig, "panico", 1.0)

Las caras usan los objetivos de expresión que trae MPFB
(data/targets/expression/units/caucasian), licencia CC0.
"""
import math
import os

import bpy

from bl_ext.user_default.mpfb.services.humanservice import HumanService as H
from bl_ext.user_default.mpfb.services.locationservice import LocationService as L
from bl_ext.user_default.mpfb.services.targetservice import TargetService as T

NARANJA = (0.78, 0.18, 0.0, 1.0)
ESCALA_CABEZA = 1.22
ESCALA_OJOS = 1.12

MACRO = {"gender": 1.0, "age": 0.5, "muscle": 0.5, "weight": 0.55, "height": 0.45}

EQUIPO = [
    ("Eyes", "eyes", "high-poly"),
    ("Eyebrows", "eyebrows", "eyebrow001"),
    ("Eyelashes", "eyelashes", "eyelashes01"),
    ("Teeth", "teeth", "teeth_base"),
    ("Tongue", "tongue", "tongue01"),
    ("Hair", "hair", "short02"),
    ("Clothes", "clothes", "male_casualsuit06"),
    ("Clothes", "clothes", "shoes01"),
]

# Caras: nombre -> {objetivo: peso}. Pesos >1 exageran; la boca se deforma
# mal por encima de ~0.9, así que va más baja.
CARAS = {
    "dormido": {"eye-left-closure": 1.0, "eye-right-closure": 1.0},
    "panico": {
        "eye-left-opened-up": 1.6, "eye-right-opened-up": 1.6,
        "eyebrows-left-inner-up": 1.6, "eyebrows-right-inner-up": 1.6,
        "eyebrows-left-up": 1.2, "eyebrows-right-up": 1.2,
        "mouth-open": 0.7, "mouth-depression-retraction": 0.9, "neck-platysma": 0.8,
    },
    "sorpresa": {
        "eye-left-opened-up": 1.4, "eye-right-opened-up": 1.4,
        "eyebrows-left-up": 1.5, "eyebrows-right-up": 1.5, "mouth-open": 0.8,
    },
    "seco": {  # "So.": resignado, "ni modo": párpados caídos, boca apretada hacia abajo
        "eye-left-slit": 0.9, "eye-right-slit": 0.9,
        "eyebrows-left-inner-up": 0.6, "eyebrows-right-inner-up": 0.6,
        "mouth-compression": 0.9, "mouth-depression": 0.7,
    },
    "asco": {  # dientes a la vista pero con las comisuras hacia abajo (no sonrisa)
        "nose-left-elevation": 1.2, "nose-right-elevation": 1.2, "nose-compression": 0.8,
        "mouth-upward-retraction": 0.6, "mouth-depression": 1.0, "mouth-depression-retraction": 0.5,
        "eye-left-slit": 0.7, "eye-right-slit": 0.7,
        "eyebrows-left-down": 0.8, "eyebrows-right-down": 0.8,
    },
    # --- v3: arco de caras (ver videos/01_camion_basura/planos_v3.md) ---
    "confundido": {  # una ceja arriba y la otra abajo: "¿dónde estoy?"
        "eyebrows-left-up": 2.0, "eyebrows-left-extern-up": 1.0, "eyebrows-right-down": 1.1,
        "eye-right-slit": 0.7, "eye-left-opened-up": 0.4, "mouth-pursing": 0.6, "mouth-depression": 0.4,
    },
    "alerta": {
        "eye-left-opened-up": 1.3, "eye-right-opened-up": 1.3,
        "eyebrows-left-up": 1.4, "eyebrows-right-up": 1.4, "mouth-open": 0.12,
        "nose-left-dilatation": 0.6, "nose-right-dilatation": 0.6,
    },
    "miedo": {  # preocupado que va creciendo
        "eyebrows-left-inner-up": 1.3, "eyebrows-right-inner-up": 1.3,
        "eye-left-opened-up": 0.6, "eye-right-opened-up": 0.6,
        "mouth-depression-retraction": 0.5, "mouth-open": 0.15, "neck-platysma": 0.3,
    },
    "miedo_contenido": {  # labios apretados, mirando a cámara
        "eyebrows-left-inner-up": 1.1, "eyebrows-right-inner-up": 1.1,
        "eye-left-opened-up": 0.4, "eye-right-opened-up": 0.4,
        "eyebrows-left-down": 0.6, "eyebrows-right-down": 0.6,  # cejas caídas hacia afuera
        "mouth-compression": 0.5, "mouth-depression": 0.6, "neck-platysma": 0.7,
    },
    "esperanza": {  # sonrisa con dientes y ojos normales: ve la salida
        "mouth-corner-puller": 1.3, "mouth-upward-retraction": 0.45, "mouth-elevation": 0.2,
        "eyebrows-left-up": 0.4, "eyebrows-right-up": 0.4,
    },
    "confianza": {  # media sonrisa de lado: "Easy."
        "mouth-corner-puller": 1.1, "mouth-elevation": 0.3,
        "eyebrows-left-up": 0.5, "eyebrows-right-up": 0.5, "eye-left-slit": 0.25, "eye-right-slit": 0.25,
    },
    "esfuerzo": {  # muerde: dientes a la vista, ceño muy fruncido, mira hacia arriba
        "eye-left-slit": 0.8, "eye-right-slit": 0.8, "mouth-retraction": 0.8,
        "mouth-upward-retraction": 0.4, "mouth-depression-retraction": 0.35,
        "nose-compression": 1.0, "eyebrows-left-down": 1.6, "eyebrows-right-down": 1.6,
        "neck-platysma": 1.2,
    },
    "terror": {
        "eye-left-opened-up": 1.8, "eye-right-opened-up": 1.8,
        "eyebrows-left-inner-up": 1.8, "eyebrows-right-inner-up": 1.8,
        "eyebrows-left-down": 0.8, "eyebrows-right-down": 0.8,  # cejas que caen hacia afuera
        "mouth-open": 0.45, "mouth-depression-retraction": 0.75, "neck-platysma": 0.9,
        "nose-left-dilatation": 1.0, "nose-right-dilatation": 1.0,
    },
    "pavor": {  # miedo quieto: cejas tristes, boca estirada hacia los lados, cuello tenso
        "eye-left-opened-up": 0.8, "eye-right-opened-up": 0.8,
        "eyebrows-left-inner-up": 1.7, "eyebrows-right-inner-up": 1.7,
        "eyebrows-left-down": 0.7, "eyebrows-right-down": 0.7,
        "mouth-retraction": 0.8, "mouth-depression-retraction": 0.6, "mouth-open": 0.1,
        "neck-platysma": 1.3,
    },
}

# Orden del arco de caras de la prueba de 30 s (para la hoja de aprobación).
ARCO = ["dormido", "confundido", "asco", "alerta", "miedo", "seco", "miedo_contenido",
        "esperanza", "confianza", "esfuerzo", "sorpresa", "terror", "pavor"]

SIGNO_OJO_ARRIBA = 1  # se comprueba en la hoja de caras

# Hacia dónde miran los ojos en cada cara (grados: arriba, a su izquierda). Sin entrada = al frente.
MIRADA = {"esfuerzo": (10, 0), "confundido": (0, 12), "pavor": (-6, 0)}


def _archivo(*partes, ext=".mhclo"):
    base = os.path.join(L.get_user_data(), *partes)
    for raiz, _, archivos in os.walk(base):
        for a in sorted(archivos):
            if a.endswith(ext):
                return os.path.join(raiz, a)
    raise FileNotFoundError(base)


def _pintar_playera(obj):
    """Pinta de naranja liso la playera (sin el logo de fábrica); los jeans quedan igual."""
    for mat in obj.data.materials:
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        enlace = bsdf.inputs["Base Color"].links
        if not enlace:
            continue
        origen = enlace[0].from_socket
        hsv = nt.nodes.new("ShaderNodeSeparateColor")
        hsv.mode = "HSV"
        nt.links.new(origen, hsv.inputs[0])
        # máscara por zona de la textura: la playera (con su logo naranja) ocupa la parte
        # de arriba (v > 0.6); los jeans, la de abajo.
        uv = nt.nodes.new("ShaderNodeTexCoord")
        xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(uv.outputs["UV"], xyz.inputs[0])
        rampa = nt.nodes.new("ShaderNodeMapRange")
        rampa.inputs["From Min"].default_value = 0.585
        rampa.inputs["From Max"].default_value = 0.6
        nt.links.new(xyz.outputs["Y"], rampa.inputs["Value"])
        # naranja casi liso: solo conserva un poco de la sombra de los pliegues (borra el logo)
        luz = nt.nodes.new("ShaderNodeMapRange")
        luz.inputs["From Min"].default_value = 0.0
        luz.inputs["From Max"].default_value = 1.0
        luz.inputs["To Min"].default_value = 0.8
        luz.inputs["To Max"].default_value = 1.0
        nt.links.new(hsv.outputs[2], luz.inputs["Value"])
        liso = nt.nodes.new("ShaderNodeMix"); liso.data_type = "RGBA"; liso.blend_type = "MULTIPLY"
        liso.inputs["Factor"].default_value = 1.0
        liso.inputs["A"].default_value = NARANJA
        nt.links.new(luz.outputs[0], liso.inputs["B"])
        tinte = nt.nodes.new("ShaderNodeMix"); tinte.data_type = "RGBA"
        nt.links.new(rampa.outputs[0], tinte.inputs["Factor"])
        nt.links.new(origen, tinte.inputs["A"])
        nt.links.new(liso.outputs["Result"], tinte.inputs["B"])
        nt.links.new(tinte.outputs["Result"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.95      # tela mate: el sol no la lava hacia piel
        for nom in ("Specular IOR Level", "Specular"):
            if nom in bsdf.inputs:
                bsdf.inputs[nom].default_value = 0.0
                break


def _ojos_y_piel(rig, humano):
    """Ojos café claro con brillo (los de fábrica se ven rojos) y piel más cálida."""
    imagen = _archivo("eyes", "materials", ext="brownlight_eye.png")  # del paquete de sistema CC0
    ojos = next(o for o in rig.children_recursive if "high-poly" in o.name)
    for mat in ojos.data.materials:
        nt = mat.node_tree
        tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
        if tex:
            tex.image = bpy.data.images.load(imagen, check_existing=True)
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Roughness"].default_value = 0.15
        bsdf.inputs["Coat Weight"].default_value = 1.0
    for mat in humano.data.materials:
        g = next((n for n in mat.node_tree.nodes if n.type == "GROUP"), None)
        if g and "colorMixIn" in g.inputs:
            g.inputs["colorMixIn"].default_value = (1.0, 0.55, 0.4, 1)
            g.inputs["colorMixInStrength"].default_value = 0.18
            g.inputs["Contrast"].default_value = 0.1


# Otros personajes de un solo video (p. ej. una persona real que el video nombra): mismas caras y mismo estilo,
# otro cuerpo, pelo y ropa. La ficha los pide con "personaje": {"variante": "<nombre>"}.
VARIANTES = {
    "mujer_1945": {   # Betty Lou Oliver (video 05): mujer joven; la máquina le pone el uniforme y la gorra
        "macro": {"gender": 0.0, "age": 0.45, "muscle": 0.45, "weight": 0.5, "height": 0.42},
        "piel": "young_caucasian_female",
        "equipo": [e for e in EQUIPO if e[0] not in ("Hair", "Clothes")] +
                  [("Hair", "hair", "bob02"), ("Clothes", "clothes", "female_elegantsuit01"),
                   ("Clothes", "clothes", "shoes02")],
    },
}


def construir(nombre="Tipo", variante=None):
    v = VARIANTES.get(variante or "", {})
    humano = H.create_human(macro_detail_dict={**T.get_default_macro_info_dict(), **v.get("macro", MACRO)})
    humano.name = nombre
    rig = H.add_builtin_rig(humano, "default")
    rig.name = nombre + ".rig"
    H.set_character_skin(_archivo("skins", v.get("piel", "young_caucasian_male"), ext=".mhmat"), humano)
    for tipo, carpeta, item in v.get("equipo", EQUIPO):
        H.add_mhclo_asset(_archivo(carpeta, item), humano, asset_type=tipo)
    ropa = next((o for o in rig.children_recursive if o.name.endswith("male_casualsuit06")), None)
    if ropa is not None and not v:
        _pintar_playera(ropa)

    # Caras como shape keys en cero, listas para animar.
    unidades = os.path.join(L.get_mpfb_data(), "targets", "expression", "units", "caucasian")
    for objetivo in sorted({o for c in CARAS.values() for o in c}):
        T.load_target(humano, os.path.join(unidades, objetivo + ".target.gz"), weight=0.0, name="x_" + objetivo)
        humano.data.shape_keys.key_blocks["x_" + objetivo].slider_max = 3.0
    H.refit(humano)
    _ojos_y_piel(rig, humano)

    # Estilo: cabeza un poco más grande; brazos abajo (de pose en T a relajado).
    pb = rig.pose.bones
    pb["head"].scale = (ESCALA_CABEZA,) * 3
    for ojo in ("eye.L", "eye.R"):
        pb[ojo].scale = (ESCALA_OJOS,) * 3
    for lado, signo in (("L", 1), ("R", -1)):
        b = pb["upperarm01." + lado]
        b.rotation_mode = "XYZ"
        b.rotation_euler = (0, signo * math.radians(70), 0)
    return rig


def cara(rig, nombre, fuerza=1.0, cuadro=None, ojos=True):
    """Pone una cara (0 = neutra). Con `cuadro`, deja una clave de animación."""
    humano = next(o for o in rig.children if o.type == "MESH" and o.data.shape_keys)
    claves = humano.data.shape_keys.key_blocks
    pesos = CARAS.get(nombre, {})
    for k in claves:
        if k.name.startswith("x_"):
            k.value = pesos.get(k.name[2:], 0.0) * fuerza
            if cuadro is not None:
                k.keyframe_insert("value", frame=cuadro)
    if ojos:  # en la actuación la mirada se anima aparte (actuacion.Actor.mirada)
        arriba, lado = MIRADA.get(nombre, (0, 0))
        mirar(rig, arriba, lado, cuadro)


def mirar(rig, arriba=0.0, lado=0.0, cuadro=None):
    """Gira los dos ojos (grados). Los huesos eye.L/eye.R apuntan hacia adelante; el eje X
    local inclina arriba/abajo y el Z local gira a los lados."""
    for n in ("eye.L", "eye.R"):
        b = rig.pose.bones.get(n)
        if b is None:
            continue
        b.rotation_mode = "XYZ"
        b.rotation_euler = (math.radians(arriba) * SIGNO_OJO_ARRIBA, 0, math.radians(lado))
        if cuadro is not None:
            b.keyframe_insert("rotation_euler", frame=cuadro)
