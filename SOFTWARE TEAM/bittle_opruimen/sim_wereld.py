"""
sim_wereld.py  -  nagemaakte mat om de code te testen ZONDER robot en camera
===========================================================================
Wordt automatisch gebruikt als in parameters.py VERBINDING = "sim" staat.
De wereld tekent het camerabeeld zoals de Bittle het zou zien (lichte mat, zwarte tape,
dubbele bovenrand, gekleurde blokjes, ook de blokjes die al in een dropzone liggen) op basis
van waar de Bittle denkt te staan.
De arm "pakt" een blokje als het vlak voor hem ligt; legen zet de blokjes op de mat achter hem.

Wat de simulatie controleert:
  * zone_controle(kleur)  na 1 keer legen: stond hij op de legplek, en liggen de blokjes in de zone?
  * resultaat()           op het einde: ligt elk blokje in de dropzone van zijn kleur?
      - "geraakt": hij is over een gelegd blokje gewandeld (het lag vlak voor/onder hem)
      - "opnieuw": hij heeft een gelegd blokje weer opgeraapt

Let op: in de simulatie wandelt de Bittle perfect. Dit test de LOGICA, niet de nauwkeurigheid.
"""

SIM_RANDBLOKJES = False      # True = per kleur 1 extra blokje vlak naast de dropzones (moeilijker)

import math
import random

import parameters as P
from navigatie import zone_rechthoek, in_dropzone, legplek, norm_hoek

try:
    import cv2
    import numpy as np
except ImportError:
    raise SystemExit("OpenCV ontbreekt. Typ in cmd:  py -m pip install opencv-python numpy")

BGR = {"blauw": (150, 60, 20), "rood": (30, 30, 200), "groen": (40, 160, 40), "geel": (30, 210, 230)}
BLOK = 0.032                 # m, zijde van een blokje
B, H = 400, 296
VRIJ = P.ZONE_BUFFER + 0.05  # blokjes bij de start liggen minstens zo ver van elke dropzone


