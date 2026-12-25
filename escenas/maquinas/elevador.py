"""Máquina del video 05 (la caída de Betty Lou Oliver, Empire State, 1945): entrada única.

Lugares (campo "lugar" de cada toma; cada uno lejos de los otros, a más de los 200 m del recorte de la cámara):
  hueco     (0, 0, 0)      el hueco con la cabina, los cables, los rieles y el número de piso      elevador_hueco.py
  fosa      (600, 0, 0)    el fondo del hueco, el amortiguador y los cables enrollados             elevador_fosa.py
  piso80    (1200, 0, 0)   el pasillo del piso 80 con los elevadores y, detrás de la puerta, la cabina por dentro
  maquinas  (1800, 0, 0)   el cuarto de máquinas con el gobernador                                  elevador_maquinas.py
  otis      (2400, 0, 0)   la demostración de Otis, 1854                                             elevador_otis.py
  edificio  (3000, 0, 0)   el Empire State en la niebla y el B-25 (a escala 1:10)                    elevador_edificio.py

Contrato de desde_ficha: construir(assets, col) -> anclas, acciones, resaltar, grupos, al_toma, con_personaje.
Campos de toma que lee esta máquina (vía al_toma y contexto.TOMA):
  lugar; estado ("intacto" | "cortado"); gob ("entero" | "cortado"); piso (número pintado a la altura de la cabina al
  empezar); vel [v0, v1] (m/s del hueco, cámara lenta); motor_z [a, b]; presion [a, b]; sin_cabina; pose (personaje);
  dial [a, b] (aguja del indicador de pisos); fosa ("vacia" | "pila" | "aplastada"); cabina_z [a, b] (fosa).
"""
import math
import random

import bpy
from mathutils import Vector

from maquinas import contexto
from maquinas import elevador_comun as E

FPS = 24
ORIGEN = {"hueco": (0.0, 0.0, 0.0), "fosa": (600.0, 0.0, 0.0), "piso80": (1200.0, 0.0, 0.0),
          "maquinas": (1800.0, 0.0, 0.0), "otis": (2400.0, 0.0, 0.0), "edificio": (3000.0, 0.0, 0.0)}
MUNDO = {"hueco": (0.004, 0.007, 0.014), "fosa": (0.004, 0.006, 0.012), "piso80": (0.01, 0.012, 0.02),
         "maquinas": (0.01, 0.013, 0.022), "otis": (0.012, 0.012, 0.02), "edificio": (0.33, 0.42, 0.52)}
S = {}   # todo lo construido


# =============================================================================================== utilidades
def _empty(col, nombre, pos, padre=None):
    o = bpy.data.objects.new("ancla_" + nombre, None)
    col.objects.link(o)
    if padre is not None:
        o.parent = padre
    o.location = pos
    return o


def _k(dueno, prop, f, valor, interp="LINEAR", indice=-1):
    setattr(dueno, prop, valor)
    E.clave(dueno, prop, indice, f, interp)


def _kprop(o, prop, f, valor, interp="CONSTANT"):
    o[prop] = valor
    o.keyframe_insert(f'["{prop}"]', frame=f)
    from planos import _curvas
    for fc in _curvas(o.animation_data.action):
        if fc.data_path == f'["{prop}"]':
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - f) < 1e-3:
                    kp.interpolation = interp


def _lugares_usados():
    ficha = contexto.FICHA or {}
    tomas = ficha.get("tomas", [])
    if not tomas:
        return set(ORIGEN)
    from tomas import cuadros_de_tomas
    rangos = contexto.RANGOS
    usados = set()
    for t, f0, f1 in cuadros_de_tomas(ficha, ficha.get("fps", FPS)):
        if "video" in t:
            continue
        if rangos is None or any(f0 <= b and f1 >= a for a, b in rangos):
            usados.add(t.get("lugar", "hueco"))
    return usados or {"hueco"}


def _luz_cine(sc):
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.name in ("llave", "relleno", "contra", "sol"):
            o.data.energy = 0.0
    from maquinas.bateria_telefono import _etalonaje
    _etalonaje(sc)
    for nombre in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = nombre
            break
        except TypeError:
            pass
    # el estudio de las fichas deja un domo y un piso: fuera de cuadro en todos los lugares, se ocultan
    for o in bpy.data.objects:
        if o.name.startswith(("domo", "piso_estudio", "Domo", "Piso")) and o.type == "MESH":
            o.hide_render = o.hide_viewport = True


# =============================================================================================== HUECO
def _hueco_al_toma(toma, f0, f1):
    from maquinas import elevador_hueco as HM
    H = S["hueco"]
    estado = toma.get("estado", "cortado")
    gob = toma.get("gob", "entero" if estado == "intacto" else "cortado")
    E.ocultar(H["enteros"], f0, estado != "intacto")
    E.ocultar(H["cortados"], f0, estado == "intacto")
    E.ocultar([H["gob_ent"]], f0, gob != "entero")
    E.ocultar([H["gob_cort"]], f0, gob == "entero")
    partes = [H["P"][k] for k in H["P"]] + H["enteros"] + H["cortados"] + [H["gob_ent"], H["gob_cort"]]
    E.ocultar([H["P"][k] for k in H["P"]], f0, bool(toma.get("sin_cabina")))
    if toma.get("sin_cabina"):
        E.ocultar(partes, f0, True)
    E.ocultar([H["aire"]], f0, "aire" not in toma.get("acciones", []))
    E.ocultar(H["flecos"], f0, estado == "intacto" or bool(toma.get("sin_cabina")))
    for c, fr in zip(H["cortados"], H.get("flecos_raiz", [])):   # en reposo: en la punta del cable recto
        p_ = c.data.splines[0].points
        _k(fr, "location", f0, Vector((p_[0].co[0], p_[0].co[1], p_[0].co[2] + c["largo"])), "CONSTANT")
        _k(fr, "rotation_euler", f0, (0, 0, 0), "CONSTANT")
    luz_cab = bool(toma.get("luz_cabina")) and not toma.get("sin_cabina")
    E.ocultar([H["rendija"]], f0, not luz_cab)
    _k(H["luz_rendija"].data, "energy", f0, 60.0 if luz_cab else 0.0, "CONSTANT")
    E.ocultar(H["chispas"], f0, True)
    E.ocultar([H["motor"]] + H["motor_partes"], f0, "motor_cae" not in toma.get("acciones", []))
    _k(H["luz_motor"].data, "energy", f0, 0.0, "CONSTANT")
    # posición del hueco y de la cabina: reposo
    _k(H["mov"], "location", f0, Vector(H["origen"]), "CONSTANT")
    _k(H["cab"], "location", f0, Vector(H["origen"]), "CONSTANT")
    _k(H["cab"], "rotation_euler", f0, (0, 0, 0), "CONSTANT")
    _cables_rectos(H, f0)
    # naranja en los cables (las curvas no entran en los rayos X de desde_ficha)
    res = set(toma.get("resaltar", []))
    for o in H["enteros"] + H["cortados"]:
        _kprop(o, "naranja", f0, 1.0 if "cuerdas" in res else 0.0)
    for o in (H["gob_ent"], H["gob_cort"]):
        _kprop(o, "naranja", f0, 1.0 if "gobernador_cable" in res else 0.0)
    _kprop(H["aire"], "presion", f0, float(toma.get("presion", [0, 0])[0]))
    corte = _corte(toma, H)
    for lado, objs in H["lados"].items():
        E.ocultar(objs, f0, lado in corte)
    # relleno del lado de la cámara (entra por el corte) para que la cabina tenga forma
    cam = _pos_camara(toma, H)
    rel = H["relleno"]
    if cam is not None:
        o = Vector(H["origen"])
        objetivo = Vector(H["anc_pos"].get(toma.get("objetivo"), (0, 0, 1.2)))
        d = (cam - objetivo)
        d.z = 0
        d = d.normalized() if d.length > 1e-3 else Vector((0, -1, 0))
        pos = o + objetivo + d * 2.6 + Vector((0, 0, 1.4))
        _k(rel, "location", f0, pos, "CONSTANT")
        _k(rel, "rotation_euler", f0, (o + objetivo - pos).to_track_quat("-Z", "Y").to_euler(), "CONSTANT")
    if "piso" in toma or "piso_en" in toma:
        v0, v1 = toma.get("vel", [0, 0])
        T = (f1 - f0) / FPS
        recorrido = (v0 + v1) / 2 * T
        k_lo = -int(math.ceil(recorrido / HM.PISO)) - 2
        piso, dz = int(toma.get("piso", 0)), 0.0
        if "piso_en" in toma:
            # {"n": 70, "z": 4.0, "u": 0.5}: el número n pasa a la altura z (local de la cabina) en la fracción u de la toma
            pe = toma["piso_en"]
            t = pe.get("u", 0.5) * T
            d = v0 * t + 0.5 * (v1 - v0) / max(T, 1e-6) * t * t
            k = round((pe["z"] - 1.55 - d) / HM.PISO)
            dz = pe["z"] - 1.55 - d - k * HM.PISO
            piso = int(pe["n"]) - k
        HM.numeros_para_toma(H, H["col"], piso, max(k_lo, HM.K_MIN), 3, f0, f1, corte=corte, dz=dz)


