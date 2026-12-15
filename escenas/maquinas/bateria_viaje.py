"""Lugares y acciones "micro" del video 03 para usar desde la ficha (desde_ficha "maquinas_extra").

Cada lugar se construye solo cuando una toma usa su acción (armado perezoso), lejos del cuarto
(origen propio, cada uno a 100 m del anterior), con su luz y sus tiras de reflejo. La animación dura
los cuadros de esa toma. Ver videos/03_bateria_telefono/lugares_micro.md.
"""
import bpy
from mathutils import Vector

from . import bateria_micro as bm

ORG = {"laminas": (100, 0, 500), "grafito": (200, 0, 500), "membrana": (300, 0, 500), "pila": (400, 0, 500), "corte": (500, 0, 500),
       "membrana_b": (2400, 0, 500)}   # membrana_b: segunda copia de t28 (t35), lejos de las demás
# piezas nuevas (bateria_piezas.py): nombre del lugar -> (función, argumento); cada una a 100 m de la anterior
NUEVAS = ["perfora", "poros_calientes", "poros_cierran", "poros_juntan", "arco", "pila_engorda", "ola", "cadena", "pila_blanca",
          "tocarse", "meter_separador", "liquido", "liquido_separador", "sei_entra", "sei_grieta", "catodo", "oxigeno", "funde"]
for _i, _n in enumerate(NUEVAS):
    ORG[_n] = (600 + 100 * _i, 0, 500)
ANCLAS = {   # nombre -> (lugar, posición local del objetivo)
    "micro_laminas": ("laminas", (0, 0, 0.2)),
    "micro_grafito": ("grafito", (0, 0.8, 0.6)),
    "micro_membrana": ("membrana", (-1, 0, 0.6)),
    "micro_membrana_b": ("membrana_b", (-1, 0, 0.6)),
    "micro_pista": ("membrana", (-8.5, 0, -0.5)),
    "micro_chip": ("membrana", (-10.8, 0, -0.3)),
    "micro_pila": ("pila", (2, 0, 0.3)),
    "micro_corte": ("corte", (0, -3, 0)),
}
for _n in NUEVAS:
    ANCLAS["micro_" + _n] = (_n, (0, 0, 0))
for _n in ("perfora", "poros_calientes", "poros_cierran", "poros_juntan", "meter_separador", "funde"):
    ANCLAS["micro_" + _n] = (_n, (-1.0, 0.0, 0.55))
ANCLAS["micro_perfora"] = ("perfora", (-1.0, 0.3, 0.3))
ANCLAS["micro_catodo"] = ("catodo", (0.9, -2.4, 0.55))
ANCLAS["micro_oxigeno"] = ("oxigeno", (0.9, -2.4, 0.55))
ANCLAS["micro_arco"] = ("arco", (0.45, -3.0, -0.005))
ANCLAS["micro_tocarse"] = ("tocarse", (0.45, -3.0, 0.0))
# intensidad de las tiras de reflejo por lugar (las piezas con superficies mate y mucho calor piden menos)
ESC = {"liquido": 0.5, "liquido_separador": 0.5,
       "sei_entra": 0.25, "sei_grieta": 0.25}
_RAIZ = {}
_HECHO = set()


def _construir_lugar(lugar, f0, f1, fn):
    if lugar in _HECHO:
        return
    _HECHO.add(lugar)
    import time as _t
    _t0 = _t.perf_counter()
    import prueba_viaje as pv

    sc = bpy.context.scene
    col = bpy.data.collections.new("micro_" + lugar)
    sc.collection.children.link(col)
    antes_o, antes_a = set(bpy.data.objects), set(bpy.data.actions)
    N = max(2, f1 - f0 + 1)
    bm.MODO_FICHA[0] = True
    try:
        fn(sc, col, N)
        bm.tiras_locales(col, ESC.get(lugar, 1.0))
    finally:
        bm.MODO_FICHA[0] = False
    raiz = _RAIZ[lugar]
    for o in set(bpy.data.objects) - antes_o:
        if o.parent is None:
            o.parent = raiz
            o.matrix_parent_inverse.identity()
        for c in list(o.users_collection):   # todo a la colección del lugar
            if c is not col and not c.name.startswith("poros_c"):   # las colecciones de operandos Boolean se respetan
                c.objects.unlink(o)
        if o.name not in col.objects:
            col.objects.link(o)
    print(f"[zona] micro:{lugar} {_t.perf_counter() - _t0:.1f} s", flush=True)
    d = f0 - 1
    for ac in set(bpy.data.actions) - antes_a:   # la animación se armó en 1..N: corrida al cuadro de la toma
        for fc in ac.fcurves if hasattr(ac, "fcurves") else _curvas(ac):
            for kp in fc.keyframe_points:
                kp.co.x += d
                kp.handle_left.x += d
                kp.handle_right.x += d


