"""Inserto 2D "sobrevivió": 'And the man I promised you? In 2015, in California, a man went through two compaction
cycles. And survived. So it is possible. Unfortunately, it is not a plan.'  (Waste Dive, 2017)
Momentos: 1) 2015 · CALIFORNIA  2) dos cronómetros de ciclo que se llenan uno tras otro  3) SURVIVED
4) la cámara baja: POSSIBLE (palomita) / A PLAN (tachado).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inserto_base import Inserto, correr, llaves  # noqa: E402
from motion2d import BLANCO, CIAN, GRIS, NARANJA, lerp, sale_atras, sale_expo, tramo  # noqa: E402

ROJO = (235, 80, 60)
ANILLOS = [(780.0, 560.0), (1140.0, 560.0)]
RAD = 120.0


class Sobrevivio(Inserto):
    nombre = "sobrevivio"
    rotulo = ("THE MAN I PROMISED YOU", "CALIFORNIA, 2015")
    SALIDA = 1.1

    def preparar(self):
        self.w_2015 = self.palabra("2015")
        self.w_cal = self.palabra("california")
        self.w_two = self.palabra("two")
        self.w_surv = self.palabra("survived")
        self.w_pos = self.palabra("possible")
        self.w_plan = self.palabra("not")      # se tacha en "not"

    def camara(self, r):
        sal = self.DUR - self.SALIDA
        return llaves([(0, (960, 480, 0.9)), (1.6, (960, 500, 1.0)), (self.w_two, (960, 540, 1.02)),
                       (self.w_surv + 0.5, (960, 580, 1.0)), (self.w_pos - 0.1, (960, 820, 1.0)),
                       (sal, (960, 840, 1.03)), (self.DUR, (960, 820, 1.35))], r)

    def dibujar(self, c, acento, r):
        c.texto_mascara((960, 300), "2015", "Merriweather.ttf", 120, "Black", BLANCO, r, self.w_2015, dur=0.9,
                        ancla="m", salida=self.w_surv + 0.3)
        c.texto_mascara((960, 360), "CALIFORNIA", "Roboto.ttf", 36, "Bold", CIAN, r, self.w_cal, dur=0.8, ancla="m",
                        salida=self.w_surv + 0.3)
        # dos ciclos, uno tras otro
        for i, cen in enumerate(ANILLOS):
            ka = sale_expo(tramo(r, self.w_two - 0.3 + i * 0.25, self.w_two + 0.5 + i * 0.25))
            if ka <= 0:
                continue
            c.arco(cen, RAD, -90, -90 + 360 * ka, CIAN, 6)
            t0 = self.w_two + 0.2 + i * 0.75
            kl = sale_expo(tramo(r, t0, t0 + 0.8))
            if kl > 0:
                acento.arco(cen, RAD - 28, -90, -90 + 360 * kl, NARANJA, 22)
            c.texto_mascara((cen[0], cen[1] + 16), f"CYCLE {i + 1}", "Roboto.ttf", 30, "Bold", BLANCO, r,
                            self.w_two + i * 0.25, dur=0.7, ancla="m")
        # SURVIVED: una línea une los dos ciclos y sale la palabra
        ks = sale_expo(tramo(r, self.w_surv - 0.2, self.w_surv + 0.5))
        if ks > 0:
            y = 560 + RAD + 50
            c.linea([(ANILLOS[0][0], y), (lerp(ANILLOS[0][0], ANILLOS[1][0], ks), y)], BLANCO, 4)
            c.texto_mascara((960, y + 80), "SURVIVED", "Merriweather.ttf", 72, "Black", BLANCO, r, self.w_surv,
                            dur=0.8, ancla="m")
            c.texto_mascara((960, y + 120), "Waste Dive, 2017", "Roboto.ttf", 22, "Regular", GRIS, r,
                            self.w_surv + 0.4, dur=0.7, ancla="m")
        # posible, sí; un plan, no
        y = 930.0
        kp = sale_atras(tramo(r, self.w_pos, self.w_pos + 0.5), 1.4)
        if kp > 0:
            c.texto_mascara((900, y), "POSSIBLE", "Merriweather.ttf", 60, "Black", BLANCO, r, self.w_pos - 0.1,
                            dur=0.7, ancla="r")
            kc = sale_expo(tramo(r, self.w_pos + 0.2, self.w_pos + 0.7))
            acento.linea([(940, y - 26), (960, y - 6), (1000, y - 50)], CIAN, 8, kc)
        kn = tramo(r, self.w_plan - 0.6, self.w_plan + 0.1)
        if kn > 0:
            c.texto_mascara((900, y + 90), "A PLAN", "Merriweather.ttf", 60, "Black", GRIS, r, self.w_plan - 0.6,
                            dur=0.7, ancla="r")
            kx = sale_expo(tramo(r, self.w_plan, self.w_plan + 0.5))
            acento.linea([(940, y + 44), (990, y + 94)], ROJO, 8, kx)
            acento.linea([(990, y + 44), (940, y + 94)], ROJO, 8, sale_expo(tramo(r, self.w_plan + 0.15,
                                                                                    self.w_plan + 0.6)))
            acento.linea([(660, y + 68), (900, y + 68)], ROJO, 5, kx)


if __name__ == "__main__":
    correr(Sobrevivio)
