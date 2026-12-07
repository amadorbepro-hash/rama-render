"""Lista de tomas (EDL) del video 01 v2: qué se ve en cada tramo de la voz y de dónde sale.

Cada tramo va de una línea de la voz (prefijo del texto en audio_v2/tiempos_en.json) a otra.
Fuentes:
  prueba   = render de la prueba v2 (render_v2/piezas), línea de tiempo vieja de la prueba
  borrador = render del borrador de 7 min (render_7min/tramo_*.mp4), con los tiempos del borrador
             (tiempos_7min.json): las líneas son las mismas, solo cambian los huecos.
             `viejo` = segundo del borrador donde empieza (si no, el de la misma línea).
  nuevo    = toma 3D que falta renderizar (render/escenas/camion_v2.py)
  2d       = inserto 2D (render/scripts/inserto_*.py)
  tarjeta  = texto sobrio sobre negro (lo hace el montaje)
"""
import json
from pathlib import Path

TRAMOS = [
    # 1. La tolva
    dict(desde="Let's start with", hasta="Stick around", fuente="prueba"),
    dict(desde="Stick around", hasta="Above you is the packer", fuente="2d", nombre="promesa"),
    dict(desde="Above you is the packer", hasta="Behind you, the opening", fuente="prueba", viejo=58.74),
    dict(desde="Behind you, the opening", hasta="A full packing cycle", fuente="borrador"),
    # 2. El ciclo
    dict(desde="A full packing cycle", hasta="Move one", fuente="2d", nombre="ciclo"),
    dict(desde="Move one", hasta="Some safety rules", fuente="borrador"),
    dict(desde="Some safety rules", hasta="Even the workers'", fuente="2d", nombre="reglas"),
    dict(desde="Even the workers'", hasta="And notice the floor", fuente="nuevo",
         nota="el estribo del camión con 3 reglas junto a él; luego el personaje solo en la tolva, la cámara se aleja"),
    dict(desde="And notice the floor", hasta="Which is a problem", fuente="borrador"),
    dict(desde="Which is a problem", hasta="But first", fuente="nuevo",
         nota="rayos X: destello de la pared eyectora en la oscuridad"),
    # Comparación
    dict(desde="But first", hasta="Honest answer", fuente="borrador", viejo=100.2),
    dict(desde="Honest answer", hasta="Inside the truck, that same", fuente="2d", nombre="fuerza"),
    dict(desde="Inside the truck, that same", hasta="That's our math", fuente="nuevo",
         nota="rayos X: la basura se comprime y la caja se llena; 1,000 lb/yd³, 3 cubos en 1, contador 16,000 lb"),
    dict(desde="That's our math", hasta="And the truck itself", fuente="nuevo",
         nota="el personaje mira hacia la caja, la cámara pasa a su lado"),
    dict(desde="And the truck itself", hasta="Let's say you missed", fuente="2d", nombre="bascula"),
    # 3. Dentro de la caja
    dict(desde="Let's say you missed", hasta="It's pushed by", fuente="borrador"),
    dict(desde="It's pushed by", hasta="As the body fills", fuente="2d", nombre="cilindro"),
    dict(desde="As the body fills", hasta="If you're still in there", fuente="borrador"),
    # 4. La descarga
    dict(desde="If you're still in there", hasta="The tailgate unlocks", fuente="2d", nombre="ruta"),
    dict(desde="The tailgate unlocks", hasta="At the landfill", fuente="borrador"),
    dict(desde="At the landfill", hasta="And the gas it makes", fuente="2d", nombre="relleno"),
    dict(desde="And the gas it makes", hasta="So, back to the hopper", fuente="nuevo",
         nota="el camión vacío, compuerta baja, toma tranquila; barra 50/50 metano/CO2 encima"),
    # Lo que sí ayuda
    dict(desde="So, back to the hopper", hasta="Remember: there's a stop", fuente="nuevo",
         nota="rebobinado a la tolva; empuja la pala sin efecto; golpea la pared y agita una bolsa"),
    dict(desde="Remember: there's a stop", hasta="Now, the serious part", fuente="borrador", viejo=108.83,
         nota="los controles del costado (toma del borrador)"),
    # Lo que pasa de verdad (sobrio)
    dict(desde="Now, the serious part", hasta="People really do end up", fuente="tarjeta", texto="NOW, THE SERIOUS PART."),
    dict(desde="People really do end up", hasta="In one year", fuente="nuevo",
         nota="contenedor de basura en la calle, de noche, sin personas"),
    dict(desde="In one year", hasta="And between 2012", fuente="2d", nombre="serio"),
    dict(desde="And between 2012", hasta="In California in 2004", fuente="nuevo",
         nota="el camión estacionado al amanecer, cámara casi fija; barra 74 % tránsito encima"),
    dict(desde="In California in 2004", hasta="So, if you ever need", fuente="nuevo",
         nota="la tolva vacía, la pala quieta, sin personaje; la frase del consejo con su fuente encima"),
    dict(desde="So, if you ever need", hasta="So. How long would you last?", fuente="nuevo",
         nota="el contenedor de noche, la cámara se aleja"),
    # La respuesta
    dict(desde="So. How long would you last?", hasta="And the man I promised", fuente="nuevo",
         nota="mira a cámara; trepa y sale por la boca (reloj chico 15 s); la pala baja detrás, corte a negro"),
    dict(desde="And the man I promised", hasta="I'm going to go wash", fuente="2d", nombre="sobrevivio"),
    dict(desde="I'm going to go wash", hasta=None, fuente="nuevo", dur_extra=20.0 - 4.4,
         nota="pantalla final 20 s: el camión se aleja de noche, lugar para 2 videos y suscribirse"),
]


