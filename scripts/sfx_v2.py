"""Efectos de sonido del video 01 v2: lista con tiempos, pista mezclada y cronograma para revisar.

Sonidos: Kenney (CC0, audio/sfx_kenney) y dos "whoosh" sintetizados aquí (entrada/salida de los insertos 2D).
Los tiempos salen de las líneas de la voz y, dentro de los insertos, de las mismas palabras que usan sus
animaciones, así un cambio de pausas no los desfasa.

Uso: python sfx_v2.py CARPETA_VIDEO SALIDA.wav DURACION
     escribe también CARPETA_VIDEO/cronograma_efectos.md
"""
import importlib
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import edl_v2  # noqa: E402
from inserto_base import palabras  # noqa: E402

base, salida, total = Path(sys.argv[1]), sys.argv[2], float(sys.argv[3])
K = base / "audio" / "sfx_kenney"
tmp = Path(tempfile.mkdtemp())
import json  # noqa: E402

LINEAS = json.loads((base / "audio_v2" / "tiempos_en.json").read_text(encoding="utf-8"))["lineas"]


def L(pre):
    return next(x for x in LINEAS if x["texto"].startswith(pre))


def P(pre, palabra, n=0):
    """Segundo en que se dice `palabra` dentro de la línea que empieza con `pre`."""
    vistas = 0
    for w, t in palabras(str(base), L(pre)):
        if "".join(ch for ch in w if ch.isalnum()).lower() == palabra.lower():
            if vistas == n:
                return t
            vistas += 1
    raise KeyError(palabra)


def k(nombre):
    return next(K.rglob(f"{nombre}.ogg"))


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, a)], check=True)


# whoosh sintetizados: ruido rosa filtrado con envolvente; el de salida es el mismo al revés
ff("-f", "lavfi", "-i", "anoisesrc=d=1.1:c=pink:a=0.6:r=48000",
   "-af", "highpass=f=250,lowpass=f=2600,afade=t=in:d=0.75:curve=exp,afade=t=out:st=0.75:d=0.35,aformat=channel_layouts=stereo",
   tmp / "whoosh_in.wav")
ff("-i", tmp / "whoosh_in.wav", "-af", "areverse", tmp / "whoosh_out.wav")
WIN, WOUT = tmp / "whoosh_in.wav", tmp / "whoosh_out.wav"

ev = []   # (segundo, archivo, volumen, qué es)


def e(t, arch, vol, que):
    ev.append((t, arch, vol, que))


# ---------------------------------------------------------------- transiciones de los insertos
salidas = {"fuerza": 1.2, "sobrevivio": 1.1}
for d in edl_v2.tramos(base):
    if d["fuente"] != "2d" or d["nombre"] == "serio":
        continue
    e(d["t0"] + 0.1, WIN, 0.32, f"entra el inserto 2D «{d['nombre']}»")
    e(d["t1"] - salidas.get(d["nombre"], 1.5) - 0.05, WOUT, 0.28, f"sale el inserto «{d['nombre']}» al 3D")


# ---------------------------------------------------------------- dentro de los insertos (mismas palabras)
def ins(nombre):
    mod = importlib.import_module(f"inserto_{nombre}")
    clase = next(v for v in vars(mod).values() if isinstance(v, type) and getattr(v, "nombre", "") == nombre)
    return clase(base)


i = ins("ciclo")
e(i.T0 + i.w_four, k("impactMetal_light_002"), 0.45, "el anillo se parte en 4 movimientos")
i = ins("reglas")
e(i.T0 + i.w_go + 0.55, k("impactMetal_medium_001"), 0.45, "el panel frena antes del filo")
i = ins("fuerza")
for j in range(3):
    e(i.T0 + i.w_cubic + 1.25 + j * 0.35, k(f"impactSoft_medium_00{j}"), 0.4, "bolsas que caen en el cubo")
e(i.T0 + i.w_two + 0.05, k("impactPlate_heavy_001"), 0.55, "el cubo cae en la báscula")
i = ins("bascula")
e(i.T0 + i.w_forty - 0.1, k("impactPlate_heavy_003"), 0.6, "el camión se asienta en la báscula")
i = ins("cilindro")
for n in range(3):
    e(i.T0 + i.w_tubo[n] - 0.1, k(f"impactMetal_medium_00{n + 2}"), 0.4, f"sale la etapa {n + 1} del cilindro")