def _pos_camara(toma, H, u=0.5):
    """Posición local aproximada de la cámara de la toma (misma cuenta que desde_ficha._camara)."""
    import desde_ficha as DF
    tipo = dict(DF.TIPOS[toma.get("tipo", "fija")])
    for k in ("dist", "angulo", "altura"):
        if k in toma:
            v = toma[k]
            tipo[k] = v if isinstance(v, (list, tuple)) else (v, v)
    objetivo = H["anc_pos"].get(toma.get("objetivo"))
    if objetivo is None:
        return None
    a = math.radians(tipo["angulo"][0] + (tipo["angulo"][1] - tipo["angulo"][0]) * u)
    d = tipo["dist"][0] + (tipo["dist"][1] - tipo["dist"][0]) * u
    h = tipo["altura"][0] + (tipo["altura"][1] - tipo["altura"][0]) * u
    return Vector(objetivo) + Vector((d * math.sin(a), -d * math.cos(a), h))


def _corte(toma, H):
    """Lados del hueco que se quitan: los que quedan entre la cámara y la cabina (o los que diga "corte")."""
    from maquinas import elevador_hueco as HM
    if "corte" in toma:
        return set(toma["corte"])
    corte = set()
    for u in (0.0, 0.5, 1.0):
        c = _pos_camara(toma, H, u)
        if c is None:
            continue
        if c.x > HM.ANCHO_X - 0.05:
            corte.add("der")
        if c.x < -HM.ANCHO_X + 0.05:
            corte.add("izq")
        if c.y < HM.FONDO_Y0 + 0.05:
            corte.add("frente")
        if c.y > HM.FONDO_Y1 - 0.05:
            corte.add("fondo")
    return corte


def _cables_rectos(H, f):
    for c in H["cortados"] + [H["gob_cort"]]:
        pts = c.data.splines[0].points
        p0 = pts[0].co
        for j, p in enumerate(pts):
            p.co = (p0[0], p0[1], p0[2] + c["largo"] * j / (len(pts) - 1), 1.0)
            p.keyframe_insert("co", frame=f)


def _sacudir_cables(H, f0, f1, flojo=(1.0, 1.0)):
    """Cables cortados ondeando por arriba de la cabina (cae con ellos: quedan flojos y se sacuden)."""
    rnd = random.Random(f0)
    fases = [(rnd.uniform(0, math.tau), rnd.uniform(0, math.tau), rnd.uniform(0.8, 1.4)) for _ in range(7)]
    for f in range(f0, f1 + 1, 2):
        u = (f - f0) / max(1, f1 - f0)
        amp = flojo[0] + (flojo[1] - flojo[0]) * u
        t = f / FPS
        for i, c in enumerate(H["cortados"] + [H["gob_cort"]]):
            fa, fb, w = fases[i]
            pts = c.data.splines[0].points
            p0 = pts[0].co
            n = len(pts) - 1
            for j, p in enumerate(pts):
                s = j / n
                dx = amp * 0.32 * s ** 1.6 * math.sin(t * 7.0 * w + fa + s * 5.0)
                dy = amp * 0.26 * s ** 1.6 * math.sin(t * 5.5 * w + fb + s * 4.0)
                dz = -amp * 0.25 * s * s * (0.5 + 0.5 * math.sin(t * 3.0 + fa))
                p.co = (p0[0] + dx, p0[1] + dy, p0[2] + c["largo"] * s + dz, 1.0)
                p.keyframe_insert("co", frame=f)
            if i < len(H.get("flecos_raiz", [])):
                a, b = pts[n].co, pts[n - 1].co
                d = Vector((a[0] - b[0], a[1] - b[1], a[2] - b[2]))
                fr = H["flecos_raiz"][i]
                _k(fr, "location", f, Vector((a[0], a[1], a[2])))
                _k(fr, "rotation_euler", f, d.to_track_quat("Z", "Y").to_euler())


def _acc_chispas(f0, f1):
    """Chispas de las zapatas que rozan los rieles: salen de las cuatro esquinas del bastidor y vuelan hacia arriba
    (la cabina cae: quedan atrás); cada una vive ~0.3 s y renace."""
    H = S["hueco"]
    rnd = random.Random(f0 * 11)
    fuentes = [(sx * 0.96, -0.05, z) for sx in (-1, 1) for z in (2.62, -0.12)]
    vida = 8
    for i, o in enumerate(H["chispas"]):
        src = Vector(fuentes[i % 4])
        E.ocultar([o], f0, False)
        f = f0 - rnd.randrange(vida)
        while f <= f1:
            v = Vector((rnd.uniform(-0.6, 0.6) - 0.5 * math.copysign(1, src.x), rnd.uniform(-1.2, 1.2), rnd.uniform(3.0, 7.0)))
            for k in range(0, vida + 1, 2):
                fk = f + k
                if f0 <= fk <= f1:
                    t = k / FPS
                    _k(o, "location", fk, src + v * t + Vector((0, 0, -4.9 * t * t)))
                    _k(o, "rotation_euler", fk, v.to_track_quat("Z", "Y").to_euler())
                    _k(o, "scale", fk, Vector((1, 1, 1)) * max(0.05, 1 - k / vida))
            f += vida
    E.ocultar(H["chispas"], f1 + 1, True)


def _desplazar(H, f0, f1, v0, v1):
    """El hueco sube (la cabina cae) con velocidad lineal v0 -> v1; claves cada 2 cuadros."""
    o = Vector(H["origen"])
    for f in range(f0, f1 + 1, 2):
        t = (f - f0) / FPS
        T = (f1 - f0) / FPS
        a = (v1 - v0) / max(T, 1e-6)
        z = v0 * t + 0.5 * a * t * t
        _k(H["mov"], "location", f, o + Vector((0, 0, z)))


def _temblor_cabina(H, f0, f1, fuerza=1.0):
    rnd = random.Random(f0 * 3)
    o = Vector(H["origen"])
    for f in range(f0, f1 + 1, 2):
        _k(H["cab"], "location", f, o + Vector((rnd.uniform(-1, 1) * 0.006 * fuerza, rnd.uniform(-1, 1) * 0.006 * fuerza, 0)))
        _k(H["cab"], "rotation_euler", f, (rnd.uniform(-1, 1) * 0.002 * fuerza, rnd.uniform(-1, 1) * 0.002 * fuerza, 0))


