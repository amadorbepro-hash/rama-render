"""Prueba de velocidad en Modal: la misma escena del video 01, renderizada en GPU NVIDIA.

Lo lanza el flujo .github/workflows/modal_prueba.yml (no hace falta Modal en la PC).
Antes, ese flujo sube a un Volume privado de Modal ("rama-datos") el archivo datos.tar
con MPFB + paquetes CC0 (~/.config/blender) y los modelos/HDRI (assets/). El Volume es
privado de la cuenta: no se publica nada (misma regla que la cache de GitHub).

Modos:
  muestra   3 tramos de 20 cuadros (6 s, 14 s y 27.5 s del video) -> mide s/cuadro
  completo  los 900 cuadros en 15 trozos (como en GitHub), máximo 10 GPUs a la vez
  rangos    solo los cuadros de --cuadros ("46-63 100-180"), partidos en --trozos pedazos
  miniaturas  fotos para miniaturas (escenas/render_miniaturas.py); --escena = config de render/miniaturas/
             (video01_camion, prueba_licuadora...); --cuadros = tomas ("A1 B1"), vacío = todas
  perfiles  los mismos 3 tramos de 10 cuadros con cada perfil de --perfiles ("base:16,ligero:8")
            (perfil de calidad de render_camion_30s.py : muestras) -> costo contra calidad

    modal run modal/prueba_t4.py --modo muestra --motor eevee --gpu T4
"""
import json
import os
import statistics
import subprocess
import tarfile
import time
from pathlib import Path

import modal

BLENDER_VERSION = "5.3.0"
BLENDER_SHA256 = "dacb8264197a3f7fda6001285a5a506fc97ee943881261c2c3bd63c882f22e05"
BLENDER_URL = (f"https://download.blender.org/release/Blender{BLENDER_VERSION.rsplit('.', 1)[0]}/"
               f"blender-{BLENDER_VERSION}-linux-x64.tar.xz")
# Precios de modal.com/pricing (leídos el 2026-12-05), en dólares por segundo.
PRECIO_GPU = {"T4": 0.000150, "L4": 0.000206, "A10": 0.000275}
PRECIO_CPU_NUCLEO = 0.0000131
PRECIO_GIB = 0.00000222

AQUI = Path(__file__).resolve().parent
app = modal.App("rama-prueba-gpu")
datos = modal.Volume.from_name("rama-datos", create_if_missing=True)

imagen = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("curl", "xz-utils", "ffmpeg",
                 "libxi6", "libxxf86vm1", "libxfixes3", "libxrender1", "libxkbcommon0",
                 "libsm6", "libice6", "libx11-6", "libxext6", "libgl1", "libegl1",
                 "libglvnd0", "libglx0", "libopengl0")
    .run_commands(
        f"curl -fL -A 'Mozilla/5.0 (rama-render)' -o /tmp/b.tar.xz {BLENDER_URL}",
        f"echo '{BLENDER_SHA256}  /tmp/b.tar.xz' | sha256sum -c -",
        "mkdir -p /opt/blender && tar -xf /tmp/b.tar.xz -C /opt/blender --strip-components=1"
        " && rm /tmp/b.tar.xz",
    )
    # Pide al runtime de NVIDIA también las librerías gráficas (EGL), no solo CUDA.
    .env({"NVIDIA_DRIVER_CAPABILITIES": "all"})
    .pip_install("numpy")
    .add_local_dir(AQUI.parent / "escenas", "/root/escenas")
    .add_local_dir(AQUI.parent / "scripts", "/root/scripts")
    .add_local_dir(AQUI.parent / "miniaturas", "/root/miniaturas")
)


def _preparar():
    if not Path("/root/.config/blender").exists():
        with tarfile.open("/datos/datos.tar") as t:
            t.extractall("/root")


@app.function(image=imagen, gpu="T4", volumes={"/datos": datos}, timeout=4 * 3600,
              max_containers=10, cpu=4, memory=16384,
              scaledown_window=2)   # sin esto Modal deja (y cobra) cada contenedor encendido ~60 s al terminar
