"""Máquinas que pueden usar las fichas de escena (desde_ficha.py).

Una máquina nueva es un archivo aquí, con esta función:

    def construir(assets, col):
        # crea la máquina dentro de la colección `col` y devuelve:
        return {
            "anclas":   {"nombre": (x, y, z) | objeto},   # puntos a los que la cámara puede apuntar
            "acciones": {"nombre": funcion(f0, f1)},       # animaciones, de un cuadro a otro
            "resaltar": [objetos],                         # piezas que brillan en rayos X
        }
"""
