"""Inserto 2D "serio" (sobrio: sin naranja, sin rebotes): 'In one year, a single British waste company found a
hundred and seventy-five people sleeping in its bins. In the U.K., at least eleven people died this way in five
years.'  (Biffa, año fiscal 2015; Waste Dive, 2017)
Momentos: 1) 175 puntos se llenan en filas  2) se apagan y se van; quedan 11 círculos vacíos: al menos 11 muertes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inserto_base import Inserto, correr, llaves  # noqa: E402
from motion2d import BLANCO, CIAN, GRIS, entra_sale, lerp, sale_expo, tramo  # noqa: E402

COLS, FILAS, PASO = 25, 7, 34
X0, Y0 = 960 - (COLS - 1) * PASO / 2, 470.0


class Serio(Inserto):
    nombre = "serio"
    rotulo = ("THE SERIOUS PART", "WHAT ACTUALLY HAPPENS")

    def preparar(self):
        self.w_175 = self.palabra("hundred")
        self.w_uk = self.palabra("UK")
        self.w_11 = self.palabra("eleven")
        self.w_died = self.palabra("died")

    def camara(self, r):
        sal = self.DUR - self.SALIDA
        return llaves([(0, (960, 520, 0.92)), (1.8, (960, 530, 1.0)), (self.w_uk, (960, 540, 1.03)),
                       (self.w_11 + 0.6, (960, 600, 1.06)), (sal, (960, 600, 1.08)), (self.DUR, (960, 560, 1.3))], r)

    def dibujar(self, c, acento, r):
        sale = entra_sale(tramo(r, self.w_uk - 0.4, self.w_uk + 0.6))
        # 1) 175 puntos, en orden de lectura, mientras se dice el número
        if sale < 1:
            for i in range(175):
                f, k = divmod(i, COLS)
                paso = (self.w_175 + 0.2 - 1.2) / 175
                ki = tramo(r, 1.2 + i * paso, 1.5 + i * paso)
                if ki <= 0:
                    continue
                p = (X0 + k * PASO, Y0 + f * PASO - 60 * sale)
                c.circulo(p, 9 * sale_expo(ki), BLANCO, alfa=(1 - sale) * 0.9)
            c.texto_mascara((960, Y0 - 90), "175", "Merriweather.ttf", 110, "Black", BLANCO, r, self.w_175, dur=0.9,
                            ancla="m", salida=self.w_uk - 0.4)
            c.texto_mascara((960, Y0 + FILAS * PASO + 40), "PEOPLE FOUND SLEEPING IN BINS", "Roboto.ttf", 34, "Bold",
                            BLANCO, r, self.w_175 + 0.6, dur=0.9, ancla="m", salida=self.w_uk - 0.4)
            c.texto_mascara((960, Y0 + FILAS * PASO + 85), "ONE UK WASTE COMPANY · ONE YEAR", "Roboto.ttf", 26,
                            "Regular", GRIS, r, self.w_175 + 0.9, dur=0.9, ancla="m", salida=self.w_uk - 0.4)
        # 2) once círculos vacíos, uno tras otro (sin efectos)
        if r > self.w_11 - 0.4:
            for i in range(11):
                ki = sale_expo(tramo(r, self.w_11 - 0.3 + i * 0.09, self.w_11 + 0.4 + i * 0.09))
                x = 960 + (i - 5) * 64
                c.circulo((x, 560), 18 * lerp(0.6, 1, ki), None, borde=BLANCO, ancho=3, alfa=ki)
            c.texto_mascara((960, 470), "AT LEAST 11 DEATHS", "Merriweather.ttf", 64, "Black", BLANCO, r,
                            self.w_11, dur=0.9, ancla="m")
            c.texto_mascara((960, 660), "UNITED KINGDOM · FIVE YEARS", "Roboto.ttf", 30, "Bold", CIAN, r,
                            self.w_died, dur=0.9, ancla="m")
            c.texto_mascara((960, 720), "Biffa (FY2015) · Waste Dive, 2017", "Roboto.ttf", 22, "Regular", GRIS, r,
                            self.w_died + 0.4, dur=0.8, ancla="m")


if __name__ == "__main__":
    correr(Serio)
