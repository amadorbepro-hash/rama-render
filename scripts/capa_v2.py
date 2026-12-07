"""Capa encima del 3D en todo el video 01 v2: rótulos junto a la pieza, datos, mapa chico y marca.

Usa los dibujos de graficos_v2.py (rótulo B, contador, manómetro, mapa) con las anclas de la línea de tiempo
completa (render_v2/anclas_v2.json). En los tramos 2D y en la tarjeta no dibuja nada (el inserto ya lo lleva).
En el bloque serio: sin mapa, sin naranja, sin marca.

Uso: python capa_v2.py CARPETA_VIDEO T0 T1 SALIDA.mov      (RGBA qtrle, 30 fps)
     python capa_v2.py CARPETA_VIDEO prueba SEG [SEG...]     (PNG sueltos con un gris de fondo)
"""
import json
import math
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import edl_v2  # noqa: E402
import graficos_v2 as g  # noqa: E402  (lee sys.argv[1] = carpeta del video)
from graficos_v2 import BLANCO, CIAN, GRIS, NARANJA, F, L, W, H, con_alfa, suave, tramo  # noqa: E402

BASE = Path(sys.argv[1])
FPS = 30
ROJO = (235, 80, 60)


@lru_cache(None)
def _anclas_v2():
    ruta = BASE / "render_v2" / "anclas_v2.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


g._anclas = _anclas_v2
TRAMOS = edl_v2.tramos(BASE)
SERIO = (L("Now, the serious part"), L("So. How long would you last?"))


def fuente_en(t):
    return next((d for d in TRAMOS if d["t0"] - 1e-6 <= t < d["t1"]), TRAMOS[-1])


def k_3d(t, fundido=0.3):
    """1 dentro de un tramo 3D, baja a 0 en los últimos/primeros `fundido` s junto a un 2D o tarjeta."""
    d = fuente_en(t)
    if d["fuente"] in ("2d", "tarjeta"):
        return 0.0
    i = TRAMOS.index(d)
    k = 1.0
    if i + 1 < len(TRAMOS) and TRAMOS[i + 1]["fuente"] in ("2d", "tarjeta"):
        k *= 1 - suave(tramo(t, d["t1"] - fundido, d["t1"]))
    if i > 0 and TRAMOS[i - 1]["fuente"] in ("2d", "tarjeta"):
        k *= suave(tramo(t, d["t0"], d["t0"] + fundido))
    return k


def R(capa, t, titulo, sub, desde, hasta, pieza=None, lado=(1, -1), sobrio=False):
    """Rótulo B; `desde`/`hasta` son (prefijo de línea, segundos de más)."""
    t0 = L(desde[0]) + desde[1]
    t1 = L(hasta[0]) + hasta[1]
    if not (t0 - 0.1 <= t <= t1 + 0.1):
        return
    if sobrio:
        viejo, g.NARANJA = g.NARANJA, GRIS
    g.rotulo(capa, t, titulo, sub, t0, t1, pieza, lado)
    if sobrio:
        g.NARANJA = viejo


def C(capa, t, desde, hasta, v0, v1, unidad, etiqueta, pieza=None, fmt="{:,.0f}"):
    t0 = L(desde[0]) + desde[1]
    t1 = L(hasta[0]) + hasta[1]
    if t0 - 0.1 <= t <= t1 + 0.1:
        g.contador(capa, t, t0, t1, v0, v1, unidad, etiqueta, pieza, fmt)