def _acc_caida(f0, f1):
    H = S["hueco"]
    v0, v1 = contexto.TOMA.get("vel", [6, 8])
    _desplazar(H, f0, f1, v0, v1)
    _sacudir_cables(H, f0, f1)
    _temblor_cabina(H, f0, f1, 1.0 + 0.1 * v1)


def _acc_arranca(f0, f1):
    """Primer segundo: los cables pasan de tensos a flojos y el hueco empieza a correr."""
    H = S["hueco"]
    v0, v1 = contexto.TOMA.get("vel", [0, 3])
    _desplazar(H, f0, f1, v0, v1)
    _sacudir_cables(H, f0, f1, flojo=(0.0, 1.0))
    _temblor_cabina(H, f0, f1, 0.7)


def _acc_bajar(f0, f1):
    H = S["hueco"]
    v0, v1 = contexto.TOMA.get("vel", [1.2, 1.2])
    _desplazar(H, f0, f1, v0, v1)


def _acc_motor_cae(f0, f1):
    H = S["hueco"]
    a, b = contexto.TOMA.get("motor_z", [30, 4])
    o = Vector(H["origen"]) + Vector((0, -0.1, 0))
    for f in range(f0, f1 + 1, 2):
        u = (f - f0) / max(1, f1 - f0)
        z = a + (b - a) * (u ** 1.4)
        _k(H["motor"], "location", f, o + Vector((0.05 * math.sin(u * 9), 0, z)))
        _k(H["motor"], "rotation_euler", f, (u * 2.2, u * 0.7, u * 1.3))
    for f, v in ((f0, 900.0), (f1, 900.0)):
        _k(H["luz_motor"].data, "energy", f, v)


def _acc_aire(f0, f1):
    H = S["hueco"]
    a, b = contexto.TOMA.get("presion", [0.2, 1.0])
    for f in range(f0, f1 + 1, 4):
        u = (f - f0) / max(1, f1 - f0)
        _kprop(H["aire"], "presion", f, a + (b - a) * u, "LINEAR")


def _construir_hueco(col):
    from maquinas import elevador_hueco as HM
    H = HM.construir(col, ORIGEN["hueco"])
    H["col"] = col
    for m in (H["M"]["cable"],):
        E.con_propiedad(m, "naranja", (1.0, 0.34, 0.02), 9.0)
    cab = H["cab"]
    an = {
        "cabina_ext": _empty(col, "cabina_ext", (0, -0.05, 1.2), cab),
        "techo": _empty(col, "techo", (0, -0.05, 2.8), cab),
        "cuerdas": _empty(col, "cuerdas", (0, -0.05, 4.0), cab),
        "frenos": _empty(col, "frenos", (0.92, -0.05, -0.32), cab),
        "bajo_cabina": _empty(col, "bajo_cabina", (0, -0.05, -1.3), cab),
        "gob_cable": _empty(col, "gob_cable", (HM.GOB_XY[0], HM.GOB_XY[1], 3.4), cab),
        "aire": _empty(col, "aire", (0, -0.05, -1.6), cab),
        "hueco_arriba": _empty(col, "hueco_arriba", (0, -0.05, 24.0)),
        "hueco_abajo": _empty(col, "hueco_abajo", (0, -0.05, -14.0)),
        "pared_num": _empty(col, "pared_num", (1.1, -0.62, 1.6)),
        "motor": H["motor"],
    }
    acc = {"caida": _acc_caida, "arranca": _acc_arranca, "bajar": _acc_bajar, "motor_cae": _acc_motor_cae,
           "aire": _acc_aire}
    P = H["P"]
    grupos = {"frenos": [P["freno_caja"], P["freno_cunas"]], "cuerdas": [P["casquillos"], P["resortes"]],
              "gobernador_cable": [P["varilla"]], "bastidor": [P["bastidor"], P["zapatas"]]}
    H["anc_pos"] = {k: tuple(v.location) if v.parent is cab or v.parent is None and k != "motor" else (0, 0, 20)
                    for k, v in an.items()}
    H["relleno"] = E.luz(col, "h_relleno", "AREA", (0, -3, 2), 70.0, (0.75, 0.85, 1.0), tam=1.2)
    # puntas deshilachadas de los cables cortados: alambres abiertos en abanico (siguen la punta en _sacudir_cables)
    flecos = []
    for i, c in enumerate(H["cortados"]):
        rnd = random.Random(40 + i)
        raiz_f = bpy.data.objects.new(f"h_fleco_{i}", None)
        col.objects.link(raiz_f)
        raiz_f.parent = cab
        for j in range(7):
            a = rnd.uniform(0, math.tau)
            ab = rnd.uniform(0.25, 0.7)
            lg = rnd.uniform(0.06, 0.16)
            pts = [(0, 0, 0), (math.cos(a) * ab * lg * 0.4, math.sin(a) * ab * lg * 0.4, lg * 0.5),
                   (math.cos(a) * ab * lg, math.sin(a) * ab * lg, lg * (0.8 + 0.2 * rnd.random()))]
            flecos.append(HM._curva(f"h_fleco_{i}_{j}", col, pts, 0.0022, H["M"]["cable"], padre=raiz_f))
        H.setdefault("flecos_raiz", []).append(raiz_f)
    H["flecos"] = flecos
    # luz cálida de la cabina que se escapa por la rendija de la puerta (frente, -Y) y por debajo de ella
    cy0 = HM.CAB["y0"]
    m_rend = E.emisivo("h_rendija", E.kelvin(2600), 60.0)
    rend = E.desde_bmesh("h_rendija", E.unir(E.bm_caja((0, cy0 - 0.043, 1.1), (0.026, 0.006, 2.04)),
                                            E.bm_caja((0, cy0 - 0.043, 0.06), (0.96, 0.006, 0.012))), col, [m_rend], padre=cab)
    rend.location = (0, 0, 0)
    H["rendija"] = rend
    lr = E.luz(col, "h_luz_rendija", "SPOT", (0, cy0 - 0.12, 1.1), 0.0, E.kelvin(2600), tam=0.02,
               mira=(0, cy0 - 2.0, 1.0), cono=120)
    mw = lr.matrix_world.copy()
    lr.parent = cab
    lr.matrix_world = mw
    H["luz_rendija"] = lr
    # chispas de las zapatas contra los rieles
    m_ch = E.emisivo("h_chispa", (1.0, 0.55, 0.15), 120.0)
    H["chispas"] = [E.desde_bmesh(f"h_chispa_{i}", E.bm_caja((0, 0, 0), (0.014, 0.014, 0.2)), col, [m_ch], padre=cab)
                    for i in range(56)]
    S["hueco"] = H
    acc["chispas"] = _acc_chispas
    return an, acc, grupos, list(H["luces"].values()) + [H["relleno"], H["luz_rendija"]]


def _fijar(idb, f, interp="CONSTANT", solo=None):
    """Pone la interpolación de las claves del cuadro f (de cualquier propiedad del dato, o solo las rutas que
    empiezan con `solo`) en `interp`."""
    from planos import _curvas
    ad = getattr(idb, "animation_data", None)
    if ad and ad.action:
        for fc in _curvas(ad.action):
            if solo and not fc.data_path.startswith(solo):
                continue
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - f) < 1e-3:
                    kp.interpolation = interp


def _ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


