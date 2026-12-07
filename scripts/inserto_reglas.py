"""Inserto 2D "las reglas": 'Some safety rules go further. If the controls are let go, the panel has to stop
short of any pinch point, between six and sixteen inches away. Safety guidelines also say no one should ever
ride in the hopper.'  (Ontario, guía de equipo compactador; NIOSH 97-110 / ANSI Z245.1)
Momentos (encadenados): 1) corte de la tolva: el panel baja hacia el filo (punto de pellizco)
2) se suelta el control -> el panel frena antes del filo; cota 6-16 in  3) la cámara baja a la tolva: el
personaje, y un círculo de prohibido que se dibuja: NO ONE RIDES IN THE HOPPER.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from inserto_base import Inserto, correr  # noqa: E402
from motion2d import (BLANCO, CIAN, FONDO_2, GRIS, NARANJA, entra, entra_sale, lerp,  # noqa: E402
                      mezcla, sale_atras, sale_expo, tramo)
from PIL import Image  # noqa: E402

PISO_Y, FILO = 760.0, (1180.0, 700.0)        # piso de la tolva y filo (punto de pellizco)
PANEL_X0, PANEL_X1 = 760.0, 1150.0
TOPE = FILO[1] - 130                         # donde frena el borde del panel (6-16 in antes)
ROJO = (235, 80, 60)


class Reglas(Inserto):
    nombre = "reglas"
    rotulo = ("SAFETY RULES", "WHAT THE RULES SAY")

    def preparar(self):
        self.w_go = self.palabra("go", 1)          # "let go"
        self.w_stop = self.palabra("stop")
        self.w_six = self.palabra("six")
        self.w_ride = self.palabra("ride")
        self.w_guias = self.palabra("guidelines")
        self.w_no = self.palabra("no")
        self.sprite = Image.open(self.base / "graficos_v2" / "sprites" / "asomado_cel.png").convert("RGBA")

    def camara(self, r):
        sal = self.DUR - self.SALIDA
        ll = [(0, (900, 520, 0.95)), (1.6, (900, 520, 1.02)), (self.w_six, (930, 560, 1.1)),
              (self.w_guias - 0.3, (940, 570, 1.12)), (self.w_no + 0.2, (1820, 800, 1.0)),
              (sal, (1840, 790, 1.04)), (self.DUR, (1820, 760, 1.35))]
        for (ta, a), (tb, b) in zip(ll, ll[1:]):
            if r <= tb:
                k = entra_sale(tramo(r, ta, tb))
                return tuple(lerp(a[i], b[i], k) for i in range(3))
        return ll[-1][1]

    def borde_panel(self, r):
        """Altura del borde de abajo del panel: baja, y al soltar el control frena (desacelera) antes del filo."""
        y0 = 300.0
        if r < 1.6:
            return y0
        if r < self.w_go:      # baja a velocidad constante
            return lerp(y0, TOPE - 60, tramo(r, 1.6, self.w_go))
        return lerp(TOPE - 60, TOPE, sale_expo(tramo(r, self.w_go, self.w_go + 0.7)))

    def dibujar(self, c, acento, r):
        k = [sale_expo(tramo(r, 0.8 + i * 0.22, 1.7 + i * 0.22)) for i in range(4)]
        # corte de la tolva: piso, pared de atrás y el filo (se dibujan en cadena)
        piso = [(560, 380), (560, PISO_Y - 60), (620, PISO_Y), (1100, PISO_Y), (FILO[0], FILO[1] + 20), FILO,
                (FILO[0] + 60, FILO[1]), (FILO[0] + 60, PISO_Y + 160)]
        c.linea(piso, CIAN, 6, k[0])
        if k[0] > 0.5:
            for x in range(600, 1240, 34):  # rayado del lado de afuera (plano técnico)
                c.linea([(x, PISO_Y + 14), (x - 20, PISO_Y + 40)], (70, 110, 150), 2, alfa=tramo(k[0], 0.5, 1))
        # el panel (placa con costillas) que baja
        yb = self.borde_panel(r)
        if k[1] > 0:
            alto = 260
            pts = [(PANEL_X0, yb - alto), (PANEL_X1, yb - alto), (PANEL_X1, yb), (PANEL_X0, yb)]
            c.poligono(pts, mezcla(FONDO_2, CIAN, 0.3 * k[1]), borde=BLANCO, ancho=3, alfa=k[1])
            for x in range(int(PANEL_X0) + 60, int(PANEL_X1), 80):
                c.linea([(x, yb - alto + 10), (x, yb - 10)], CIAN, 2, alfa=0.6 * k[1])
            # franja de peligro en el filo del panel
            for i, x in enumerate(range(int(PANEL_X0), int(PANEL_X1), 40)):
                c.poligono([(x, yb - 22), (x + 20, yb - 22), (x + 40, yb), (x + 20, yb)],
                           NARANJA if i % 2 == 0 else (30, 30, 30), alfa=k[1])
            # pistones arriba
            for x in (PANEL_X0 + 80, PANEL_X1 - 80):
                c.linea([(x, 120), (x, yb - alto)], GRIS, 12, alfa=k[1])
                c.linea([(x, 120), (x, 200)], BLANCO, 18, alfa=k[1])
        # flechas de movimiento mientras baja
        if 1.6 < r < self.w_go + 0.3:
            for j in range(3):
                y = yb + 40 + ((r * 120 + j * 40) % 120)
                c.linea([(PANEL_X1 + 70, y - 20), (PANEL_X1 + 85, y), (PANEL_X1 + 100, y - 20)], NARANJA, 4,
                        alfa=0.7 * (1 - tramo(r, self.w_go, self.w_go + 0.3)))
        # "PINCH POINT": el filo, marcado
        kp = sale_atras(tramo(r, 2.0, 2.6), 1.6)
        if kp > 0:
            acento.circulo(FILO, 16 * kp, NARANJA)
            if r < self.w_go + 1.2:
                kr = (r * 1.4) % 1
                acento.circulo(FILO, 20 + 50 * kr, None, borde=NARANJA, ancho=3, alfa=(1 - kr) * 0.8)
            c.texto_mascara((FILO[0] + 90, FILO[1] + 70), "PINCH POINT", "Roboto.ttf", 34, "Bold", NARANJA, r, 2.2,
                            dur=0.7, salida=self.w_guias - 0.2)
        # el control (botón de presión sostenida) a la izquierda: al soltarlo, el panel frena
        kc = sale_expo(tramo(r, 1.0, 1.8))
        if kc > 0:
            bx, by = 300.0, 470.0
            c.poligono([(bx - 90, by - 120), (bx + 90, by - 120), (bx + 90, by + 120), (bx - 90, by + 120)],
                       FONDO_2, borde=CIAN, ancho=3, alfa=kc)
            hundido = 1 - entra_sale(tramo(r, self.w_go - 0.05, self.w_go + 0.2))   # se suelta: sube
            acento.circulo((bx, by - 10 + 14 * hundido), 52, mezcla(ROJO, NARANJA, 0.2), borde=BLANCO, ancho=3,
                           alfa=kc)
            c.texto_mascara((bx, by + 105), "CONTROLS", "Roboto.ttf", 28, "Bold", CIAN, r, 1.2, dur=0.7, ancla="m",
                            salida=self.w_guias - 0.2)
            c.texto_mascara((bx, by - 150), "RELEASED", "Roboto.ttf", 30, "Bold", NARANJA, r, self.w_go, dur=0.6,
                            ancla="m", salida=self.w_guias - 0.2)
            # cable del control al panel: el pulso viaja cuando se suelta (encadenado)
            cable = [(bx + 90, by), (560, by), (560, 330), (PANEL_X0, 330)]
            c.linea(cable, (60, 90, 120), 3, alfa=kc)
            kv = tramo(r, self.w_go, self.w_go + 0.5)
            if 0 < kv < 1:
                cab = acento.linea(cable, NARANJA, 5, kv)
                if cab:
                    acento.circulo(cab, 9, BLANCO)
        # cota 6-16 in entre el borde del panel y el filo
        kq = sale_expo(tramo(r, self.w_six - 0.1, self.w_six + 0.7))
        if kq > 0:
            x = FILO[0] - 60
            y0, y1 = TOPE, FILO[1]
            ym = (y0 + y1) / 2
            c.linea([(x, ym), (x, lerp(ym, y0, kq))], BLANCO, 3)
            c.linea([(x, ym), (x, lerp(ym, y1, kq))], BLANCO, 3)
            for y, d in ((y0, 1), (y1, -1)):
                c.linea([(x - 14, y + 18 * d * kq), (x, y), (x + 14, y + 18 * d * kq)], BLANCO, 3, alfa=kq)
                c.linea([(x - 30, y), (x + 30, y)], BLANCO, 2, alfa=kq)
            c.texto_mascara((x - 50, ym + 22), "6–16 in", "Merriweather.ttf", 64, "Black", BLANCO, r, self.w_six,
                            dur=0.8, ancla="r", salida=self.w_guias - 0.2)
            c.texto_mascara((x - 50, ym + 66), "STOPS SHORT", "Roboto.ttf", 28, "Bold", CIAN, r, self.w_six + 0.3,
                            dur=0.7, ancla="r", salida=self.w_guias - 0.2)
        # 3) nadie viaja en la tolva: el personaje y el círculo de prohibido
        kr = tramo(r, self.w_guias - 0.2, self.w_guias + 0.5)
        if kr > 0:
            pie = (1900, PISO_Y + 290)
            c.circulo((1900, PISO_Y + 80), 300 * sale_expo(kr), FONDO_2, borde=CIAN, ancho=4)
            c.dibujo(self.sprite, pie, 380, 0, 1, 1, alfa=entra(kr))
            kx = sale_expo(tramo(r, self.w_no, self.w_no + 0.8))
            if kx > 0:
                cen, R = (1900, PISO_Y + 80), 320
                acento.arco(cen, R, -135, -135 + 360 * kx, ROJO, 16)
                if kx > 0.6:
                    kd = tramo(kx, 0.6, 1)
                    a = math.radians(-135)
                    p0 = (cen[0] + R * math.cos(a), cen[1] + R * math.sin(a))
                    acento.linea([p0, (lerp(p0[0], cen[0] - (p0[0] - cen[0]), kd),
                                       lerp(p0[1], cen[1] - (p0[1] - cen[1]), kd))], ROJO, 16)
            c.texto_mascara((1900, PISO_Y - 290), "NO ONE RIDES", "Merriweather.ttf", 70, "Black", BLANCO, r,
                            self.w_no + 0.2, dur=0.8, ancla="m")
            c.texto_mascara((1900, PISO_Y - 220), "IN THE HOPPER", "Merriweather.ttf", 70, "Black", NARANJA, r,
                            self.w_no + 0.4, dur=0.8, ancla="m")
            c.texto_mascara((1900, PISO_Y + 440), "NIOSH Alert 97-110 · ANSI Z245.1", "Roboto.ttf", 24, "Regular",
                            GRIS, r, self.w_no + 0.8, dur=0.7, ancla="m")


if __name__ == "__main__":
    correr(Reglas)