def _curvas(ac):
    from maquinas import bateria_telefono as bt
    return bt._curvas(ac)


def construir(assets, col):
    import prueba_viaje as pv

    for lugar, org in ORG.items():
        r = bpy.data.objects.new("micro_" + lugar, None)
        col.objects.link(r)
        r.location = org
        _RAIZ[lugar] = r
    _HECHO.clear()
    anclas = {}
    for nombre, (lugar, loc) in ANCLAS.items():
        a = bpy.data.objects.new("ancla_" + nombre, None)
        col.objects.link(a)
        a.parent = _RAIZ[lugar]
        a.location = loc
        anclas[nombre] = a
    from . import bateria_piezas as bp

    fn = {"laminas": pv.t26, "grafito": pv.t27, "membrana": pv.t28, "membrana_b": pv.t28, "pila": pv.t30, "corte": pv.t31}
    L = lambda f, a: (lambda sc, col, N: f(sc, col, N, a))  # noqa: E731
    fn.update({
        "perfora": L(bp._mem_ctx, "perfora"), "poros_calientes": L(bp._mem_ctx, "calienta"),
        "poros_cierran": L(bp._mem_ctx, "cierra"), "poros_juntan": L(bp._mem_ctx, "junta"),
        "arco": L(bp._corte_ctx, "arco"), "pila_engorda": L(bp._pila_zona, "engorda"), "ola": L(bp._pila_zona, "ola"),
        "cadena": L(bp._pila_zona, "cadena"), "pila_blanca": L(bp._pila_zona, "blanca"),
        "tocarse": L(bp._corte_ctx, "tocarse"), "meter_separador": L(bp._mem_ctx, "separador"),
        "funde": L(bp._mem_ctx, "funde"),   # t59: la pared azul se derrite de verdad
        "liquido": L(bp._laminas_zona, "liquido"), "liquido_separador": L(bp._laminas_zona, "liquido_sep"),
        "sei_entra": L(bp._sei, "entra"), "sei_grieta": L(bp._sei, "grieta"),
        "catodo": L(bp._cat_ctx, "red"), "oxigeno": L(bp._cat_ctx, "oxigeno"),
    })
    acciones = {"micro_" + k: (lambda f0, f1, k=k: _construir_lugar(k, f0, f1, fn[k])) for k in ORG}

    def calor(toma, f0, f1):
        """calor_nivel [inicio, fin] de la toma sobre la zona micro que mira (brillo naranja en sus materiales)."""
        lugar = ANCLAS[toma["objetivo"]][0]
        if lugar == "poros_calientes":   # esa zona lo hace en su propia acción (azul a naranja sin lavanda)
            return
        if lugar not in _HECHO:
            raise KeyError(f"toma {toma['id']}: calor_nivel sobre la zona '{lugar}', que ninguna toma construye (falta su acción)")
        a, b = toma["calor_nivel"]
        k = float(toma.get("calor_k", 1.0))   # fuerza del brillo naranja sin cambiar el nivel nominal (lectura de la estructura)
        bp.calentar_zona(_RAIZ[lugar], lugar, f0, f1, float(a) * k, float(b) * k)

    zonas = {"ancla": {n: "micro:" + lg for n, (lg, _) in ANCLAS.items()},
             "accion": {"micro_" + k: "micro:" + k for k in ORG}}
    return {"anclas": anclas, "acciones": acciones, "resaltar": [], "calor": calor, "zonas": zonas}