def barra(capa, t, t0, t1, partes, titulo, fuente, sobrio=False):
    """Barra partida (p. ej. metano / CO2) que se llena parte por parte, abajo a la izquierda."""
    k = suave(tramo(t, t0, t0 + 0.4)) * (1 - suave(tramo(t, t1 - 0.3, t1)))
    if k <= 0:
        return
    d = ImageDraw.Draw(capa)
    x, y, ancho, alto = 110, H - 330, 760, 46
    d.rectangle((x - 30, y - 90, x + ancho + 30, y + alto + 110), fill=(10, 10, 12, int(165 * k)))
    d.rectangle((x - 30, y - 90, x - 23, y + alto + 110), fill=con_alfa(GRIS if sobrio else NARANJA, k))
    d.text((x, y - 70), titulo, font=F("Roboto.ttf", 34, "Bold"), fill=con_alfa(BLANCO, k))
    x0 = x
    for i, (frac, nombre, color) in enumerate(partes):
        kp = suave(tramo(t, t0 + 0.4 + i * 0.6, t0 + 1.1 + i * 0.6))
        w = ancho * frac * kp
        if w > 1:
            d.rectangle((x0, y, x0 + w, y + alto), fill=con_alfa(color, k))
        d.text((x0 + 12, y + alto + 14), nombre, font=F("Roboto.ttf", 30, "Bold"), fill=con_alfa(color, k * kp))
        x0 += ancho * frac
    d.rectangle((x, y, x + ancho, y + alto), outline=con_alfa(BLANCO, 0.6 * k), width=2)
    d.text((x, y + alto + 62), fuente, font=F("Roboto.ttf", 24, "Regular"), fill=con_alfa(GRIS, k))


def cita(capa, t, t0, t1, texto, fuente):
    """Frase entre comillas, sobria, abajo al centro."""
    k = suave(tramo(t, t0, t0 + 0.5)) * (1 - suave(tramo(t, t1 - 0.4, t1)))
    if k <= 0:
        return
    d = ImageDraw.Draw(capa)
    ft = F("Merriweather.ttf", 50, "Black")
    b = d.textbbox((0, 0), texto, font=ft)
    w = b[2] - b[0]
    x, y = (W - w) / 2, H - 300
    d.rectangle((x - 40, y - 40, x + w + 40, y + 140), fill=(10, 10, 12, int(170 * k)))
    d.text((x, y), texto, font=ft, fill=con_alfa(BLANCO, k))
    d.text((x, y + 86), fuente, font=F("Roboto.ttf", 26, "Regular"), fill=con_alfa(GRIS, k))


def reloj(capa, t, t0, t1, segundos=15, cx=W - 230, cy=H - 330, r=90):
    """Reloj chico que se llena en `segundos` s (sin cuenta regresiva: no muestra números que bajan)."""
    k = suave(tramo(t, t0, t0 + 0.4)) * (1 - suave(tramo(t, t1 - 0.3, t1)))
    if k <= 0:
        return
    d = ImageDraw.Draw(capa)
    d.ellipse((cx - r - 26, cy - r - 26, cx + r + 26, cy + r + 26), fill=(10, 10, 12, int(165 * k)))
    d.arc((cx - r, cy - r, cx + r, cy + r), 0, 360, fill=con_alfa(BLANCO, 0.5 * k), width=4)
    lleno = tramo(t, t0 + 0.4, t0 + 0.4 + 3.0)        # se llena rápido: es una idea, no un cronómetro real
    if lleno > 0:
        d.arc((cx - r + 10, cy - r + 10, cx + r - 10, cy + r - 10), -90, -90 + 360 * lleno,
              fill=con_alfa(NARANJA, k), width=16)
    d.text((cx, cy + 16), f"~{segundos} s", font=F("Merriweather.ttf", 44, "Black"), fill=con_alfa(BLANCO, k),
           anchor="ms")


def pantalla_final(capa, t, t0):
    """Lugares de los elementos de pantalla final de YouTube (2 videos + suscribirse), muy tenues."""
    k = suave(tramo(t, t0 + 0.5, t0 + 1.5))
    if k <= 0:
        return
    d = ImageDraw.Draw(capa)
    for x0 in (220, 1020):
        d.rounded_rectangle((x0, 300, x0 + 680, 300 + 382), 14, fill=(10, 10, 12, int(120 * k)),
                            outline=con_alfa(CIAN, 0.5 * k), width=3)
    d.ellipse((W / 2 - 80, 760, W / 2 + 80, 920), fill=(10, 10, 12, int(120 * k)), outline=con_alfa(CIAN, 0.5 * k),
              width=3)
    d.text((W / 2, 200), "PICK YOUR NEXT NIGHTMARE", font=F("Merriweather.ttf", 60, "Black"),
           fill=con_alfa(BLANCO, k), anchor="ms")


