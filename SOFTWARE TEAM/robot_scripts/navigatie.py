"""
navigatie.py  -  waar is de Bittle, en hoe komt hij ergens?
==========================================================
Wat erin zit:
  * positie bijhouden: x, y, richting (snelheid x tijd, uit kalibratie.json), ook de afwijking naar rechts
  * kijken tijdens het wandelen: elk camerabeeld wordt nagekeken op de rand en (bij zoeken) op een blokje
  * rand: stoppen, positie juistzetten (die rand ligt op een gekende plek), richting juistzetten met de
    hoek van de tape, en bij zoeken 120-150 graden wegdraaien
  * zoekbanen over het zoekveld + om de 40 cm 60 graden links en rechts kijken
  * naar_stapelplek(n): linkerrand zoeken (x juist), naar de x van plek n, naar boven tot de
    dubbele lijn (y juist), omdraaien met de rug naar de rand
  * vangnet: ook zonder camera komt het midden van de Bittle nooit dichter dan 8 cm bij de tape

TEST (F5) - kies MODUS:
  "zoekronde"   1 volledige zoekronde zonder blokjes
  "rand"        5 keer rechtdoor tot de rand en wegdraaien
  "stapelplek"  vanaf de start naar plek 1, 2, 3 en 4 (telkens even wachten zodat je kan meten)
Met VERBINDING = "sim" in parameters.py draait alles in een nagemaakte wereld (sim_wereld.py).
Klaar als: nooit over de tape, stapelplek binnen +-5 cm.
"""

MODUS = "zoekronde"

import math
import random
import time

import parameters as P
from kleur_blokjes import zoek_blokje, teken as teken_blok
from rand_herkennen import analyseer, teken as teken_rand, tekst as rand_tekst

ZOEK_X = (P.MARGE, P.MAT_BREEDTE - P.MARGE)
ZOEK_Y = (P.MARGE, P.MAT_LENGTE - P.STAPELSTROOK - P.RIJ_ONDER_STROOK)
GRENS_STRIKT = ((0.08, P.MAT_BREEDTE - 0.08), (0.08, P.MAT_LENGTE - 0.08))   # vangnet
GRENS_RUIM = ((0.03, P.MAT_BREEDTE - 0.03), (0.03, P.MAT_LENGTE - 0.03))   # bij het opzoeken van een rand
NORMAAL = {"boven": 90.0, "onder": -90.0, "links": 180.0, "rechts": 0.0}


def norm_hoek(h):
    return (h + 180.0) % 360.0 - 180.0