# =============================================================================================== FOSA
def _fosa_al_toma(toma, f0, f1):
    from maquinas import elevador_fosa as FM
    F = S["fosa"]
    o = Vector(F["origen"])
    FM.poner_pila(F, f0, toma.get("fosa", "pila"))
    for c in F["espiral"]:
        _fijar(c.data, f0)
    z = toma.get("cabina_z", [30, 30])[0]
    _k(F["cab"], "location", f0, o + Vector((0, 0, z)), "CONSTANT")
    _k(F["cab"], "rotation_euler", f0, (0, 0, 0), "CONSTANT")
    E.ocultar(F["chispas"], f0, "soplete" not in toma.get("acciones", []))
    _k(F["soplete"].data, "energy", f0, 0.0, "CONSTANT")
    res = set(toma.get("resaltar", []))
    for c in F["espiral"]:
        _kprop(c, "naranja", f0, 1.0 if "espiral" in res else 0.0)
    corte = _corte(toma, F)
    for lado, objs in F["lados"].items():
        E.ocultar(objs, f0, lado in corte)


def _acc_fosa_baja(f0, f1):
    """La cabina baja hacia la cámara (que mira hacia arriba desde el fondo)."""
    F = S["fosa"]
    o = Vector(F["origen"])
    a, b = contexto.TOMA.get("cabina_z", [26, 6])
    for f in range(f0, f1 + 1, 2):
        u = (f - f0) / max(1, f1 - f0)
        _k(F["cab"], "location", f, o + Vector((0, 0, a + (b - a) * u)))


def _acc_aterriza(f0, f1):
    """La cabina cae sobre la pila de cables: la aplasta como un resorte y rebota apenas."""
    from maquinas import elevador_fosa as FM
    F = S["fosa"]
    o = Vector(F["origen"])
    a = contexto.TOMA.get("cabina_z", [5, 0])[0]
    fi = f0 + int((f1 - f0) * contexto.TOMA.get("impacto_u", 0.3))
    for f in range(f0, fi + 1):
        u = (f - f0) / max(1, fi - f0)
        _k(F["cab"], "location", f, o + Vector((0, 0, a + (FM.Z_REPOSO_SOBRE_PILA - a) * u)))
    FM.poner_pila(F, fi, "pila")
    FM.poner_pila(F, fi + 5, "aplastada")
    for f, dz, rx in ((fi + 5, 0.0, 0.025), (fi + 9, 0.035, -0.012), (fi + 13, 0.0, 0.006), (fi + 18, 0.01, 0.0),
                      (fi + 22, 0.0, 0.0)):
        _k(F["cab"], "location", f, o + Vector((0, 0, FM.Z_APLASTADA + dz)))
        _k(F["cab"], "rotation_euler", f, (rx, rx * 0.5, 0))
    for f, v in ((fi, 70.0), (fi + 1, 260.0), (fi + 8, 70.0)):   # golpe de luz del foco que se sacude
        _k(F["luces"]["f_calida"].data, "energy", f, v)


def _acc_cuerdas_caen(f0, f1):
    from maquinas import elevador_fosa as FM
    FM.cuerdas_caen(S["fosa"], f0, f1)


def _acc_soplete(f0, f1):
    F = S["fosa"]
    rnd = random.Random(f0)
    for f in range(f0, f1 + 1, 2):
        _k(F["soplete"].data, "energy", f, rnd.uniform(60, 240))
        for c in F["chispas"]:
            E.ocultar([c], f, rnd.random() < 0.45)


def _construir_fosa(col):
    from maquinas import elevador_fosa as FM
    F = FM.construir(col, ORIGEN["fosa"])
    E.con_propiedad(F["M"]["cable"], "naranja", (1.0, 0.34, 0.02), 9.0)
    o = Vector(ORIGEN["fosa"])
    loc = {"fosa_piso": (0, 0.1, 0.35), "pila": (0, -0.05, 0.35), "fosa_arriba": (0, -0.05, 14.0),
           "amortiguador": (0, -0.05, 0.2), "soplete": (0.83, -0.35, 1.05)}
    an = {k: _empty(col, k, o + Vector(v)) for k, v in loc.items()}
    an["cabina_fosa"] = _empty(col, "cabina_fosa", (0, -0.05, 1.2), F["cab"])
    F["anc_pos"] = dict(loc, cabina_fosa=(0, -0.05, 1.2))
    acc = {"fosa_baja": _acc_fosa_baja, "aterriza": _acc_aterriza, "cuerdas_caen": _acc_cuerdas_caen,
           "soplete": _acc_soplete}
    grupos = {"espiral": [F["resorte"]]}
    S["fosa"] = F
    S.setdefault("especiales", {})["fosa"] = [F["soplete"]]
    return an, acc, grupos, list(F["luces"].values())


# =============================================================================================== CUARTO DE MÁQUINAS
def _maquinas_al_toma(toma, f0, f1):
    from maquinas import elevador_maquinas as MQ
    G = S["maquinas"]
    gob = toma.get("gob", "entero")
    E.ocultar(G["cab_ent"], f0, gob != "entero")
    E.ocultar(G["cab_cort"], f0, gob == "entero")
    MQ.girar(G, f0, f0 + 1, 0.0, 0.0, 0.0, 0.0)   # reposo (las acciones lo pisan)


def _gob(f0, f1, por_defecto, mordaza=False):
    from maquinas import elevador_maquinas as MQ
    t = contexto.TOMA
    v0, v1 = t.get("gob_vel", por_defecto[:2])
    a0, a1 = t.get("gob_abre", por_defecto[2:])
    MQ.girar(S["maquinas"], f0, f1, v0, v1, a0, a1, mordaza=mordaza)


def _acc_gob_gira(f0, f1):
    _gob(f0, f1, (1.0, 1.0, 0.25, 0.25))


def _acc_gob_dispara(f0, f1):
    _gob(f0, f1, (1.4, 3.4, 0.55, 1.15), mordaza=True)


def _acc_gob_quieto(f0, f1):
    _gob(f0, f1, (0.0, 0.0, 0.0, 0.0))


def _construir_maquinas(col):
    from maquinas import elevador_maquinas as MQ
    G = MQ.construir(col, ORIGEN["maquinas"])
    o = Vector(ORIGEN["maquinas"])
    g = MQ.GOB
    loc = {"gobernador": (g.x, g.y, 1.45), "gob_pesas": (g.x, g.y, 1.75), "gob_polea": (g.x, g.y, MQ.POLEA_Z),
           "gob_mordaza": (g.x + 0.33, g.y, MQ.POLEA_Z + 0.05), "gob_agujero": (g.x, g.y, 0.05),
           "traccion": (-1.4, 0.4, 0.8), "cuarto": (0, 0, 1.5)}
    an = {k: _empty(col, k, o + Vector(v)) for k, v in loc.items()}
    acc = {"gob_gira": _acc_gob_gira, "gob_dispara": _acc_gob_dispara, "gob_quieto": _acc_gob_quieto}
    grupos = {"pesas": list(G["bolas"]), "mordaza": [G["mordaza"]]}
    S["maquinas"] = G
    return an, acc, grupos, list(G["luces"].values())


# =============================================================================================== OTIS 1854
def _otis_al_toma(toma, f0, f1):
    from maquinas import elevador_otis as OM
    O = S["otis"]
    _k(O["plat"], "location", f0, Vector((0, 0, OM.PLAT_Z)), "CONSTANT")
    cortada = toma.get("cuerda") == "cortada"
    E.ocultar([O["cuerda"]], f0, cortada)
    E.ocultar([O["cuerda_arriba"], O["cuerda_abajo"]], f0, not cortada)
    for piv in O["unas"]:
        _k(piv, "rotation_euler", f0, (0, 0.0 if cortada else -piv["signo"] * math.radians(35), 0), "CONSTANT")


