"""Inserto 2D "el cilindro": 'It's pushed by a three-stage telescopic cylinder: a tube, inside a tube, inside a tube.'
Momentos: 1) corte del cilindro cerrado (tres tubos concéntricos) y la placa expulsora  2) en cada "tube" una
etapa se marca y sale de la anterior (encadenado: cada una empuja a la siguiente)  3) la placa empujada.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inserto_base import Inserto, correr, llaves  # noqa: E402
from motion2d import BLANCO, CIAN, FONDO_2, GRIS, NARANJA, entra_sale, mezcla, sale_atras, sale_expo, tramo  # noqa: E402

CY = 560.0
X0, X1 = 380.0, 860.0                 # tubo de afuera (cerrado)
ALTOS = [190.0, 136.0, 84.0]
SALE = 400.0                          # cuánto sale cada etapa


class Cilindro(Inserto):
    nombre = "cilindro"
    rotulo = ("THE EJECTOR", "HOW IT PUSHES")

    def preparar(self):
        self.w_tres = self.palabra("threestage")
        self.w_tele = self.palabra("telescopic")
        self.w_tubo = [self.palabra("tube", i) for i in range(3)]

    def camara(self, r):
        sal = self.DUR - self.SALIDA
        return llaves([(0, (760, 540, 0.9)), (1.6, (720, 550, 1.0)), (self.w_tubo[0], (760, 560, 1.0)),
                       (self.w_tubo[2] + 0.9, (1180, 560, 0.84)), (sal, (1200, 560, 0.86)),
                       (self.DUR, (1500, 560, 1.25))], r)

    def salida_etapa(self, r, i):
        """Cuánto salió la etapa i (1 y 2; la 0 es fija)."""
        if i == 0:
            return 0.0
        t = self.w_tubo[i] - 0.15
        return SALE * entra_sale(tramo(r, t, t + 0.75))

    def dibujar(self, c, acento, r):
        kd = sale_expo(tramo(r, 0.8, 1.9))
        if kd <= 0:
            return
        # base fija a la izquierda (la caja del camión)
        c.poligono([(X0 - 70, CY - 160), (X0, CY - 160), (X0, CY + 160), (X0 - 70, CY + 160)], (40, 58, 84),
                   borde=GRIS, ancho=3, alfa=kd)
        for y in range(int(CY - 150), int(CY + 160), 26):
            c.linea([(X0 - 70, y + 20), (X0 - 50, y)], GRIS, 2, alfa=kd)
        x_ini, x_fin = X0, X1
        punta = X1
        for i, h in enumerate(ALTOS):
            s = self.salida_etapa(r, 1) + (self.salida_etapa(r, 2) if i == 2 else 0)
            a = x_ini + 16 * i + (s if i else 0)
            b = X1 + s
            punta = b
            ki = tramo(kd, i * 0.2, i * 0.2 + 0.6)
            if ki <= 0:
                continue
            pts = [(a, CY - h / 2), (b, CY - h / 2), (b, CY + h / 2), (a, CY + h / 2)]
            c.poligono(pts, mezcla(FONDO_2, CIAN, 0.1 + 0.12 * i), alfa=ki)
            marca = tramo(r, self.w_tubo[i] - 0.1, self.w_tubo[i] + 0.3) * (1 - tramo(r, self.w_tubo[i] + 0.9,
                                                                                   self.w_tubo[i] + 1.4))
            c.linea(pts + [pts[0]], mezcla(CIAN, NARANJA, marca), 4, ki)
            if marca > 0:
                acento.linea(pts + [pts[0]], NARANJA, 5, alfa=marca)
            # aceite: rayado fino dentro de cada etapa
            for x in range(int(a) + 30, int(b) - 10, 40):
                c.linea([(x, CY - h / 2 + 8), (x - 14, CY - h / 2 + 22)], (70, 110, 150), 2, alfa=0.6 * ki)
            # etiqueta de cada etapa, pegada a su tubo
            ke = sale_atras(tramo(r, self.w_tubo[i], self.w_tubo[i] + 0.5), 1.4)
            if ke > 0:
                xm = (max(a, X1 + (s - SALE if i else 0)) + b) / 2 if i else (a + b) / 2
                y = CY - ALTOS[0] / 2 - 50 - 0 * i if i == 0 else CY + ALTOS[0] / 2 + 40 + 0 * i
                acento.circulo((xm, y), 22 * ke, NARANJA)
                acento.texto((xm, y + 2), str(i + 1), "Roboto.ttf", 26 * ke, "Bold", FONDO_2, "mm")
        # vástago y placa expulsora en la punta
        if kd > 0.5:
            al = tramo(kd, 0.5, 1)
            c.poligono([(punta, CY - 240), (punta + 46, CY - 240), (punta + 46, CY + 240), (punta, CY + 240)],
                       mezcla(FONDO_2, BLANCO, 0.15), borde=BLANCO, ancho=3, alfa=al)
            for j in range(4):
                y = CY - 240 + 60 + j * 120
                c.linea([(punta + 10, y), (punta + 36, y)], GRIS, 3, alfa=al)
        # flechas de empuje mientras sale
        if self.w_tubo[1] - 0.2 < r < self.w_tubo[2] + 0.9:
            for j in range(3):
                x = punta + 70 + ((r * 160 + j * 50) % 150)
                c.linea([(x, CY - 24), (x + 24, CY), (x, CY + 24)], NARANJA, 5, alfa=0.8)
        # textos
        c.texto_mascara((X1 + 60, CY - 330), "3-STAGE TELESCOPIC CYLINDER", "Merriweather.ttf", 50, "Black", BLANCO,
                        r, self.w_tres, dur=0.9, escalon=0.06, ancla="m")
        c.texto_mascara((X1 + 60, CY - 280), "A TUBE, INSIDE A TUBE, INSIDE A TUBE", "Roboto.ttf", 28, "Bold", CIAN,
                        r, self.w_tubo[0], dur=0.8, ancla="m")
        kx = sale_expo(tramo(r, self.w_tubo[2] + 0.4, self.w_tubo[2] + 1.1))
        if kx > 0:
            c.texto_mascara((punta + 80, CY + 300), "PUSHES THE EJECTOR PANEL", "Roboto.ttf", 30, "Bold", NARANJA, r,
                            self.w_tubo[2] + 0.4, dur=0.7)


if __name__ == "__main__":
    correr(Cilindro)