class Navigator:
    def __init__(self, bittle, camera, arm=None, kal=None, log=print):
        from kalibratie import laad_kalibratie
        self.b, self.cam, self.arm, self.log_uit = bittle, camera, arm, log
        self.kal = kal or laad_kalibratie()
        self.x, self.y, self.hoek = P.START_X, P.START_Y, P.START_HOEK
        self.afstand_totaal = self.draaien_totaal = 0.0
        self.zoekkleur = None          # welke kleur zoeken (None = niet op blokjes letten)
        self.zoekend = False           # True = een gevonden blokje onderbreekt het wandelen
        self.rand_actief = True
        self.blok, self.zien, self.kwijt = None, 0, 0
        self.rand_nu, self.laatste_rand = None, None
        self.status = "start"
        self._punten, self._i = [], 0
        self.einde = time.time() + P.OPRUIM_MAX_TIJD

    def log(self, wat):
        self.log_uit(f"[{wat:>12}]  x={self.x:.2f} y={self.y:.2f} hoek={self.hoek:+6.1f}")

    # ------------------------------------------------------------ camera
    def afstand_uit_y(self, y):
        (y1, d1), (y2, d2) = P.ZICHT_DICHT, P.ZICHT_VER
        return max(0.05, d1 + (y - y1) * (d2 - d1) / (y2 - y1))

    def blok_op_mat(self, blok):
        """Waar ligt dit blokje op de mat? (schatting uit de plek in het beeld)"""
        d = self.afstand_uit_y(blok["y"])
        opzij = -blok["x_afw"] * 2 * d * math.tan(math.radians(P.CAMERA_BEELDHOEK / 2))
        h = math.radians(self.hoek)
        return (self.x + d * math.cos(h) - opzij * math.sin(h),
                self.y + d * math.sin(h) + opzij * math.cos(h))

    def in_stapelstrook(self, blok):
        return self.blok_op_mat(blok)[1] > P.MAT_LENGTE - P.STAPELSTROOK - 0.02

    def kijk(self):
        """1 camerabeeld bekijken: rand en (als er een zoekkleur is) blokje."""
        if self.arm is not None and not self.arm.camera_mag_kijken():
            time.sleep(0.005)
            return
        if not self.cam.sim:
            if self.cam.tijd == getattr(self, "_beeld_tijd", None):   # nog geen nieuw beeld
                time.sleep(0.005)
                return
            self._beeld_tijd = self.cam.tijd
        beeld = self.cam.lees()
        if beeld is None:
            return
        rand = analyseer(beeld)
        self.laatste_beeld_rand = rand
        if self.rand_actief and rand["dichtbij"]:
            self.rand_nu = rand
        blok = zoek_blokje(beeld, self.zoekkleur) if self.zoekkleur else None
        if blok is not None and (self.in_stapelstrook(blok) or
                                 (self.zoekend and self.afstand_uit_y(blok["y"]) > P.ZIEN_MAX_AFSTAND)):
            blok = None
        self.blok = blok
        if blok:
            self.zien, self.kwijt = self.zien + 1, 0
        else:
            self.zien, self.kwijt = 0, self.kwijt + 1
        if P.TOON_BEELD and not self.cam.sim:
            teken_rand(beeld, rand)
            if blok:
                teken_blok(beeld, {self.zoekkleur: blok})
            self.cam.toon(beeld, f"{self.status} | {rand_tekst(rand)} | x={self.x:.2f} y={self.y:.2f}")

    def blok_gevonden(self):
        return self.zoekend and self.zien >= P.ZIEN_BEELDEN

    def wacht(self, sec, onderbreek=False):
        """Wacht en kijk ondertussen. onderbreek=True: stop bij een rand vlakbij of een gevonden blokje.
        Geeft terug hoeveel seconden er echt verstreken zijn."""
        t0 = time.time()
        while True:
            self.kijk()
            if onderbreek and (self.rand_nu is not None or self.blok_gevonden()):
                return sec / 2 if self.b.sim else min(sec, time.time() - t0)
            if self.b.sim:
                return sec
            rest = sec - (time.time() - t0)
            if rest <= 0:
                return sec
            if rest < 0.05:
                time.sleep(rest)
                return sec

    # ------------------------------------------------------------ bewegen
    def draai(self, graden, onderbreek=False):
        """+ = links, - = rechts. onderbreek: stoppen zodra er een blokje gevonden is."""
        graden = norm_hoek(graden)
        if abs(graden) < 5:
            return 0.0
        if self.b.sim and abs(graden) > 10:           # sim: in stukjes, zodat hij onderweg kijkt
            gedaan = 0.0
            while abs(graden - gedaan) > 0.5:
                stuk = math.copysign(min(10.0, abs(graden - gedaan)), graden)
                self._draai_stuk(stuk, onderbreek)
                gedaan += stuk
                if onderbreek and self.blok_gevonden():
                    break
            self.log("draai")
            return gedaan
        g = self._draai_stuk(graden, onderbreek)
        self.log("draai")
        return g

    def _draai_stuk(self, graden, onderbreek):
        snel = self.kal["draai_links"] if graden > 0 else self.kal["draai_rechts"]
        self.b.stuur(P.CMD_LINKS if graden > 0 else P.CMD_RECHTS)
        rand_was = self.rand_actief
        self.rand_actief = False                  # tijdens draaien op de plaats geen rand-stop
        t = self.wacht(abs(graden) / snel, onderbreek=onderbreek)
        self.rand_actief = rand_was
        self.b.stuur(P.CMD_STIL)
        graden = math.copysign(min(abs(graden), t * snel), graden)
        self.hoek = norm_hoek(self.hoek + graden)
        self.draaien_totaal += abs(graden)
        self.rand_nu = None
        self.wacht(P.PAUZE_NA_STOP)
        return graden

    def draai_naar(self, richting, onderbreek=False):
        return self.draai(richting - self.hoek, onderbreek)

    def max_afstand(self, grenzen=GRENS_STRIKT):
        dx, dy = math.cos(math.radians(self.hoek)), math.sin(math.radians(self.hoek))
        t = float("inf")
        for pos, d, (lo, hi) in ((self.x, dx, grenzen[0]), (self.y, dy, grenzen[1])):
            if d > 1e-6:
                t = min(t, (hi - pos) / d)
            elif d < -1e-6:
                t = min(t, (lo - pos) / d)
        return max(0.0, t)

    def vooruit(self, meter, grenzen=GRENS_STRIKT):
        """Rechtdoor. Geeft de reden van stoppen: "klaar", "blok", "rand" of "grens"."""
        gedaan, v = 0.0, self.kal["snelheid"]
        self.rand_nu = None
        while meter - gedaan > 0.02:
            if self.blok_gevonden():
                return "blok"
            ruimte = self.max_afstand(grenzen)
            if ruimte < 0.02:
                self.log("vangnet")
                return "grens"
            stuk = min(0.03 if self.b.sim else P.STAP, meter - gedaan, ruimte)   # sim: kleine stapjes = vaak kijken
            self.b.stuur(P.CMD_VOORUIT)
            t = self.wacht(stuk / v, onderbreek=True)
            self.b.stuur(P.CMD_STIL)
            stuk = min(stuk, t * v)
            h = math.radians(self.hoek)
            self.x += stuk * math.cos(h)
            self.y += stuk * math.sin(h)
            self.hoek = norm_hoek(self.hoek - self.kal.get("afwijking", 0.0) * t)   # + = naar rechts
            gedaan += stuk
            self.afstand_totaal += stuk
            if not self.b.sim:
                self.log("vooruit")
            if self.rand_nu is not None:
                rand, self.rand_nu = self.rand_nu, None
                self.corrigeer_op_rand(rand)
                self.wacht(P.PAUZE_NA_STOP)
                self.rand_nu = None
                return "rand"
            self.wacht(P.PAUZE_NA_STOP)
        return "klaar"

    def ga_naar(self, x, y, grenzen=(ZOEK_X, ZOEK_Y)):
        tx = max(grenzen[0][0], min(grenzen[0][1], x))
        ty = max(grenzen[1][0], min(grenzen[1][1], y))
        dx, dy = tx - self.x, ty - self.y
        afstand = math.hypot(dx, dy)
        if afstand < 0.03:
            return "klaar"
        self.draai(math.degrees(math.atan2(dy, dx)) - self.hoek, onderbreek=self.zoekend)
        if self.blok_gevonden():
            return "blok"
        return self.vooruit(afstand)

    # ------------------------------------------------------------ rand
    def welke_rand(self, rand):
        if rand["soort"] == "dubbel":
            return "boven"
        dx, dy = math.cos(math.radians(self.hoek)), math.sin(math.radians(self.hoek))
        kandidaten = []
        for naam, pos, d, grens in (("links", self.x, dx, 0.0), ("rechts", self.x, dx, P.MAT_BREEDTE),
                                    ("onder", self.y, dy, 0.0), ("boven", self.y, dy, P.MAT_LENGTE)):
            if abs(d) > 1e-6 and (grens - pos) / d > 0:
                kandidaten.append(((grens - pos) / d, naam))
        kandidaten.sort()
        if not kandidaten:
            return None
        if kandidaten[0][1] == "boven" and len(kandidaten) > 1 and kandidaten[1][0] - kandidaten[0][0] < 0.25:
            return kandidaten[1][1]                     # enkele lijn = niet de bovenrand
        return kandidaten[0][1]

    def corrigeer_op_rand(self, rand):
        """De tape ligt RAND_AFSTAND voor hem: zet de coordinaat van die rand juist (+ de richting)."""
        naam = self.welke_rand(rand)
        self.laatste_rand = dict(rand, naam=naam)
        if naam is None:
            return
        normaal = NORMAAL[naam]
        verschil = norm_hoek(self.hoek - normaal)
        if abs(verschil) > 45:                          # te schuin: afstand uit het beeld is onbetrouwbaar
            self.log(f"rand {naam} (schuin)")
            return
        vooruit_tot_tape = self.afstand_uit_y(rand["y"]) if rand.get("y") else P.RAND_AFSTAND
        d = vooruit_tot_tape * max(0.3, math.cos(math.radians(verschil)))
        if naam == "boven":
            self.y = P.MAT_LENGTE - d
        elif naam == "onder":
            self.y = d
        elif naam == "links":
            self.x = d
        else:
            self.x = P.MAT_BREEDTE - d
        if P.SCHEEF_CORRECTIE and abs(verschil) < 35 and abs(rand["scheef"]) < 35:
            self.hoek = norm_hoek(normaal + rand["scheef"])
        self.log(f"rand {naam}")

    def wegdraaien(self, rand):
        """Weg van de rand: willekeurig 120-150 graden (hoek: 135), naar de kant van het midden."""
        hoek = P.HOEK_WEGDRAAI if rand and rand.get("hoek") else random.uniform(*P.RAND_WEGDRAAI)
        mx, my = sum(ZOEK_X) / 2, sum(ZOEK_Y) / 2
        naar_midden = math.atan2(my - self.y, mx - self.x)
        def score(teken):
            h = math.radians(self.hoek + teken * hoek)
            return math.cos(h - naar_midden)
        self.draai(hoek if score(1) >= score(-1) else -hoek)

    # ------------------------------------------------------------ zoeken
    def zoekpunten(self):
        breedte = ZOEK_X[1] - ZOEK_X[0]
        n_banen = max(1, math.ceil(breedte / P.BAAN_AFSTAND - 1e-9))
        punten = []
        for i in range(n_banen + 1):
            x = ZOEK_X[0] + breedte * i / n_banen
            y0, y1 = ZOEK_Y if i % 2 == 0 else ZOEK_Y[::-1]
            n = max(1, round(abs(y1 - y0) / P.KIJK_AFSTAND))
            punten += [(x, y0 + (y1 - y0) * k / n) for k in range(n + 1)]
        return punten

    def rondkijken(self):
        if P.KIJK_HOEK <= 0:
            return False
        for g in (P.KIJK_HOEK, -2 * P.KIJK_HOEK, P.KIJK_HOEK):
            self.draai(g, onderbreek=True)
            if self.blok_gevonden():
                return True
            self.wacht(P.KIJK_PAUZE, onderbreek=True)
            if self.blok_gevonden():
                return True
        return False

    def zoek_ronde(self):
        """Zoek verder langs de banen. True = blokje gevonden (hij staat ervoor),
        False = een volledige ronde zonder blokje (of de tijd is op)."""
        if not self._punten:
            self._punten, self._i = self.zoekpunten(), 0
        self.zoekend, self.zien = True, 0
        self.status = f"zoeken {self.zoekkleur or ''}"
        try:
            for _ in range(len(self._punten)):
                if time.time() > self.einde:
                    self.log_uit("Maximale tijd voorbij.")
                    return False
                x, y = self._punten[self._i]
                reden = self.ga_naar(x, y)
                if reden == "blok":
                    return True
                if reden == "rand":
                    self.wegdraaien(self.laatste_rand)
                elif self.rondkijken():
                    return True
                self._i += 1
                if self._i >= len(self._punten):        # volgende ronde in omgekeerde volgorde
                    self._punten.reverse()
                    self._i = 0
            return False
        finally:
            self.zoekend = False

    def volgende_punt(self):
        """Na een mislukte poging: niet opnieuw op hetzelfde punt beginnen."""
        if self._punten:
            self._i = (self._i + 1) % len(self._punten)

    # ------------------------------------------------------------ stapelplek
    def naar_stapelplek(self, plek):
        """Naar stapelplek 1..4 en met de rug naar de bovenrand gaan staan."""
        oude_kleur, self.zoekkleur, self.zoekend = self.zoekkleur, None, False
        self.status = f"naar plek {plek}"
        xp = P.STAPEL_EERSTE + (plek - 1) * P.STAPEL_AFSTAND
        y_rij = P.MAT_LENGTE - P.STAPELSTROOK - P.RIJ_ONDER_STROOK
        self.log_uit(f"--- naar stapelplek {plek} (x={xp:.2f}) ---")
        self.ga_naar(self.x, y_rij, grenzen=GRENS_STRIKT)
        self.draai_naar(180.0)                                  # 1. linkerrand opzoeken
        if self.vooruit(P.MAT_BREEDTE + 0.2, GRENS_RUIM) != "rand":
            self.log_uit("  !! linkerrand niet gezien, ik vertrouw op de schatting")
        self.draai_naar(0.0)                                    # 2. naar de x van de plek
        if xp - self.x > 0.02:
            self.vooruit(xp - self.x)
        self.draai_naar(90.0)                                   # 3. naar boven tot de dubbele lijn
        if self.vooruit(P.MAT_LENGTE, GRENS_RUIM) == "rand":
            if self.laatste_rand and self.laatste_rand.get("soort") != "dubbel":
                self.log_uit("  !! enkele lijn gezien waar ik de dubbele bovenrand verwachtte")
        else:
            self.log_uit("  !! bovenrand niet gezien, ik vertrouw op de schatting")
        self.draai_naar(-90.0)                                  # 4. rug naar de bovenrand
        afstand = P.MAT_LENGTE - self.y
        if P.LEGEN_AFSTAND - afstand > 0.02:
            self.vooruit(P.LEGEN_AFSTAND - afstand)
        self.zoekkleur = oude_kleur
        self.log(f"op plek {plek}")


