"""Inserto 2D "la báscula": 'And the truck itself weighs forty to sixty thousand pounds. ... You do not.'
Momentos: 1) el camión se dibuja de perfil sobre una báscula  2) baja, pesa: 40,000-60,000 LB
3) la cámara se corre al personaje en su propia báscula chiquita: ~180 LB.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inserto_base import Inserto, correr, llaves  # noqa: E402
from motion2d import BLANCO, CIAN, FONDO_2, GRIS, NARANJA, entra, lerp, mezcla, sale_expo, tramo  # noqa: E402
from PIL import Image  # noqa: E402

PISO = 712.0
CAB = [(520, 650), (520, 480), (560, 430), (690, 430), (700, 470), (700, 650)]
VIDRIO = [(565, 450), (675, 450), (680, 520), (552, 520)]
CAJA = [(720, 650), (720, 380), (1330, 380), (1400, 430), (1400, 650)]
CHASIS = [(500, 650), (1420, 650)]
RUEDAS = [(620, 660), (1120, 660), (1250, 660)]
PERSONA = 1640.0


class Bascula(Inserto):
    nombre = "bascula"
    rotulo = ("FOR SCALE", "THE TRUCK ITSELF")

    def preparar(self):
        self.w_forty = self.palabra("forty")
        self.w_pounds = self.palabra("pounds")
        self.w_you = self.palabra("you")
        self.w_not = self.palabra("not")
        self.sprite = Image.open(self.base / "graficos_v2" / "sprites" / "parado_cel.png").convert("RGBA")

    def camara(self, r):
        sal = self.DUR - self.SALIDA
        return llaves([(0, (960, 520, 0.86)), (1.8, (960, 540, 0.98)), (self.w_you - 0.4, (1010, 560, 1.02)),
                       (self.w_not + 0.3, (1330, 600, 1.12)), (sal, (1350, 600, 1.15)),
                       (self.DUR, (1300, 560, 1.4))], r)

    def baja(self, r):
        k = tramo(r, self.w_forty - 0.6, self.w_forty - 0.1)
        rb = tramo(r, self.w_forty - 0.1, self.w_forty + 0.4)
        return -60 * (1 - entra(k)) + 8 * math.sin(math.pi * rb) * (1 - rb)

    def dibujar(self, c, acento, r):
        # báscula grande
        kb = sale_expo(tramo(r, 0.7, 1.5))
        hund = max(0.0, self.baja(r) + 60) / 60 * 6 if r > self.w_forty - 0.1 else 0
        if kb > 0:
            a = 520 * kb
            y = PISO + hund
            c.poligono([(960 - a, y), (960 + a, y), (960 + a - 20, y + 26), (960 - a + 20, y + 26)],
                       mezcla(FONDO_2, CIAN, 0.25), borde=BLANCO, ancho=3)
            c.linea([(960, y + 26), (960, y + 90)], GRIS, 14, kb)
            c.poligono([(700, PISO + 90), (1220, PISO + 90), (1220, PISO + 220), (700, PISO + 220)], FONDO_2,
                       borde=CIAN, ancho=3, alfa=kb)
        # el camión, de perfil, dibujado en cadena (cabina, caja, chasis, ruedas)
        dy = self.baja(r)
        mover = lambda pts: [(x, y + dy) for x, y in pts]  # noqa: E731
        k = [sale_expo(tramo(r, 1.0 + i * 0.3, 2.0 + i * 0.3)) for i in range(4)]
        if k[1] > 0.3:
            c.poligono(mover(CAJA), mezcla(FONDO_2, CIAN, 0.12), alfa=tramo(k[1], 0.3, 1))
            for x in range(780, 1330, 70):
                c.linea(mover([(x, 400), (x, 630)]), (60, 95, 130), 2, alfa=tramo(k[1], 0.3, 1))
        c.linea(mover(CAB + [CAB[0]]), CIAN, 4, k[0])
        c.linea(mover(VIDRIO + [VIDRIO[0]]), CIAN, 2, k[0])
        c.linea(mover(CAJA), CIAN, 4, k[1])
        c.linea(mover(CHASIS), BLANCO, 5, k[2])
        for i, (x, y) in enumerate(RUEDAS):
            kr = sale_expo(tramo(k[3], i * 0.2, i * 0.2 + 0.6))
            if kr > 0:
                c.circulo((x, y + dy), 52 * kr, (14, 22, 34), borde=CIAN, ancho=4)
                c.circulo((x, y + dy), 18 * kr, None, borde=GRIS, ancho=3)
        # lectura: cuenta hasta 40,000 y muestra el rango
        if r > self.w_forty - 0.15:
            kn = sale_expo(tramo(r, self.w_forty - 0.1, self.w_pounds - 0.2))
            txt = f"{int(lerp(0, 40000, kn) / 100) * 100:,}" + ("–60,000" if kn >= 0.999 else "")
            acento.texto((960, PISO + 182), txt, "Merriweather.ttf", 64 if kn < 0.999 else 54, "Black", NARANJA, "ms")
            c.texto((960, PISO + 212), "LB", "Roboto.ttf", 24, "Bold", BLANCO, "ms")
            kr = tramo(r, self.w_pounds - 0.2, self.w_pounds + 0.5)
            if 0 < kr < 1:
                acento.circulo((960, PISO + 155), 150 + 200 * sale_expo(kr), None, borde=NARANJA, ancho=4, alfa=1 - kr)
        # "You do not.": el personaje en su báscula chiquita, al lado
        kp = tramo(r, self.w_you - 0.3, self.w_you + 0.5)
        if kp > 0:
            ks = sale_expo(kp)
            c.poligono([(PERSONA - 90 * ks, PISO), (PERSONA + 90 * ks, PISO), (PERSONA + 80 * ks, PISO + 18),
                        (PERSONA - 80 * ks, PISO + 18)], mezcla(FONDO_2, CIAN, 0.25), borde=BLANCO, ancho=3)
            c.dibujo(self.sprite, (PERSONA, PISO), 165, alfa=entra(kp))
            c.poligono([(PERSONA - 80, PISO + 50), (PERSONA + 80, PISO + 50), (PERSONA + 80, PISO + 120),
                        (PERSONA - 80, PISO + 120)], FONDO_2, borde=CIAN, ancho=2, alfa=ks)
            c.linea([(PERSONA, PISO + 18), (PERSONA, PISO + 50)], GRIS, 8, ks)
            c.texto_mascara((PERSONA, PISO + 102), "~180", "Merriweather.ttf", 40, "Black", BLANCO, r,
                            self.w_not - 0.1, dur=0.6, ancla="m")
            c.texto_mascara((PERSONA, PISO - 200), "YOU", "Roboto.ttf", 34, "Bold", NARANJA, r, self.w_you,
                            dur=0.6, ancla="m")


if __name__ == "__main__":
    correr(Bascula)
