"""
sim_wereld.py  -  nagemaakte mat om de code te testen ZONDER robot en camera
===========================================================================
Wordt automatisch gebruikt als in parameters.py VERBINDING = "sim" staat.
De wereld tekent het camerabeeld zoals de Bittle het zou zien (lichte mat, zwarte tape,
dubbele bovenrand, gekleurde blokjes) op basis van waar de Bittle denkt te staan.
De arm "pakt" een blokje als het vlak voor hem ligt; legen zet de blokjes op de mat achter hem.
Na afloop toont resultaat() of alle blokjes op de juiste stapel liggen.

Let op: in de simulatie wandelt de Bittle perfect. Dit test de LOGICA, niet de nauwkeurigheid.
"""

import math
import random

import parameters as P

try:
    import cv2
    import numpy as np
except ImportError:
    raise SystemExit("OpenCV ontbreekt. Typ in cmd:  py -m pip install opencv-python numpy")

BGR = {"blauw": (150, 60, 20), "rood": (30, 30, 200), "groen": (40, 160, 40), "geel": (30, 210, 230)}
BLOK = 0.032                 # m, zijde van een blokje
B, H = 400, 296


class SimWereld:
    def __init__(self, nav, arm, blokjes_per_kleur=2, zaad=1):
        self.nav = nav
        nav.cam.wereld = self
        arm.bij_grijpen = self.grijp
        rnd = random.Random(zaad)
        self.blokjes = []
        while len(self.blokjes) < blokjes_per_kleur * len(P.KLEUR_VOLGORDE):
            kleur = P.KLEUR_VOLGORDE[len(self.blokjes) % len(P.KLEUR_VOLGORDE)]
            x = rnd.uniform(0.25, P.MAT_BREEDTE - 0.25)
            y = rnd.uniform(0.40, P.MAT_LENGTE - P.STAPELSTROOK - 0.15)
            if all(math.hypot(x - bx, y - by) > 0.12 for bx, by, _ in self.blokjes):
                self.blokjes.append((x, y, kleur))
        self.bakje, self.gelegd = [], []

    # ------------------------------------------------------------ hulp
    def _relatief(self, px, py):
        h = math.radians(self.nav.hoek)
        dx, dy = px - self.nav.x, py - self.nav.y
        vooruit = dx * math.cos(h) + dy * math.sin(h)
        links = -dx * math.sin(h) + dy * math.cos(h)
        return vooruit, links

    def _y_beeld(self, d):
        (y1, d1), (y2, d2) = P.ZICHT_DICHT, P.ZICHT_VER
        return y1 + (d - d1) * (y2 - y1) / (d2 - d1)

    # ------------------------------------------------------------ camerabeeld
    def teken(self):
        beeld = np.full((H, B, 3), 205, np.uint8)
        nav, tan_half = self.nav, math.tan(math.radians(P.CAMERA_BEELDHOEK / 2))
        # rand: de dichtste tape recht voor hem
        dx, dy = math.cos(math.radians(nav.hoek)), math.sin(math.radians(nav.hoek))
        beste = None
        for naam, pos, d, grens in (("links", nav.x, dx, 0.0), ("rechts", nav.x, dx, P.MAT_BREEDTE),
                                    ("onder", nav.y, dy, 0.0), ("boven", nav.y, dy, P.MAT_LENGTE)):
            if abs(d) > 1e-6 and (grens - pos) / d > 0:
                t = (grens - pos) / d
                if beste is None or t < beste[0]:
                    beste = (t, naam)
        if beste and beste[0] < 0.6:
            t, naam = beste
            normaal = {"boven": 90, "onder": -90, "links": 180, "rechts": 0}[naam]
            scheef = max(-40, min(40, (nav.hoek - normaal + 180) % 360 - 180))
            yc = self._y_beeld(t) * H
            dikte = int(0.05 * H)
            for k in range(2 if naam == "boven" else 1):
                y = yc - k * (dikte + int(0.06 * H))
                dyl = math.tan(math.radians(scheef)) * B / 2
                pts = np.array([[0, y - dyl - dikte / 2], [B, y + dyl - dikte / 2],
                                [B, y + dyl + dikte / 2], [0, y - dyl + dikte / 2]], np.int32)
                cv2.fillPoly(beeld, [pts], (35, 35, 35))
        # blokjes (verste eerst tekenen)
        zichtbaar = []
        for bx, by, kleur in self.blokjes:
            f, l = self._relatief(bx, by)
            if 0.05 < f < 0.75 and abs(math.atan2(l, f)) < math.radians(P.CAMERA_BEELDHOEK / 2):
                zichtbaar.append((f, l, kleur))
        for f, l, kleur in sorted(zichtbaar, reverse=True):
            x_afw = -l / (2 * f * tan_half)
            cx, cy = (0.5 + x_afw) * B, self._y_beeld(f) * H
            half = BLOK / (2 * f * tan_half) * B / 2
            cv2.rectangle(beeld, (int(cx - half), int(cy - half)), (int(cx + half), int(cy + half)), BGR[kleur], -1)
        return beeld

    # ------------------------------------------------------------ arm en bakje
    def grijp(self):
        """Ligt er een blokje vlak voor de klauw? Dan zit het nu in het bakje."""
        kandidaten = []
        for i, (bx, by, kleur) in enumerate(self.blokjes):
            f, l = self._relatief(bx, by)
            if 0.04 < f < 0.20 and abs(l) < 0.06:
                kandidaten.append((abs(l) + abs(f - 0.12), i))     # het best geplaatste blokje
        if not kandidaten:
            return False
        self.bakje.append(self.blokjes.pop(min(kandidaten)[1]))
        return True

    def legen(self):
        h = math.radians(self.nav.hoek)
        for _, _, kleur in self.bakje:                # ze vallen 10 cm achter hem
            self.gelegd.append((self.nav.x - 0.10 * math.cos(h), self.nav.y - 0.10 * math.sin(h), kleur))
        self.bakje = []

    def positie_tekst(self):
        return f"x={self.nav.x:.2f} y={self.nav.y:.2f} hoek={self.nav.hoek:+.0f}"

    def resultaat(self):
        print("\n=== RESULTAAT SIMULATIE ===")
        print(f"Nog op de mat: {len(self.blokjes)}   in het bakje: {len(self.bakje)}   gelegd: {len(self.gelegd)}")
        fout = len(self.blokjes) + len(self.bakje)
        for i, kleur in enumerate(P.KLEUR_VOLGORDE):
            xp = P.STAPEL_EERSTE + i * P.STAPEL_AFSTAND
            hier = [(x, y) for x, y, k in self.gelegd if k == kleur]
            naast = [x for x, y in hier if abs(x - xp) > 0.05 or y < P.MAT_LENGTE - P.STAPELSTROOK]
            fout += len(naast)
            xs = ", ".join(f"{x:.2f}" for x, _ in hier)
            print(f"  plek {i+1} ({kleur:5s}, x={xp:.2f}): {len(hier)} blokjes op x = {xs or '-'}"
                  + (f"   {len(naast)} NAAST de plek!" if naast else ""))
        print("Alles juist opgeruimd." if fout == 0 else f"{fout} blokje(s) niet goed.")
        return fout