# ---------------------------------------------------------------------- TEST
def maak_alles(blokjes=0):
    """Bittle, camera, arm en navigator maken (met nagemaakte wereld bij VERBINDING = "sim")."""
    from bittle_verbinding import Bittle
    from camera_xiao import Camera
    from arm import Arm
    b = Bittle()
    cam = Camera("sim" if b.sim else None)
    arm = Arm(b)
    nav = Navigator(b, cam, arm)
    wereld = None
    if b.sim:
        from sim_wereld import SimWereld
        wereld = SimWereld(nav, arm, blokjes_per_kleur=blokjes)
    return b, cam, arm, nav, wereld


def test(modus=MODUS):
    b, cam, arm, nav, wereld = maak_alles()
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        arm.rust()
        if modus == "zoekronde":
            nav.zoek_ronde()
        elif modus == "rand":
            for _ in range(5):
                nav.vooruit(3.0, GRENS_RUIM)
                nav.wegdraaien(nav.laatste_rand)
        elif modus == "stapelplek":
            for plek in (1, 2, 3, 4):
                nav.naar_stapelplek(plek)
                if wereld:
                    print("  echte plek in de simulatie:", wereld.positie_tekst())
                else:
                    input(f"  Meet: staat hij op plek {plek} ({P.STAPEL_EERSTE + (plek-1)*P.STAPEL_AFSTAND:.2f} m "
                          "van de linkerhoek)? Enter = verder")
        print(f"Klaar. Afgelegd {nav.afstand_totaal:.1f} m, gedraaid {nav.draaien_totaal:.0f} graden.")
    except KeyboardInterrupt:
        print("Gestopt.")
    finally:
        b.sluit()
        cam.sluit()


if __name__ == "__main__":
    test()
