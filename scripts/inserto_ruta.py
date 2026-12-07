"""Inserto 2D "la ruta": 'If you're still in there at the end of the route, the truck drives to a transfer
station or a landfill.'  Momentos: 1) el mapa de la ruta se dibuja y el punto (tú) la recorre parada a parada
2) al final se abre en dos: TRANSFER STATION / LANDFILL  3) el punto sigue hacia el relleno (la escena que sigue).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inserto_base import Inserto, correr, llaves, punto_en  # noqa: E402
from motion2d import BLANCO, CIAN, FONDO_2, GRIS, NARANJA, entra_sale, mezcla, sale_atras, sale_expo, tramo  # noqa: E402

RUTA = [(260, 760), (260, 470), (560, 470), (560, 800), (880, 800), (880, 520), (1160, 520)]
ARRIBA = [(1160, 520), (1300, 360), (1560, 360)]
ABAJO = [(1160, 520), (1300, 680), (1560, 680)]


class Ruta(Inserto):
    nombre = "ruta"
    rotulo = ("CHAPTER 4", "END OF THE ROUTE")

    def preparar(self):
        self.w_route = self.palabra("route")
        self.w_transfer = self.palabra("transfer")
        self.w_landfill = self.palabra("landfill")

    def pos(self, r):
        k = entra_sale(tramo(r, 1.3, self.w_route + 0.2))
        if r < self.w_landfill + 0.2:
            return punto_en(RUTA, k)
        return punto_en(ABAJO, entra_sale(tramo(r, self.w_landfill + 0.2, self.DUR - self.SALIDA + 0.4)) * 0.92)

    def camara(self, r):
        p = self.pos(r)
        sal = self.DUR - self.SALIDA
        base = llaves([(0, (760, 600, 0.86)), (1.6, (760, 600, 0.95)), (self.w_route + 0.3, (1000, 560, 1.0)),
                       (self.w_landfill, (1240, 540, 1.0)), (sal, (1380, 620, 1.08)), (self.DUR, (1500, 680, 1.4))], r)
        # sigue un poco al punto
        return (base[0] * 0.8 + p[0] * 0.2, base[1] * 0.8 + p[1] * 0.2, base[2])

    def dibujar(self, c, acento, r):
        kd = sale_expo(tramo(r, 0.8, 2.0))
        if kd <= 0:
            return
        # calles de fondo (manzanas), en cadena
        for i, (x, y) in enumerate([(380, 600), (720, 620), (720, 340), (1020, 660), (380, 900), (1020, 360)]):
            km = tramo(kd, i * 0.1, i * 0.1 + 0.5)
            c.poligono([(x - 90, y - 70), (x + 90, y - 70), (x + 90, y + 70), (x - 90, y + 70)],
                       mezcla(FONDO_2, CIAN, 0.06), borde=(40, 64, 92), ancho=2, alfa=km)
        c.linea(RUTA, (60, 95, 130), 10, kd)
        # recorrido hecho (naranja) y paradas
        k = entra_sale(tramo(r, 1.3, self.w_route + 0.2))
        acento.linea(RUTA, NARANJA, 6, k)
        for i, p in enumerate(RUTA[1:-1]):
            kp = sale_atras(tramo(kd, 0.2 + i * 0.12, 0.5 + i * 0.12), 1.6)
            c.circulo(p, 12 * kp, FONDO_2, borde=CIAN, ancho=3)
        c.texto_mascara((RUTA[0][0] - 30, RUTA[0][1] + 60), "START", "Roboto.ttf", 26, "Bold", GRIS, r, 1.1, dur=0.6)
        c.texto_mascara((RUTA[-1][0] - 60, RUTA[-1][1] + 60), "END OF ROUTE", "Roboto.ttf", 28, "Bold", BLANCO, r,
                        self.w_route, dur=0.7)
        # las dos salidas
        for pts, w, txt, ic in ((ARRIBA, self.w_transfer, "TRANSFER STATION", "edificio"),
                                (ABAJO, self.w_landfill, "LANDFILL", "monte")):
            kb = sale_expo(tramo(r, w - 0.3, w + 0.5))
            if kb <= 0:
                continue
            c.linea(pts, (60, 95, 130), 10, kb)
            fin = pts[-1]
            ki = sale_atras(tramo(r, w + 0.1, w + 0.7), 1.4)
            if ki > 0:
                x, y = fin[0] + 110, fin[1]
                if ic == "edificio":
                    c.poligono([(x - 70 * ki, y + 50), (x - 70 * ki, y - 20), (x, y - 60 * ki), (x + 70 * ki, y - 20),
                                (x + 70 * ki, y + 50)], FONDO_2, borde=CIAN, ancho=4)
                    c.poligono([(x - 26, y + 50), (x + 26, y + 50), (x + 26, y), (x - 26, y)], None, borde=CIAN,
                               ancho=3, alfa=ki)
                else:
                    c.poligono([(x - 100 * ki, y + 50), (x - 40 * ki, y - 40 * ki), (x + 50 * ki, y - 50 * ki),
                                (x + 100 * ki, y + 50)], mezcla(FONDO_2, NARANJA, 0.15), borde=CIAN, ancho=4)
                    for j in range(2):
                        yy = y + 10 + j * 22
                        c.linea([(x - 70 * ki, yy), (x + 75 * ki, yy)], (90, 130, 170), 2)
            c.texto_mascara((fin[0] + 110, fin[1] + 100), txt, "Roboto.ttf", 30, "Bold",
                            NARANJA if ic == "monte" else BLANCO, r, w, dur=0.7, ancla="m")
        c.texto_mascara((1240, 530), "OR", "Roboto.ttf", 26, "Bold", GRIS, r, self.w_landfill - 0.4, dur=0.5,
                        ancla="m")
        # el punto: tú, adentro del camión
        p = self.pos(r)
        kt = sale_atras(tramo(r, 1.0, 1.5), 1.6)
        if kt > 0:
            pul = (r * 1.2) % 1
            acento.circulo(p, 24 + 40 * pul, None, borde=NARANJA, ancho=3, alfa=(1 - pul) * 0.8)
            acento.circulo(p, 18 * kt, NARANJA, borde=BLANCO, ancho=3)
            c.texto((p[0] + 30, p[1] - 26), "YOU", "Roboto.ttf", 26, "Bold", BLANCO, alfa=kt)


if __name__ == "__main__":
    correr(Ruta)
