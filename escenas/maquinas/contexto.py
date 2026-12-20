"""La toma que se está armando (la pone desde_ficha antes de llamar a sus acciones).

Así una acción puede leer parámetros de la toma ("calor_nivel", "mota") sin cambiar su firma (f0, f1).
"""
TOMA = {}
FICHA = None    # la ficha que se está armando (la pone desde_ficha antes de construir la máquina)
RANGOS = None   # [(inicio, fin)] de cuadros que este trabajo renderiza; None = la ficha entera
AVISOS = []    # avisos que la máquina deja para hoja_ficha (p. ej. cámaras tapadas por el muro)