def renderizar(inicio: int, fin: int, motor: str, muestras: int, fps: int = 30, perfil: str = "base",
               escena: str = "camion_30s", rangos: str = "", limite: int = 0):
    """Un contenedor, UNA armada de la escena y uno o varios rangos de cuadros ("a-b c-d"; vacío = inicio-fin).
    Devuelve las piezas (un mp4 por rango). Con la ficha, desde_ficha arma solo las zonas que miran esos cuadros."""
    t0 = time.time()
    _preparar()
    smi = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total",
                          "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    out = Path("/tmp/out")
    # OpenGL siempre (2026-12-06): con Vulkan (el de Blender 5.3) en las GPU de Modal salían muchos
    # cuadros sin geometría; con OpenGL salieron todos bien (corrida 47712212043).
    # "perfil@vulkan" vuelve a Vulkan; "perfil@hilo1" compila shaders en un solo hilo.
    perfil, *opciones = perfil.split("@")
    backend = [] if "vulkan" in opciones else ["--gpu-backend", "opengl"]
    extra = ["--hilos-shader", "1"] if "hilo1" in opciones else []
    lista = [tuple(int(x) for x in r.split("-")) for r in rangos.split()] if rangos else [(inicio, fin)]
    inicio, fin = lista[0][0], lista[-1][1]
    cmd = ["/opt/blender/blender", "-b", *backend, "--python-exit-code", "1",
           "-P", "/root/escenas/render_camion_30s.py", "--",
           "--assets", "/root/assets", "--inicio", str(inicio), "--fin", str(fin),
           "--rangos", " ".join(f"{a}-{b}" for a, b in lista),
           "--muestras", str(muestras), "--motor", motor, "--fps", str(fps), "--perfil", perfil, *extra,
           "--escena", escena,
           "--salida", str(out / "frames"), "--tiempos", str(out / "tiempos.json")]
    # Con tope de tiempo, Blender se detiene 120 s antes del corte de Modal: los rangos ya terminados se codifican y se
    # entregan (si Modal corta el contenedor se paga todo y no queda nada).
    cortado = False
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=max(60, limite - 120 - (time.time() - t0)) if limite and len(lista) > 1 else None)
        log = (p.stdout + p.stderr)[-6000:]
    except subprocess.TimeoutExpired as e:
        cortado, p = True, None
        log = (e.stdout or b"").decode(errors="replace")[-6000:] + " | CORTADO por el tope de tiempo"
    listo = lambda a, b: (out / "frames" / f"f_{b:04d}.png").exists() and (len(lista) == 1 or (out / f"tiempos_{a}-{b}.json").exists())  # noqa: E731
    # Varios rangos en un solo Blender: en la PC (512 MB de VRAM) el 2o render del mismo proceso se cae.
    # Si pasa aqui, los rangos que falten se rehacen cada uno en su propio proceso (cuesta otra armada solo en ese caso).
    if len(lista) > 1:
        for a, b in ([] if cortado else lista):
            if limite and time.time() - t0 > limite * 0.6:
                break   # sin tiempo para otra armada: se entrega lo que haya
            if not listo(a, b):
                otra = list(cmd)
                otra[otra.index("--inicio") + 1], otra[otra.index("--fin") + 1] = str(a), str(b)
                otra[otra.index("--rangos") + 1] = f"{a}-{b}"
                otra[otra.index("--tiempos") + 1] = str(out / f"tiempos_{a}-{b}.json")
                q = subprocess.run(otra, capture_output=True, text=True)
                log += f" | rango {a}-{b} rehecho aparte (rc={q.returncode})"
    elif p.returncode != 0:
        return dict(ok=False, inicio=inicio, fin=fin, gpu=smi, log=log,
                    segundos_contenedor=time.time() - t0)
    faltan = [(a, b) for a, b in lista if not listo(a, b)]
    lista = [x for x in lista if x not in faltan]
    varios = len(lista) + len(faltan) > 1
    if not lista:
        return dict(ok=False, inicio=inicio, fin=fin, gpu=smi, log=log + f" | faltan rangos {faltan}",
                    segundos_contenedor=time.time() - t0)

    def codificar(a, b):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(fps),
                        "-start_number", str(a), "-i", str(out / "frames" / "f_%04d.png"),
                        "-frames:v", str(b - a + 1), "-c:v", "libx264", "-preset", "medium",
                        "-crf", "18", "-pix_fmt", "yuv420p", "-g", "60",
                        "-video_track_timescale", "15360", str(out / f"trozo_{a}.mp4")], check=True)

    piezas, rehechos = [], []
    for a, b in lista:
        codificar(a, b)
        # Cuadros fallados al azar en la GPU (fondo en vez del camión): detectarlos y rehacerlos.
        for _ in range(2):
            malos = subprocess.run(["python3", "/root/scripts/detectar_fallas.py", str(out / f"trozo_{a}.mp4"),
                                    str(a)], capture_output=True, text=True, check=True).stdout.split()
            malos = [int(m) for m in malos]
            if not malos:
                break
            if limite and time.time() - t0 > limite * 0.6:
                log += f" | fallados sin rehacer (sin tiempo): {malos}"
                break
            for m in malos:
                otra = list(cmd)
                otra[otra.index("--inicio") + 1] = otra[otra.index("--fin") + 1] = str(m)
                otra[otra.index("--rangos") + 1] = f"{m}-{m}"
                otra[otra.index("--tiempos") + 1] = "/tmp/tiempos_rehecho.json"
                subprocess.run(otra, capture_output=True, text=True)
            rehechos += malos
            codificar(a, b)
        tj = out / (f"tiempos_{a}-{b}.json" if varios else "tiempos.json")
        piezas.append(dict(inicio=a, fin=b, tiempos=json.loads(tj.read_text()), mp4=(out / f"trozo_{a}.mp4").read_bytes()))
    log += f" | Cuadros rehechos: {rehechos}"
    return dict(ok=True, inicio=inicio, fin=fin, gpu=smi, log=log, rehechos=rehechos, piezas=piezas, faltan=faltan,
                segundos_contenedor=time.time() - t0)