def _acc_otis_corte(f0, f1):
    """Cortan la cuerda: la plataforma cae unos centímetros y las uñas muerden los dientes."""
    from maquinas import elevador_otis as OM
    O = S["otis"]
    fc = f0 + int((f1 - f0) * contexto.TOMA.get("corte_u", 0.3))
    E.ocultar([O["cuerda"]], fc, True)
    E.ocultar([O["cuerda_arriba"], O["cuerda_abajo"]], fc, False)
    z = OM.PLAT_Z
    for f, dz in ((fc, 0.0), (fc + 4, -0.22), (fc + 6, -0.26), (fc + 9, -0.23), (fc + 12, -0.26)):
        _k(O["plat"], "location", f, Vector((0, 0, z + dz)))
    for piv in O["unas"]:
        _k(piv, "rotation_euler", fc, (0, -piv["signo"] * math.radians(35), 0))
        _k(piv, "rotation_euler", fc + 4, (0, 0.0, 0))
    _k(O["cuerda_arriba"], "rotation_euler", fc, (0, 0, 0))
    _k(O["cuerda_arriba"], "rotation_euler", fc + 10, (math.radians(-25), 0, math.radians(10)))


def _construir_otis(col):
    from maquinas import elevador_otis as OM
    O = OM.construir(col, ORIGEN["otis"])
    o = Vector(ORIGEN["otis"])
    loc = {"otis_salon": (0, -2.0, 4.5), "otis_torre": (0, 0, 6.2), "otis_publico": (0, -6.0, 1.5),
           "cameo_otis": (1.5, -2.5, 0), "otis_mira": (1.0, -1.7, 3.9)}
    an = {k: _empty(col, k, o + Vector(v)) for k, v in loc.items()}
    an["otis_plat"] = _empty(col, "otis_plat", (0, 0, 0.9), O["plat"])
    an["otis_figura"] = _empty(col, "otis_figura", (0.15, -0.2, 1.6), O["plat"])
    an["dientes"] = _empty(col, "dientes", (OM.POSTE_X - 0.15, 0, 1.22), O["plat"])
    an["otis_cuerda"] = _empty(col, "otis_cuerda", (0, -0.1, 8.0), O["raiz"])
    acc = {"otis_corte": _acc_otis_corte}
    grupos = {"dientes": [c for p in O["unas"] for c in p.children]}
    S["otis"] = O
    luces = []
    for v in O["luces"].values():
        luces += v if isinstance(v, list) else [v]
    return an, acc, grupos, luces


# =============================================================================================== PASILLO DEL PISO 80
def _piso80_al_toma(toma, f0, f1):
    from maquinas import elevador_piso80 as PM
    P = S["piso80"]
    o = Vector(P["origen"])
    _k(P["raiz"], "location", f0, o, "CONSTANT")
    abierta = toma.get("puerta_cab", "abierta") == "abierta"
    n = toma.get("dial", [80, 80])[0]
    for i, pu in enumerate(P["puertas"]):
        for h in pu["hojas"]:
            x = h["abierta_x"] if (abierta and i == 1) else h["cerrada_x"]
            _k(h, "location", f0, Vector((x, PM.YP + 0.03, 0)), "CONSTANT")
            _k(h, "rotation_euler", f0, (0, 0, 0), "CONSTANT")
        _k(pu["aguja"], "rotation_euler", f0, (0, -PM.angulo_dial(n), 0), "CONSTANT")
    for i, h in enumerate(P["humo"]):
        _k(h, "location", f0, Vector((0, 0, toma.get("humo_z", -0.6))), "CONSTANT")
    E.ocultar(P["humo"], f0, not toma.get("humo"))
    E.ocultar(P["rescate"], f0, not toma.get("rescate"))
    E.ocultar([P["gorra"]] + list(P["gorra"].children), f0, not (toma.get("gorra") or "explosion" in toma.get("acciones", [])))
    _k(P["gorra"], "location", f0, Vector(toma.get("gorra_pos", (-1.9, -0.3, 0))), "CONSTANT")
    E.ocultar(P["escombros"], f0, "explosion" not in toma.get("acciones", []) and not toma.get("escombros"))
    rnd = random.Random(5)
    for e in P["escombros"]:   # tirados en el piso (después del choque)
        _k(e, "location", f0, Vector((PM.PUERTAS_X[0] + rnd.uniform(-0.8, 1.6), rnd.uniform(-1.2, 1.0), 0.02)), "CONSTANT")
    _k(P["luz_fuego"].data, "energy", f0, 0.0, "CONSTANT")
    _k(P["luces"]["p_cab"].data, "energy", f0, 70.0, "CONSTANT")


def _hojas_mover(hojas, f0, f1, abrir):
    for h in hojas:
        a, b = (h["cerrada_x"], h["abierta_x"]) if abrir else (h["abierta_x"], h["cerrada_x"])
        from maquinas import elevador_piso80 as PM
        for f in range(f0, f1 + 1, 2):
            u = _ease((f - f0) / max(1, f1 - f0))
            _k(h, "location", f, Vector((a + (b - a) * u, PM.YP + 0.03, 0)))


def _acc_puertas_cierran(f0, f1):
    d = f1 - f0
    _hojas_mover(S["piso80"]["puertas"][1]["hojas"], f0 + int(d * 0.15), f0 + int(d * 0.75), abrir=False)


def _acc_puertas_abren(f0, f1):
    d = f1 - f0
    _hojas_mover(S["piso80"]["puertas"][1]["hojas"], f0 + int(d * 0.1), f0 + int(d * 0.6), abrir=True)


def _acc_dial_baja(f0, f1):
    from maquinas import elevador_piso80 as PM
    a, b = contexto.TOMA.get("dial", [80, 60])
    ag = S["piso80"]["puertas"][1]["aguja"]
    for f in range(f0, f1 + 1, 2):
        u = (f - f0) / max(1, f1 - f0)
        _k(ag, "rotation_euler", f, (0, -PM.angulo_dial(a + (b - a) * u * u), 0))


def _sacudir_pasillo(f0, f1, fuerza):
    P = S["piso80"]
    o = Vector(P["origen"])
    rnd = random.Random(f0 * 7)
    for f in range(f0, f1 + 1, 2):
        u = (f - f0) / max(1, f1 - f0)
        a = fuerza * (1 - u)
        _k(P["raiz"], "location", f, o + Vector((rnd.uniform(-a, a), rnd.uniform(-a, a), rnd.uniform(-a, a) * 0.5)))
    _k(P["raiz"], "location", f1 + 1, o)


def _acc_explosion(f0, f1):
    """El choque del avión visto desde el pasillo: la puerta de la izquierda revienta, fogonazo, humo, la gorra rueda."""
    from maquinas import elevador_piso80 as PM
    P = S["piso80"]
    fe = f0 + int((f1 - f0) * contexto.TOMA.get("explosion_u", 0.2))
    x0 = PM.PUERTAS_X[0]
    for i, h in enumerate(P["puertas"][0]["hojas"]):
        s = -1 if i == 0 else 1
        _k(h, "location", fe, Vector((h["cerrada_x"], PM.YP + 0.03, 0)))
        _k(h, "rotation_euler", fe, (0, 0, 0))
        _k(h, "location", fe + 8, Vector((x0 + s * 0.7, PM.YP - 1.3, 0.5)))
        _k(h, "rotation_euler", fe + 8, (math.radians(55), 0, math.radians(s * 25)))
        _k(h, "location", fe + 14, Vector((x0 + s * 0.9, PM.YP - 1.4, 0.03)))
        _k(h, "rotation_euler", fe + 14, (math.radians(88), 0, math.radians(s * 30)))
    rnd = random.Random(9)
    g = -9.8
    for e in P["escombros"]:
        p0 = Vector((x0 + rnd.uniform(-0.3, 0.3), PM.YP - 0.2, rnd.uniform(0.6, 2.0)))
        v = Vector((rnd.uniform(-2.0, 2.5), rnd.uniform(-4.5, -1.5), rnd.uniform(0.0, 3.0)))
        r = Vector((rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(-9, 9)))
        _k(e, "location", fe - 1, p0)
        for f in range(fe, f1 + 1, 2):
            t = (f - fe) / FPS
            p = p0 + v * t + Vector((0, 0, 0.5 * g * t * t))
            if p.z < 0.02:
                p.z = 0.02
                v *= 0.0
                p0 = p.copy()
            p.y = max(p.y, -PM.ANCHO / 2 + 0.05)
            _k(e, "location", f, p)
            _k(e, "rotation_euler", f, tuple(r * min(t, 0.6)))
    lf = P["luz_fuego"].data
    for f, v in ((fe - 1, 0.0), (fe, 2600.0), (fe + 4, 1800.0), (fe + 16, 500.0), (f1, 260.0)):
        _k(lf, "energy", f, v)
    for f, v in ((fe, 70.0), (fe + 1, 0.0), (fe + 3, 40.0), (fe + 5, 0.0), (fe + 9, 25.0), (f1, 20.0)):
        _k(P["luces"]["p_cab"].data, "energy", f, v, "CONSTANT")
    E.ocultar(P["humo"], fe, False)
    for i, h in enumerate(P["humo"]):
        _k(h, "location", fe, Vector((0, 0, 0.0)))
        _k(h, "location", f1, Vector((0, 0, -0.75 - 0.1 * i)))
    gr = P["gorra"]
    a, b = Vector((x0 + 0.4, PM.YP - 0.5, 0)), Vector(contexto.TOMA.get("gorra_pos", (-1.9, -0.3, 0)))
    for f in range(fe, f1 + 1, 2):
        u = _ease((f - fe) / max(1, min(f1, fe + 40) - fe))
        _k(gr, "location", f, a + (b - a) * u)
        _k(gr, "rotation_euler", f, (0, 0, u * 7.0))
    _sacudir_pasillo(fe, min(f1, fe + 14), 0.035)


