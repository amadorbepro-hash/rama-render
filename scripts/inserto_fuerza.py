"""Inserto 2D "la fuerza": 'Honest answer: the manufacturers don't publish a total force. They publish density.
A cubic yard of loose household trash weighs about two hundred fifty to three hundred pounds.'
Momentos (encadenados): 1) hoja de especificaciones: FORCE se tacha, DENSITY se subraya
2) el subrayado se dobla y se vuelve la arista de un cubo (1 yd³) que se llena de bolsas
3) el cubo cae en una báscula que cuenta hasta 250-300 lb.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inserto_base import Inserto, correr  # noqa: E402
from motion2d import (BLANCO, CIAN, FONDO_2, GRIS, NARANJA, entra, entra_sale, lerp,  # noqa: E402
                      mezcla, sale_expo, tramo)

HOJA = (560.0, 540.0)          # centro de la hoja
CUBO = (1380.0, 560.0)         # centro del cubo
LADO = 300.0


def iso(c, x, y, z, k=LADO):
    """Punto isométrico de un cubo de lado k con centro c (x, y, z de -0.5 a 0.5)."""
    return (c[0] + (x - y) * k * 0.82, c[1] + (x + y) * k * 0.42 - z * k * 0.95)


class Fuerza(Inserto):
    nombre = "fuerza"
    rotulo = ("HOW HARD DOES IT SQUEEZE?", "THE SPEC SHEET")
    SALIDA = 1.2

    def preparar(self):
        self.w_force = self.palabra("force")
        self.w_dens = self.palabra("density")
        self.w_cubic = self.palabra("cubic")
        self.w_two = self.palabra("two")
        self.w_pounds = self.palabra("pounds")
        rnd = random.Random(3)
        self.bolsas = [(rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(-0.45, 0.35),
                        rnd.uniform(26, 44), rnd.random()) for _ in range(26)]
        self.bolsas.sort(key=lambda b: b[2])

    def camara(self, r):
        sal = self.DUR - self.SALIDA
        ll = [(0, (700, 540, 0.85)), (1.6, (640, 540, 1.0)), (self.w_dens + 0.3, (720, 545, 1.03)),
              (self.w_cubic + 0.6, (1260, 600, 1.0)), (sal, (1290, 620, 1.04)), (self.DUR, (1380, 560, 1.4))]
        for (ta, a), (tb, b) in zip(ll, ll[1:]):
            if r <= tb:
                k = entra_sale(tramo(r, ta, tb))
                return tuple(lerp(a[i], b[i], k) for i in range(3))
        return ll[-1][1]

    def dibujar(self, c, acento, r):
        # 1) la hoja de especificaciones
        kh = sale_expo(tramo(r, 0.9, 1.8))
        sale = 1 - entra_sale(tramo(r, self.w_cubic + 0.4, self.w_cubic + 1.2))
        if kh > 0 and sale > 0:
            x0, y0, w, h = HOJA[0] - 300, HOJA[1] - 360, 600, 720
            y_off = (1 - kh) * 60
            c.poligono([(x0, y0 + y_off), (x0 + w, y0 + y_off), (x0 + w, y0 + h + y_off), (x0, y0 + h + y_off)],
                       FONDO_2, borde=CIAN, ancho=3, alfa=kh * sale)
            c.texto_mascara((x0 + 40, y0 + 80), "SPEC SHEET", "Roboto.ttf", 30, "Bold", CIAN, r, 1.1, dur=0.7,
                            salida=self.w_cubic + 0.4)
            c.texto_mascara((x0 + 40, y0 + 140), "Rear loader · 25 yd³", "Merriweather.ttf", 40, "Black", BLANCO,
                            r, 1.25, dur=0.7, salida=self.w_cubic + 0.4)
            filas = [("BODY", "13–25 yd³"), ("CYCLE", "15–17 s"), ("PRESSURE", "2,750 psi"), ("FORCE", "?"),
                     ("DENSITY", "up to 1,000 lb/yd³")]
            for i, (a, b) in enumerate(filas):
                y = y0 + 250 + i * 92
                t0 = 1.5 + i * 0.18
                c.linea([(x0 + 40, y + 26), (x0 + w - 40, y + 26)], (50, 76, 108), 2,
                        sale_expo(tramo(r, t0, t0 + 0.6)), alfa=sale)
                color = NARANJA if a == "DENSITY" else BLANCO
                c.texto_mascara((x0 + 40, y), a, "Roboto.ttf", 30, "Bold", GRIS if a != "DENSITY" else NARANJA, r,
                                t0, dur=0.6, salida=self.w_cubic + 0.4)
                c.texto_mascara((x0 + w - 40, y), b, "Roboto.ttf", 30, "Bold", color, r, t0 + 0.1, dur=0.6,
                                ancla="r", salida=self.w_cubic + 0.4)
            # FORCE: se tacha
            kt = sale_expo(tramo(r, self.w_force, self.w_force + 0.5))
            y = y0 + 250 + 3 * 92 - 10
            if kt > 0:
                acento.linea([(x0 + 30, y), (x0 + w - 30, y)], (235, 80, 60), 6, kt, alfa=sale)
                c.texto_mascara((x0 + w + 30, y + 10), "NOT PUBLISHED", "Roboto.ttf", 26, "Bold", (235, 80, 60), r,
                                self.w_force + 0.3, dur=0.6, salida=self.w_cubic + 0.4)
        # DENSITY: subrayado que se dobla en la arista del cubo (encadenado)
        ku = sale_expo(tramo(r, self.w_dens, self.w_dens + 0.6))
        kv = entra_sale(tramo(r, self.w_cubic - 0.2, self.w_cubic + 0.6))
        yd = HOJA[1] - 360 + 250 + 4 * 92 + 34
        if ku > 0:
            a = (HOJA[0] - 260, yd)
            b = (lerp(HOJA[0] - 260, HOJA[0] + 260, ku), yd)
            a2, b2 = iso(CUBO, -0.5, 0.5, -0.5), iso(CUBO, 0.5, 0.5, -0.5)
            acento.linea([lerp2(a, a2, kv), lerp2(b, b2, kv)], NARANJA, 6)
        # 2) el cubo de 1 yd³ que se dibuja desde esa arista
        kc = tramo(r, self.w_cubic + 0.4, self.w_cubic + 1.4)
        if kc > 0:
            v = {(x, y, z): iso(CUBO, x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)}
            aristas = [((-0.5, 0.5, -0.5), (-0.5, -0.5, -0.5)), ((0.5, 0.5, -0.5), (0.5, -0.5, -0.5)),
                       ((-0.5, -0.5, -0.5), (0.5, -0.5, -0.5))]
            aristas += [((x, y, -0.5), (x, y, 0.5)) for x in (-0.5, 0.5) for y in (-0.5, 0.5)]
            aristas += [((-0.5, 0.5, 0.5), (0.5, 0.5, 0.5)), ((-0.5, -0.5, 0.5), (0.5, -0.5, 0.5)),
                        ((-0.5, 0.5, 0.5), (-0.5, -0.5, 0.5)), ((0.5, 0.5, 0.5), (0.5, -0.5, 0.5))]
            caida = self.caida(r)
            for i, (p, q) in enumerate(aristas):
                ki = sale_expo(tramo(kc, i / 14, i / 14 + 0.4))
                a, b = v[p], v[q]
                c.linea([(a[0], a[1] + caida), (lerp(a[0], b[0], ki), lerp(a[1], b[1], ki) + caida)], CIAN, 4)
            # bolsas que caen adentro, una tras otra
            for j, (bx, by, bz, br, tono) in enumerate(self.bolsas):
                kb = tramo(r, self.w_cubic + 0.9 + j * 0.05, self.w_cubic + 1.3 + j * 0.05)
                if kb <= 0:
                    continue
                p = iso(CUBO, bx, by, lerp(1.2, bz, entra(kb)))
                col = mezcla((60, 70, 80), (110, 125, 140), tono) if j % 5 else mezcla(NARANJA, (120, 80, 40), 0.6)
                # bolsa: mancha irregular con su nudo arriba
                n = 10
                pts = [(p[0] + br * (1 + 0.16 * math.sin(3 * i + tono * 9)) * math.cos(2 * math.pi * i / n),
                        p[1] + caida + br * 0.86 * (1 + 0.16 * math.cos(2 * i + tono * 7)) * math.sin(2 * math.pi * i / n))
                       for i in range(n)]
                c.poligono(pts, col, borde=(20, 28, 40), ancho=2)
                c.poligono([(p[0] - 7, p[1] + caida - br * 0.8), (p[0] + 7, p[1] + caida - br * 0.8),
                            (p[0], p[1] + caida - br * 1.15)], mezcla(col, BLANCO, 0.25))
            c.texto_mascara((CUBO[0], CUBO[1] - 330 + caida), "1 CUBIC YARD", "Roboto.ttf", 34, "Bold", CIAN, r,
                            self.w_cubic + 0.6, dur=0.7, ancla="m")
            c.texto_mascara((CUBO[0], CUBO[1] - 290 + caida), "LOOSE HOUSEHOLD TRASH", "Roboto.ttf", 24, "Regular",
                            GRIS, r, self.w_cubic + 0.8, dur=0.7, ancla="m")
        # 3) la báscula: aparece debajo, el cubo cae y el número cuenta
        ks = sale_expo(tramo(r, self.w_two - 1.0, self.w_two - 0.3))
        if ks > 0:
            y = CUBO[1] + LADO * 0.42 + LADO * 0.47 + 26
            ancho = 380 * ks
            c.poligono([(CUBO[0] - ancho, y), (CUBO[0] + ancho, y), (CUBO[0] + ancho - 20, y + 30),
                        (CUBO[0] - ancho + 20, y + 30)], mezcla(FONDO_2, CIAN, 0.25), borde=BLANCO, ancho=3)
            c.linea([(CUBO[0], y + 30), (CUBO[0], y + 110)], GRIS, 14, ks)
            c.poligono([(CUBO[0] - 200, y + 110), (CUBO[0] + 200, y + 110), (CUBO[0] + 200, y + 230),
                        (CUBO[0] - 200, y + 230)], FONDO_2, borde=CIAN, ancho=3, alfa=ks)
            kn = entra_sale(tramo(r, self.w_two, self.w_two + 0.75))
            if r > self.w_two - 0.1:
                txt = f"{int(lerp(0, 250, kn)):,}" + ("–300" if kn >= 1 else "")
                acento.texto((CUBO[0] + 10, y + 192), txt, "Merriweather.ttf", 76, "Black", NARANJA, "ms")
                c.texto((CUBO[0], y + 222), "LB", "Roboto.ttf", 26, "Bold", BLANCO, "ms")
            if kn >= 1:
                kr = tramo(r, self.w_two + 0.75, self.w_two + 1.4)
                if kr < 1:
                    acento.circulo((CUBO[0], y + 170), 120 + 200 * sale_expo(kr), None, borde=NARANJA, ancho=4,
                                   alfa=1 - kr)

    def caida(self, r):
        """El cubo baja y rebota un poco al llegar a la báscula."""
        k = tramo(r, self.w_two - 0.35, self.w_two + 0.05)
        if k <= 0:
            return 0.0
        rb = tramo(r, self.w_two + 0.05, self.w_two + 0.5)
        return 40 * entra(k) - 10 * math.sin(math.pi * rb) * (1 - rb)


def lerp2(p, q, k):
    return (lerp(p[0], q[0], k), lerp(p[1], q[1], k))


if __name__ == "__main__":
    correr(Fuerza)