def zona_mapa(t):
    if t < L("Let's say you missed"):
        return "tolva"
    if t < L("The tailgate unlocks"):
        return "cuerpo"
    if t < L("So, back to the hopper"):
        return "vertedero"
    return "tolva"


# ---------------------------------------------------------------- la capa, segundo a segundo
def capa(t):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    k = k_3d(t)
    if k <= 0 or t < 30.4:
        return img
    if t < L("Behind you, the opening"):
        return g.capa(t) if k >= 1 else _con_k(g.capa(t), k)
    serio = SERIO[0] <= t < SERIO[1]
    fin = L("I'm going to go wash")
    # 1. la tolva / el ciclo
    R(img, t, "80 in wide", "67 in tall. Plenty of room.", ("Behind you, the opening", 0.3),
      ("The problem isn't space", -0.1), "exit", (-1, -1))
    R(img, t, "Not Space. Time.", None, ("The problem isn't space", 0.9), ("A full packing cycle", -0.2))
    for n, (pre, sub) in enumerate((("Move one", "Up, back and over."), ("Move two", "Down. Pressed into the floor."),
                                    ("Move three", "The sweep."), ("Move four", "The pack. Into the body."))):
        sig = ("Move two", "Move three", "Move four", "Then the panels reset")[n]
        R(img, t, f"Move {n + 1}", sub, (pre, 0.2), (sig, -0.15), "packer", (1, -1))
    R(img, t, "Reset", "Another 6–8 s.", ("Then the panels reset", 0.3), ("The crew can stop", -0.1), "packer")
    R(img, t, "Controls", "Stop · start · reverse. Both sides.", ("The crew can stop", 0.4),
      ("Which would be great news", 0.0), "controls", (-1, -1))
    R(img, t, "Riding Steps", "Not backing · ≤10 mph · ≤0.2 mi", ("Even the workers'", 0.6),
      ("You are not on the steps", -0.1), "steps", (1, -1))
    R(img, t, "No Rule for This", "Nobody planned for it.", ("You are not on the steps", 2.0),
      ("And notice the floor", -0.2), "hopper", (1, -1))
    R(img, t, "Hopper Floor", "Lower than the body floor.", ("And notice the floor", 0.4),
      ("That's on purpose", 0.0), "hopper", (1, 1))
    R(img, t, "One Way In", "Not supposed to come back out.", ("That's on purpose", 0.3),
      ("Which is a problem", -0.2), "hopper", (1, 1))
    # comparación (rayos X)
    C(img, t, ("Inside the truck, that same", 0.1), ("Same trash", -0.05), 250, 1000, "lb", "One packed yd³", "body")
    R(img, t, "3 yd³ → 1 yd³", "Same trash. A third of the space.", ("Same trash", 0.1), ("Take a twenty", -0.1),
      "body", (1, -1))
    C(img, t, ("Take a twenty", 0.3), ("That's our math", -0.1), 0, 16000, "lb", "20 yd³ × 800 lb/yd³", "body")
    R(img, t, "Our Math", "Not a spec sheet.", ("That's our math", 0.2), ("And the truck itself", -0.3))
    # 3. dentro de la caja
    R(img, t, "The Body", "Dark. Closed. Steel.", ("Let's say you missed", 0.4), ("Every time the crew", -0.1),
      "body", (1, -1))
    R(img, t, "Another Load", "Every can. Every cycle.", ("Every time the crew", 0.5), ("Remember the wall", -0.1),
      "packer")
    R(img, t, "Ejector Panel", "The wall that moves.", ("Remember the wall", 1.6), ("It's pushed by", -0.2),
      "ejector", (1, -1))
    R(img, t, "One Cycle at a Time", "It gives way slowly.", ("So your space doesn't", 0.3),
      ("How long would you last in here", -0.1), "ejector")
    R(img, t, "Never Measured", "Air · heat · gases in a packer body", ("How long would you last in here", 2.0),
      ("What we do know", -0.1))
    # 4. la descarga
    R(img, t, "Tailgate", "Unlocks and lifts.", ("The tailgate unlocks", 0.2), ("Then the ejector panel", 0.0),
      "exit", (-1, -1))
    R(img, t, "Ejector Panel", "Now it pushes everything out.", ("Then the ejector panel", 0.4),
      ("The whole load comes out", 0.0), "ejector", (1, -1))
    t_gas = L("And the gas it makes")
    barra(img, t, t_gas + 0.3, L("And then the truck goes back") + 0.4,
          [(0.5, "METHANE ~50%", NARANJA), (0.5, "CO₂ ~50%", CIAN)], "Landfill gas, not the truck",
          "ATSDR Landfill Gas Primer")
    # lo que sí ayuda
    R(img, t, "Not Strength", "You can't out-push a hydraulic cylinder.", ("Not strength", 0.1),
      ("What helps is being noticed", -0.1))
    R(img, t, "Be Noticed", "Yell · Bang on the steel · Wave", ("What helps is being noticed", 0.3),
      ("Remember: there's a stop", -0.1))
    R(img, t, "Stop Buttons", "Both sides of the truck.", ("Remember: there's a stop", 0.4),
      ("Now, the serious part", -0.3))
    # lo que pasa de verdad (sobrio)
    R(img, t, "Sleeping in Dumpsters", "How people really end up inside.", ("People really do end up", 2.4),
      ("In one year", -0.3), "container", (1, -1), sobrio=True)
    C_serio = L("And between 2012")
    if C_serio <= t < L("Most of those deaths"):
        viejo, g.NARANJA = g.NARANJA, BLANCO
        g.contador(img, t, C_serio + 0.3, L("Most of those deaths") - 0.05, 0, 310, "workers", "U.S. · 2012–2022")
        g.NARANJA = viejo
    barra(img, t, L("Most of those deaths") + 0.1, L("In California in 2004") - 0.2,
          [(0.74, "TRAFFIC 74%", BLANCO), (0.26, "OTHER", GRIS)], "Refuse-truck worker deaths",
          "NIOSH 2024-123", sobrio=True)
    R(img, t, "California, 2004", "A worker. A hopper. A running cycle.", ("In California in 2004", 0.4),
      ("The investigators' advice", -0.2), sobrio=True)
    cita(img, t, L("The investigators' advice") + 1.2, L("So, if you ever need") - 0.2,
         "“Do not reach into the hopper when it’s cycling.”", "California FACE report 04CA005")
    R(img, t, "If You See Someone", "Tell the driver.", ("So, if you ever need", 3.2), ("So. How long", -0.3),
      "container", (1, -1), sobrio=True)
    # la respuesta
    R(img, t, "~15 Seconds", "One cycle. An 80-inch opening.", ("In the hopper, about fifteen", 0.6),
      ("After that, it's not up to you", -0.1), "exit", (-1, -1))
    reloj(img, t, L("In the hopper, about fifteen") + 0.6, L("After that, it's not up to you") + 0.5)
    # pantalla final
    if t >= fin:
        pantalla_final(img, t, fin + 4.4)
    # mapa chico y marca (no en el bloque serio ni en la pantalla final)
    if not serio and t < fin + 4.0:
        km = 1 - suave(tramo(t, SERIO[0] - 0.4, SERIO[0])) if t < SERIO[0] else suave(tramo(t, SERIO[1], SERIO[1] + 0.5))
        g.mapa(img, t, zona_mapa(t), km)
    if not serio:
        g.marca(img)
    return _con_k(img, k) if k < 1 else img


def _con_k(img, k):
    img.putalpha(img.getchannel("A").point(lambda v: int(v * k)))
    return img


def _bytes(t):
    return capa(t).tobytes()


if __name__ == "__main__":
    if sys.argv[2] == "prueba":
        for s in sys.argv[3:]:
            fondo = Image.new("RGBA", (W, H), (60, 66, 74, 255))
            fondo.alpha_composite(capa(float(s)))
            fondo.convert("RGB").save(str(BASE / "render_v2" / f"capa_prueba_{float(s):.1f}.png"))
    else:
        t0, t1, salida = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        ts = [t0 + i / FPS for i in range(int(round((t1 - t0) * FPS)))]
        ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt",
                               "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", salida],
                              stdin=subprocess.PIPE)
        with Pool() as pool:
            for b in pool.imap(_bytes, ts, chunksize=8):
                ff.stdin.write(b)
        ff.stdin.close()
        ff.wait()
        print("listo", salida, len(ts))