@app.function(image=imagen, gpu="T4", volumes={"/datos": datos}, timeout=3600, cpu=4, memory=16384)
def fotos(tomas: str, muestras: int, config: str):
    """Fotos fijas para miniaturas, todas en un mismo contenedor (la escena se arma una vez)."""
    t0 = time.time()
    _preparar()
    out = Path("/tmp/fotos")
    cmd = ["/opt/blender/blender", "-b", "--gpu-backend", "opengl", "--python-exit-code", "1",
           "-P", "/root/escenas/render_miniaturas.py", "--", "--assets", "/root/assets",
           "--config", f"/root/miniaturas/{config}.json",
           "--salida", str(out), "--tomas", tomas, "--muestras", str(muestras)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return dict(ok=p.returncode == 0, log=(p.stdout + p.stderr)[-8000:],
                png={f.name: f.read_bytes() for f in sorted(out.iterdir()) if f.suffix in (".png", ".json")} if out.exists() else {},
                segundos_contenedor=time.time() - t0)


@app.local_entrypoint()
def main(modo: str = "muestra", motor: str = "eevee", muestras: int = 16, gpu: str = "T4",
         salida: str = "modal_out", fps: int = 30, cuadros: str = "", trozos: str = "10",
         perfiles: str = "base:16", escena: str = "camion_30s", perfil: str = "base"):
    total = 30 * fps
    # trozos = "N" o "N:S": S = segundos máximos por contenedor (tope de gasto; Modal corta ahí)
    trozos, _, limite = str(trozos).partition(":")
    trozos = int(trozos)
    limite = int(limite) if limite else None
    if modo == "miniaturas":
        # escena = nombre de la configuración en render/miniaturas/ (sin .json); tomas vacías = todas
        config = escena if (AQUI.parent / "miniaturas" / f"{escena}.json").exists() else "video01_camion"
        return _miniaturas(cuadros, muestras, gpu, salida, config)
    if modo == "perfiles":
        return _perfiles(perfiles, motor, gpu, salida, fps)
    grupos = []   # trabajos por lugar: "a-b c-d / e-f": cada grupo es UN contenedor que arma la escena una sola vez
    if modo == "rangos" and "/" in cuadros:
        grupos = [g.strip() for g in cuadros.split("/") if g.strip()]
        tramos = [(int(g.split()[0].split("-")[0]), int(g.split()[-1].split("-")[1])) for g in grupos]
    elif modo == "rangos":  # cada rango se parte en pedazos seguidos de tamaño parecido
        rangos = [tuple(int(x) for x in r.split("-")) for r in cuadros.split()]
        cuantos = sum(b - a + 1 for a, b in rangos)
        por = -(-cuantos // max(1, trozos))
        tramos = []
        for a, b in rangos:
            k = -(-(b - a + 1) // por)
            paso = -(-(b - a + 1) // k)
            tramos += [(a + j * paso, min(a + (j + 1) * paso - 1, b)) for j in range(k)]
    elif modo == "muestra":  # 20 cuadros desde los 6 s, 14 s y 27.5 s
        tramos = [(round(t * fps) + 1, round(t * fps) + 20) for t in (6.0, 14.0, 27.5)]
    else:
        por = -(-total // 15)
        tramos = [(i * por + 1, min((i + 1) * por, total)) for i in range(15) if i * por < total]
    f = renderizar.with_options(gpu=gpu, timeout=limite) if limite else renderizar.with_options(gpu=gpu)
    if limite:
        print(f"Tope de gasto: cada contenedor se corta a los {limite} s")
    t0 = time.time()
    resultados = list(f.starmap([(a, b, motor, muestras, fps, perfil, escena, grupos[i] if grupos else "", limite or 0)
                                 for i, (a, b) in enumerate(tramos)], return_exceptions=True))
    pared = time.time() - t0

    base = Path(salida)
    base.mkdir(parents=True, exist_ok=True)
    por_cuadro, contenedor, fallas, dispositivos = [], 0.0, [], set()
    n_pieza = 0
    for i, r in enumerate(resultados):
        if isinstance(r, Exception):
            fallas.append(f"tramo {tramos[i]}: {r!r}")
            continue
        contenedor += r["segundos_contenedor"]
        d = base / "piezas" / f"trozo-{motor}-{n_pieza:02d}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "render.log").write_text(r["log"])
        if not r["ok"]:
            fallas.append(f"tramo {tramos[i]} falló (ver {d}/render.log)")
            n_pieza += 1
            continue
        if r.get("faltan"):
            fallas.append(f"faltan por tope de tiempo: {r['faltan']}")
        for k, pz in enumerate(r["piezas"]):   # un mp4 por rango; todos conservan su inicio en tiempos.json
            if k:
                n_pieza += 1
                d = base / "piezas" / f"trozo-{motor}-{n_pieza:02d}"
                d.mkdir(parents=True, exist_ok=True)
            (d / "trozo.mp4").write_bytes(pz["mp4"])
            (d / "tiempos.json").write_text(json.dumps(pz["tiempos"], indent=1))
            por_cuadro += pz["tiempos"]["por_cuadro_s"]
            dispositivos.add(f"{r['gpu']} -> {pz['tiempos'].get('dispositivo')}")
        n_pieza += 1

    costo_s = PRECIO_GPU.get(gpu, 0) + 4 * PRECIO_CPU_NUCLEO + 16 * PRECIO_GIB
    med = statistics.median(por_cuadro) if por_cuadro else None
    cuadros_mes = 8 * 7 * 60 * fps  # 8 videos de 7 min
    resumen = dict(
        modo=modo, motor=motor, gpu=gpu, muestras=muestras, fps=fps, escena=escena, perfil=perfil,
        dispositivos=sorted(dispositivos), fallas=fallas,
        cuadros=len(por_cuadro),
        s_por_cuadro_mediana=med,
        s_por_cuadro_max=max(por_cuadro) if por_cuadro else None,
        segundos_de_contenedor=round(contenedor),
        minutos_de_reloj=round(pared / 60, 1),
        costo_de_esta_prueba_usd=round(contenedor * costo_s, 3),
        estimado_mes_8_videos_7min=dict(
            horas_gpu=round(cuadros_mes * med / 3600, 1) if med else None,
            usd=round(cuadros_mes * med * costo_s, 2) if med else None,
            nota="solo render; sin contar la preparación de cada contenedor ni re-renders",
        ),
    )
    (base / "resumen.json").write_text(json.dumps(resumen, indent=1, ensure_ascii=False))
    print(json.dumps(resumen, indent=1, ensure_ascii=False))
    if not por_cuadro:
        raise SystemExit("Ningún tramo salió bien")


def _perfiles(perfiles, motor, gpu, salida, fps):
    """Mismos tramos con cada perfil: exterior con neblina, rayos X (con los cuadros que fallaron) e interior."""
    tramos = [(round(t * fps) + 1, round(t * fps) + 10) for t in (3.5, 6.5, 14.5)]
    pedidos = []
    for p in perfiles.split(","):
        nombre, muestras = p.split(":")
        pedidos += [(a, b, motor, int(muestras), fps, nombre) for a, b in tramos]
    f = renderizar.with_options(gpu=gpu)
    resultados = list(f.starmap(pedidos, return_exceptions=True))
    costo_s = PRECIO_GPU.get(gpu, 0) + 4 * PRECIO_CPU_NUCLEO + 16 * PRECIO_GIB
    base = Path(salida)
    tabla = {}
    for (a, b, _, muestras, _, nombre), r in zip(pedidos, resultados):
        clave = f"{nombre}-{muestras}"
        fila = tabla.setdefault(clave, dict(por_cuadro=[], contenedor=0.0, fallas=[]))
        if isinstance(r, Exception) or not r["ok"]:
            fila["fallas"].append(f"{a}-{b}: {r!r}"[:300] if isinstance(r, Exception) else f"{a}-{b}: {r['log'][-300:]}")
            continue
        d = base / "piezas" / f"trozo-{clave}-{a:04d}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "trozo.mp4").write_bytes(r["mp4"])
        (d / "tiempos.json").write_text(json.dumps(r["tiempos"], indent=1))
        (d / "render.log").write_text(r["log"])
        fila["por_cuadro"] += r["tiempos"]["por_cuadro_s"][1:]  # sin el 1er cuadro (compila shaders)
        fila["contenedor"] += r["segundos_contenedor"]
    resumen = dict(gpu=gpu, fps=fps, perfiles={})
    for clave, fila in tabla.items():
        med = statistics.median(fila["por_cuadro"]) if fila["por_cuadro"] else None
        resumen["perfiles"][clave] = dict(
            s_por_cuadro_mediana=round(med, 2) if med else None,
            usd_video_7min_30fps=round(7 * 60 * 30 * med * costo_s, 2) if med else None,
            usd_video_7min_24fps=round(7 * 60 * 24 * med * costo_s, 2) if med else None,
            segundos_de_contenedor=round(fila["contenedor"]), fallas=fila["fallas"])
    (base / "resumen.json").write_text(json.dumps(resumen, indent=1, ensure_ascii=False))
    print(json.dumps(resumen, indent=1, ensure_ascii=False))


def _miniaturas(tomas, muestras, gpu, salida, config):
    r = fotos.with_options(gpu=gpu).remote(tomas, muestras, config)
    base = Path(salida) / "miniaturas"
    base.mkdir(parents=True, exist_ok=True)
    (base / "render.log").write_text(r["log"])
    for nombre, datos_png in r["png"].items():
        (base / nombre).write_bytes(datos_png)
    costo_s = PRECIO_GPU.get(gpu, 0) + 4 * PRECIO_CPU_NUCLEO + 16 * PRECIO_GIB
    resumen = dict(modo="miniaturas", config=config, gpu=gpu, muestras=muestras, tomas=tomas, ok=r["ok"],
                   fotos=sorted(r["png"]), segundos_de_contenedor=round(r["segundos_contenedor"]),
                   costo_usd=round(r["segundos_contenedor"] * costo_s, 3))
    (Path(salida) / "resumen.json").write_text(json.dumps(resumen, indent=1, ensure_ascii=False))
    print(json.dumps(resumen, indent=1, ensure_ascii=False))
    if not r["png"]:
        print(r["log"][-3000:])
        raise SystemExit("No salió ninguna foto")
