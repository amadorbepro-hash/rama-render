"""Máquina del video 04 (choque a 56 km/h): entrada única que arma el lugar CARRETERA, el auto moderno con su interior,
el personaje al volante y el reloj del choque. El auto rígido y el laboratorio (parte 2) son aún huecos que no fallan.

Contrato de desde_ficha: construir(assets, col) -> {"anclas", "acciones", "resaltar", "grupos", "al_toma", "con_personaje"}.
Todas las acciones leen contexto.TOMA["ms"] = [a, b] (reloj del choque) y escriben el estado COMPLETO cada 2 cuadros:
`estado(ms)` es una función pura, `escribir()` la vuelca a claves. Estado base de cada toma: CONSTANT en f0 (al_toma).
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from maquinas import auto_interior as I
from maquinas import auto_moderno as A
from maquinas import auto_sketchfab as AS
from maquinas import auto_rigido as AR
from maquinas import choque_laboratorio as LAB
from maquinas import choque_carretera as R
from maquinas import choque_comun as C
from maquinas import contexto

FPS = 24
V0 = 15.56                  # 56 km/h en m/s
T_FRENA = 0.080             # s
DIST_FRENA = V0 * T_FRENA / 2
E = {}                      # todo lo construido (una sola construcción por proceso)


# ============================================================================================ física
def _sm(x):
    return C.suavizar(x)


def _r(x, a, b):
    return C.rampa(x, a, b)


def _dist(ms):
    """Cuánto se ha aplastado el frente / avanzado la cabina (m) a ms después del contacto."""
    if ms <= 0:
        return 0.0
    t = ms / 1000.0
    if ms <= T_FRENA * 1000:
        return V0 * t - V0 * t * t / (2 * T_FRENA)
    return DIST_FRENA


def _estado_base(ms):
    """Parte común: auto, ruedas, aguja, módulo, cables, tapa, bolsa, pretensor y limitador (choque normal)."""
    s = {"ms": ms}
    d = _dist(ms)
    reb = 0.04 * _sm(_r(ms, 100, 140))
    aprox = V0 * (-ms / 1000.0) if ms < 0 else 0.0     # ms < 0: el auto viene de +Y
    s["raiz_y"] = -d + reb + aprox
    s["raiz_z"] = 0.0
    s["cabeceo"] = 0.004 * _sm(_r(ms, 0, 40)) * (1 - _sm(_r(ms, 80, 200))) if ms > 0 else 0.0
    s["c"] = min(d, 0.62)
    s["rueda_giro"] = aprox / A.R_RUEDA * -1 if ms < 0 else 0.0
    s["kmh"] = 56.0 if ms <= 1 else 56.0 * max(0.0, 1.0 - (ms - 1) / 110.0)
    # módulo y cables
    if ms < 0:
        s["flash"] = 0.18
    elif ms < 15:
        s["flash"] = 0.22 + 0.55 * _r(ms, 0, 15) * (0.55 + 0.45 * math.sin(ms * math.tau * 1.0))
    elif ms < 22:
        s["flash"] = 1.0
    else:
        s["flash"] = 0.18
    s["pulso_a"] = _r(ms, 15, 17) if 15 <= ms <= 17.2 else -5.0
    s["pulso_b"] = s["pulso_a"]
    s["chispa"] = 1.0 if 16.5 <= ms <= 19.5 else 0.0
    s["pret"] = _sm(_r(ms, 15, 25))
    s["brilla_p"] = _sm(_r(ms, 15, 17)) * (1 - _sm(_r(ms, 25, 40)))
    s["lim"] = _sm(_r(ms, 55, 85))
    s["tapa"] = _sm(_r(ms, 15, 18))
    s["bolsa"] = 3.0 * _sm(_r(ms, 18, 45))
    s["dent"] = _sm(_r(ms, 50, 90))
    s["desinfla"] = _sm(_r(ms, 113, 400))
    s["suelto"] = 0.0
    s["hueco"] = 0.0
    # ocupante: cuánto avanza la cabeza (m) y la cinta (m)
    dh = 0.22 * _sm(_r(ms, 20, 50)) + 0.12 * _sm(_r(ms, 50, 90)) - 0.06 * _sm(_r(ms, 113, 400))
    dh -= 0.03 * _sm(_r(ms, 15, 25)) * (1 - _r(ms, 20, 50))
    s["dh"] = dh
    s["avance"] = 0.55 * dh
    return s


def estado(ms, variante="normal"):
    s = _estado_base(ms)
    if variante == "normal":
        return s
    if variante == "holgura":
        G = 0.10
        t = max(ms, 0) / 1000.0
        dc = 97.0 * t * t if ms < 32 else 0.10 + 0.06 * _sm(_r(ms, 32, 90))
        s["pret"] = 0.0
        s["brilla_p"] = 0.0
        s["dh"] = 1.75 * dc
        s["avance"] = max(dc, G)
        return s
    if variante == "tarde":
        s["bolsa"] = 0.0
        s["dent"] = 0.0
        s["desinfla"] = 0.0
        s["tapa"] = 0.15 * _r(ms, 40, 52)
        s["dh"] = 0.31 * _sm(_r(ms, 0, 52))
        s["avance"] = 0.55 * s["dh"]
        return s
    if variante == "sin":
        s["pret"] = 0.0
        s["brilla_p"] = 0.0
        s["lim"] = 0.0
        s["suelto"] = 1.0
        s["avance"] = 0.0
        s["dh"] = 0.30 * min(max(ms, 0) / 30.0, 1.5) ** 2
        s["tapa"] = _sm(_r(ms, 25, 30))
        s["bolsa"] = 0.3 * _sm(_r(ms, 26, 40))
        s["dent"] = 0.0
        s["desinfla"] = 0.0
        return s
    raise KeyError(variante)


# ============================================================================================ canales
class Canales:
    """Registro de (dueño, propiedad, índice, función estado->valor). `escribir(f, s, interp)` pone una clave en cada uno."""

    def __init__(self):
        self.lista = []
        self.extra = []      # canales de efectos (solo se reescriben si estuvieron activos)

    def add(self, dueno, prop, idx, fn, efecto=False):
        (self.extra if efecto else self.lista).append((dueno, prop, idx, fn))

    def escribir(self, f, s, interp, efectos=False, solo=None):
        for dueno, prop, idx, fn in self.lista + (self.extra if efectos else []):
            if solo is not None and not solo(dueno, prop):
                continue
            v = fn(s)
            if idx < 0:
                if prop.startswith("["):
                    dueno[prop[2:-2]] = v
                else:
                    setattr(dueno, prop, v)
                C.clave(dueno, prop, -1, f, interp) if False else _clave_prop(dueno, prop, f, interp)
            else:
                getattr(dueno, prop)[idx] = v
                C.clave(dueno, prop, idx, f, interp)


def _clave_prop(dueno, prop, f, interp):
    if prop.startswith("["):
        dueno.keyframe_insert(prop, frame=f)
        fc = C._curva(dueno.id_data, prop, -1)
    else:
        dueno.keyframe_insert(prop, frame=f)
        fc = C._curva(dueno.id_data, prop if dueno == dueno.id_data else dueno.path_from_id(prop), -1)
    if fc is not None:
        for k in reversed(fc.keyframe_points):
            if abs(k.co[0] - f) < 1e-3:
                k.interpolation = interp
                break


# ============================================================================================ construcción
def _solo_rayos(objs):
    """Estructura tecnica (jaula): invisible salvo en tomas de rayos X (propiedad de objeto `rayos`, la mueve desde_ficha)."""
    for o in objs:
        if o.type != "MESH":
            continue
        nuevos = []
        for m in o.data.materials:
            m2 = m.copy()
            m2.name = m.name + "_rx"
            nt = m2.node_tree
            sal = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            lk = sal.inputs["Surface"].links[0]
            orig = lk.from_node
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_type = "OBJECT"
            at.attribute_name = "rayos"
            mx = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(at.outputs["Fac"], mx.inputs["Fac"])
            nt.links.new(tr.outputs[0], mx.inputs[1])
            nt.links.new(lk.from_socket, mx.inputs[2])
            nt.links.new(mx.outputs[0], sal.inputs["Surface"])
            nuevos.append(m2)
        for i, m2 in enumerate(nuevos):
            o.data.materials[i] = m2
        o.visible_shadow = False


def _toyama(col, raiz):
    """Carrocería real (Toyama XR, Sketchfab) en el marco del auto. Devuelve (casco, piezas_deformables, ruedas, []).
    Las ruedas cuelgan de pivotes en su eje; las pinzas de freno van en un pivote aparte que no gira."""
    ty = AS.importar("toyama", col, 4.70, nariz=-2.38, prefijo="ty", quitar=("Shadow",))
    AS.pintar_toyama(ty)
    ruedas, rueda_objs = {}, []
    for tag, nom in (("FL", "rd_d"), ("FR", "rd_i"), ("RL", "rt_d"), ("RR", "rt_i")):
        partes = [o for o in ty if f"Wheel_{tag}" in o.name]
        pinza = [o for o in ty if f"Caliper_{tag}" in o.name]
        neu = next(o for o in partes if "Tire" in o.name)
        vs = [v.co for v in neu.data.vertices]
        cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
        cz = (min(v.z for v in vs) + max(v.z for v in vs)) / 2
        cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
        for nombre, grupo in ((nom, partes), ("cal_" + nom, pinza)):
            piv = bpy.data.objects.new("pivote_" + nombre, None)
            col.objects.link(piv)
            piv.parent = raiz
            piv.location = (cx, cy, cz)
            for o in grupo:
                o.data.transform(Matrix.Translation((-cx, -cy, -cz)))
                o.parent = piv
            ruedas[nombre] = piv
        rueda_objs += partes + pinza
    cuerpo = [o for o in ty if o not in rueda_objs]
    for o in cuerpo:
        o.parent = raiz
    casco = next(o for o in cuerpo if "Body_Paint_Body_Paint" in o.name)
    # el negro del modelo trae su propio tablero, repisa y un busto: dentro de la cabina se quita (queda mi interior)
    pn = next((o for o in cuerpo if "Perfect_Black" in o.name), None)
    if pn is not None:
        bm = bmesh.new()
        bm.from_mesh(pn.data)
        dentro = [f for f in bm.faces if abs(f.calc_center_median().x) < 0.62 and -0.58 < f.calc_center_median().y < 1.68
                  and f.calc_center_median().z > 0.30]
        bmesh.ops.delete(bm, geom=dentro, context="FACES")
        bm.to_mesh(pn.data)
        bm.free()
        pn.data.update()
    E["vidrios"] = [o for o in cuerpo if "Glass_Body_Glass_0" in o.name]
    return casco, [o for o in cuerpo if o is not casco], ruedas, []


def construir(assets, col):
    from maquinas import bateria_telefono as bt

    sc = bpy.context.scene
    bt._luz_cine(sc)            # apaga el estudio y baja el mundo; _etalonaje queda puesto
    for att, val in (("use_raytracing", True), ("use_shadows", True), ("shadow_ray_count", 2), ("shadow_step_count", 8)):
        try:
            setattr(sc.eevee, att, val)
        except (AttributeError, TypeError):
            pass
    # En la nube (A10, 23 GB) la memoria de sombras por defecto se llenaba ("Shadow buffer full"
    # cientos de veces en la prueba del 2026-12-20). En la PC (512 MB) se deja como está.
    import os
    if os.environ.get("MODAL_TASK_ID"):
        for tam in ("2048", "1024"):
            try:
                sc.eevee.shadow_pool_size = tam
                print("POOL DE SOMBRAS", tam, flush=True)
                break
            except (AttributeError, TypeError):
                pass
    for nom in ("domo_estudio", "piso_estudio"):      # el estudio azul no va: cada lugar trae su suelo y su cielo
        o = bpy.data.objects.get(nom)
        if o is not None:
            o.hide_render = True
            o.hide_viewport = True
    car = R.construir(sc, assets)
    E["car"] = car

    raiz = bpy.data.objects.new("auto_raiz", None)
    col.objects.link(raiz)
    E["raiz"] = raiz
    ctrl = bpy.data.objects.new("ctrl_choque", None)
    col.objects.link(ctrl)
    for p in ("crush", "bolsa", "dent", "desinfla", "avance", "hueco", "suelto"):
        ctrl[p] = 0.0
    E["ctrl"] = ctrl

    M = A.materiales()
    N = I.materiales_interior(M)
    if AS.existe("toyama"):
        casco, delanteros, ruedas, extra_def = _toyama(col, raiz)
        cabina, detalles, espejos = None, [], []
    else:
        casco, cabina, bvh = A.construir_casco(col, raiz, M)
        detalles, delanteros = A.construir_detalles(col, raiz, casco, bvh, M)
        ruedas = A.construir_ruedas(col, raiz, M)
        espejos = A.construir_espejos(col, raiz, M, bvh)
        extra_def = []
    zona = I.construir_zona(col, raiz, N, M, ctrl)
    jaula = I.construir_jaula(col, raiz, N)
    _solo_rayos([o for o in jaula if o.name.split(".")[0] != "piso_cabina"])
    cabina_int = I.construir_cabina(col, raiz, N, M)
    vel = I.construir_velocimetro(col, raiz, N)
    vol = I.construir_volante(col, raiz, N)
    bolsa = I.construir_bolsa(col, raiz, N, ctrl)
    cinta = I.construir_cinturon(col, raiz, N, ctrl)
    ret = I.construir_retractor(col, raiz, N)
    sen = I.construir_sensor(col, raiz, N)
    cab = I.construir_cables(col, raiz, N, ret["centro"])

    # deformación: carrocería, piezas del frente, zona
    I.hacer_deformables([casco] + delanteros + extra_def + zona, ctrl)
    # las ruedas delanteras y las piezas pegadas se mueven con el frente
    # efectos en una colección aparte (el modo rayos X no los toca)
    cfx = bpy.data.collections.new("fx_choque")
    bpy.context.scene.collection.children.link(cfx)
    fx = I.construir_efectos(cfx, raiz, M)

    # luz suave dentro de la cabina (el interior no ve el cielo)
    luz = bpy.data.lights.new("luz_cabina", "POINT")
    luz.energy = 70.0
    luz.color = (1.0, 0.86, 0.68)
    luz.shadow_soft_size = 0.35
    lo = bpy.data.objects.new("luz_cabina", luz)
    col.objects.link(lo)
    lo.parent = raiz
    lo.location = (0.0, 0.35, 1.30)
    E["luz_cab"] = luz
    # relleno frontal para los planos de cabina (solo se enciende en la accion `holgura`)
    lz2 = bpy.data.lights.new("luz_relleno_cabina", "AREA")
    lz2.energy = 0.0
    lz2.color = (1.0, 0.9, 0.78)
    lz2.size = 0.8
    lo2 = bpy.data.objects.new("luz_relleno_cabina", lz2)
    col.objects.link(lo2)
    lo2.parent = raiz
    lo2.location = (-0.15, -1.0, 1.75)
    lo2.rotation_euler = (math.radians(135), 0, 0)
    E["luz_relleno"] = lz2

    # --- canales -----------------------------------------------------------------------------
    ch = Canales()
    E["ch"] = ch
    ch.add(raiz, "location", 1, lambda s: s["raiz_y"])
    ch.add(raiz, "location", 2, lambda s: s["raiz_z"])
    ch.add(raiz, "rotation_euler", 0, lambda s: s["cabeceo"])
    for k in ("crush", "bolsa", "dent", "desinfla", "avance", "hueco", "suelto"):
        src = {"crush": "c"}.get(k, k)
        ch.add(ctrl, f'["{k}"]', -1, (lambda src: lambda s: s[src])(src))
    for nombre, piv in ruedas.items():
        if nombre.startswith("rd") or nombre.startswith("cal_rd"):
            # el frente se mueve +c * k(y de la rueda) respecto de la carrocería
            ed = piv.location.y
            ch.add(piv, "location", 1, (lambda ed: lambda s: ed + s["c"] * (1 - (ed - A.NARIZ) / (A.Y_FUEGO - A.NARIZ)) ** 1.35)(ed))
        if not nombre.startswith("cal_"):
            ch.add(piv, "rotation_euler", 0, lambda s: s["rueda_giro"])
    # velocímetro
    piv_a = vel["pivote"]
    ch.add(piv_a, "rotation_euler", 1, lambda s: -vel["ang"](max(0.0, min(220.0, s["kmh"]))))
    # volante: tapa en H y cubo
    for piv, t, sg in vol["tapas"]:
        ch.add(piv, "rotation_euler", 0, (lambda sg: lambda s: -sg * math.radians(75) * s["tapa"])(sg))
    # carrete, pistón, brillo de la carga, módulo
    ch.add(ret["carrete_piv"], "rotation_euler", 0, lambda s: 2.7 * s["pret"] - 1.7 * s["lim"])
    ch.add(ret["piston"], "location", 2, lambda s: ret["centro"].z + 0.06 + 0.10 * s["pret"])
    ch.add(ret["carga"], '["brilla_p"]', -1, lambda s: s["brilla_p"])
    ch.add(sen["led"], '["flash"]', -1, lambda s: s["flash"])
    ch.add(cab["a"], '["pulso"]', -1, lambda s: s["pulso_a"])
    ch.add(cab["b"], '["pulso"]', -1, lambda s: s["pulso_b"])
    # lengüeta: cuelga con la cinta cuando está suelta
    ch.add(cinta["lengueta"], "location", 0, lambda s: -0.22 * (1 - s["suelto"]) + -0.80 * s["suelto"])
    ch.add(cinta["lengueta"], "location", 1, lambda s: 0.34 * (1 - s["suelto"]) + 0.50 * s["suelto"])
    ch.add(cinta["lengueta"], "location", 2, lambda s: 0.585 * (1 - s["suelto"]) + 0.34 * s["suelto"])
    # efectos
    _canales_efectos(ch, fx)

    E.update(dict(casco=casco, detalles=detalles, delanteros=delanteros, ruedas=ruedas, espejos=espejos, zona=zona,
                  jaula=jaula, cabina_int=cabina_int, vel=vel, vol=vol, bolsa=bolsa, cinta=cinta, ret=ret, sen=sen,
                  cab=cab, fx=fx, cabina=cabina, luz=lo, N=N, M=M))
    car_objs = [o for o in col.all_objects]
    E["objs_auto"] = car_objs
    E["rigido"] = AR.construir(col, E)         # parte 2: auto de acero + maniquí de porcelana
    E["lab"] = LAB.construir(col, E)           # parte 2: laboratorio (400, 0, 0), Bel Air y Malibu

    # --- anclas ------------------------------------------------------------------------------
    def anc(nombre, pos):
        e = bpy.data.objects.new("ancla_" + nombre, None)
        col.objects.link(e)
        e.parent = raiz
        e.location = pos
        return e
    anclas = {
        "auto": anc("auto", (0, 0, 0.7)), "frente": anc("frente", (0, -1.9, 0.7)),
        "parachoques": anc("parachoques", (-0.3, -2.38, 0.45)), "capo": anc("capo", (0, -1.5, 0.95)),
        "larguero": anc("larguero", (-0.5, -1.7, 0.45)), "cabina": anc("cabina", (0, 0.2, 0.9)),
        "velocimetro": anc("velocimetro", (-0.37, -0.55, 1.0)), "volante": anc("volante", (-0.37, -0.35, 1.0)),
        "bolsa": anc("bolsa", (-0.37, -0.15, 1.05)), "sensor": anc("sensor", (0, -0.2, 0.35)),
        "retractor": anc("retractor", (-0.75, 0.55, 0.3)), "pretensor": anc("pretensor", (-0.75, 0.55, 0.4)),
        "limitador": anc("limitador", (-0.75, 0.55, 0.28)), "hebilla": anc("hebilla", (-0.12, 0.35, 0.6)),
    }
    anclas.update(car["anclas"])
    anclas.update(E["rigido"]["anclas"])
    anclas.update(E["lab"]["anclas"])
    E["anclas"] = anclas
    if contexto.FICHA:
        pos = {k: tuple(o.location) if hasattr(o, 'location') else tuple(o) for k, o in anclas.items()}
        pos["parachoques"] = (-0.3, -2.38, 0.45)
        avisar_camaras(contexto.FICHA, pos)

    G = {
        "zona_deformacion": [o for o in zona],
        "sensor": [sen["modulo"], sen["led"]],
        "cables": [cab["a"], cab["b"]],
        "pretensor": [ret["tubo"], ret["carga"], ret["piston"], ret["caja"]],
        "limitador": [ret["limitador"], ret["carrete"]],
        "cinta": [cinta["cinta"], cinta["lengueta"], cinta["hebilla"], cinta["anillo"]],
        "inflador": [vol["inflador"]],
        "bolsa": [bolsa],
        "jaula": list(jaula),
    }
    G.update(E["lab"]["grupos"])
    E["grupos"] = G
    resaltar = [o for v in G.values() for o in v]

    acciones = _acciones()
    return {"anclas": anclas, "acciones": acciones, "resaltar": resaltar, "grupos": G,
            "al_toma": al_toma, "con_personaje": con_personaje}


XD = -0.37


# ============================================================================================ efectos
def _canales_efectos(ch, fx):
    def esc(o, f):
        return o.scale

    for i, o in enumerate(fx["polvo"]):
        v = Vector(o["v"])
        p0 = Vector(o.location)

        def pos(s, i=i, v=v, p0=p0):
            t = max(s["ms"], 0) / 1000.0
            k = (1 - math.exp(-t * 3.0)) / 3.0
            return p0 + Vector((v.x, v.y, v.z * 0.5)) * k
        def tam(s, v=v):
            ms = s["ms"]
            if ms < 0:
                return 0.001
            return max(0.001, (0.14 + 0.42 * v.z) * _sm(_r(ms, 0, 160)) * (1 - 0.7 * _r(ms, 250, 400)))
        for k in range(3):
            ch.add(o, "location", k, (lambda k, pos: lambda s: pos(s)[k])(k, pos), efecto=True)
            ch.add(o, "scale", k, tam, efecto=True)
    for i, o in enumerate(fx["vapor"]):
        v = Vector(o["v"])
        p0 = Vector(o.location)

        def pos(s, v=v, p0=p0):
            t = max(s["ms"] - 90, 0) / 1000.0
            return p0 + Vector((v.x, v.y, v.z)) * t
        def tam(s, v=v):
            ms = s["ms"]
            return max(0.001, (0.5 + 0.5 * v.z) * _sm(_r(ms, 90, 220)) * (1 - 0.5 * _r(ms, 300, 400)))
        for k in range(3):
            ch.add(o, "location", k, (lambda k, pos: lambda s: pos(s)[k])(k, pos), efecto=True)
            ch.add(o, "scale", k, tam, efecto=True)
    for i, o in enumerate(fx["esquirlas"]):
        v, w, p0 = Vector(o["v"]), Vector(o["w"]), Vector(o.location)

        def pos(s, v=v, p0=p0):
            t = max(s["ms"], 0) / 1000.0
            q = p0 + v * t + Vector((0, 0, -4.9 * t * t))
            q.z = max(q.z, 0.02)
            return q
        def tam(s):
            return 1.0 if 1.0 < s["ms"] < 600 else 0.001
        for k in range(3):
            ch.add(o, "location", k, (lambda k, pos: lambda s: pos(s)[k])(k, pos), efecto=True)
            ch.add(o, "rotation_euler", k, (lambda k, w: lambda s: w[k] * max(s["ms"], 0) / 1000.0)(k, w), efecto=True)
            ch.add(o, "scale", k, tam, efecto=True)


# ============================================================================================ personaje
def _apuntar(pb, destino):
    """Gira el hueso (matriz de pose) para que su eje apunte de su cabeza al destino (espacio del armature)."""
    cabeza = pb.head.copy()
    actual = (pb.tail - cabeza).normalized()
    quiere = (Vector(destino) - cabeza).normalized()
    q = actual.rotation_difference(quiere)
    m = pb.matrix.copy()
    R_ = q.to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(cabeza) @ R_ @ Matrix.Translation(-cabeza) @ m
    bpy.context.view_layer.update()


def _ik_brazo(rig, lado, mano_mundo):
    """Lleva la muñeca al punto (coordenadas del auto) con dos huesos: codo analítico hacia abajo y afuera."""
    pbs = rig.pose.bones
    inv = rig.matrix_world.inverted()
    meta = inv @ Vector(mano_mundo)
    sh = pbs["upperarm01." + lado]
    s0 = sh.head.copy()
    codo_rest = pbs["lowerarm01." + lado].head.copy()
    muneca_rest = pbs["wrist." + lado].head.copy()
    l1, l2 = (codo_rest - s0).length, (muneca_rest - codo_rest).length
    d = meta - s0
    dist = min(d.length, (l1 + l2) * 0.985)
    dirv = d.normalized()
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(l1 * l1 - a * a, 0.0))
    polo = Vector((1.0 if lado == "L" else -1.0, 0.25, -0.9))
    polo = (polo - dirv * polo.dot(dirv)).normalized()
    codo = s0 + dirv * a + polo * h
    for nombre, dest in (("upperarm01.", codo), ("upperarm02.", codo)):
        _apuntar(pbs[nombre + lado], dest)
    for nombre in ("lowerarm01.", "lowerarm02."):
        _apuntar(pbs[nombre + lado], meta)


def con_personaje(rig):
    """Sienta al personaje al volante (cadera ~(-0.37, 0.35, 0.50)), lo cuelga del auto y crea el ancla `pecho`."""
    raiz = E["raiz"]
    rig.parent = raiz
    rig.location = (XD, 0.35 + 0.003, 0.50 - 0.906)
    rig.rotation_euler = (0, 0, 0)
    pbs = rig.pose.bones
    for pb in pbs:
        pb.rotation_mode = "XYZ"
    base_lean = -math.radians(13)
    pbs["spine05"].rotation_euler[0] = base_lean
    for lado, sg in (("L", 1), ("R", -1)):
        pbs[f"upperleg01.{lado}"].rotation_euler = (-math.radians(82), 0, sg * math.radians(-4))
        pbs[f"lowerleg01.{lado}"].rotation_euler[0] = math.radians(24)
        pbs[f"foot.{lado}"].rotation_euler[0] = math.radians(44)
    bpy.context.view_layer.update()
    # manos en el volante: a las 9 y a las 3 del aro, a la altura del centro
    g = E["vol"]["grupo"]
    bpy.context.view_layer.update()
    for lado, sg in (("L", 1), ("R", -1)):
        # L está en +x del rig; el volante tiene el aro en x local = +-0.185
        mano = g.matrix_world @ Vector((-sg * 0.185 * -1, 0.0, 0.0))
        _ik_brazo(rig, lado, mano)
    E["rig"] = rig
    ch = E["ch"]
    sp = pbs["spine05"]
    ch.add(sp, "rotation_euler", 0, lambda s: base_lean + math.asin(max(-0.5, min(0.5, s["dh"] / 0.75)) ) * 0.78)
    ch.add(pbs["neck01"], "rotation_euler", 0, lambda s: math.radians(35) * s["dh"] / 0.34)
    pecho = bpy.data.objects.new("ancla_pecho", None)
    bpy.context.scene.collection.objects.link(pecho)
    pb = pbs["spine03"]
    pecho.parent = rig
    pecho.parent_type = "BONE"
    pecho.parent_bone = "spine03"
    # el hijo de hueso cuelga de la COLA del hueso: la matriz inversa deja el punto donde se pidió (pecho, de frente)
    cola = rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))
    pecho.matrix_parent_inverse = cola.inverted()
    pecho.location = raiz.matrix_world @ Vector((XD, 0.12, 1.12))
    return {"pecho": pecho}


# ============================================================================================ acciones
def _frames(f0, f1, paso=2):
    out = list(range(f0, f1 + 1, paso))
    if out[-1] != f1:
        out.append(f1)
    return out


def _ms_de(f, f0, f1):
    a, b = contexto.TOMA["ms"]
    u = (f - f0) / max(f1 - f0, 1)
    if contexto.TOMA.get("ms_curva") == "suave":
        u = C.suavizar(u)
    return a + (b - a) * u


def _escribir(f, s, interp="LINEAR", efectos=True, solo=None):
    E["ch"].escribir(f, s, interp, efectos=efectos, solo=solo)


def _accion_choque(variante):
    def fn(f0, f1):
        if "ms" not in contexto.TOMA:
            raise KeyError(f"toma {contexto.TOMA.get('id')}: la acción de choque necesita el campo 'ms'")
        E["fx_sucio"] = True
        for f in _frames(f0, f1, 1 if abs(contexto.TOMA["ms"][1] - contexto.TOMA["ms"][0]) < 1e-6 else 2):
            _escribir(f, estado(_ms_de(f, f0, f1), variante))
    return fn


def _estado_ruta(t):
    """Conducción: t segundos desde el comienzo de la toma. Devuelve estado con y, ruedas y cabeceo."""
    s = estado(-1000.0)
    s["ms"] = -1000.0
    s["flash"] = 0.18
    s["bolsa"] = s["dent"] = s["desinfla"] = s["tapa"] = s["pret"] = s["lim"] = s["brilla_p"] = 0.0
    s["dh"] = 0.0
    s["avance"] = 0.0
    s["kmh"] = 56.0
    s["c"] = 0.0
    return s


def _conducir(s, t):
    s["raiz_y"] = 250.0 - V0 * t
    s["rueda_giro"] = V0 * t / A.R_RUEDA
    s["cabeceo"] = 0.003 * math.sin(math.tau * 1.3 * t)
    s["raiz_z"] = 0.004 * math.sin(math.tau * 2.1 * t + 1)
    s["dh"] = 0.01 * math.sin(math.tau * 1.3 * t)
    return s


def _accion_conducir(f0, f1):
    for f in _frames(f0, f1, 2):
        t = (f - f0) / FPS
        s = _conducir(_estado_ruta(t), t)
        _escribir(f, s)


def _accion_bache(f0, f1, con_bolsa=False):
    dur = (f1 - f0) / FPS
    if con_bolsa:
        t_hit = dur * 0.25
    else:
        t_hit = dur * contexto.TOMA.get("bache_frac", 0.5)
    y_hit = 40.0 + 1.46
    for f in _frames(f0, f1, 1 if con_bolsa else 2):
        t = (f - f0) / FPS
        s = _estado_ruta(t)
        if not con_bolsa:
            s["raiz_y"] = y_hit + V0 * (t_hit - t)
        else:
            s = _conducir(s, t)
        s["rueda_giro"] = V0 * t / A.R_RUEDA
        dt = t - t_hit
        golpe = math.exp(-((dt / 0.045) ** 2))
        osc = math.exp(-max(dt, 0) * 6.0) * math.sin(math.tau * 2.2 * dt) if dt > 0 else 0.0
        s["cabeceo"] = (0.028 * golpe + 0.012 * osc) if not con_bolsa else 0.012 * golpe + 0.006 * osc
        s["raiz_z"] = -0.025 * golpe + 0.006 * osc
        s["dh"] = 0.02 * golpe + 0.01 * osc
        if con_bolsa:
            tb = t_hit
            s["tapa"] = _sm(_r(t, tb, tb + 0.06))
            s["bolsa"] = 3.0 * _sm(_r(t, tb + 0.05, tb + 0.14))
            s["desinfla"] = 0.35 * _sm(_r(t, tb + 0.9, tb + 1.8))
            s["dh"] += 0.06 * _sm(_r(t, tb + 0.08, tb + 0.14))
        _escribir(f, s)


def _accion_estado(fn_estado):
    def fn(f0, f1):
        E["fx_sucio"] = True
        s = fn_estado()
        for f in (f0, f1):
            _escribir(f, s)
    return fn


def _accion_abrochar(f0, f1):
    for f in _frames(f0, f1, 1):
        u = (f - f0) / max(f1 - f0, 1)
        s = estado(0.0)
        s["suelto"] = 1.0 - _sm(_r(u, 0.0, 0.7))
        s["avance"] = 0.0
        s["flash"] = 0.18
        _escribir(f, s)


def _accion_holgura(f0, f1):
    """Cinta floja con el personaje encorvado; se suma a `conducir` (solo toca cinta y torso)."""
    solo = lambda d, p: p == '["avance"]' or d.__class__.__name__ == "PoseBone"   # noqa: E731
    vid = [o for o in E.get("vidrios", []) if o.name in bpy.data.objects]
    if vid:        # plano de cabina: sin vidrio delante (los reflejos tapan al personaje)
        C.ocultar(vid, 0, False)
        C.ocultar(vid, f0, True)
        C.ocultar(vid, f1 + 1, False)
    lz = E.get("luz_relleno")
    if lz is not None:
        for fr, w in ((0, 0.0), (f0 - 1, 0.0), (f0, 130.0), (f1, 130.0), (f1 + 1, 0.0)):
            lz.energy = w
            lz.keyframe_insert("energy", frame=fr)
    for f in _frames(f0, f1, 2):
        t = (f - f0) / FPS
        s = _conducir(_estado_ruta(t), t)
        s["dh"] += 0.10
        s["avance"] = 0.55 * s["dh"] + 0.07
        _escribir(f, s, solo=solo, efectos=False)


def _accion_rigido(f0, f1):
    if "ms" not in contexto.TOMA:
        raise KeyError(f"toma {contexto.TOMA.get('id')}: rigido_choque necesita el campo 'ms'")
    for f in _frames(f0, f1, 2):
        AR.canales(E["rigido"], f, AR.estado(_ms_de(f, f0, f1)))


def _accion_lab(f0, f1):
    if "ms" not in contexto.TOMA:
        raise KeyError(f"toma {contexto.TOMA.get('id')}: lab_choque necesita el campo 'ms'")
    for f in _frames(f0, f1, 2):
        LAB.canales(E["lab"], f, LAB.estado(_ms_de(f, f0, f1)))


def _acciones():
    return {
        "choque": _accion_choque("normal"),
        "choque_holgura": _accion_choque("holgura"),
        "choque_bolsa_tarde": _accion_choque("tarde"),
        "choque_sin_cinturon": _accion_choque("sin"),
        "bache": lambda f0, f1: _accion_bache(f0, f1, False),
        "bache_bolsa": lambda f0, f1: _accion_bache(f0, f1, True),
        "conducir": _accion_conducir,
        "holgura": _accion_holgura,
        "abrochar": _accion_abrochar,
        "silueta_original": _accion_silueta,
        "rigido_choque": _accion_rigido,
        "lab_luces": LAB.accion_luces(E),
        "lab_choque": _accion_lab,
    }


def _accion_silueta(f0, f1):
    """Contorno azul hielo del frente intacto (copia de la carrocería en reposo) y relleno naranja del hueco."""
    sil = _silueta()
    for o in sil:
        C.ocultar([o], f0, False)
        C.ocultar([o], f1 + 1, True)


def _silueta():
    if "silueta" in E:
        return E["silueta"]
    raiz, col = E["raiz"], list(E["raiz"].users_collection)[0]
    mat = C.mat("fx_silueta", (0.3, 0.7, 1.0), rug=0.4, alfa=0.0)
    nt = mat.node_tree
    sal = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    nt.nodes.remove(next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"))
    fr = nt.nodes.new("ShaderNodeLayerWeight")
    fr.inputs["Blend"].default_value = 0.35
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.35, 0.75, 1.0, 1)
    em.inputs["Strength"].default_value = 3.0
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mz = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fr.outputs["Facing"], mz.inputs[0])
    nt.links.new(em.outputs[0], mz.inputs[1])
    nt.links.new(tr.outputs[0], mz.inputs[2])
    # Facing: 0 en los bordes -> emisión; 1 de frente -> transparente
    nt.links.new(mz.outputs[0], sal.inputs["Surface"])
    for atr in ("surface_render_method", "blend_method"):
        try:
            setattr(mat, atr, "BLENDED" if atr == "surface_render_method" else "BLEND")
        except Exception:
            pass
    copia = E["casco"].copy()
    copia.data = E["casco"].data.copy()
    copia.name = "silueta_original"
    copia.animation_data_clear()
    copia.data.materials.clear()
    copia.data.materials.append(mat)
    col.objects.link(copia)
    copia.parent = raiz
    # sin shape keys ni drivers: copiar la malla en reposo
    if copia.data.shape_keys:
        copia.shape_key_clear()
    mat2 = C.mat("fx_hueco", (1.0, 0.45, 0.08), rug=0.6, alfa=0.28, emision=(1.0, 0.45, 0.08), fuerza=1.5)
    bm = C.bm_caja((0, -2.07, 0.62), (1.66, 0.62, 0.68), bisel=0.05, seg=2)
    C.poner_material(bm, 0)
    hueco = C.desde_bmesh("silueta_hueco", bm, col, [mat2], padre=raiz)
    for o in (copia, hueco):
        o.hide_render = o.hide_viewport = True
    E["silueta"] = [copia, hueco]
    C.ocultar([copia, hueco], 0, True)      # antes de su primera toma no existe a la vista (si no, la curva se extiende hacia atrás)
    return E["silueta"]


# ============================================================================================ al_toma
_lugar = {"actual": None}


def _ver(lugar, f):
    """Muestra el lugar de la toma y oculta los demás (claves CONSTANT, solo si cambia)."""
    if _lugar["actual"] == lugar:
        return
    via = lugar in ("carretera", "rigido")        # la carretera sirve también al auto rígido
    moderno = lugar == "carretera"
    car = E["car"]
    C.ocultar(list(car["objetos"]), f, not via)
    C.ocultar([o for o in E["objs_auto"] if o.type != "LIGHT"], f, not moderno)
    C.ocultar([E["luz"]], f, not moderno)
    rig = E.get("rig")
    if rig is not None:
        C.ocultar([rig] + list(rig.children_recursive), f, not moderno)
    for o in car["luces"]:
        o.hide_render = not via
        o.keyframe_insert("hide_render", frame=f)
        C.fixar_constante(o, ("hide_render",), f)
    AR.ver(E["rigido"], lugar == "rigido", f)
    LAB.ver(E["lab"], lugar == "laboratorio", f)
    _lugar["actual"] = lugar


_BASE_LUZ = {}


def _oscurecer_para_rayos(rayos, f0, lab=False, sol=1.0):
    """En rayos X el cielo y las luces bajan (fondo oscuro, auto translúcido) para que el naranja sea lo único vivo."""
    car = E["car"]
    mundo = car.get("mundo")
    bg = next((n for n in mundo.node_tree.nodes if n.type == "BACKGROUND"), None) if mundo and mundo.node_tree else None
    if bg is not None:
        _BASE_LUZ.setdefault("bg", bg.inputs["Strength"].default_value)
        bg.inputs["Strength"].default_value = _BASE_LUZ["bg"] * (0.0 if lab else 0.03 if rayos else sol)
        bg.inputs["Strength"].keyframe_insert("default_value", frame=f0)
        C.fixar_constante(mundo.node_tree, ('nodes["%s"].inputs[1].default_value' % bg.name,), f0)
    for l in car["luces"]:
        if l.type != "LIGHT":
            continue
        _BASE_LUZ.setdefault(l.name, l.data.energy)
        l.data.energy = _BASE_LUZ[l.name] * (0.0 if (rayos or lab) else sol)
        l.data.keyframe_insert("energy", frame=f0)
        C.fixar_constante(l.data, ("energy",), f0)


def al_toma(toma, f0):
    lugar = toma.get("lugar", "carretera")
    _ver(lugar, f0)
    s = estado(0.0, "normal")
    ch = E["ch"]
    ch.escribir(f0, s, "CONSTANT", efectos=E.get("fx_sucio", False))
    E["fx_sucio"] = False
    sil = E.get("silueta")
    if sil:
        C.ocultar(sil, f0, True)
    lc = E.get("luz_cab")
    if lc is not None:   # "luz_cabina": vatios de la luz suave de cabina en esta toma (70 por defecto)
        lc.energy = float(toma.get("luz_cabina", 70.0))
        lc.keyframe_insert("energy", frame=f0)
        C.fixar_constante(lc, ("energy",), f0)
    _oscurecer_para_rayos(bool(toma.get("rayos_x")), f0, lugar == "laboratorio", float(toma.get("sol", 1.0)))
    if lugar == "rigido":
        AR.canales(E["rigido"], f0, AR.estado(-30.0), "CONSTANT")
    elif lugar == "laboratorio":
        LAB.canales(E["lab"], f0, LAB.estado(-600.0), "CONSTANT")
        LAB.luces(E["lab"], f0, "lab_luces" not in toma.get("acciones", []))
        LAB.estructura(E["lab"], bool(toma.get("rayos_x")), f0)
        LAB.cielo(E["lab"], toma.get("tipo") == "desde_arriba", f0)
        LAB.corte(E["lab"], toma.get("corte_malibu", False), f0)


# ============================================================================================ avisos de cámara
MURO_CAJA = ((-2.25, 2.25), (-3.42, -2.42), (0.0, 1.8))


def _toca_muro(a, b):
    """True si el segmento a->b (sin el último 3 %) atraviesa el muro (método de las losas)."""
    t0, t1 = 0.0, 0.97
    for k, (lo, hi) in enumerate(MURO_CAJA):
        d = b[k] - a[k]
        if abs(d) < 1e-9:
            if a[k] < lo or a[k] > hi:
                return False
            continue
        ta, tb = (lo - a[k]) / d, (hi - a[k]) / d
        if ta > tb:
            ta, tb = tb, ta
        t0, t1 = max(t0, ta), min(t1, tb)
        if t0 > t1:
            return False
    return True


def avisar_camaras(ficha, pos_ancla):
    """Deja en contexto.AVISOS las tomas de carretera cuya cámara queda dentro del muro o con el muro delante."""
    mal = []
    for t in ficha["tomas"]:
        if t.get("lugar", "carretera") != "carretera" or t.get("seguir") or t.get("objetivo") not in pos_ancla:
            continue
        c = pos_ancla[t["objetivo"]]
        if all(lo <= c[k] <= hi for k, (lo, hi) in enumerate(MURO_CAJA)):
            continue   # el objetivo es el propio muro
        dd, aa, hh = t.get("dist", [4, 4]), t.get("angulo", [0, 0]), t.get("altura", [1, 1])
        for j in range(5):
            u = j / 4
            a = math.radians(aa[0] + (aa[1] - aa[0]) * u)
            d = dd[0] + (dd[1] - dd[0]) * u
            h = hh[0] + (hh[1] - hh[0]) * u
            cam = (c[0] + d * math.sin(a), c[1] - d * math.cos(a), c[2] + h)
            if _toca_muro(cam, c):
                mal.append(t["id"])
                break
    if mal:
        contexto.AVISOS.append("camara tapada por el muro de concreto (o dentro de el) en: " + ", ".join(mal)
                               + " -> angulo mas abierto (|angulo| >= 100) o muro mas bajo en esas tomas")
