"""Inserto 2D "el ciclo": 'A full packing cycle takes about fifteen to seventeen seconds. And it happens in
four moves.'  Momentos: 1) un cronómetro (anillo) se dibuja y se llena: 15-17 s  2) el anillo se parte en
4 sectores que se separan (empujados uno por otro), con el nombre de cada movimiento  3) la cámara se mete
al sector 1 y se abre el 3D del movimiento uno.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inserto_base import Inserto, correr  # noqa: E402
from motion2d import (BLANCO, CIAN, FONDO_2, GRIS, NARANJA, entra_sale, lerp, mezcla,  # noqa: E402
                      sale_atras, sale_expo, tramo)

CX, CY, RAD = 960.0, 560.0, 300.0
MOVS = ["UP & OVER", "DOWN", "SWEEP", "PACK"]


class Ciclo(Inserto):
    nombre = "ciclo"
    rotulo = ("CHAPTER 2", "THE PACKING CYCLE")

    def preparar(self):
        self.w_quince = self.palabra("fifteen")
        self.w_seg = self.palabra("seconds")
        self.w_four = self.palabra("four")
        self.w_moves = self.palabra("moves")

    def camara(self, r):
        sal = self.DUR - self.SALIDA
        llaves = [(0, (CX, CY, 0.8)), (1.4, (CX, CY, 0.86)), (self.w_seg + 0.6, (CX + 20, CY - 10, 1.0)),
                  (self.w_four - 0.2, (CX - 10, CY, 1.03)), (sal, (CX, CY + 10, 0.9)),
                  (self.DUR, (CX - 180, CY - 170, 1.6))]
        for (ta, a), (tb, b) in zip(llaves, llaves[1:]):
            if r <= tb:
                k = entra_sale(tramo(r, ta, tb))
                return tuple(lerp(a[i], b[i], k) for i in range(3))
        return llaves[-1][1]

    def dibujar(self, c, acento, r):
        kd = sale_expo(tramo(r, 0.9, 2.0))                   # el anillo se dibuja
        separa = entra_sale(tramo(r, self.w_four, self.w_four + 0.9))
        if kd <= 0:
            return
        # marcas de reloj (60, las de 5 más largas) que aparecen en cadena tras la línea
        for i in range(60):
            ki = tramo(kd, i / 70, i / 70 + 0.15)
            if ki <= 0 or separa > 0.2:
                continue
            a = math.radians(-90 + i * 6)
            l = 26 if i % 5 == 0 else 12
            p1 = (CX + (RAD + 18) * math.cos(a), CY + (RAD + 18) * math.sin(a))
            p2 = (CX + (RAD + 18 + l * ki) * math.cos(a), CY + (RAD + 18 + l * ki) * math.sin(a))
            c.linea([p1, p2], CIAN if i % 5 else BLANCO, 3, alfa=1 - separa * 5)
        # cuatro sectores: juntos son el anillo; en "four" se separan hacia afuera (cada uno empuja al siguiente)
        lleno = sale_expo(tramo(r, self.w_quince - 0.2, self.w_seg + 0.6))
        for j in range(4):
            kj = entra_sale(tramo(r, self.w_four + j * 0.12, self.w_four + 0.7 + j * 0.12))
            mid = math.radians(-45 + j * 90)
            off = 46 * kj
            cen = (CX + off * math.cos(mid), CY + off * math.sin(mid))
            a0, a1 = -90 + j * 90 + 4 * kj, -90 + (j + 1) * 90 - 4 * kj
            # trazo del anillo (se dibuja en orden: el sector j cuando la línea llega a él)
            kj_d = tramo(kd, j / 4, (j + 1) / 4)
            if kj_d > 0:
                c.arco(cen, RAD, a0, lerp(a0, a1, kj_d), CIAN, 6)
            # relleno naranja del cronómetro (el tiempo que pasa)
            fr = tramo(lleno, j / 4, (j + 1) / 4)
            if fr > 0:
                acento.arco(cen, RAD - 34, a0, lerp(a0, a1, fr), mezcla(NARANJA, (255, 190, 90), kj), 26)
            # número y nombre de cada movimiento
            kn = sale_atras(tramo(r, self.w_moves + 0.1 + j * 0.28, self.w_moves + 0.6 + j * 0.28), 1.4)
            if kn > 0:
                pn = (cen[0] + (RAD + 95) * math.cos(mid), cen[1] + (RAD + 95) * math.sin(mid))
                acento.circulo(pn, 34 * kn, NARANJA)
                acento.texto((pn[0], pn[1] + 2), str(j + 1), "Roboto.ttf", 38 * kn, "Bold", FONDO_2, "mm")
                lado = 1 if math.cos(mid) > 0 else -1
                c.texto_mascara((pn[0] + lado * 56, pn[1] + 14), MOVS[j], "Roboto.ttf", 36, "Bold", BLANCO, r,
                                self.w_moves + 0.2 + j * 0.28, dur=0.7, ancla="l" if lado > 0 else "r")
        # aguja del cronómetro
        if r > self.w_quince - 0.3 and separa < 1:
            a = math.radians(-90 + 360 * lleno)
            p0 = (CX + (RAD - 70) * math.cos(a), CY + (RAD - 70) * math.sin(a))
            p1 = (CX + (RAD + 6) * math.cos(a), CY + (RAD + 6) * math.sin(a))
            acento.linea([p0, p1], BLANCO, 6, alfa=1 - separa)
            acento.circulo(p1, 10, BLANCO, alfa=1 - separa)
        # el número del centro
        ks = 1 - entra_sale(tramo(r, self.w_four - 0.1, self.w_four + 0.4))
        if ks > 0:
            c.texto_mascara((CX, CY + 40), "15–17", "Merriweather.ttf", 150, "Black", BLANCO, r, self.w_quince,
                            dur=0.8, escalon=0.1, ancla="m", salida=self.w_four - 0.1)
            c.texto_mascara((CX, CY + 105), "SECONDS", "Roboto.ttf", 40, "Bold", CIAN, r, self.w_seg, dur=0.7,
                            ancla="m", salida=self.w_four - 0.05)
        kc = sale_expo(tramo(r, self.w_four + 0.3, self.w_four + 1.1))
        if kc > 0:
            c.texto_mascara((CX, CY + 30), "4", "Merriweather.ttf", 170, "Black", NARANJA, r, self.w_four + 0.25,
                            dur=0.8, ancla="m")
            c.texto_mascara((CX, CY + 85), "MOVES", "Roboto.ttf", 36, "Bold", GRIS, r, self.w_four + 0.45,
                            dur=0.7, ancla="m")


if __name__ == "__main__":
    correr(Ciclo)