def _lineas(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))["lineas"]


def tramos(base):
    """Lista de tramos con tiempos ya resueltos: t0, t1 (video final) y, si aplica, viejo (fuente)."""
    base = Path(base)
    nuevas = _lineas(base / "audio_v2" / "tiempos_en.json")
    viejas = _lineas(base / "tiempos_7min.json")

    def t(lista, pre):
        return next(x["t"] for x in lista if x["texto"].startswith(pre))

    final = max(x["fin"] for x in nuevas)
    out = []
    for d in TRAMOS:
        d = dict(d)
        d["t0"] = t(nuevas, d["desde"])
        d["t1"] = t(nuevas, d["hasta"]) if d["hasta"] else final + 0.6 + d.get("dur_extra", 0)
        if d["fuente"] == "borrador" and "viejo" not in d:
            d["viejo"] = t(viejas, d["desde"])
        if d["fuente"] == "prueba" and "viejo" not in d:
            d["viejo"] = d["t0"]
        out.append(d)
    return out


def revisar(base):
    """En los tramos del borrador, compara la línea de la voz con la del borrador (deben ir juntas)."""
    base = Path(base)
    nuevas = _lineas(base / "audio_v2" / "tiempos_en.json")
    viejas = _lineas(base / "tiempos_7min.json")
    for d in tramos(base):
        if d["fuente"] != "borrador":
            continue
        dentro = [x for x in nuevas if d["t0"] <= x["t"] < d["t1"]]
        for x in dentro:
            v = next((y for y in viejas if y["texto"][:30] == x["texto"][:30]), None)
            if v:
                fuente = d["viejo"] + (x["t"] - d["t0"])
                print(f"  {x['t']:7.2f} {x['texto'][:34]:34} desfase {fuente - v['t']:+.2f} s")


if __name__ == "__main__":
    import sys
    tot = {}
    for d in tramos(sys.argv[1]):
        tot[d["fuente"]] = tot.get(d["fuente"], 0) + d["t1"] - d["t0"]
        print(f"{d['t0']:7.2f}-{d['t1']:7.2f} {d['fuente']:8} {d.get('nombre') or d.get('nota', '')[:60]}")
    print({k: round(v, 1) for k, v in tot.items()})
    revisar(sys.argv[1])
