"""Reparte los cuadros 3D de una ficha en contenedores AGRUPADOS POR LUGAR, para que cada contenedor arme solo las
zonas (micro:/macro:) que sus tomas miran, en vez de armar la escena entera 10 veces (294 s cada una en el video 3).

Salida: la cadena `cuadros` del workflow modal_prueba.yml (grupos separados por "/", rangos por espacio) y la
estimacion de costo.  Sin bpy: importa los mapas de anclas/acciones con bpy falso.

Uso:  python render/scripts/trabajos_por_lugar.py video03_bateria_viaje [--spc 1.0] [--max 10] [--json]
Modelo: costo = sum(contenedores)(ARRANQUE + armado de sus zonas + cuadros * spc) * USD_POR_SEGUNDO
ESTADO: probado solo el reparto; el modo "/" de modal/prueba_t4.py NO se ha corrido en Modal."""
import argparse, json, sys
from pathlib import Path
from unittest.mock import MagicMock

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "escenas"))
from tomas import cuadros_de_tomas  # noqa: E402

USD_POR_SEGUNDO = 0.000275 + 4 * 0.0000131 + 16 * 0.00000222
ARRANQUE = 60     # s por contenedor: arrancar Blender/contenedor + cuarto + personaje + "otros" (PC: 0.6 + 3.3 + 20 s) + cierre
# segundos de armado medidos en la PC (print "[zona]" de bateria_viaje.construir); lo no medido usa POR_DEFECTO
ARMADO = {"micro:pila": 129.0, "micro:laminas": 26.0, "micro:membrana": 15.0, "micro:membrana_b": 15.0,
          "micro:meter_separador": 15.0, "micro:perfora": 15.0, "micro:catodo": 15.0, "micro:oxigeno": 15.0,
          "micro:grafito": 1.0, "micro:corte": 1.0, "micro:arco": 1.0, "micro:sei_entra": 0.1, "micro:sei_grieta": 0.3,
          "micro:funde": 15.0, "micro:liquido": 0.1, "micro:liquido_separador": 0.1}
POR_DEFECTO = {"micro": 15.0, "macro": 1.5}   # macro: 15.5 s en total para ~10 zonas


def mapas():
    for m in ("bpy", "mathutils", "bmesh", "bpy_extras", "bpy_extras.object_utils"):
        sys.modules.setdefault(m, MagicMock())
    sys.path.insert(0, str(R / "escenas" / "maquinas"))
    import maquinas.bateria_viaje as v, maquinas.bateria_macro as m  # noqa: E401
    ancla = {n: "micro:" + lg for n, (lg, _) in v.ANCLAS.items()}
    ancla.update({n: "macro:" + lg for n, (lg, _) in m.ANCLAS.items()})
    accion = {"micro_" + k: "micro:" + k for k in v.ORG}
    accion.update({k: "macro:" + lg for k, (lg, _) in m.ACCIONES.items()})
    return ancla, accion


def zonas_de(toma, ancla, accion):
    z = set()
    if toma.get("objetivo") in ancla:
        z.add(ancla[toma["objetivo"]])
    for ac in toma.get("acciones") or []:
        nombre = ac if isinstance(ac, str) else (ac.get("accion") or ac.get("nombre") or "")
        if nombre in accion:
            z.add(accion[nombre])
    return z


def coste_zona(z):
    return ARMADO.get(z, POR_DEFECTO[z.split(":")[0]])


def repartir(ficha, fps, spc, maximo):
    ancla, accion = mapas()
    unidades = []   # (cuadros, f0, f1, zonas)
    for toma, f0, f1 in cuadros_de_tomas(ficha, fps):
        if "video" in toma:
            continue
        unidades.append((f1 - f0 + 1, f0, f1, zonas_de(toma, ancla, accion)))
    # una zona que arma la accion de OTRA toma tambien cuenta: desde_ficha la arma si alguien la mira (ver RANGOS)
    cont = [dict(zonas=set(), uni=[], cuadros=0) for _ in range(maximo)]

    def segundos(c):
        return ARRANQUE + sum(coste_zona(z) for z in c["zonas"]) + c["cuadros"] * spc
    # las tomas con zonas caras primero, para que se junten en pocos contenedores
    for n, f0, f1, z in sorted(unidades, key=lambda u: (-sum(coste_zona(x) for x in u[3]), -u[0])):
        def con(c):
            extra = sum(coste_zona(x) for x in z - c["zonas"])
            return segundos(c) + extra + n * spc
        # el costo marginal manda; el maximo pesa porque el tiempo de pared lo fija el mas lento
        mejor = min(cont, key=lambda c: (con(c) - segundos(c)) + 0.15 * con(c))
        mejor["zonas"] |= z
        mejor["uni"].append((f0, f1))
        mejor["cuadros"] += n
    grupos = []
    for c in cont:
        if not c["uni"]:
            continue
        rangos = []
        for a, b in sorted(c["uni"]):
            if rangos and rangos[-1][1] + 1 == a:
                rangos[-1][1] = b
            else:
                rangos.append([a, b])
        grupos.append(dict(rangos=rangos, zonas=sorted(c["zonas"]), cuadros=c["cuadros"], segundos=segundos(c)))
    return grupos


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("ficha")
    p.add_argument("--spc", type=float, default=1.0, help="segundos por cuadro (A10, 1080p)")
    p.add_argument("--max", type=int, default=10)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    ruta = R / "escenas" / "fichas" / f"{a.ficha}.json"
    ficha = json.loads(ruta.read_text(encoding="utf-8"))
    grupos = repartir(ficha, ficha.get("fps", 24), a.spc, a.max)
    texto = " / ".join(" ".join(f"{x}-{y}" for x, y in g["rangos"]) for g in grupos)
    total = sum(g["segundos"] for g in grupos)
    cuadros = sum(g["cuadros"] for g in grupos)
    viejo = (cuadros * a.spc + 10 * 354) * USD_POR_SEGUNDO   # 294 s armando todo + 60 s de arranque, en cada uno de 10
    if a.json:
        print(json.dumps(dict(cuadros=texto, grupos=grupos, usd=total * USD_POR_SEGUNDO), indent=1))
    else:
        for i, g in enumerate(grupos):
            print(f"{i}: {g['cuadros']} cuadros, {g['segundos']:.0f} s, zonas {g['zonas']}")
        print(f"cuadros {cuadros}; tiempo de pared {max(g['segundos'] for g in grupos):.0f} s; "
              f"estimado ${total * USD_POR_SEGUNDO:.2f} (armando todo en cada contenedor: ${viejo:.2f})")
        print("cuadros=" + texto)
