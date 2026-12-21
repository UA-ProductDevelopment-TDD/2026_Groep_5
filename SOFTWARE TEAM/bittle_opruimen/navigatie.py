"""
navigatie.py  -  waar is de Bittle, en hoe komt hij ergens?
==========================================================
Wat erin zit:
  * positie bijhouden: x, y, richting (snelheid x tijd, uit kalibratie.json), ook de afwijking naar rechts
  * kijken tijdens het wandelen: elk camerabeeld wordt nagekeken op de rand en (bij zoeken) op een blokje
  * rand: stoppen, positie juistzetten (die rand ligt op een gekende plek), richting juistzetten met de
    hoek van de tape, en bij zoeken 120-150 graden wegdraaien
  * zoekbanen over het zoekveld + om de 40 cm 60 graden links en rechts kijken
  * dropzones: 1 per kleur in de 4 hoeken (DROPZONES in parameters.py, zie DROPZONES_STRATEGIE.md).
    Blokjes in een dropzone (of net erbuiten) raapt hij nooit opnieuw op (niet_oprapen).
  * naar_dropzone(kleur): via de middenkolom naar de boven/onderrand (y juist), dan langs de rand
    naar de zijrand (x juist), omdraaien met de rug naar de rand. weg_van_dropzone() na het legen.
  * vangnet: ook zonder camera komt het midden van de Bittle nooit dichter dan 8 cm bij de tape

TEST (F5) - kies MODUS:
  "zoekronde"   1 volledige zoekronde zonder blokjes
  "rand"        5 keer rechtdoor tot de rand en wegdraaien
  "dropzone"    vanaf de start naar de dropzone van elke kleur (telkens even wachten zodat je kan
                meten). Met TEST_LEGEN = True legt hij er ook het bakje leeg. ("stapelplek" mag ook)
Met VERBINDING = "sim" in parameters.py draait alles in een nagemaakte wereld (sim_wereld.py).
Klaar als: nooit over de tape, legplek in de dropzone binnen +-5 cm.
"""

MODUS = "zoekronde"
TEST_LEGEN = False          # bij MODUS "dropzone" (echte robot): ook het bakje legen op elke legplek

import math
import random
import time

import parameters as P
from kleur_blokjes import zoek_blokje, teken as teken_blok
from rand_herkennen import analyseer, teken as teken_rand, tekst as rand_tekst

ZOEK_X = (P.MARGE, P.MAT_BREEDTE - P.MARGE)
ZOEK_Y = (P.ZONE_DIEPTE + P.ZONE_GANG, P.MAT_LENGTE - P.ZONE_DIEPTE - P.ZONE_GANG)   # zoekveld blijft uit de zones
GRENS_STRIKT = ((0.08, P.MAT_BREEDTE - 0.08), (0.08, P.MAT_LENGTE - 0.08))   # vangnet
GRENS_RUIM = ((0.03, P.MAT_BREEDTE - 0.03), (0.03, P.MAT_LENGTE - 0.03))   # bij het opzoeken van een rand
NORMAAL = {"boven": 90.0, "onder": -90.0, "links": 180.0, "rechts": 0.0}


def norm_hoek(h):
    return (h + 180.0) % 360.0 - 180.0


# ---------------------------------------------------------------------- dropzones
def zone_rechthoek(kleur, buffer=0.0):
    """Dropzone van deze kleur als (x0, x1, y0, y1), 'buffer' meter groter aan elke kant."""
    (mx, my) = P.DROPZONES[kleur]["midden"]
    return (mx - P.ZONE_BREEDTE / 2 - buffer, mx + P.ZONE_BREEDTE / 2 + buffer,
            my - P.ZONE_DIEPTE / 2 - buffer, my + P.ZONE_DIEPTE / 2 + buffer)


def in_dropzone(x, y, buffer=0.0):
    """In welke dropzone ligt punt (x, y)? Geeft de kleur, of None (in geen enkele zone)."""
    for kleur in P.DROPZONES:
        x0, x1, y0, y1 = zone_rechthoek(kleur, buffer)
        if x0 <= x <= x1 and y0 <= y <= y1:
            return kleur
    return None


def verschuiving(bezoek):
    """Hoeveel verder van de rand hij legt bij het zoveelste bezoek (0 = eerste) aan dezelfde zone."""
    return min(bezoek * P.DROP_VOLGENDE, P.DROP_MAX_VERSCHUIF)