e(i.T0 + i.w_tubo[1] - 0.2, k("spaceEngineLow_001"), 0.25, "zumbido hidráulico del cilindro")
i = ins("relleno")
e(i.T0 + i.w_load + 0.1, k("impactSoft_heavy_001"), 0.5, "la carga cae en el relleno")
e(i.T0 + i.w_buried + 0.2, k("impactMining_002"), 0.4, "la tierra la tapa")

# ---------------------------------------------------------------- 3D
for n, pre in enumerate(("Move one", "Move two", "Move three", "Move four")):
    e(L(pre)["t"] + 0.4, k(f"spaceEngineLow_00{n}"), 0.28, f"hidráulica: movimiento {n + 1}")
e(L("Then the panels reset")["t"] + 0.3, k("spaceEngineLow_004"), 0.22, "los paneles regresan")
e(L("Which is a problem")["t"] + 2.6, k("forceField_001"), 0.4, "destello de la pared eyectora (rayos X)")
e(P("Remember the wall", "ejector"), k("impactMetal_heavy_000"), 0.5, "aparece la pared eyectora")
e(L("Every time the crew")["t"] + 1.4, k("spaceEngineLow_002"), 0.25, "la pala corre otra vez")
e(L("The tailgate unlocks")["t"] + 0.2, k("impactMetal_medium_004"), 0.5, "se destraba la compuerta")
e(L("The tailgate unlocks")["t"] + 0.8, k("doorOpen_001"), 0.4, "la compuerta sube")
e(L("Then the ejector panel")["t"] + 0.4, k("spaceEngineLarge_001"), 0.25, "empuja la pared eyectora")
e(L("The whole load comes out")["t"] + 0.5, k("impactMining_004"), 0.5, "sale la carga entera")
e(L("The whole load comes out")["t"] + 0.6, k("lowFrequency_explosion_000"), 0.22, "golpe grave de la carga")
e(L("And then the truck goes back")["t"] + 0.2, k("engineCircular_001"), 0.3, "el camión se va")
e(L("Not strength")["t"] + 0.2, k("spaceEngineLow_003"), 0.25, "la pala no cede")
e(P("What helps is being noticed", "bang"), k("impactMetal_heavy_002"), 0.55, "golpe en el acero (Bang)")
e(P("What helps is being noticed", "bang") + 0.35, k("impactMetal_heavy_003"), 0.45, "segundo golpe")
e(L("After that, it's not up to you")["fin"] + 0.05, k("impactMetal_heavy_004"), 0.5,
  "la pala baja detrás, corte a negro")
e(L("After that, it's not up to you")["fin"] + 0.1, k("lowFrequency_explosion_001"), 0.3, "golpe grave del corte")

ev.sort(key=lambda x: x[0])

# ---------------------------------------------------------------- mezcla
entradas, filtro, marcas = [], "", []
for n, (t, arch, vol, _) in enumerate(ev):
    entradas += ["-i", arch]
    ms = int(t * 1000)
    filtro += f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol},adelay={ms}|{ms}[e{n}];"
    marcas.append(f"[e{n}]")
filtro += "".join(marcas) + f"amix=inputs={len(ev)}:normalize=0,apad=whole_dur={total:.2f},atrim=0:{total:.2f}[s]"
ff(*entradas, "-filter_complex", filtro, "-map", "[s]", "-ar", 48000, "-ac", 2, salida)

# ---------------------------------------------------------------- cronograma
filas = ["# Cronograma de efectos de sonido — video 01 v2", "",
         "Si un sonido se te hace raro, dime el minuto y lo cambio o lo quito.",
         "Kenney = packs Impact Sounds y Sci-Fi Sounds (CC0). Whoosh = sintetizado aquí (ruido filtrado).", "",
         "| Minuto | Qué pasa | Sonido | Volumen |", "|---|---|---|---|"]
for t, arch, vol, que in ev:
    nombre = Path(arch).stem if Path(arch).parent != tmp else ("whoosh (sintetizado)" if arch == WIN
                                                                 else "whoosh al revés (sintetizado)")
    filas.append(f"| {int(t // 60)}:{t % 60:04.1f} | {que} | {nombre} | {vol:.2f} |")
(base / "cronograma_efectos.md").write_text("\n".join(filas) + "\n", encoding="utf-8")
print("listo", salida, len(ev), "efectos")
