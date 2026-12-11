"""Reparto de cuadros de las tomas de una ficha. Sin bpy: lo usan Blender y hacer_video.py."""


def cuadros_de_tomas(ficha, fps):
    """(toma, primer cuadro, último cuadro) de cada toma, seguidas y sin huecos."""
    t, salida = 0.0, []
    for toma in ficha["tomas"]:
        a, t = int(round(t * fps)) + 1, t + toma["dur"]
        salida.append((toma, a, int(round(t * fps))))
    return salida