class SimWereld:
    def __init__(self, nav, arm, blokjes_per_kleur=2, zaad=1):
        self.nav = nav
        nav.cam.wereld = self
        arm.bij_grijpen = self.grijp
        rnd = random.Random(zaad)
        self.rnd = random.Random(zaad + 1000)        # voor de spreiding bij het legen
        self.blokjes = []
        tussen, pogingen = 0.12, 0           # min. afstand tussen 2 blokjes
        while len(self.blokjes) < blokjes_per_kleur * len(P.KLEUR_VOLGORDE):
            kleur = P.KLEUR_VOLGORDE[len(self.blokjes) % len(P.KLEUR_VOLGORDE)]
            x = rnd.uniform(0.25, P.MAT_BREEDTE - 0.25)
            y = rnd.uniform(0.40, P.MAT_LENGTE - 0.35)
            if in_dropzone(x, y, VRIJ) is None and all(math.hypot(x - bx, y - by) > tussen
                                                       for bx, by, _ in self.blokjes):
                self.blokjes.append((x, y, kleur))
                pogingen = 0
                continue
            pogingen += 1
            if pogingen >= 200000:             # geen plaats meer voor dit blokje -> iets dichter bij elkaar
                if tussen <= 0.08:
                    raise SystemExit("Te veel blokjes voor de simulatie: kies minder blokjes per kleur.")
                tussen, pogingen = tussen - 0.01, 0
        if SIM_RANDBLOKJES:          # blokje van de zonekleur net buiten VRIJ, aan de binnenkant van elke zone
            for kleur in P.KLEUR_VOLGORDE:
                x0, x1, y0, y1 = zone_rechthoek(kleur, VRIJ + 0.01)
                bx = (x0 + x1) / 2 + (0.10 if x0 < P.MAT_BREEDTE / 2 else -0.10)
                by = y0 if y0 > P.MAT_LENGTE / 2 else y1
                self.blokjes.append((bx, by, kleur))
        self.bakje = []
        self.gelegd = []             # [x, y, kleur] per blokje dat hij gelegd heeft
        self.laatst_gelegd = []      # de blokjes van de laatste keer legen
        self.geraakt = 0             # zoveel keer liep hij over een gelegd blokje
        self.opnieuw = 0             # zoveel gelegde blokjes heeft hij weer opgeraapt
        self._onder = set()          # gelegde blokjes die nu vlak voor/onder hem liggen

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

    def _onder_bittle(self, bx, by):
        """Ligt dit blokje vlak voor of onder de Bittle (zodat hij erover/ertegen loopt)?"""
        f, l = self._relatief(bx, by)
        return -0.08 < f < 0.15 and abs(l) < 0.07

    def _tel_geraakt(self):
        nu = {id(g) for g in self.gelegd if self._onder_bittle(g[0], g[1])}
        nieuw = nu - self._onder
        if nieuw:
            self.geraakt += len(nieuw)
            print(f"  [SIM] !! {len(nieuw)} gelegd blokje(s) geraakt bij x={self.nav.x:.2f} y={self.nav.y:.2f}")
        self._onder = nu

    # ------------------------------------------------------------ camerabeeld
    def teken(self):
        self._tel_geraakt()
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
        # blokjes, ook de gelegde (verste eerst tekenen)
        zichtbaar = []
        for bx, by, kleur in list(self.blokjes) + [tuple(g) for g in self.gelegd]:
            f, l = self._relatief(bx, by)
            if 0.05 < f < 0.75 and abs(math.atan2(l, f)) < math.radians(P.CAMERA_BEELDHOEK / 2):
                zichtbaar.append((f, l, kleur))
        for f, l, kleur in sorted(zichtbaar, reverse=True):
            x_afw = -l / (2 * f * tan_half)
            cx, cy = (0.5 + x_afw) * B, self._y_beeld(f) * H
            if cy >= H - 2:                           # onder de rand van het beeld
                continue
            half = BLOK / (2 * f * tan_half) * B / 2
            # Het midden van het blokje blijft op de hoogte die ZICHT_DICHT/ZICHT_VER voorspellen (de echte
            # camera kijkt schuin naar beneden): het blokje mag dus niet half uit het beeld vallen.
            half_h = min(half, H - 1 - cy)
            cv2.rectangle(beeld, (int(cx - half), int(cy - half_h)), (int(cx + half), int(cy + half_h)),
                          BGR[kleur], -1)
        return beeld

    # ------------------------------------------------------------ arm en bakje
    def grijp(self):
        """Ligt er een blokje vlak voor de klauw? Dan zit het nu in het bakje.
        Een gelegd blokje (in een dropzone) kan hij ook pakken: dat telt als 'opnieuw'."""
        kandidaten = []
        for i, (bx, by, kleur) in enumerate(self.blokjes):
            f, l = self._relatief(bx, by)
            if 0.04 < f < 0.20 and abs(l) < 0.06:
                kandidaten.append((abs(l) + abs(f - 0.12), 0, i))     # het best geplaatste blokje
        for i, (bx, by, kleur) in enumerate(self.gelegd):
            f, l = self._relatief(bx, by)
            if 0.04 < f < 0.20 and abs(l) < 0.06:
                kandidaten.append((abs(l) + abs(f - 0.12), 1, i))
        if not kandidaten:
            return False
        _, gelegd, i = min(kandidaten)
        if gelegd:
            self._onder.discard(id(self.gelegd[i]))
            bx, by, kleur = self.gelegd.pop(i)
            self.opnieuw += 1
            print(f"  [SIM] !! gelegd {kleur} blokje opnieuw opgeraapt bij x={bx:.2f} y={by:.2f}")
            self.bakje.append((bx, by, kleur))
        else:
            self.bakje.append(self.blokjes.pop(i))
        return True

    def vul_bakje(self, kleur, n=3):
        """Test: n blokjes van deze kleur in het bakje doen (zonder ze eerst op te rapen)."""
        self.bakje += [(self.nav.x, self.nav.y, kleur)] * n

    def legen(self):
        """De blokjes vallen 10-13 cm achter hem, met 2 cm spreiding opzij."""
        h = math.radians(self.nav.hoek)
        self.laatst_gelegd = []
        for _, _, kleur in self.bakje:
            achter = self.rnd.uniform(0.10, 0.13)
            opzij = self.rnd.uniform(-0.02, 0.02)
            g = [self.nav.x - achter * math.cos(h) - opzij * math.sin(h),
                 self.nav.y - achter * math.sin(h) + opzij * math.cos(h), kleur]
            self.gelegd.append(g)
            self.laatst_gelegd.append(g)
            if self._onder_bittle(g[0], g[1]):        # net gelegd onder hem: niet als 'geraakt' tellen
                self._onder.add(id(g))
        self.bakje = []

    # ------------------------------------------------------------ controle
    def positie_tekst(self):
        return f"x={self.nav.x:.2f} y={self.nav.y:.2f} hoek={self.nav.hoek:+.0f}"

    def zone_controle(self, kleur):
        """Na het legen in de zone van 'kleur': stond hij op de legplek (+-5 cm, kop +-10 graden)
        en liggen alle net gelegde blokjes in de juiste zone? Geeft een regel tekst."""
        x, y, kop = self.nav.laatste_legplek or legplek(kleur)
        fout_pos = math.hypot(self.nav.x - x, self.nav.y - y)
        fout_kop = abs(norm_hoek(self.nav.hoek - kop))
        x0, x1, y0, y1 = zone_rechthoek(kleur)
        juist = [g for g in self.laatst_gelegd if g[2] == kleur and x0 <= g[0] <= x1 and y0 <= g[1] <= y1]
        ok = (fout_pos <= 0.05 and fout_kop <= 10 and len(self.laatst_gelegd) > 0
              and len(juist) == len(self.laatst_gelegd))
        plekken = ", ".join(f"({g[0]:.2f}, {g[1]:.2f})" for g in self.laatst_gelegd) or "-"
        return (f"{'OK  ' if ok else 'FOUT'} zone {kleur:5s}: Bittle {fout_pos*100:.1f} cm van de legplek "
                f"({x:.2f}, {y:.2f}), kop {fout_kop:.0f} graden ernaast; "
                f"{len(juist)}/{len(self.laatst_gelegd)} blokjes in de zone: {plekken}")

    def resultaat(self):
        print("\n=== RESULTAAT SIMULATIE ===")
        print(f"Nog op de mat: {len(self.blokjes)}   in het bakje: {len(self.bakje)}   gelegd: {len(self.gelegd)}"
              f"   geraakt: {self.geraakt}   opnieuw opgeraapt: {self.opnieuw}")
        fout = len(self.blokjes) + len(self.bakje) + self.geraakt + self.opnieuw
        for kleur in P.KLEUR_VOLGORDE:
            x0, x1, y0, y1 = zone_rechthoek(kleur)
            zone = P.DROPZONES[kleur]
            hier = [(x, y) for x, y, k in self.gelegd if k == kleur]
            naast = [(x, y) for x, y in hier if not (x0 <= x <= x1 and y0 <= y <= y1)]
            fout += len(naast)
            plekken = ", ".join(f"({x:.2f}, {y:.2f})" for x, y in hier)
            print(f"  zone {kleur:5s} ({zone['zij']}{zone['rand']}, x {x0:.2f}-{x1:.2f}, y {y0:.2f}-{y1:.2f}): "
                  f"{len(hier)} blokjes op {plekken or '-'}"
                  + (f"   {len(naast)} NAAST de zone!" if naast else ""))
        print("Alles juist opgeruimd." if fout == 0 else f"{fout} fout(en).")
        return fout