def _acc_cab_cae(f0, f1):
    """Dentro de la cabina que cae: todo tiembla y la luz parpadea."""
    P = S["piso80"]
    _sacudir_pasillo(f0, f1, contexto.TOMA.get("temblor", 0.012))
    rnd = random.Random(f0 * 5)
    for f in range(f0, f1 + 1, 3):
        _k(P["luces"]["p_cab"].data, "energy", f, 70.0 * (0.25 if rnd.random() < 0.2 else rnd.uniform(0.75, 1.1)),
           "CONSTANT")


# ---------------------------------------------------------------------------------------- personaje (ascensorista)
AZUL_UNIFORME = (0.016, 0.026, 0.075, 1.0)
POSES = {   # (posición en el mundo, giro en grados); el personaje mira hacia -Y con giro 0
    "pasillo": ((1200 - 2.2, 0.3, 0.0), 20),
    "puerta": ((1200 - 2.5, 0.95, 0.0), 10),
    "ventana": ((1200 - 5.6, 0.2, 0.0), -70),
    "en_cabina": ((1200 + 0.25, 2.55, 0.0), 0),
    "palanca": ((1200 - 0.42, 2.05, 0.0), 0),   # de frente a la puerta, la palanca a su derecha
    "humo": ((1200 - 1.6, 0.6, 0.0), 35),
}


def _brazos(rig, f, grados, interp="CONSTANT"):
    for lado, signo in (("L", 1), ("R", -1)):
        b = rig.pose.bones.get("upperarm01." + lado)
        if b is None:
            continue
        b.rotation_mode = "XYZ"
        b.rotation_euler = (0, signo * math.radians(grados), 0)
        b.keyframe_insert("rotation_euler", frame=f)
    _fijar(rig, f, interp, solo="pose.bones")   # sin tocar la posición del rig (si no, el personaje sale volando)


def _teñir_ropa(obj, color, luz=(0.55, 1.0)):
    """Tela de un color liso conservando los pliegues de la textura (valor de la textura → brillo)."""
    for m in obj.data.materials:
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        enl = bsdf.inputs["Base Color"].links
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        mul.inputs["A"].default_value = color
        if enl:
            hsv = nt.nodes.new("ShaderNodeSeparateColor"); hsv.mode = "HSV"
            nt.links.new(enl[0].from_socket, hsv.inputs[0])
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = luz
            nt.links.new(hsv.outputs[2], mr.inputs["Value"])
            nt.links.new(mr.outputs[0], mul.inputs["B"])
        else:
            mul.inputs["B"].default_value = (1, 1, 1, 1)
        nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.85
        for nom in ("Specular IOR Level", "Specular"):
            if nom in bsdf.inputs:
                bsdf.inputs[nom].default_value = 0.15
                break


