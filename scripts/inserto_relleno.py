"""Inserto 2D "el relleno": 'At the landfill, the whole load gets buried with everything else. Down there,
bacteria keep the trash at seventy-seven to a hundred and thirteen degrees Fahrenheit.'  (ATSDR)
Momentos: 1) corte del relleno: capas que se apilan; la carga cae y una capa de tierra la tapa
2) la cámara baja a la carga enterrada: bacterias  3) el termómetro sube: 77-113 °F.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inserto_base import Inserto, correr, llaves  # noqa: E402
from motion2d import (BLANCO, CIAN, FONDO_2, GRIS, NARANJA, entra, entra_sale, lerp, mezcla,  # noqa: E402
                      sale_expo, tramo)

FONDO_Y, TOP_Y = 900.0, 380.0
TIERRA = (96, 78, 58)
BASURA = (70, 82, 96)
TERMO = (1580.0, 300.0, 760.0)        # x, y de arriba, y de abajo
VERDE = (150, 230, 140)


def borde_x(y):
    u = (FONDO_Y - y) / (FONDO_Y - TOP_Y)
    return lerp(560, 380, u), lerp(1360, 1540, u)


def franja(y0, y1):
    a0, b0 = borde_x(y0)
    a1, b1 = borde_x(y1)
    return [(a0, y0), (b0, y0), (b1, y1), (a1, y1)]


class Relleno(Inserto):
    nombre = "relleno"
    rotulo = ("CHAPTER 4", "THE LANDFILL")

    def preparar(self):
        self.w_load = self.palabra("load")
        self.w_buried = self.palabra("buried")
        self.w_bact = self.palabra("bacteria")
        self.w_77 = self.palabra("seventyseven")
        rnd = random.Random(5)
        self.bichos = [(rnd.uniform(-130, 130), rnd.uniform(-22, 22), rnd.random() * 6.28) for _ in range(40)]
        self.bolsas = [(rnd.uniform(-150, 150), rnd.uniform(-18, 18), rnd.uniform(16, 26)) for _ in range(16)]

    def camara(self, r):
        sal = self.DUR - self.SALIDA
        return llaves([(0, (960, 560, 0.86)), (1.6, (960, 600, 0.95)), (self.w_buried + 0.4, (960, 600, 1.0)),
                       (self.w_bact + 0.6, (1300, 500, 1.2)), (sal, (1320, 500, 1.23)),
                       (self.DUR, (1000, 460, 1.6))], r)

    def dibujar(self, c, acento, r):
        kd = sale_expo(tramo(r, 0.8, 1.8))
        if kd <= 0:
            return
        # suelo y hueco
        c.linea([(160, TOP_Y), (380, TOP_Y)], CIAN, 4, kd)
        c.linea([(1540, TOP_Y), (1760, TOP_Y)], CIAN, 4, kd)
        c.linea([(380, TOP_Y), (560, FONDO_Y), (1360, FONDO_Y), (1540, TOP_Y)], CIAN, 5, kd)
        # capas viejas que se apilan (basura / tierra), en cadena
        for i in range(5):
            y1 = FONDO_Y - i * 80
            ki = sale_expo(tramo(r, 1.1 + i * 0.18, 1.6 + i * 0.18))
            if ki <= 0:
                continue
            col = TIERRA if i % 2 else BASURA
            c.poligono(franja(y1 - 80 * ki, y1), mezcla(FONDO_2, col, 0.6), borde=(40, 60, 84), ancho=2)
        # la carga del camión cae en la capa de arriba
        y_carga = FONDO_Y - 5 * 80 - 35
        for j, (bx, by, br) in enumerate(self.bolsas):
            kb = tramo(r, self.w_load - 0.5 + j * 0.03, self.w_load + 0.1 + j * 0.03)
            if kb <= 0:
                continue
            p = (960 + bx, y_carga + by + lerp(-420, 0, entra(kb)))
            col = mezcla(NARANJA, (120, 80, 40), 0.55) if j % 4 == 0 else mezcla(BASURA, BLANCO, 0.15)
            c.circulo(p, br, col, borde=(20, 28, 40), ancho=2)
        c.texto_mascara((960, y_carga - 120), "THE WHOLE LOAD", "Roboto.ttf", 30, "Bold", BLANCO, r,
                        self.w_load, dur=0.6, ancla="m", salida=self.w_buried + 0.2)
        # la capa de tierra que la tapa (entra desde la izquierda)
        kt = entra_sale(tramo(r, self.w_buried - 0.2, self.w_buried + 0.6))
        if kt > 0:
            y0, y1 = TOP_Y, y_carga - 38
            a0, b0 = borde_x(y0)
            a1, b1 = borde_x(y1)
            c.poligono([(a0, y0), (lerp(a0, b0, kt), y0), (lerp(a1, b1, kt), y1), (a1, y1)],
                       mezcla(FONDO_2, TIERRA, 0.7), borde=(120, 100, 76), ancho=3)
            c.texto_mascara((960, TOP_Y - 40), "BURIED", "Merriweather.ttf", 52, "Black", BLANCO, r, self.w_buried,
                            dur=0.7, ancla="m", salida=self.w_bact)
        # bacterias en la carga enterrada (lupa)
        kb = sale_expo(tramo(r, self.w_bact - 0.2, self.w_bact + 0.6))
        if kb > 0:
            c.circulo((960, y_carga), 190 * kb, None, borde=CIAN, ancho=3)
            for j, (bx, by, f) in enumerate(self.bichos):
                kj = tramo(kb, j / 50, j / 50 + 0.3)
                if kj <= 0:
                    continue
                p = (960 + bx * 1.15 + 5 * math.sin(r * 3 + f), y_carga + by * 3.2 + 5 * math.cos(r * 2.6 + f))
                acento.circulo(p, 5 * kj, VERDE)
            c.texto_mascara((960, y_carga + 240), "BACTERIA", "Roboto.ttf", 30, "Bold", VERDE, r,
                            self.w_bact + 0.1, dur=0.6, ancla="m")
        # termómetro
        kq = sale_expo(tramo(r, self.w_bact, self.w_bact + 0.8))
        if kq > 0:
            x, ya, yb = TERMO
            c.poligono([(x - 22, ya), (x + 22, ya), (x + 22, yb), (x - 22, yb)], FONDO_2, borde=BLANCO, ancho=3,
                       alfa=kq)
            c.circulo((x, yb + 30), 44 * kq, FONDO_2, borde=BLANCO, ancho=3)
            nivel = 0.62 * entra_sale(tramo(r, self.w_bact + 0.3, self.w_77 + 0.4))
            nivel += 0.24 * entra_sale(tramo(r, self.w_77 + 0.4, self.w_77 + 1.6))
            acento.circulo((x, yb + 30), 32 * kq, NARANJA)
            if nivel > 0:
                yn = lerp(yb, ya, nivel)
                acento.poligono([(x - 12, yb), (x + 12, yb), (x + 12, yn), (x - 12, yn)], NARANJA)
            for u in (0.62, 0.86):
                y = lerp(yb, ya, u)
                c.linea([(x + 22, y), (x + 50, y)], BLANCO, 3, alfa=kq)
            ym = lerp(yb, ya, 0.74)
            c.texto_mascara((x + 70, ym + 20), "77–113 °F", "Merriweather.ttf", 56, "Black", BLANCO, r, self.w_77,
                            dur=0.8, ancla="l")
            c.texto_mascara((x + 70, ym + 66), "25–45 °C", "Roboto.ttf", 30, "Bold", CIAN, r, self.w_77 + 0.3, dur=0.7,
                            ancla="l")
            c.texto_mascara((x + 70, ym + 106), "ATSDR", "Roboto.ttf", 22, "Regular", GRIS, r, self.w_77 + 0.6,
                            dur=0.6, ancla="l")


if __name__ == "__main__":
    correr(Relleno)