def legplek(kleur, bezoek=0):
    """Waar het midden van de Bittle staat bij het legen in deze zone: (x, y, kop in graden).
    Kop = met de rug naar de rand: -90 (naar onder kijken) in een zone boven, +90 in een zone onder.
    Bij een volgend bezoek ligt de legplek DROP_VOLGENDE verder van de rand."""
    zone = P.DROPZONES[kleur]
    x = P.DROP_ZIJ_AFSTAND if zone["zij"] == "links" else P.MAT_BREEDTE - P.DROP_ZIJ_AFSTAND
    afstand = P.LEGEN_AFSTAND + verschuiving(bezoek)
    if zone["rand"] == "boven":
        return x, P.MAT_LENGTE - afstand, -90.0
    return x, afstand, 90.0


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
        self.bezoeken = {}             # per kleur: hoe vaak al naar de dropzone geweest
        self.laatste_legplek = None    # (x, y, kop) waar hij de laatste keer legde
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

    def niet_oprapen(self, blok):
        """True = dit blokje laten liggen: het ligt (volgens de schatting) buiten de mat, of in een
        dropzone (of tot ZONE_BUFFER erbuiten). Wordt als 'negeer' aan zoek_blokje gegeven."""
        x, y = self.blok_op_mat(blok)
        m = 0.03
        if not (-m <= x <= P.MAT_BREEDTE + m and -m <= y <= P.MAT_LENGTE + m):
            return True
        return in_dropzone(x, y, P.ZONE_BUFFER) is not None

    def _negeer_bij_kijken(self, blok):
        """Niet oprapen, of (bij het zoeken) te ver om te volgen."""
        return self.niet_oprapen(blok) or (self.zoekend and self.afstand_uit_y(blok["y"]) > P.ZIEN_MAX_AFSTAND)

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
        # eerst de vlekken in een dropzone (en bij het zoeken de te verre) weglaten, DAN kiezen
        blok = zoek_blokje(beeld, self.zoekkleur, negeer=self._negeer_bij_kijken) if self.zoekkleur else None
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

    # ------------------------------------------------------------ dropzone
    def naar_dropzone(self, kleur):
        """Naar de legplek in de dropzone van deze kleur en met de rug naar de boven/onderrand gaan
        staan (zie DROPZONES_STRATEGIE.md). Onderweg let hij niet op blokjes.
        Bij een volgend bezoek aan dezelfde zone ligt de legplek DROP_VOLGENDE verder van de rand:
        zo draait hij nooit vlak naast de stapel van vorige keer."""
        zone = P.DROPZONES[kleur]
        boven, links = zone["rand"] == "boven", zone["zij"] == "links"
        bezoek = self.bezoeken.get(kleur, 0)
        self.bezoeken[kleur] = bezoek + 1
        x_doel, y_doel, kop = legplek(kleur, bezoek)
        doel_afstand = P.LEGEN_AFSTAND + verschuiving(bezoek)    # midden Bittle tot de boven/onderrand
        self.laatste_legplek = (x_doel, y_doel, kop)
        oude_kleur, oud_zoekend = self.zoekkleur, self.zoekend
        self.zoekkleur, self.zoekend = None, False
        self.status = f"naar dropzone {kleur}"
        self.log_uit(f"--- naar dropzone {kleur} ({zone['zij']}{zone['rand']}, bezoek {bezoek + 1}, "
                     f"legplek x={x_doel:.2f} y={y_doel:.2f}) ---")
        try:
            # 1. naar de middenkolom, bovenaan of onderaan het zoekveld (daar ligt nooit een stapel)
            self.ga_naar(P.DROP_AANLOOP_X, ZOEK_Y[1] if boven else ZOEK_Y[0], grenzen=GRENS_STRIKT)
            # 2. naar de boven/onderrand tot de tape: dan is y juist
            self.draai_naar(90.0 if boven else -90.0)
            if self.vooruit(P.MAT_LENGTE, GRENS_RUIM) != "rand":
                self.log_uit(f"  !! {zone['rand']}rand niet gezien, ik vertrouw op de schatting")
            else:
                soort = self.laatste_rand.get("soort") if self.laatste_rand else None
                if boven and soort != "dubbel":
                    self.log_uit("  !! enkele lijn gezien waar ik de dubbele bovenrand verwachtte")
                elif not boven and soort == "dubbel":
                    self.log_uit("  !! dubbele lijn gezien waar ik de enkele onderrand verwachtte")
            # 2b. nog in de middenkolom (daar ligt geen stapel): de afstand tot de rand juist zetten,
            #     zodat hij straks evenwijdig met de rand op de juiste lijn wandelt.
            #     Te ver: nog wat naar de rand. Te dicht (of een volgend bezoek): omdraaien en wat weg.
            afstand = (P.MAT_LENGTE - self.y) if boven else self.y
            if afstand - doel_afstand > 0.02:
                rand_was, self.rand_actief = self.rand_actief, False
                try:
                    self.vooruit(afstand - doel_afstand, GRENS_STRIKT)
                finally:
                    self.rand_actief = rand_was
            elif doel_afstand - afstand > 0.02:
                self.draai_naar(kop)
                self.vooruit(doel_afstand - afstand)
            # 3. langs de rand naar de zijrand tot de tape: dan is x juist (de stapel ligt achter zijn lijn)
            self.draai_naar(180.0 if links else 0.0)
            if self.vooruit(P.MAT_BREEDTE, GRENS_RUIM) != "rand":
                self.log_uit(f"  !! {zone['zij']}rand niet gezien, ik vertrouw op de schatting")
            # 4. te vroeg gestopt (bv. door de vlag "hoek")? Bijschuiven tot DROP_ZIJ_AFSTAND (vangnet blijft aan)
            rest = (self.x - x_doel) if links else (x_doel - self.x)
            if rest > 0.02:
                rand_was, self.rand_actief = self.rand_actief, False
                try:
                    self.vooruit(rest, GRENS_STRIKT)
                finally:
                    self.rand_actief = rand_was
            # 5. rug naar de rand, en bijstellen op LEGEN_AFSTAND (alleen vooruit: achteruit kan hij niet)
            self.draai_naar(kop)
            afstand = (P.MAT_LENGTE - self.y) if boven else self.y
            if doel_afstand - afstand > 0.02:
                self.vooruit(doel_afstand - afstand)
            elif afstand - doel_afstand > 0.05:
                self.log_uit(f"  !! {afstand - doel_afstand:.2f} m te ver van de rand (achteruit kan niet)")
            self.log(f"in zone {kleur}")
        finally:
            self.zoekkleur, self.zoekend = oude_kleur, oud_zoekend

    def weg_van_dropzone(self):
        """Na het legen: DROP_WEG rechtdoor weg van de rand (zijn kop wijst al van de stapel weg)."""
        return self.vooruit(P.DROP_WEG, GRENS_STRIKT)

    def naar_stapelplek(self, plek):
        """Oude naam: plek 1..4 = de dropzone van de 1e..4e kleur in KLEUR_VOLGORDE."""
        return self.naar_dropzone(P.KLEUR_VOLGORDE[plek - 1])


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
        elif modus in ("dropzone", "stapelplek"):
            from legen import legen
            for kleur in P.KLEUR_VOLGORDE:
                nav.naar_dropzone(kleur)
                x, y, kop = nav.laatste_legplek
                if wereld:
                    print("  echte plek in de simulatie:", wereld.positie_tekst())
                    wereld.vul_bakje(kleur, 3)
                    legen(b, arm, wereld)
                    print(" ", wereld.zone_controle(kleur))
                else:
                    input(f"  Meet: staat het midden van de Bittle op x={x:.2f} y={y:.2f} (+-5 cm), "
                          f"kop {kop:+.0f} graden (rug naar de rand)? Enter = verder")
                    if TEST_LEGEN:
                        input("  Doe 3 blokjes in het bakje. Enter = legen")
                        legen(b, arm)
                        input(f"  Liggen ze in de dropzone van {kleur}? Enter = verder")
                nav.weg_van_dropzone()
        print(f"Klaar. Afgelegd {nav.afstand_totaal:.1f} m, gedraaid {nav.draaien_totaal:.0f} graden.")
        if wereld:
            wereld.resultaat()
    except KeyboardInterrupt:
        print("Gestopt.")
    finally:
        b.sluit()
        cam.sluit()


if __name__ == "__main__":
    test()