def _botones(rig, ropa):
    """Dos filas de botones de latón en el frente del saco (chaqueta cruzada de ascensorista), pegados al pecho."""
    from mathutils import Matrix
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ropa.evaluated_get(dg)
    me = ev.to_mesh()
    pts = [ev.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    cx = rig.matrix_world.translation.x
    col = rig.users_collection[0]
    mat = E.laton("u_boton", rug=0.22)
    hechos = []
    zs = [p.z for p in pts]
    zmin, zmax = min(zs), max(zs)
    for i, fz in enumerate((0.70, 0.645, 0.59, 0.535)):     # alturas relativas del saco (cintura → pecho)
        z = zmin + (zmax - zmin) * fz
        for dx in (-0.045, 0.045):
            cerca = [p for p in pts if abs(p.z - z) < 0.02 and abs(p.x - (cx + dx)) < 0.02]
            if not cerca:
                continue
            fr = min(cerca, key=lambda p: p.y)          # el personaje mira hacia -Y: el punto más al frente
            o = E.desde_bmesh(f"u_boton_{i}_{dx > 0}", E.bm_esfera((0, 0, 0), 0.009, esc=(1, 0.45, 1), seg=10, anillos=6),
                              col, [mat])
            o.parent = rig
            o.parent_type = "BONE"
            o.parent_bone = "spine03" if "spine03" in rig.pose.bones else "spine02"
            bpy.context.view_layer.update()
            o.matrix_world = Matrix.Translation((fr.x, fr.y - 0.003, fr.z))
            hechos.append(o)
    return hechos


def _uniforme(rig):
    """La ropa del personaje pasa a uniforme azul marino de ascensorista de 1945 y se le pone la gorra con banda de latón."""
    from mathutils import Matrix
    ropa = next((o for o in rig.children_recursive if o.name.endswith("male_casualsuit06")), None)
    saco = next((o for o in rig.children_recursive if "elegantsuit" in o.name), None)
    if saco is not None:   # Betty Lou: saco entallado y falda, azul marino, botones de latón
        _teñir_ropa(saco, AZUL_UNIFORME)
        try:
            _botones(rig, saco)
        except Exception as e:
            print("AVISO botones:", e)
    for o in rig.children_recursive:
        if o.type == "MESH" and "bob" in o.name:   # pelo castaño oscuro de la época (el de fábrica es gris)
            _teñir_ropa(o, (0.075, 0.04, 0.022, 1), luz=(0.45, 1.0))
            o.visible_shadow = False   # su sombra (con alfa) le ensuciaba la cara bajo la luz del techo
        if "shoes" in o.name:
            _teñir_ropa(o, (0.02, 0.015, 0.012, 1), luz=(0.4, 1.0))
    if ropa is not None:
        for m in ropa.data.materials:
            for n in m.node_tree.nodes:
                if n.type == "MIX" and n.data_type == "RGBA" and n.blend_type == "MULTIPLY":
                    s = next((x for x in n.inputs if x.identifier == "A_Color"), None)
                    if s is not None:
                        s.default_value = AZUL_UNIFORME
                if n.type == "MAP_RANGE" and abs(n.inputs["From Min"].default_value - 0.585) < 1e-4:
                    n.inputs["From Min"].default_value = -2.0   # toda la ropa (playera y pantalón) toma el azul
                    n.inputs["From Max"].default_value = -1.9
    humano = next(o for o in rig.children if o.type == "MESH" and o.data.shape_keys)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    pelo = [o for o in rig.children_recursive if o.type == "MESH" and any(k in o.name for k in ("bob", "short0", "long", "braid", "ponytail"))]
    for obj in [humano] + pelo:   # la gorra se apoya sobre el pelo si lo hay
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        pts += [ev.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
    ztop = max(p.z for p in pts) + (0.012 if pelo else 0.0)
    arriba = [p for p in pts if p.z > ztop - 0.07]
    cx = sum(p.x for p in arriba) / len(arriba)
    cy = sum(p.y for p in arriba) / len(arriba)
    r = max(0.072, min(0.095, max(math.hypot(p.x - cx, p.y - cy) for p in arriba) * 1.05))
    col = rig.users_collection[0]
    paño = E.mat("u_pano", AZUL_UNIFORME[:3], rug=0.8, sheen=0.3)
    bms = [E.bm_cilindro((0, 0, 0.035), r * 1.02, 0.07, lados=28, radio2=r * 1.16),
           E.bm_cilindro((0, 0, 0.074), r * 1.16, 0.012, lados=28)]
    gorra = E.desde_bmesh("u_gorra", E.unir(*bms), col, [paño])
    banda = E.desde_bmesh("u_gorra_banda", E.bm_cilindro((0, 0, 0.016), r * 1.035, 0.022, lados=28), col,
                          [E.laton("u_laton", rug=0.25)])
    import bmesh as _bm
    vis = _bm.new()
    pts_v = []
    for i in range(13):
        a = math.radians(-160 + i * (140 / 12))
        pts_v.append((math.cos(a), math.sin(a)))
    vv = [vis.verts.new((r * 1.0 * x, r * 1.0 * y, 0.0)) for x, y in pts_v] + \
         [vis.verts.new((r * 1.42 * x, r * 1.42 * y - 0.0, -0.012)) for x, y in pts_v]
    for i in range(12):
        vis.faces.new((vv[i], vv[i + 1], vv[13 + i + 1], vv[13 + i]))
    _bm.ops.solidify(vis, geom=vis.faces[:], thickness=0.004)
    visera = E.desde_bmesh("u_gorra_visera", vis, col, [E.mat("u_visera", (0.005, 0.005, 0.006), rug=0.25, coat=0.6)])
    for o in (banda, visera, gorra):
        o.visible_shadow = False   # sin sombra sobre la cara (la luz de la cabina viene de arriba)
    for o in (banda, visera):
        o.parent = gorra
    gorra.parent = rig
    gorra.parent_type = "BONE"
    gorra.parent_bone = "head"
    bpy.context.view_layer.update()
    gorra.matrix_world = Matrix.Translation((cx, cy, ztop - 0.074)) @ Matrix.Rotation(math.radians(-6), 4, "X")
    return gorra


def _con_personaje(rig):
    S["rig"] = rig
    try:
        S["gorra"] = _uniforme(rig)
    except Exception as e:   # la vista previa sigue aunque la gorra falle; se ve en la hoja
        print("AVISO uniforme:", e)
    return {"cuerpo": _empty(rig.users_collection[0], "cuerpo", (0, 0, 1.05), rig)}


def _poner_personaje(toma, f0):
    rig = S["rig"]
    pose = toma.get("pose")
    lejos = toma.get("lugar") != "piso80" or pose is None
    pos = Vector((1200.0, 30.0, -20.0)) if lejos else Vector(POSES[pose][0])
    giro = 0 if lejos else POSES[pose][1]
    S["rig_pos"] = (pos, giro)
    _k(rig, "location", f0, pos, "CONSTANT")
    _k(rig, "rotation_euler", f0, (0, 0, math.radians(giro)), "CONSTANT")
    _brazos(rig, f0, 70)


def _acc_saltar(f0, f1):
    rig = S.get("rig")
    if rig is None:
        return
    pos, _ = S["rig_pos"]
    d = f1 - f0
    a, b = f0 + int(d * 0.3), f0 + int(d * 0.62)
    _k(rig, "location", a, pos)
    for f in range(a, b + 1, 2):
        u = (f - a) / max(1, b - a)
        _k(rig, "location", f, pos + Vector((0, 0, 0.32 * 4 * u * (1 - u))))
    _k(rig, "location", b + 2, pos)
    _brazos(rig, a, 70, "LINEAR")
    _brazos(rig, a + 6, 35, "LINEAR")
    _brazos(rig, b + 2, 60, "LINEAR")


def _acc_flotar(f0, f1):
    rig = S.get("rig")
    if rig is None:
        return
    pos, _ = S["rig_pos"]
    for f in range(f0, f1 + 1, 2):
        u = (f - f0) / max(1, f1 - f0)
        _k(rig, "location", f, pos + Vector((0.02 * math.sin(u * 5), 0, 0.16 * _ease(u * 1.5))))
    _brazos(rig, f0, 65, "LINEAR")
    _brazos(rig, f0 + int((f1 - f0) * 0.6), 20, "LINEAR")


def _acc_agarrar(f0, f1):
    rig = S.get("rig")
    if rig is None:
        return
    _brazos(rig, f0, 70, "LINEAR")
    _brazos(rig, f0 + 8, 12, "CONSTANT")


def _construir_piso80(col):
    from maquinas import elevador_piso80 as PM
    P = PM.construir(col, ORIGEN["piso80"])
    o = Vector(ORIGEN["piso80"])
    yp = PM.YP
    cab_y = (PM.CAB_Y0 + PM.CAB_Y1) / 2
    loc = {"pasillo": (0, 0, 1.5), "puerta_izq": (PM.PUERTAS_X[0], yp - 0.3, 1.3), "puerta_cab": (0, yp - 0.2, 1.3),
           "dial": (0, yp - 0.1, 2.66), "dial_izq": (PM.PUERTAS_X[0], yp - 0.1, 2.66), "ventana": (-6.6, 0, 1.7),
           "cabina_dentro": (0.1, cab_y, 1.3), "palanca": (-0.8, PM.CAB_Y0 + 0.28, 1.12), "rescate": (-1.0, -0.2, 1.0),
           "gorra_piso": (-1.9, -0.3, 0.1), "techo_cab": (0, cab_y, 2.3)}
    an = {k: _empty(col, k, o + Vector(v)) for k, v in loc.items()}
    acc = {"puertas_cierran": _acc_puertas_cierran, "puertas_abren": _acc_puertas_abren, "dial_baja": _acc_dial_baja,
           "explosion": _acc_explosion, "cab_cae": _acc_cab_cae, "saltar": _acc_saltar, "flotar": _acc_flotar,
           "agarrar": _acc_agarrar}
    S["piso80"] = P
    S.setdefault("especiales", {})["piso80"] = [P["luz_fuego"]]
    luces = []
    for v in P["luces"].values():
        luces += v if isinstance(v, list) else [v]
    # relleno suave de frente a la cara de Betty Lou dentro de la cabina (la luz del techo + la gorra la dejaban en sombra)
    pc, _ = POSES["en_cabina"]
    luces.append(E.luz(col, "p_luz_cara", "AREA", (pc[0], pc[1] - 1.0, 1.8), 160.0, E.kelvin(3200), tam=0.6,
                       mira=(pc[0], pc[1], 1.55)))
    return an, acc, {}, luces


# =============================================================================================== EDIFICIO
def _edificio_al_toma(toma, f0, f1):
    B = S["edificio"]
    acc = toma.get("acciones", [])
    vis = "avion_vuela" in acc or "avion_choca" in acc
    E.ocultar([o for o in B["avion"].children_recursive if o.type == "MESH"], f0, not vis)
    _k(B["avion"], "location", f0, Vector((0, -80, 29)), "CONSTANT")
    fuego = bool(toma.get("fuego")) or "avion_choca" in acc
    E.ocultar([B["fuego"]], f0, not fuego)
    s = 0.9 if toma.get("fuego") else 0.001
    _k(B["fuego"], "scale", f0, Vector((s, s * 0.7, s)), "CONSTANT")
    _k(B["luz_fuego"].data, "energy", f0, 600.0 if toma.get("fuego") else 0.0, "CONSTANT")


def _avion_tramo(B, f0, f1, a, b):
    a, b = Vector(a), Vector(b)
    d = b - a
    phi = math.atan2(d.x, -d.y)
    for f in range(f0, f1 + 1, 2):
        u = (f - f0) / max(1, f1 - f0)
        _k(B["avion"], "location", f, a + d * u)
        _k(B["avion"], "rotation_euler", f, (math.radians(-3), math.radians(-12) * (1 - u), phi))


def _acc_avion_vuela(f0, f1):
    B = S["edificio"]
    a, b = contexto.TOMA.get("avion", [(-14, -38, 32), (-3, -14, 30.2)])
    _avion_tramo(B, f0, f1, a, b)


def _acc_avion_choca(f0, f1):
    B = S["edificio"]
    zi = B["z_impacto"]
    fi = f0 + int((f1 - f0) * contexto.TOMA.get("impacto_u", 0.35))
    meta = (0.4, -1.6, zi)
    a = contexto.TOMA.get("avion", [(-4, -16, zi + 0.6)])[0]
    _avion_tramo(B, f0, fi, a, meta)
    E.ocultar([o for o in B["avion"].children_recursive if o.type == "MESH"], fi + 1, True)
    fu = B["fuego"]
    for f, s in ((fi, 0.02), (fi + 5, 1.1), (fi + 14, 1.6), (f1, 1.8)):
        _k(fu, "scale", f, Vector((s, s * 0.7, s)))
    lf = B["luz_fuego"].data
    for f, v in ((fi, 0.0), (fi + 1, 9000.0), (fi + 8, 4000.0), (f1, 1500.0)):
        _k(lf, "energy", f, v)


def _construir_edificio(col):
    from maquinas import elevador_edificio as ED
    B = ED.construir(col, ORIGEN["edificio"])
    o = Vector(ORIGEN["edificio"])
    zi = B["z_impacto"]
    loc = {"torre": (0, 0, 16.0), "torre_alto": (0, 0, 30.0), "calle": (0, -3.4, 1.2), "impacto": (0.4, -1.5, zi),
           "mastil": (0, 0, 40.0), "ciudad": (0, -20, 8)}
    an = {k: _empty(col, k, o + Vector(v)) for k, v in loc.items()}
    an["avion"] = B["avion"]
    acc = {"avion_vuela": _acc_avion_vuela, "avion_choca": _acc_avion_choca}
    S["edificio"] = B
    S.setdefault("especiales", {})["edificio"] = [B["luz_fuego"]]
    return an, acc, {}, list(B["luces"].values())


# =============================================================================================== entrada
CONSTRUCTORES = {"hueco": _construir_hueco, "fosa": _construir_fosa, "piso80": _construir_piso80,
                 "maquinas": _construir_maquinas, "otis": _construir_otis, "edificio": _construir_edificio}
AL_TOMA = {"hueco": _hueco_al_toma, "fosa": _fosa_al_toma, "piso80": _piso80_al_toma, "maquinas": _maquinas_al_toma,
           "otis": _otis_al_toma, "edificio": _edificio_al_toma}
# nombres de anclas, acciones y grupos de cada lugar (para registrar los de lugares que este trabajo no arma)
NOMBRES = {
    "hueco": (["cabina_ext", "techo", "cuerdas", "frenos", "bajo_cabina", "gob_cable", "aire", "hueco_arriba",
               "hueco_abajo", "pared_num", "motor"], ["caida", "arranca", "bajar", "motor_cae", "aire", "chispas"],
              ["frenos", "cuerdas", "gobernador_cable", "bastidor"]),
    "fosa": (["fosa_piso", "pila", "fosa_arriba", "amortiguador", "soplete", "cabina_fosa"],
             ["fosa_baja", "aterriza", "cuerdas_caen", "soplete"], ["espiral"]),
    "maquinas": (["gobernador", "gob_pesas", "gob_polea", "gob_mordaza", "gob_agujero", "traccion", "cuarto"],
                 ["gob_gira", "gob_dispara", "gob_quieto"], ["pesas", "mordaza"]),
    "otis": (["otis_mira", "otis_salon", "otis_torre", "otis_publico", "cameo_otis", "otis_plat", "otis_figura", "dientes",
              "otis_cuerda"], ["otis_corte"], ["dientes"]),
    "piso80": (["pasillo", "puerta_izq", "puerta_cab", "dial", "dial_izq", "ventana", "cabina_dentro", "palanca",
                "rescate", "gorra_piso", "techo_cab"],
               ["puertas_cierran", "puertas_abren", "dial_baja", "explosion", "cab_cae", "saltar", "flotar", "agarrar"],
               []),
    "edificio": (["torre", "torre_alto", "calle", "impacto", "mastil", "ciudad", "avion"],
                 ["avion_vuela", "avion_choca"], []),
}


def _nada(f0, f1):
    pass


def construir(assets, col):
    sc = bpy.context.scene
    _luz_cine(sc)
    usados = _lugares_usados()
    anclas, acciones, grupos = {}, {}, {}
    luces_por_lugar = {}
    for lugar, fn in CONSTRUCTORES.items():
        if lugar not in usados:
            an_n, acc_n, gr_n = NOMBRES[lugar]
            for n in an_n:
                anclas.setdefault(n, tuple(Vector(ORIGEN[lugar]) + Vector((0, 0, 1.0))))
            for n in acc_n:
                acciones.setdefault(n, _nada)
            for g in gr_n:
                grupos.setdefault(g, [])
            continue
        an, acc, gr, luces = fn(col)
        anclas.update(an)
        acciones.update(acc)
        for g, objs in gr.items():
            grupos.setdefault(g, []).extend(objs)
        luces_por_lugar[lugar] = luces
    S["luces"] = luces_por_lugar
    for m in bpy.data.materials:   # el personaje (MPFB) purga lo huérfano: los materiales de los números aún no tienen dueño
        m.use_fake_user = True
    resaltar = [o for objs in grupos.values() for o in objs]
    return {"anclas": anclas, "acciones": acciones, "resaltar": resaltar, "grupos": grupos,
            "al_toma": _al_toma, "con_personaje": _con_personaje}


def _al_toma(toma, f0):
    lugar = toma.get("lugar", "hueco")
    f1 = f0 + int(round(toma["dur"] * FPS)) - 1
    for lg, luces in S["luces"].items():
        for l in luces:
            x = float(toma.get("luces_x", 1.0)) if lg == lugar else 0.0   # "luces_x": más luz en una toma (p. ej. rayos X)
            _k(l.data, "energy", f0, l["energia_base"] * x, "CONSTANT")
    for lg, luces in S.get("especiales", {}).items():
        if lg != lugar:
            for l in luces:
                _k(l.data, "energy", f0, 0.0, "CONSTANT")
    w = bpy.context.scene.world
    fondo = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    fondo.inputs["Color"].default_value = (*MUNDO.get(lugar, (0.01, 0.01, 0.02)), 1)
    fondo.inputs["Color"].keyframe_insert("default_value", frame=f0)
    fondo.inputs["Strength"].default_value = 1.0
    fondo.inputs["Strength"].keyframe_insert("default_value", frame=f0)
    from planos import _curvas
    if w.node_tree.animation_data and w.node_tree.animation_data.action:
        for fc in _curvas(w.node_tree.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
    if lugar in AL_TOMA and lugar in S:
        AL_TOMA[lugar](toma, f0, f1)
    if S.get("rig") is not None:
        _poner_personaje(toma, f0)
