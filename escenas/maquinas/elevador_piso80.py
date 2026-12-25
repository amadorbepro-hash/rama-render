"""Lugar PISO80 del video 05 (origen 1200, 0, 0): el pasillo de elevadores del piso 80 del Empire State en 1945 y,
detrás de la puerta del centro, la cabina por dentro.

Qué lo hace reconocible (fotos del vestíbulo y de los pasillos de elevadores del Empire State, cabinas Otis de 1931):
- mármol en dos tonos (zócalo oscuro, arriba miel veteado), piso de terrazo con filetes de latón;
- puertas de bronce con estrías verticales y marco escalonado art déco; encima, el indicador de pisos de media luna
  con su aguja; lámparas de vidrio opalino que dan luz cálida; una ventana alta al final del pasillo (afuera, niebla);
- la cabina: paneles de nogal con filetes de latón, pasamanos de latón, techo de vidrio que brilla, el control de
  palanca de latón del ascensorista y la reja plegable de latón.
Puertas: izquierda (x = -3.2) = la cabina de Betty Lou en el choque; centro (x = 0) = la cabina del rescate (la que cae).
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

from maquinas import elevador_comun as E

LARGO, ANCHO, ALTO = 14.0, 3.2, 3.2
PUERTAS_X = (-3.2, 0.0, 3.2)
YP = ANCHO / 2            # pared de los elevadores (+Y)
CAB_Y0, CAB_Y1 = YP + 0.12, YP + 1.65
FPS = 24


def _mats():
    M = {}
    M["marmol"] = E.marmol("p_marmol", (0.50, 0.40, 0.27), (0.20, 0.13, 0.07), escala=1.6)
    M["zocalo"] = E.marmol("p_zocalo", (0.06, 0.045, 0.04), (0.18, 0.12, 0.08), escala=2.2)
    M["terrazo"] = E.concreto("p_terrazo", (0.16, 0.11, 0.075), escala=60.0, manchas=0.35, rug=0.25)
    M["laton"] = E.laton("p_laton", rug=0.2)
    M["bronce"] = E.laton("p_bronce", (0.36, 0.22, 0.11), rug=0.3, patina=0.5)
    M["yeso"] = E.mat("p_yeso", (0.30, 0.26, 0.21), rug=0.9)
    M["opalino"] = E.emisivo("p_opalino", E.kelvin(2900), 6.0)
    M["dial"] = E.emisivo("p_dial", E.kelvin(2700), 2.2)
    M["negro"] = E.mat("p_negro", (0.01, 0.01, 0.01), rug=0.5)
    M["nogal"] = E.madera("p_nogal")
    M["nogal_h"] = E.madera("p_nogal_h", eje="X")
    M["linoleo"] = E.mat("p_linoleo", (0.035, 0.02, 0.015), rug=0.55, coat=0.2)
    M["techo_cab"] = E.emisivo("p_techo_cab", E.kelvin(3000), 4.0)
    M["niebla"] = E.emisivo("p_niebla", (0.42, 0.52, 0.62), 1.6)
    M["vidrio"] = E.vidrio("p_vidrio", alfa=0.12)
    M["humo"] = _mat_humo()
    M["silueta"] = E.mat("p_silueta", (0.01, 0.01, 0.012), rug=0.7)
    M["gorra"] = E.mat("p_gorra", (0.02, 0.03, 0.07), rug=0.6)
    return M


def _mat_humo():
    m = bpy.data.materials.new("p_humo")
    nt = m.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    r = nt.nodes.new("ShaderNodeTexNoise")
    r.inputs["Scale"].default_value = 1.2
    r.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], r.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.3
    mr.inputs["From Max"].default_value = 0.62
    mr.inputs["To Max"].default_value = 0.95
    nt.links.new(r.outputs["Fac"], mr.inputs["Value"])
    d = nt.nodes.new("ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value = (0.11, 0.10, 0.095, 1)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mz = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mr.outputs[0], mz.inputs[0])
    nt.links.new(tr.outputs[0], mz.inputs[1])
    nt.links.new(d.outputs[0], mz.inputs[2])
    nt.links.new(mz.outputs[0], sal.inputs["Surface"])
    for at, v in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        try:
            setattr(m, at, v)
        except (TypeError, AttributeError):
            pass
    return m


def _caja(nombre, col, c, d, m, raiz, bisel=0.01, seg=1):
    o = E.desde_bmesh(nombre, E.bm_caja(c, d, bisel=bisel, seg=seg), col, [m], padre=raiz, suave=False)
    o.location = (0, 0, 0)
    return o


def _plano(nombre, col, V, m, raiz):
    o = E.objeto(nombre, V, [(0, 1, 2, 3)], col, [m], suave=False, padre=raiz)
    o.location = (0, 0, 0)
    return o


def _puerta(col, M, raiz, x, nombre):
    """Marco escalonado de bronce + dos hojas estriadas (objetos aparte, para abrir/cerrar) + indicador de media luna."""
    bms = []
    for i, (w, h, d) in enumerate(((1.5, 2.55, 0.06), (1.38, 2.45, 0.09), (1.26, 2.38, 0.12))):
        for sx in (-1, 1):
            bms.append(E.bm_caja((x + sx * (w / 2 - 0.05), YP - d / 2, h / 2), (0.1, d, h), bisel=0.006, seg=1))
        bms.append(E.bm_caja((x, YP - d / 2, h - 0.05), (w, d, 0.1), bisel=0.006, seg=1))
    marco = E.desde_bmesh(nombre + "_marco", E.unir(*bms), col, [M["bronce"]], padre=raiz, suave=False)
    marco.location = (0, 0, 0)
    hojas = []
    for sx in (-1, 1):
        bms = [E.bm_caja((0, 0, 1.12), (0.56, 0.04, 2.24), bisel=0.006, seg=1)]
        for i in range(7):   # estrías
            bms.append(E.bm_caja((-0.21 + i * 0.07, -0.022, 1.12), (0.022, 0.012, 1.9), bisel=0.005, seg=1))
        for zz in (0.18, 2.08):
            bms.append(E.bm_caja((0, -0.024, zz), (0.5, 0.012, 0.05), bisel=0.004, seg=1))
        h = E.desde_bmesh(f"{nombre}_hoja_{'i' if sx < 0 else 'd'}", E.unir(*bms), col, [M["bronce"]], padre=raiz, suave=False)
        h.location = (x + sx * 0.285, YP + 0.03, 0)
        h["cerrada_x"] = x + sx * 0.285
        h["abierta_x"] = x + sx * 0.86
        hojas.append(h)
    # indicador de pisos: media luna de bronce con vidrio que brilla, números y aguja
    bms = [E.bm_cilindro((0, 0, 0), 0.36, 0.05, eje="Y", lados=32)]
    disco = E.desde_bmesh(nombre + "_dial_marco", E.unir(*bms), col, [M["bronce"]], padre=raiz)
    disco.location = (x, YP - 0.03, 2.66)
    cara = E.desde_bmesh(nombre + "_dial_cara", E.bm_cilindro((0, 0, 0), 0.31, 0.01, eje="Y", lados=32), col, [M["dial"]],
                         padre=raiz)
    cara.location = (x, YP - 0.06, 2.66)
    # mitad de abajo tapada (media luna)
    tapa = _caja(nombre + "_dial_tapa", col, (x, YP - 0.065, 2.66 - 0.2), (0.74, 0.02, 0.4), M["bronce"], raiz)
    nums = []
    for n in (1, 20, 40, 60, 80):
        a = math.radians(180 - (n - 1) / 85 * 180)
        t = E.texto(f"{nombre}_n{n}", str(n), col, 0.05, (x + 0.24 * math.cos(a), YP - 0.075, 2.66 + 0.24 * math.sin(a)),
                    material=M["negro"])
        t.parent = raiz
        t.location = (x + 0.24 * math.cos(a), YP - 0.075, 2.66 + 0.24 * math.sin(a))
        nums.append(t)
    aguja = E.desde_bmesh(nombre + "_aguja", E.bm_caja((0.12, 0, 0), (0.24, 0.006, 0.014), bisel=0.002, seg=1), col,
                          [M["negro"]], padre=raiz)
    aguja.location = (x, YP - 0.08, 2.66)
    return dict(marco=marco, hojas=hojas, aguja=aguja, tapa=tapa)


def angulo_dial(n):
    return math.radians(180 - (n - 1) / 85 * 180)


def _cabina(col, M, raiz):
    """La cabina del rescate por dentro (detrás de la puerta del centro)."""
    x0, x1 = -0.92, 0.92
    y0, y1 = CAB_Y0, CAB_Y1
    objs = []
    # paredes de nogal (normales hacia dentro), en paneles con filete de latón
    objs.append(_plano("p_cab_fondo", col, [(x1, y1, 0), (x0, y1, 0), (x0, y1, 2.45), (x1, y1, 2.45)], M["nogal"], raiz))
    objs.append(_plano("p_cab_izq", col, [(x0, y1, 0), (x0, y0, 0), (x0, y0, 2.45), (x0, y1, 2.45)], M["nogal_h"], raiz))
    objs.append(_plano("p_cab_der", col, [(x1, y0, 0), (x1, y1, 0), (x1, y1, 2.45), (x1, y0, 2.45)], M["nogal_h"], raiz))
    # frente interior a los lados de la puerta
    for xa, xb in ((x0, -0.56), (0.56, x1)):
        objs.append(_plano(f"p_cab_frente_{xa:.1f}", col, [(xa, y0, 0), (xb, y0, 0), (xb, y0, 2.45), (xa, y0, 2.45)],
                           M["nogal"], raiz))
    objs.append(_plano("p_cab_frente_arriba", col, [(-0.56, y0, 2.25), (0.56, y0, 2.25), (0.56, y0, 2.45), (-0.56, y0, 2.45)],
                       M["nogal"], raiz))
    objs.append(_plano("p_cab_piso", col, [(x0, y0, 0.005), (x1, y0, 0.005), (x1, y1, 0.005), (x0, y1, 0.005)], M["linoleo"], raiz))
    objs.append(_plano("p_cab_techo", col, [(x0, y1, 2.45), (x1, y1, 2.45), (x1, y0, 2.45), (x0, y0, 2.45)], M["yeso"], raiz))
    # panel de luz del techo con marco de latón
    objs.append(_caja("p_cab_luz", col, (0, (y0 + y1) / 2, 2.43), (1.1, 0.9, 0.02), M["techo_cab"], raiz, bisel=0.0))
    bms = []
    for c, d in (((0, y0 + 0.28, 2.42), (1.18, 0.04, 0.04)), ((0, y1 - 0.28, 2.42), (1.18, 0.04, 0.04)),
                 ((-0.57, (y0 + y1) / 2, 2.42), (0.04, 0.98, 0.04)), ((0.57, (y0 + y1) / 2, 2.42), (0.04, 0.98, 0.04))):
        bms.append(E.bm_caja(c, d, bisel=0.005, seg=1))
    # filetes de latón de los paneles (horizontales y verticales)
    for zz in (0.12, 0.98, 2.3):
        bms.append(E.bm_caja((0, y1 - 0.008, zz), (1.84, 0.012, 0.025), bisel=0.003, seg=1))
        for sx in (-1, 1):
            bms.append(E.bm_caja((sx * (x1 - 0.008), (y0 + y1) / 2, zz), (0.012, y1 - y0, 0.025), bisel=0.003, seg=1))
    for xx in (-0.45, 0.45):
        bms.append(E.bm_caja((xx, y1 - 0.008, 1.2), (0.025, 0.012, 2.3), bisel=0.003, seg=1))
    for sx in (-1, 1):
        for yy in (y0 + 0.5, y0 + 1.05):
            bms.append(E.bm_caja((sx * (x1 - 0.008), yy, 1.2), (0.012, 0.025, 2.3), bisel=0.003, seg=1))
    # pasamanos en tres lados
    bms.append(E.bm_cilindro((0, y1 - 0.07, 0.95), 0.02, 1.7, eje="X", lados=16))
    for sx in (-1, 1):
        bms.append(E.bm_cilindro((sx * (x1 - 0.07), (y0 + y1) / 2 + 0.1, 0.95), 0.02, 1.2, eje="Y", lados=16))
        for yy in (y0 + 0.4, y1 - 0.2):
            bms.append(E.bm_cilindro((sx * (x1 - 0.035), yy, 0.95), 0.012, 0.07, eje="X", lados=10))
    objs.append(E.desde_bmesh("p_cab_laton", E.unir(*bms), col, [M["laton"]], padre=raiz, suave=False))
    objs[-1].location = (0, 0, 0)
    # control de palanca del ascensorista (tambor de latón con manija) en la pared izquierda, junto a la puerta
    bms = [E.bm_cilindro((x0 + 0.06, y0 + 0.28, 1.12), 0.1, 0.09, eje="X", lados=24),
           E.bm_caja((x0 + 0.02, y0 + 0.28, 1.12), (0.03, 0.3, 0.32), bisel=0.01, seg=2)]
    objs.append(E.desde_bmesh("p_cab_control", E.unir(*bms), col, [M["laton"]], padre=raiz))
    objs[-1].location = (0, 0, 0)
    palanca = E.desde_bmesh("p_cab_palanca", E.unir(E.bm_cilindro((0, 0, 0.08), 0.009, 0.16, lados=10),
                                                    E.bm_cilindro((0, 0, 0.17), 0.022, 0.05, lados=14)),
                            col, [M["negro"]], padre=raiz)
    palanca.location = (x0 + 0.12, y0 + 0.28, 1.12)
    palanca.rotation_euler = (math.radians(-20), 0, 0)
    # reja plegable de latón (recogida a la izquierda cuando está abierta)
    bms = []
    for i in range(9):
        xx = -0.58 + i * 0.022
        bms.append(E.bm_caja((xx, y0 + 0.05, 1.1), (0.008, 0.012, 2.15), bisel=0.002, seg=1))
    reja = E.desde_bmesh("p_cab_reja", E.unir(*bms), col, [M["laton"]], padre=raiz, suave=False)
    reja.location = (0, 0, 0)
    objs += [palanca, reja]
    return objs, palanca


def _figura(col, M, raiz, pos, giro, casco=True, nombre="fig"):
    """Silueta de rescatista (bombero de 1945) para el humo: torso, cabeza, casco de ala ancha. Solo se ve a contraluz."""
    from maquinas import choque_comun as C
    # abrigo largo de bombero (más ancho abajo), hombros, cabeza chica y casco de ala ancha: que se lea "persona"
    bms = [C.bm_cilindro((0, 0, 0.98), 0.24, 0.86, lados=14, radio2=0.19),
           C.bm_esfera((0, 0, 1.4), 0.21, esc=(1.0, 0.62, 0.38), seg=14, anillos=8),
           C.bm_cilindro((0, 0, 1.5), 0.05, 0.1, lados=8),
           C.bm_esfera((0, 0, 1.6), 0.095, seg=12, anillos=8),
           C.bm_cilindro((-0.095, 0, 0.3), 0.07, 0.6, lados=8), C.bm_cilindro((0.095, 0, 0.3), 0.07, 0.6, lados=8),
           C.bm_cilindro((-0.25, 0, 1.08), 0.055, 0.6, lados=8), C.bm_cilindro((0.25, 0, 1.08), 0.055, 0.6, lados=8)]
    if casco:
        bms += [C.bm_cilindro((0, 0, 1.69), 0.105, 0.09, lados=14), C.bm_cilindro((0, 0.05, 1.655), 0.19, 0.018, lados=16)]
    o = E.desde_bmesh(nombre, E.unir(*bms), col, [M["silueta"]], padre=raiz)
    o.location = pos
    o.rotation_euler = (0, 0, math.radians(giro))
    return o


def construir(col, origen):
    M = _mats()
    ox, oy, oz = origen
    raiz = bpy.data.objects.new("p_raiz", None)
    col.objects.link(raiz)
    raiz.location = origen
    L, W, H = LARGO / 2, ANCHO / 2, ALTO
    objs = []
    # piso de terrazo con filetes de latón en zigzag
    objs.append(_plano("p_piso", col, [(-L, -W, 0), (L, -W, 0), (L, W, 0), (-L, W, 0)], M["terrazo"], raiz))
    bms = []
    for i in range(-7, 7):
        x = i * 1.0
        bms.append(E.bm_caja((x + 0.5, 0, 0.002), (0.012, 2.4, 0.004)))
    bms.append(E.bm_caja((0, -1.2, 0.002), (LARGO, 0.012, 0.004)))
    bms.append(E.bm_caja((0, 1.2, 0.002), (LARGO, 0.012, 0.004)))
    objs.append(E.desde_bmesh("p_filetes", E.unir(*bms), col, [M["laton"]], padre=raiz, suave=False))
    objs[-1].location = (0, 0, 0)
    # paredes: zócalo oscuro hasta 1.0 m y mármol miel arriba (normales hacia dentro)
    for nombre, y, sgn in (("frente", -W, 1), ("fondo", W, -1)):
        for (za, zb, m) in ((0, 1.0, M["zocalo"]), (1.0, H, M["marmol"])):
            if sgn > 0:
                V = [(L, y, za), (-L, y, za), (-L, y, zb), (L, y, zb)]
            else:
                V = [(-L, y, za), (L, y, za), (L, y, zb), (-L, y, zb)]
            if nombre == "fondo":   # pared con vanos de las puertas
                for i, (xa, xb) in enumerate(((-L, -3.75), (-2.65, -0.55), (0.55, 2.65), (3.75, L))):
                    objs.append(_plano(f"p_pared_{nombre}_{i}_{za}", col, [(xa, y, za), (xb, y, za), (xb, y, zb), (xa, y, zb)],
                                       m, raiz))
                if za > 0:
                    for xc in PUERTAS_X:
                        objs.append(_plano(f"p_dintel_{xc}", col, [(xc - 0.55, y, 2.3), (xc + 0.55, y, 2.3), (xc + 0.55, y, zb),
                                                                     (xc - 0.55, y, zb)], m, raiz))
            else:
                objs.append(_plano(f"p_pared_{nombre}_{za}", col, V, m, raiz))
    # pared del fondo: el lado de abajo de los vanos (zócalo) entre 0 y 1.0 se tapó arriba; vano libre de 0 a 2.3
    # pared del extremo con la ventana (x = -L) y pared del otro extremo (x = +L)
    for (xa, xb, za, zb) in ((-W, -0.75, 0, H), (0.75, W, 0, H), (-0.75, 0.75, 0, 0.7), (-0.75, 0.75, 2.75, H)):
        objs.append(_plano(f"p_ventana_pared_{xa}_{za}", col, [(-L, xa, za), (-L, xb, za), (-L, xb, zb), (-L, xa, zb)],
                           M["marmol"], raiz))
    objs.append(_plano("p_pared_este", col, [(L, W, 0), (L, -W, 0), (L, -W, H), (L, W, H)], M["marmol"], raiz))
    # niebla detrás de la ventana, marco y parteluces
    objs.append(_plano("p_niebla", col, [(-L - 0.6, -1.4, -0.5), (-L - 0.6, 1.4, -0.5), (-L - 0.6, 1.4, 3.8),
                                         (-L - 0.6, -1.4, 3.8)], M["niebla"], raiz))
    bms = [E.bm_caja((-L + 0.02, 0, 0.7), (0.08, 1.56, 0.08)), E.bm_caja((-L + 0.02, 0, 2.75), (0.08, 1.56, 0.08)),
           E.bm_caja((-L + 0.02, -0.75, 1.72), (0.08, 0.08, 2.1)), E.bm_caja((-L + 0.02, 0.75, 1.72), (0.08, 0.08, 2.1)),
           E.bm_caja((-L + 0.02, 0, 1.72), (0.05, 0.04, 2.0)), E.bm_caja((-L + 0.02, 0, 1.4), (0.05, 1.5, 0.04)),
           E.bm_caja((-L + 0.02, 0, 2.1), (0.05, 1.5, 0.04)), E.bm_caja((-L + 0.15, 0, 0.66), (0.3, 1.7, 0.05))]
    objs.append(E.desde_bmesh("p_ventana_marco", E.unir(*bms), col, [M["bronce"]], padre=raiz, suave=False))
    objs[-1].location = (0, 0, 0)
    # techo con cornisa escalonada y lámparas de vidrio opalino
    objs.append(_plano("p_techo", col, [(-L, W, H), (L, W, H), (L, -W, H), (-L, -W, H)], M["yeso"], raiz))
    bms = []
    for i, d in enumerate((0.08, 0.14, 0.2)):
        for y, s in ((-W, 1), (W, -1)):
            bms.append(E.bm_caja((0, y + s * d / 2, H - 0.06 - i * 0.07), (LARGO, d, 0.07), bisel=0.005, seg=1))
    objs.append(E.desde_bmesh("p_cornisa", E.unir(*bms), col, [M["yeso"]], padre=raiz, suave=False))
    objs[-1].location = (0, 0, 0)
    lamparas = []
    for x in (-4.8, -1.6, 1.6, 4.8):
        bms = [E.bm_cilindro((x, 0, H - 0.2), 0.32, 0.12, lados=24, radio2=0.22)]
        o = E.desde_bmesh(f"p_lampara_{x}", E.unir(*bms), col, [M["opalino"]], padre=raiz)
        o.location = (0, 0, 0)
        b2 = E.desde_bmesh(f"p_lampara_aro_{x}", E.bm_cilindro((x, 0, H - 0.12), 0.34, 0.03, lados=24), col, [M["laton"]],
                           padre=raiz)
        b2.location = (0, 0, 0)
        lamparas.append(o)
    # puertas de los tres elevadores
    puertas = [_puerta(col, M, raiz, x, f"p_puerta{i}") for i, x in enumerate(PUERTAS_X)]
    # detrás de las puertas laterales: oscuro (hueco); detrás de la del centro: la cabina
    for x in (PUERTAS_X[0], PUERTAS_X[2]):
        objs.append(_caja(f"p_tras_{x}", col, (x, YP + 0.6, 1.2), (1.2, 1.0, 2.4), M["negro"], raiz, bisel=0.0))
    cab_objs, palanca = _cabina(col, M, raiz)
    # humo en el techo (después del choque) y siluetas de rescatistas
    humo = [_caja(f"p_humo_{i}", col, (-3 + i * 2.5, 0, H - 0.45 - 0.15 * i), (4.0, ANCHO - 0.1, 0.9), M["humo"], raiz, bisel=0.0)
            for i in range(3)]
    rescate = [_figura(col, M, raiz, (-1.6, -0.3, 0), 70, nombre="p_rescatista_1"),
               _figura(col, M, raiz, (-0.4, -0.1, 0), 80, nombre="p_rescatista_2")]
    camilla = _caja("p_camilla", col, (-1.0, -0.2, 0.85), (1.9, 0.55, 0.06), M["silueta"], raiz, bisel=0.01)
    # gorra del ascensorista en el piso (rueda en la explosión)
    bms = [E.bm_cilindro((0, 0, 0.04), 0.11, 0.08, lados=20), E.bm_cilindro((0, -0.07, 0.005), 0.1, 0.01, lados=20)]
    gorra = E.desde_bmesh("p_gorra_piso", E.unir(*bms), col, [M["gorra"]], padre=raiz)
    banda = E.desde_bmesh("p_gorra_banda", E.bm_cilindro((0, 0, 0.065), 0.112, 0.02, lados=20), col, [M["laton"]], padre=gorra)
    banda.location = (0, 0, 0)
    gorra.location = (-3.6, 0.6, 0)
    # escombros
    rnd = random.Random(2)
    escombros = []
    for i in range(18):
        o = _caja(f"p_escombro_{i}", col, (0, 0, 0), (rnd.uniform(0.04, 0.16), rnd.uniform(0.03, 0.12), rnd.uniform(0.02, 0.06)),
                  M["marmol"] if i % 2 else M["bronce"], raiz, bisel=0.004)
        o.location = (PUERTAS_X[0], YP - 0.2, 1.2)
        escombros.append(o)
    luces = {
        "p_lamparas": [E.luz(col, f"p_luz_lampara_{x}", "POINT", (ox + x, oy, oz + H - 0.4), 60.0, E.kelvin(2800), tam=0.25)
                       for x in (-4.8, -1.6, 1.6, 4.8)],
        "p_ventana": E.luz(col, "p_luz_ventana", "AREA", (ox - L + 0.3, oy, oz + 1.7), 160.0, (0.55, 0.7, 0.9), tam=1.5,
                           mira=(ox, oy, oz + 1.2)),
        "p_cab": E.luz(col, "p_luz_cabina", "AREA", (ox, oy + (CAB_Y0 + CAB_Y1) / 2, oz + 2.38), 70.0, E.kelvin(3000), tam=1.0,
                       mira=(ox, oy + (CAB_Y0 + CAB_Y1) / 2, oz)),
        "p_contra": E.luz(col, "p_luz_contra", "SPOT", (ox + 3.0, oy - 1.2, oz + 2.8), 300.0, (0.6, 0.75, 1.0), tam=0.3,
                          mira=(ox, oy + 1.0, oz + 1.4), cono=50),
    }
    luz_fuego = E.luz(col, "p_luz_fuego", "POINT", (ox + PUERTAS_X[0], oy + YP - 0.3, oz + 1.3), 0.0, (1.0, 0.42, 0.1), tam=0.5)
    return dict(M=M, raiz=raiz, puertas=puertas, cab_objs=cab_objs, palanca=palanca, humo=humo, rescate=rescate + [camilla],
                gorra=gorra, escombros=escombros, luces=luces, luz_fuego=luz_fuego, origen=origen)
