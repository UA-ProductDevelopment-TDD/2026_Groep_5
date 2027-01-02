"""
naderen.py  -  naar een blokje wandelen tot het in het DOELVAK ligt, en het dan grijpen
=======================================================================================
Wat het doet: naderen_en_grijpen(kleur) doet naderen(kleur) en daarna meteen grijpen_naar_bakje(kleur) uit
grijpen/grijpen_naar_bakje.py (hetzelfde grijpen als de testmodus van grijpen.py). Mislukt het grijpen, dan kijkt hij of hij het blokje
nog ziet (zo niet: stapjes achteruit) en nadert en grijpt opnieuw, in totaal hooguit NADER_POGINGEN keer. True = het blokje is in het
bakje. False = niet, of naderen lukte niet.
naderen(kleur), in de zoekhouding met de klauw DICHT, in de dichte zone met de klauw OPEN (zie daar):
  Verre stuk (zoekhouding), op een van twee manieren (NADEREN_MANIER):
    1. draai_naar_blokje(kleur): op de plaats draaien tot het blokje recht voor hem ligt.
    "doorlopend": 2. hij wandelt (CMD_VOORUIT) en kijkt intussen. Ligt het blokje meer dan MIDDEN_MARGE opzij, dan stuurt hij
       bij met CMD_BOCHT_LINKS/RECHTS zonder te stoppen. Hij stopt voorspellend: als y + (zakken per beeld x
       STOP_VOORUITKIJK) STOP_LIJN_BEELDEN (2) beelden na elkaar de STOP_LIJN (oranje) haalt: verder bij 3. Was het blokje in de
       kijkhouding niet te zien, dan gaat hij pas weer daarheen als y in de zoekhouding de STOP_LIJN echt haalt; tot dan kleine stapjes.
       Verdwijnt het terwijl het al onder NADEREN_DICHTBIJ_Y lag (NADEREN_DICHTBIJ_KWIJT_BEELDEN gemiste beelden na elkaar EN
       NADEREN_DICHTBIJ_KWIJT_S s), dan is het te dichtbij: stoppen en kijken; niet te zien, dan achteruit verschuiven (hooguit
       NADEREN_ACHTERUIT_MAX stappen). Ligt het dan boven de STOP_LIJN - NADEREN_KIJK_MARGE, dan wandelt hij weer doorlopend, anders
       alleen nog kleine stapjes. Bij kleine stapjes en een blokje op of onder die grens: geen stap meer, meteen de kijkhouding. Ziet hij
       daar NADEREN_KIJK_POGINGEN keer niets, dan geeft naderen() op.
       Komt er NADEREN_WAAKHOND_S s geen beeld, dan staat hij stil.
       Geeft de camera hetzelfde oude beeld nog eens, dan stopt hij meteen, zet de arm terug op de zoekhoek en wandelt pas verder
       bij een beeld van daarna.
       Ligt het blokje NADEREN_STOP_OPZIJ_BEELDEN beelden na elkaar meer dan NADEREN_STOP_OPZIJ naast het midden (DOELVAK_X), dan
       stopt hij, centreert opnieuw met draai_naar_blokje en wandelt verder (telt niet als kwijt).
    "stapjes":    2. VOORUIT_STAP_S vooruit, stilstaan, arm terug op de zoekhoek, nieuw beeld, en opnieuw vanaf 1, tot het
       blokje in de dichte zone ligt.
  Dichte zone (dezelfde kijkhouding en hetzelfde DOELVAK als de leermodus d van grijpen.py: rechtstaan, klauw OPEN op KLAUW_OPEN, arm op
  NADER_ARMHOEK). De klauw blijft open tijdens het kijken en de stapjes, op de manier van KLAUW_HOUD (grijpen.klauw_open_houden): een
  wiebel gebeurt alleen tussen twee beelden, en het volgende beeld telt pas NA_BEWEGING_WACHT s later (de klauw staat dan stil).
  rechtstaan (kup) doet hij alleen bij de eerste keer. Daarna staat hij al zo door kbalance (dezelfde poten). Let op: kbalance na een
  stapje of draai zet de klauw even dicht, de kijkhouding zet hem meteen weer open.
  Het grijpen begint met de klauw al open en slaat het openen over. Terug naar de zoekhouding: klauw weer dicht.
    3. elke meting is de MEDIAAN van NADEREN_MEDIAAN_BEELDEN (3) beelden, op het ZWAARTEPUNT van de gekleurde pixels. Afwijkingen in pixels
       t.o.v. het midden van het doelvak (DOELVAK_X/Y). Per ronde 1 handeling:
       - links/rechts (x): het lichaam draait (zo lang als de afwijking vraagt, DRAAI_PIXELS_PER_S, tussen DRAAI_STAP_MIN_S en
         DRAAI_STAP_S), of in de arm-modi dichtbij de arm evenredig (zie boven). Ver weg (buiten de fijne zone) telt opzij alleen
         MIDDEN_MARGE: dan stapt hij vooruit, met de arm recht.
       - voor/achter (y): ligt het blokje nog buiten de FIJNE ZONE (meer dan FIJN_ZONE_Y van het doelvak) en te ver: een stapje wandelen,
         VOORUIT_STAP_KLEIN_S naar VOORUIT_STAP_MIN_S. NOOIT achteruit wandelen (dat duwde het blokje weg).
         In de fijne zone, of als het te dichtbij ligt, wandelt hij NIET meer: het lichaam schuift (de schouders van voor- en achterpoten
         gelijk, de voeten blijven staan): FIJN_GRADEN_PER_PIXEL x afwijking, binnen +-FIJN_MAX graden. Die verschuiving blijft staan tijdens
         het grijpen en telt op bij GRIJP_NAAR_VOOR. Welke kant + het lichaam opschuift leert hij zelf (FIJN_RICHTING, bewaard in parameters.py).
         Is de grens FIJN_MAX bereikt en ligt het blokje nog niet goed: False met een melding (verder weg leggen of FIJN_MAX hoger).
       Ziet hij het blokje in de kijkhouding niet, dan kijkt hij eerst in de zoekhouding: nog voor hem = klein stapje vooruit;
       ook daar niet en het was net dichtbij = het lichaam naar achter verschuiven (niet wandelen).
  Kwijt (na DRAAI_KWIJT_BEELDEN beelden), hooguit NADEREN_ZOEKDRAAIEN keer: naar de kant waar het blokje het LAATST lag draaien;
    lag het in het midden, dan eerst achteruit.
    4. "goed" = binnen +-DOELVAK_TOL_X en +-DOELVAK_TOL_Y pixels van het midden van het doelvak (breedte en hoogte van het vak tellen niet
       meer mee), NADEREN_GOED_BEELDEN (2) metingen na elkaar (groen kader): stoppen, True.
  Beelden: de server leest de stream van de camera zelf. Na een beweging neemt hij het eerste beeld dat NA het stoppen plus NA_BEWEGING_WACHT s
  (alleen het uitwiebelen, standaard 0,15) binnenkwam (robot.foto(na=...)), zonder vaste wachttijd en zonder beeld weg te gooien, en beweegt pas weer als 2 beelden na elkaar hetzelfde
  zeggen (middelpunt binnen NADEREN_ZELFDE_PIXELS pixels). OUTPUT zegt hoeveel s na de beweging het gebruikte beeld kwam.
  False na NADEREN_MAX_SECONDEN (gecontroleerd tussen twee bewegingen) of als hij het blokje ook na het zoeken niet vindt.
De gyro volgt GYRO_PER_ACTIE bij wandelen, draaien en stilstaan. In de kijkhouding staat hij zoals bij "grijpen", net als
waarmee het DOELVAK is afgesteld.

Arm draaien (modi d en e, naderen(kleur, arm=True)): hetzelfde naderen, maar in de dichte zone draait hij NIET het lichaam maar de ARM
(joint 0 = de nek, met camera en klauw) om het blokje in het doelvak te krijgen:
  - ligt het blokje links/rechts naast het doelvak (meer dan DOELVAK_TOL_X pixels), dan draait joint 0 EVENREDIG: nieuwe hoek = huidige hoek +
    ARM_GRADEN_PER_PIXEL x afwijking in x (ook bij een grote afwijking dus in een keer bijna goed), binnen +-ARM_DRAAI_MAX graden. Ligt de
    nodige hoek daarbuiten, dan gaat de arm terug naar 0 en draait hij eerst het lichaam een tikje bij (zoals zonder arm).
  - de richting leert hij zelf: brengt een armstap het blokje de VERKEERDE KANT op (meer dan ARM_DRAAI_RICHTING_MARGE van de beeldbreedte),
    dan draait ARM_DRAAI_RICHTING om (+1 of -1) en wordt dat meteen in parameters.py bewaard (alleen die regel).
  - ziet hij het blokje dichtbij niet, dan kijkt hij eerst met de arm op -ARM_SCAN_HOEK, +ARM_SCAN_HOEK en 0 voor hij het lichaam draait of opgeeft.
  - kbalance en kup zetten joint 0 weer op 0: na elke beweging stuurt hij de armhoek opnieuw. Tijdens het grijpen en de zwaai naar het bakje
    blijft joint 0 staan (grijpen stuurt joint 0 nooit); pas daarna gaat hij terug naar 0.
  - OUTPUT toont bij elke stap de armhoek (joint 0), waar het blokje ligt en wat hij doet.

Keuze en schuifjes (tabblad Python scripts, boven de uitleg; Opslaan zet ze in parameters.py): NADEREN_MANIER, STOP_LIJN, STOP_VOORUITKIJK, ACHTERUIT_STAP_S, VOORUIT_STAP_S, VOORUIT_STAP_KLEIN_S,
VOORUIT_STAP_MIN_S, DRAAI_STAP_MIN_S, NA_BEWEGING_WACHT, NADEREN_MAX_SECONDEN, NADER_POGINGEN, FIJN_ZONE_Y, FIJN_GRADEN_PER_PIXEL, FIJN_MAX,
ARM_GRADEN_PER_PIXEL, ARM_DRAAI_MAX, DOELVAK_TOL_X, DOELVAK_TOL_Y, en de schuifjes van "Draaien". (ACHTERUIT_STAP_S wordt in de dichte zone niet meer gebruikt.)
Elke grijppoging komt als een regel in docs/grijplog.csv: tijd, kleur, eind_dx_px, eind_dy_px, armhoek, lichaamsverschuiving, gelukt (ja/nee,
volgens de KLAUWZONE-meting van het grijpen).
Ze werken ook terwijl het script loopt (de maximale tijd vanaf de volgende poging).

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect, dan ▶ Run. Kies n, g, d of e, typ de kleur, leg het blokje
20 tot 50 cm voor hem (recht of schuin) en druk Enter.
  n: naderen (lichaam draaien). Als hij stopt: "Ligt het blokje goed om te grijpen? j/n".
  g: naderen en grijpen (lichaam draaien): hij nadert, grijpt en legt het blokje in het bakje, daarna "In het bakje? j/n". Zitten er
     BAKJE_LEEG_NA blokjes in, dan vraagt hij om het bakje met de hand leeg te maken.
  d: "naderen (arm draaien)": zoals n, maar in de dichte zone draait de arm. Leg het blokje ook eens schuin: links/rechts naast het doelvak.
  e: "naderen en grijpen (arm draaien)": zoals d, dan meteen grijpen_naar_bakje(kleur) met de arm in die zijhoek; daarna "In het bakje? j/n".

Testmodus a (arm_draaien): typ a, kies een kleur, druk Enter. Joint 0 (de nek) gaat rustig naar -20, 0, +20 en 0 (ARM_DRAAI_TEST_*
in parameters.py), met het live beeld erbij. Kijk of arm en camera links/rechts draaien en welke kant + is; je beantwoordt dat in OUTPUT.

Klaar als: n en d: recht en schuin telkens minstens 4 van de 5 keer j. g en e: de meeste keren j.
"""

NODIG = ["robot", "camera"]

import csv
import os
import statistics
import sys
import threading
import time

import parameters as P
import robot

for _map in ("kleur", "grijpen", "zoeken"):
    _pad = os.path.join(P.MAP, _map)
    if _pad not in sys.path:
        sys.path.append(_pad)
import cv2
import draai_naar_blokje
import grijpen
import grijpen_naar_bakje
import zoek_blokje

# stil = laatste beweging, z = laatst gebruikte beeld; x en doelvak_x = waar het blokje het laatst opzij lag (beide houdingen);
# y = de hoogte waarop het het laatst in de ZOEKHOUDING gezien is.
_laatste = {"stil": 0.0, "z": None, "x": None, "y": None, "doelvak_x": None}
# hoek = de hoek van joint 0 (de nek) zoals hij nu bevolen is; kbalance en kup zetten hem weer op 0, dus na elke beweging sturen we hem opnieuw.
_nek = {"hoek": 0}
# eind = (dx, dy) in pixels van de laatste meting in de dichte zone (voor grijplog.csv).
_laatste["eind"] = None
# houd = grijpen.klauw_open_houden() zolang hij in de dichte zone kijkt (klauw open); None = de klauw hoort niet open gehouden te worden.
_laatste["houd"] = None
LOG_KOP = ["tijd", "kleur", "eind_dx_px", "eind_dy_px", "armhoek", "lichaamsverschuiving", "gelukt"]


def _onthoud(z, zoekhouding=True):
    """Bewaar waar het blokje in dit beeld ligt (niets gezien = het vorige blijft staan)."""
    if z is not None and z.vlek is not None:
        _laatste["x"], _laatste["doelvak_x"] = z.midden[0], z.w["doelvak_x"]
        if zoekhouding:
            _laatste["y"] = z.midden[1]


def _achter():
    """ACHTERUIT_STAP_S zoals het schuifje nu staat."""
    return robot.naderen_instellingen()["achteruit"]


def _was_dichtbij():
    return _laatste["y"] is not None and _laatste["y"] >= P.NADEREN_DICHTBIJ_Y


class _Waakhond:
    """Stuurt kbalance als er NADEREN_WAAKHOND_S s geen nieuw beeld komt (een foto kan seconden hangen): nooit blind doorlopen."""

    def __init__(self):
        self.timer, self.gebeten = None, False

    def voed(self):
        self.stop()
        self.timer = threading.Timer(P.NADEREN_WAAKHOND_S, self._bijt)
        self.timer.daemon = True
        self.timer.start()

    def stop(self):
        if self.timer:
            self.timer.cancel()

    def _bijt(self):
        self.gebeten = True
        print(f"  Al {P.NADEREN_WAAKHOND_S:g} s geen nieuw beeld: stilstaan.", flush=True)
        robot.stuur_stil(P.CMD_STIL)


def _teken(z, stop_lijn):
    """Het beeld van de zoekhouding: kaders, middenzone, kruisje en de STOP_LIJN."""
    uit = draai_naar_blokje.teken(z, robot.draai_instellingen()["marge"])
    hoogte, breedte = uit.shape[:2]
    y = int(stop_lijn * hoogte)
    cv2.line(uit, (0, y), (breedte, y), P.STOP_LIJN_KLEUR, P.KADER_DIKTE)
    cv2.putText(uit, "STOP_LIJN", (4, max(10, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, P.LIJN_LABEL_SCHAAL, P.STOP_LIJN_KLEUR, 1, cv2.LINE_AA)
    return uit


def _doorlopen(kleur, einde):
    """Wandelen en bijsturen zonder te stoppen. De robot moet in zoekhouding staan en het blokje voor hem hebben.
    True = het blokje haalt (straks) de STOP_LIJN; "dichtbij" = het verdween terwijl het al dichtbij was; None = kwijt;
    "scheef" = te ver naast het midden, eerst opnieuw centreren; False = de tijd is om. Hij staat in alle gevallen stil na afloop."""
    robot.gyro_voor("wandelen")
    hond = _Waakhond()
    gang, gewisseld, kwijt = None, 0.0, 0
    vorige_y, over = None, 0   # over = zoveel beelden na elkaar haalt het de STOP_LIJN
    gezien = time.time()   # wanneer het blokje het laatst in beeld was
    beeld_tijd, oud_sinds = None, None   # tijd van het vorige beeld; oud_sinds = sinds wanneer hij op een nieuw beeld wacht
    opzij = 0   # zoveel beelden na elkaar ligt het meer dan NADEREN_STOP_OPZIJ naast het midden
    na = None   # na een oud beeld: alleen een beeld van na dit tijdstip telt
    try:
        hond.voed()
        robot.start_lopen(P.CMD_VOORUIT)
        gang, gewisseld = P.CMD_VOORUIT, time.time()
        while time.time() < einde:
            w = robot.naderen_instellingen()
            marge = robot.draai_instellingen()["marge"]
            begin = time.time()
            z = robot.zie_blokje(kleur) if na is None else robot.zie_blokje(kleur, na=na)
            duur = time.time() - begin
            tijd = robot.beeld_info().get("tijd")
            if tijd is not None and tijd == beeld_tijd:   # hetzelfde oude beeld: niet blind doorlopen
                if oud_sinds is None:
                    print("OUD BEELD: de camera gaf geen nieuw beeld. Meteen stoppen tot er een nieuw is.", flush=True)
                    hond.stop()
                    robot.stop_lopen()
                    gang, oud_sinds = None, begin
                    _zoek_arm()   # kbalance zette de arm op 0
                    _bewogen()
                    na = time.time() + w["wacht"]
                continue
            beeld_tijd, na = tijd, None
            if oud_sinds is not None:
                print("Weer een nieuw beeld: verder.", flush=True)
                gezien += time.time() - oud_sinds   # het stilstaan telt niet mee voor "kwijt"
                oud_sinds = None
                robot.gyro_voor("wandelen")   # stop_lopen zette de gyro op "stilstaan"
            hond.voed()
            robot.toon_live(_teken(z, w["stop_lijn"]))
            if hond.gebeten:
                hond.gebeten, gang = False, None   # hij staat stil: de gang opnieuw sturen
            if z.vlek is None:
                opzij = 0
                kwijt += 1   # gemiste beelden na elkaar
                weg = time.time() - gezien
                if _was_dichtbij():
                    if kwijt >= P.NADEREN_DICHTBIJ_KWIJT_BEELDEN and weg >= P.NADEREN_DICHTBIJ_KWIJT_S:   # niet op 1 gemist beeld
                        print(f"Uit beeld terwijl het dichtbij was (y = {_laatste['y']:.2f}): te dichtbij, stoppen.", flush=True)
                        return "dichtbij"
                    continue
                if kwijt >= P.DRAAI_KWIJT_BEELDEN and weg >= P.NADEREN_WANDEL_KWIJT_S:   # in tijd: bij 30 beelden/s zijn 3 beelden maar 0,1 s
                    print(f"Al {weg:.1f} s geen {kleur} blokje. Kwijt: stoppen en opnieuw zoeken.", flush=True)
                    return None
                if kwijt == 1:
                    print(f"Tijdens het wandelen even geen {kleur} blokje: hij loopt hooguit {P.NADEREN_WANDEL_KWIJT_S:g} s door.", flush=True)
                continue
            x, y = z.midden
            scheef = x - z.w["doelvak_x"]
            zakt = 0.0 if vorige_y is None else max(0.0, (y - vorige_y) / (kwijt + 1))   # per beeld, ook over gemiste beelden
            vorige_y, kwijt, gezien = y, 0, time.time()
            _onthoud(z)
            straks = y + zakt * w["vooruitkijk"]
            print(f"  Wandelen: y = {y:.2f}, zakt {zakt:.2f} per beeld, straks {straks:.2f} (STOP_LIJN {w['stop_lijn']:.2f}), "
                  f"zijafwijking {scheef:+.2f}, beeld in {duur:.2f} s.", flush=True)
            over = over + 1 if straks >= w["stop_lijn"] else 0
            if over >= P.STOP_LIJN_BEELDEN:   # niet op 1 uitschieter stoppen
                print("Haalt de STOP_LIJN: stoppen, dan kleine stapjes.", flush=True)
                return True
            opzij = opzij + 1 if abs(scheef) > P.NADEREN_STOP_OPZIJ else 0
            if opzij >= P.NADEREN_STOP_OPZIJ_BEELDEN:
                print(f"TE VER OPZIJ: {opzij} beelden na elkaar meer dan {P.NADEREN_STOP_OPZIJ:.2f} naast het midden. "
                      "Stoppen en opnieuw centreren.", flush=True)
                return "scheef"
            if abs(scheef) > marge:
                wens = P.CMD_BOCHT_LINKS if scheef < 0 else P.CMD_BOCHT_RECHTS
            elif abs(scheef) <= marge / 2 or gang is None:
                wens = P.CMD_VOORUIT
            else:
                wens = gang   # tussen de halve en de hele marge: niet heen en weer wisselen
            if gang is None or (wens != gang and time.time() - gewisseld >= P.NADEREN_BOCHT_MIN_S):
                robot.start_lopen(wens)
                gang, gewisseld = wens, time.time()
        return False
    finally:
        hond.stop()
        robot.stop_lopen()


def _bewogen():
    """Aanroepen na het laatste commando van een beweging: vanaf nu telt NA_BEWEGING_WACHT."""
    _laatste["stil"] = time.time()


def _na_draai():
    """Na een draai van draai_naar_blokje: kbalance zette de arm op 0, dus eerst terug op de zoekhoek, anders kijkt hij te laag."""
    _zoek_arm()
    _bewogen()


def _zelfde(a, b):
    """Zeggen twee beelden hetzelfde? Allebei niets gezien, of het middelpunt hooguit NADEREN_ZELFDE_PIXELS pixels verschoven."""
    if a.vlek is None or b.vlek is None:
        return a.vlek is None and b.vlek is None
    hoogte, breedte = b.beeld.shape[:2]
    return (abs(a.midden[0] - b.midden[0]) * breedte <= P.NADEREN_ZELFDE_PIXELS
            and abs(a.midden[1] - b.midden[1]) * hoogte <= P.NADEREN_ZELFDE_PIXELS)


def _klauw_houden(na):
    """Voor elk beeld aanroepen: houdt de klauw open (alleen in de dichte zone). Bewoog de klauw nu, dan telt pas een beeld van
    NA_BEWEGING_WACHT s later. Geeft het tijdstip waarna het volgende beeld mag komen (minstens 'na')."""
    houd = _laatste["houd"]
    if houd is None:
        return na
    aantal = houd.aantal()
    houd()
    if houd.aantal() == aantal:
        return na
    return max(na, time.time() + robot.naderen_instellingen()["wacht"])


def _zwaartepunt(z):
    """Het zwaartepunt (x, y) in pixels van de gekleurde pixels van het gekozen blokje: dezelfde kleurgrenzen en hetzelfde ruisfilter als het
    zoeken, binnen het kader van de vlek. Zonder pixels (kan eigenlijk niet) het midden van het kader."""
    _, x, y, b, h, zone = z.vlek
    stukken, erode, dilateer = z.grenzen[z.kleur], z.w["erode"], z.w["dilateer"]
    if zone == "ver":
        stukken, erode, dilateer = zoek_blokje.soepeler(stukken, z.w["soepeler"]), z.w["ver_erode"], z.w["ver_erode"]
    hsv = cv2.cvtColor(z.beeld[y:y + h, x:x + b], cv2.COLOR_BGR2HSV)
    momenten = cv2.moments(zoek_blokje.ruisfilter(zoek_blokje.ruw_masker(hsv, stukken), erode, dilateer), binaryImage=True)
    if momenten["m00"] == 0:
        return x + b / 2, y + h / 2
    return x + momenten["m10"] / momenten["m00"], y + momenten["m01"] / momenten["m00"]


def _kijk_mediaan(kleur):
    """Een meting voor de dichte zone: NADEREN_MEDIAAN_BEELDEN beelden na elkaar (het eerste NA het stoppen + NA_BEWEGING_WACHT, de rest steeds
    nieuwer), per beeld het zwaartepunt van de gekleurde pixels, en de MEDIAAN van x en y. Is het blokje in minder dan de helft van de
    beelden gezien, dan telt het als niet gezien (Zicht met vlek None). Geeft een Zicht waarvan midden de mediaan is."""
    na = _laatste["stil"] + robot.naderen_instellingen()["wacht"]
    zichten = []
    for _ in range(P.NADEREN_MEDIAAN_BEELDEN):
        na = _klauw_houden(na)
        zichten.append(robot.zie_blokje(kleur, na=na))
        na = robot.beeld_info()["tijd"]
    gezien = [z for z in zichten if z.vlek is not None]
    if len(gezien) * 2 <= len(zichten):
        print(f"  Blokje in {len(gezien)} van {len(zichten)} beelden gezien: telt als niet gezien.", flush=True)
        z = zichten[-1]._replace(vlek=None, richting=None, afstand=None, onderrand=None, midden=None)
    else:
        punten = [_zwaartepunt(z) for z in gezien]
        hoogte, breedte = gezien[-1].beeld.shape[:2]
        xs, ys = [p[0] for p in punten], [p[1] for p in punten]
        mx, my = statistics.median(xs), statistics.median(ys)
        z = gezien[-1]._replace(midden=(mx / breedte, my / hoogte), richting=robot.richting_t_o_v_doelvak(mx / breedte, gezien[-1].w))
        print(f"  Mediaan van {len(gezien)} beelden: zwaartepunt x = {mx:.0f}, y = {my:.0f} px (spreiding x {max(xs) - min(xs):.0f}, "
              f"y {max(ys) - min(ys):.0f} px), laatste beeld {robot.beeld_info()['tijd'] - _laatste['stil']:.2f} s na stil.", flush=True)
    _laatste["z"] = z
    return z


def _kijk(kleur, mediaan=False):
    """Een betrouwbaar beeld: het eerste beeld dat NA de laatste beweging + NA_BEWEGING_WACHT s binnenkwam (foto(na=...): zeker niet van voor
    het stoppen), dan nieuwere beelden tot 2 na elkaar hetzelfde zeggen. OUTPUT zegt hoe oud het beeld is en hoeveel beelden per seconde
    de stream haalt. Geeft dat Zicht, of None na NADEREN_BEELDEN_MAX beelden.
    mediaan=True (de dichte zone): de mediaan van NADEREN_MEDIAAN_BEELDEN beelden, op het zwaartepunt van de gekleurde pixels (_kijk_mediaan)."""
    if mediaan:
        return _kijk_mediaan(kleur)
    wacht = robot.naderen_instellingen()["wacht"]
    vorige = robot.zie_blokje(kleur, na=_klauw_houden(_laatste["stil"] + wacht))   # het eerste beeld dat NA het stoppen (en het uitwiebelen) binnenkwam
    for _ in range(P.NADEREN_BEELDEN_MAX - 1):
        z = robot.zie_blokje(kleur, na=_klauw_houden(robot.beeld_info()["tijd"]))   # en dan telkens een beeld dat nieuwer is dan het vorige
        if _zelfde(vorige, z):
            print(f"  Twee beelden komen overeen; gebruikt beeld {robot.beeld_info()['tijd'] - _laatste['stil']:.2f} s na stil.", flush=True)
            _laatste["z"] = z
            return z
        print("  Twee beelden komen NIET overeen: nog niet bewegen, nieuw beeld.", flush=True)
        vorige = z
    return None


def _fractie(z):
    """0 = het blokje ligt op de hoogte van het doelvak (of lager), 1 = helemaal bovenaan in beeld."""
    rand = z.w["doelvak_y"] - z.w["doelvak_h"] / 2
    return min(1.0, max(0.0, (rand - z.midden[1]) / rand)) if rand > 0 else 0.0


def _schaal(fractie, dichtbij, ver):
    """Van 'dichtbij' (fractie 0) evenredig naar 'ver' (fractie 1)."""
    return dichtbij + fractie * (max(ver, dichtbij) - dichtbij)


def _zoek_arm():
    """De arm terug op de zoekhoek: stilstaan (kbalance) zet hem op 0."""
    robot.stuur(f"i {P.ARM} {robot.zoekinstellingen()['arm']}", P.NADER_WACHT)


def _nek_zetten(hoek, van=None):
    """Joint 0 (de nek: draait arm, camera en klauw links/rechts) rustig naar 'hoek' graden, in stapjes (_nek_naar). van = waar hij nu echt
    staat, als dat niet de laatst bevolen hoek is (na kbalance: 0)."""
    van = _nek["hoek"] if van is None else van
    _nek["hoek"] = int(hoek)
    if van == _nek["hoek"]:
        robot.stuur(f"i {P.NEK} {_nek['hoek']}")
    else:
        _nek_naar(van, _nek["hoek"])


def _nek_terug():
    """Joint 0 terug naar 0 (alleen als hij niet al op 0 staat)."""
    if _nek["hoek"]:
        print(f"Arm (joint {P.NEK}) terug van {_nek['hoek']:+d} naar 0 graden.", flush=True)
        _nek_zetten(0)


def _zoekhouding():
    _nek["hoek"] = 0   # rechtstaan (kup) zet joint 0 weer op 0
    _laatste["houd"] = None   # de klauw gaat weer dicht
    robot.zoekhouding()
    robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_dicht']}")
    _bewogen()


def _kijkhouding(eerst=False):
    """Dezelfde houding als de leermodus d van grijpen.py: klauw OPEN, arm op NADER_ARMHOEK. eerst=True (binnenkomen in de dichte zone):
    eerst rechtstaan. Daarna niet meer: na een beweging staat hij al recht door kbalance.
    Stond joint 0 gedraaid (arm draaien) of het lichaam verschoven (fijne zone), dan krijgen ze dezelfde waarde opnieuw: kup en kbalance
    zetten ze op 0."""
    schuif = robot.LICHAAM_SCHUIF
    if eerst:
        robot.rechtstaan()
    robot.kijkhouding(klauw_open=True)
    if schuif:
        robot.lichaam_schuiven(schuif)
    if _nek["hoek"]:
        _nek_zetten(_nek["hoek"], van=0)   # kbalance zette joint 0 op 0
    _bewogen()


def _schuif_grens(graden, w):
    """graden binnen +-FIJN_MAX (schuifje), als geheel getal."""
    return int(round(max(-w["fijn_max"], min(w["fijn_max"], graden))))


def _schuif(graden, gyro=False):
    """Het lichaam verschuiven: de schouders (joints 8-11) op 'graden' (robot.lichaam_schuiven), de voeten blijven staan. De gyro moet uit
    zijn (de kijkhouding zet hem uit); gyro=True zet hem eerst uit (in de zoekhouding staat hij aan en trekt hij de schouders terug)."""
    if gyro:
        robot.gyro_voor("grijpen")
    robot.lichaam_schuiven(graden)
    _bewogen()


def _schuif_terug():
    """De verschuiving weg (na het grijpen en de zwaai, of na de test)."""
    if robot.LICHAAM_SCHUIF:
        print(f"Lichaam terug van {robot.LICHAAM_SCHUIF:+d} naar 0 graden verschuiving.", flush=True)
        robot.lichaam_terug()


def _log_grijp(kleur, gelukt, armhoek, schuif, eind):
    """Een regel per grijppoging in grijplog.csv (P.GRIJPLOG): tijd, kleur, eindafwijking x en y in pixels van de laatste meting voor het
    grijpen, armhoek (joint 0), lichaamsverschuiving (graden), gelukt (ja/nee: het blokje zat vast volgens de KLAUWZONE-meting van
    grijpen(), en ging in het bakje). Staat het bestand open in een ander programma, dan een waarschuwing en het script gaat door."""
    dx, dy = eind if eind else (None, None)
    try:
        os.makedirs(os.path.dirname(P.GRIJPLOG), exist_ok=True)
        nieuw = not os.path.exists(P.GRIJPLOG) or os.path.getsize(P.GRIJPLOG) == 0
        with open(P.GRIJPLOG, "a", newline="", encoding="utf-8") as bestand:
            schrijver = csv.writer(bestand)
            if nieuw:
                schrijver.writerow(LOG_KOP)
            schrijver.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), kleur, "" if dx is None else f"{dx:.0f}", "" if dy is None else f"{dy:.0f}",
                                armhoek, schuif, "ja" if gelukt else "nee"])
        afwijking = "onbekend" if dx is None else f"{dx:+.0f},{dy:+.0f} px"
        print(f"  Log: {os.path.normpath(P.GRIJPLOG)} (eindafwijking {afwijking}, arm {armhoek:+d}, verschuiving {schuif:+d}, "
              f"{'gelukt' if gelukt else 'niet gelukt'}).", flush=True)
    except OSError as fout:
        print(f"  Waarschuwing: kon niet loggen in {P.GRIJPLOG} ({fout}). Het script gaat door.", flush=True)


def _arm_scannen(kleur):
    """Het blokje dichtbij niet gezien: met de arm kijken op -ARM_SCAN_HOEK, +ARM_SCAN_HOEK en 0. Geeft het Zicht waarin het blokje
    staat (de arm blijft op die hoek), of None (de arm staat dan op 0)."""
    for hoek in (-P.ARM_SCAN_HOEK, P.ARM_SCAN_HOEK, 0):
        print(f"Niet gezien: met de arm kijken op {hoek:+d} graden (joint {P.NEK}).", flush=True)
        _nek_zetten(hoek)
        _bewogen()
        z = _kijk(kleur)
        if z is not None and z.vlek is not None:
            print(f"Gezien met de arm op {hoek:+d} graden.", flush=True)
            return z
    print("Ook met de arm niet gezien.", flush=True)
    return None


def _kijk_zoek(kleur):
    """_kijk() in de zoekhouding: onthoudt ook op welke hoogte het blokje lag."""
    z = _kijk(kleur)
    _onthoud(z)
    return z


def _achteruit_tot_zichtbaar(kleur):
    """Te dichtbij (onder de klauw uit beeld): het lichaam in stapjes naar ACHTER verschuiven (NIET wandelen: dat duwde het blokje weg) tot het
    in de zoekhouding weer te zien is, hooguit tot -FIJN_MAX graden. True = gezien."""
    w = robot.naderen_instellingen()
    for nummer in range(1, P.NADEREN_ACHTERUIT_MAX + 1):
        graden = _schuif_grens(-w["fijn_richting"] * w["fijn_max"] * nummer / P.NADEREN_ACHTERUIT_MAX, w)
        print(f"Te dichtbij: lichaam naar achter verschuiven, schouders {graden:+d} graden ({nummer}/{P.NADEREN_ACHTERUIT_MAX}).", flush=True)
        _schuif(graden, gyro=True)
        z = _kijk_zoek(kleur)
        if z is not None and z.vlek is not None:
            print("Weer in beeld: verder met kleine stapjes.", flush=True)
            return True
    print("Ook na het achteruit verschuiven niet gezien: leg het blokje verder weg.", flush=True)
    return False


def _zoeken(poging):
    """Na "kwijt": naar de kant waar het blokje het LAATST lag. Lag het in het midden: eerst het lichaam naar achter verschuiven, daarna bijdraaien."""
    scheef = _laatste["x"] - _laatste["doelvak_x"]
    kant = "links" if scheef < 0 else "rechts"
    print(f"Zoeken {poging}/{P.NADEREN_ZOEKDRAAIEN}: het lag laatst op x = {_laatste['x']:.2f} "
          f"(zijafwijking {scheef:+.2f}).", flush=True)
    if poging == 1 and abs(scheef) <= robot.draai_instellingen()["marge"]:
        w = robot.naderen_instellingen()
        graden = _schuif_grens(robot.LICHAAM_SCHUIF - w["fijn_richting"] * w["fijn_max"] / 2, w)
        print(f"Het lag in het midden: eerst het lichaam naar achter verschuiven (schouders {graden:+d} graden).", flush=True)
        _schuif(graden, gyro=True)
    else:
        print(f"Bijdraaien naar {kant}.", flush=True)
        (robot.draai_links if kant == "links" else robot.draai_rechts)(robot.draai_instellingen()["stap"])
    _zoek_arm()
    _bewogen()


def _laatste_stuk(kleur, einde, arm=False):
    """Het stuk in de dichte zone. True = het blokje ligt goed (binnen +-DOELVAK_TOL_X en +-DOELVAK_TOL_Y pixels van het midden van het
    DOELVAK, NADEREN_GOED_BEELDEN metingen na elkaar); False = de tijd is om of het lukt niet meer (te dichtbij, FIJN_MAX bereikt);
    "kwijt" = het was te zien en is nu weg; None = in de kijkhouding nog niet gezien.
    Elke meting is de mediaan van NADEREN_MEDIAAN_BEELDEN beelden op het zwaartepunt van de gekleurde pixels. Per ronde 1 handeling:
      x (links/rechts): arm=True: joint 0 draait de ARM evenredig (ARM_GRADEN_PER_PIXEL x afwijking, binnen +-ARM_DRAAI_MAX; ligt de nodige
        hoek daarbuiten, dan eerst het lichaam een tikje bijdraaien en de arm terug naar 0). arm=False: het lichaam draait.
      y (voor/achter): ligt het blokje nog ver voor de FIJNE ZONE (meer dan FIJN_ZONE_Y van het doelvak), dan een stapje wandelen (nooit
        achteruit). In de fijne zone, of als het te dichtbij ligt, wandelt hij NIET meer: het lichaam schuift (schouders voor- en achterpoten
        gelijk, de voeten blijven staan), FIJN_GRADEN_PER_PIXEL x afwijking, binnen +-FIJN_MAX graden.
    Bij True blijven de armhoek en de lichaamsverschuiving staan voor het grijpen."""
    _kijkhouding(eerst=True)
    _laatste["houd"] = grijpen.klauw_open_houden()
    gezien, vorige = False, None
    goed = kwijt = 0
    # voor_arm = (dx, graden gedraaid) van de laatste armstap, voor_schuif = |dy| voor de laatste schuifstap: ging die de goede kant op?
    voor_arm = voor_schuif = None
    _laatste["eind"] = None
    while time.time() < einde:
        w = robot.naderen_instellingen()
        z = _kijk(kleur, mediaan=True)
        vorige_arm, voor_arm = voor_arm, None
        vorige_schuif, voor_schuif = voor_schuif, None
        if z is None:
            goed = 0
            continue
        if z.vlek is None:
            goed = 0
            if gezien and vorige == "vooruit":
                graden = _schuif_grens(robot.LICHAAM_SCHUIF - w["fijn_richting"] * w["fijn_max"] / 2, w)
                print(f"Na het stapje vooruit uit beeld: te dichtbij, het lichaam naar achter verschuiven (schouders {graden:+d} graden).", flush=True)
                _schuif(graden)
                vorige = "schuif"
                continue
            kwijt += 1
            print(f"Geen {kleur} blokje in de kijkhouding ({kwijt}/{P.DRAAI_KWIJT_BEELDEN}).", flush=True)
            if kwijt >= P.DRAAI_KWIJT_BEELDEN:
                if arm and _arm_scannen(kleur) is not None:
                    kwijt = 0   # gezien met de arm gedraaid: gewoon verder centreren
                    continue
                if not gezien:
                    return None
                print("Blokje kwijt.", flush=True)
                return "kwijt"
            continue
        gezien, kwijt = True, 0
        _onthoud(z, zoekhouding=False)
        hoogte, breedte = z.beeld.shape[:2]
        dx = (z.midden[0] - z.w["doelvak_x"]) * breedte       # pixels: + = het blokje ligt rechts van het midden van het doelvak
        dy = (z.midden[1] - z.w["doelvak_y"]) * hoogte        # pixels: + = te dichtbij (lager in beeld), - = te ver
        fout_y = z.midden[1] - z.w["doelvak_y"]               # dezelfde afwijking als fractie van het beeld, voor FIJN_ZONE_Y
        _laatste["eind"] = (dx, dy)
        goed_nu = abs(dx) <= w["tol_x"] and abs(dy) <= w["tol_y"]
        robot.toon_live(grijpen.teken_doelvak(z, goed_nu))
        draaien = robot.draai_instellingen()
        fractie = _fractie(z)
        tekst = (f"{'Armhoek (joint %d) %+d graden. ' % (P.NEK, _nek['hoek']) if arm else ''}"
                 f"Verschuiving {robot.LICHAAM_SCHUIF:+d} graden. Blokje x {z.midden[0] * breedte:.0f} y {z.midden[1] * hoogte:.0f} px, "
                 f"afwijking dx {dx:+.0f} (mag {w['tol_x']}), dy {dy:+.0f} (mag {w['tol_y']}) px")
        if goed_nu:
            goed += 1
            print(f"{tekst}: ligt goed ({goed}/{P.NADEREN_GOED_BEELDEN}), niet bewegen.", flush=True)
            if goed >= P.NADEREN_GOED_BEELDEN:
                return True
            continue
        goed = 0
        # De richtingen leren. Arm: alleen omdraaien als het blokje de VERKEERDE KANT op ging. Voorbij het doel schieten telt niet:
        # dan klopt de richting, en is de stap alleen te groot.
        if (vorige_arm is not None and abs(dx - vorige_arm[0]) > P.ARM_DRAAI_RICHTING_MARGE * breedte
                and (dx - vorige_arm[0]) * vorige_arm[1] * w["arm_richting"] > 0):
            w["arm_richting"] = -w["arm_richting"]
            print(f"{tekst}: de armstap bracht het blokje de VERKEERDE kant op ({vorige_arm[0]:+.0f} -> {dx:+.0f} px): "
                  f"ARM_DRAAI_RICHTING wordt {w['arm_richting']:+d} (bewaard in parameters.py).", flush=True)
            robot.arm_richting_opslaan(w["arm_richting"])
        if vorige_schuif is not None and abs(dy) > vorige_schuif + P.FIJN_RICHTING_MARGE_PX:
            w["fijn_richting"] = -w["fijn_richting"]
            print(f"{tekst}: de verschuiving bracht het blokje VERDER van het doelvak ({vorige_schuif:.0f} -> {abs(dy):.0f} px): "
                  f"FIJN_RICHTING wordt {w['fijn_richting']:+d} (bewaard in parameters.py).", flush=True)
            robot.fijn_richting_opslaan(w["fijn_richting"])
        # Ver weg (boven de fijne zone) is opzij maar ruw nodig: eerst dichterbij komen. De strenge DOELVAK_TOL_X geldt pas dichtbij.
        ver = fout_y < 0 and abs(fout_y) > w["fijn_zone"]
        mag_x = max(w["tol_x"], draaien["marge"] * breedte) if ver else w["tol_x"]
        dx_lichaam = dx + _nek["hoek"] / (w["arm_richting"] * w["arm_gpp"])   # waar het blokje zou liggen met de arm op 0
        if abs(dx_lichaam if ver else dx) > mag_x:
            if arm and not ver:
                kant = "links" if dx < 0 else "rechts"
                doel = _nek["hoek"] + w["arm_richting"] * w["arm_gpp"] * dx
                if abs(doel) <= w["arm_max"]:
                    nieuw = int(round(doel))
                    if nieuw == _nek["hoek"]:
                        nieuw += 1 if w["arm_richting"] * dx > 0 else -1   # minstens 1 graad de goede kant op
                    print(f"{tekst}: blokje {kant}, arm van {_nek['hoek']:+d} naar {nieuw:+d} graden "
                          f"({w['arm_gpp']:g} graden per pixel, grens +-{w['arm_max']}).", flush=True)
                    voor_arm = (dx, nieuw - _nek["hoek"])
                    _nek_zetten(nieuw)
                    _bewogen()
                    vorige = "arm"
                    continue
                print(f"{tekst}: de nodige armhoek {doel:+.0f} ligt buiten +-{w['arm_max']} graden: arm terug naar 0 en eerst het lichaam bijdraaien.", flush=True)
                _nek_zetten(0)
            elif _nek["hoek"]:
                _nek_zetten(0)
            kant = "links" if dx_lichaam < 0 else "rechts"
            # Zo lang draaien als de afwijking vraagt (gemeten: DRAAI_PIXELS_PER_S), nooit korter dan draai_min of langer dan een gewone draai.
            stap = min(draaien["stap"], max(w["draai_min"], abs(dx_lichaam) / P.DRAAI_PIXELS_PER_S))
            print(f"{tekst}: {stap:.2f} s draaien naar {kant}.", flush=True)
            (robot.draai_links if kant == "links" else robot.draai_rechts)(stap)
            vorige = "draai"
        elif ver and _nek["hoek"]:
            print(f"{tekst}: nog ver: eerst de arm recht, dan wandelen.", flush=True)
            _nek_zetten(0)
            _bewogen()
            vorige = "arm"
            continue
        elif ver:
            stap = _schaal(fractie, w["stap_min"], w["klein"])
            print(f"{tekst}: nog buiten de fijne zone (meer dan {w['fijn_zone']:g} van het doelvak): {stap:.2f} s vooruit.", flush=True)
            robot.vooruit(stap)
            vorige = "vooruit"
        else:
            doel = robot.LICHAAM_SCHUIF - w["fijn_richting"] * w["fijn_gpp"] * dy
            nieuw = _schuif_grens(doel, w)
            wat = "te dichtbij" if dy > 0 else "te ver"
            if nieuw == robot.LICHAAM_SCHUIF:
                if abs(doel) > w["fijn_max"]:
                    print(f"{tekst}: {wat}, maar de verschuiving staat al op de grens (+-{w['fijn_max']} graden): geef op. "
                          f"Leg het blokje {'verder weg' if dy > 0 else 'dichterbij'} of zet FIJN_MAX hoger.", flush=True)
                    return False
                nieuw += -w["fijn_richting"] if dy > 0 else w["fijn_richting"]   # minstens 1 graad de goede kant op
            print(f"{tekst}: {wat}, het lichaam schuift van {robot.LICHAAM_SCHUIF:+d} naar {nieuw:+d} graden "
                  f"({w['fijn_gpp']:g} graden per pixel, grens +-{w['fijn_max']}), de voeten blijven staan.", flush=True)
            voor_schuif = abs(dy)
            _schuif(nieuw)
            vorige = "schuif"
            continue
        _kijkhouding()
    print("De tijd is om in de dichte zone.", flush=True)
    return False


def naderen(kleur, arm=False):
    """Draai en wandel naar het blokje van 'kleur' tot zijn middelpunt in het DOELVAK ligt. Grijpt niet.
    True = het ligt goed om te grijpen (hij staat in de kijkhouding met OPEN klauw); False = kwijt of niet binnen de tijd.
    arm=True: in de dichte zone draait de arm (joint 0) het blokje in het doelvak; bij True blijft joint 0 op die hoek staan
    (de aanroeper zet hem terug met _nek_terug() als hij klaar is)."""
    maximum = robot.naderen_instellingen()["max"]
    einde = time.time() + maximum
    _laatste.update(z=None, x=None, y=None, doelvak_x=None)
    _zoekhouding()
    zoekpogingen, kleine_stapjes, opnieuw_zoeken = 0, False, False
    niet_gezien = 0   # zo vaak niets gezien in de kijkhouding
    while time.time() < einde:
        if opnieuw_zoeken:
            opnieuw_zoeken = False
            if _laatste["x"] is None or zoekpogingen >= P.NADEREN_ZOEKDRAAIEN:
                return False
            zoekpogingen += 1
            _zoeken(zoekpogingen)
        gedraaid = draai_naar_blokje.draai_naar_blokje(kleur, kijk=_kijk_zoek, bewogen=_na_draai)
        if gedraaid is None:
            continue   # nog geen twee gelijke beelden
        if not gedraaid:
            z = _laatste["z"]
            if z is not None and z.vlek is not None:
                return False   # wel gezien, maar niet in het midden te krijgen
            opnieuw_zoeken = True
            continue
        z = _laatste["z"]
        w = robot.naderen_instellingen()
        # Na "te dichtbij" of "nog niet gezien in de kijkhouding" niet meer doorlopen: alleen nog kleine stapjes.
        doorlopend = w["manier"] == "doorlopend"
        robot.toon_live(_teken(z, w["stop_lijn"]) if doorlopend else grijpen.teken_doelvak(z, False))
        waar = f"Afstand: zone {z.afstand}, hoogte in beeld y = {z.midden[1]:.2f}"
        if doorlopend and not kleine_stapjes and z.midden[1] < w["stop_lijn"]:
            print(f"{waar}: doorlopend wandelen tot STOP_LIJN ({w['stop_lijn']:.2f}).", flush=True)
            gekomen = _doorlopen(kleur, einde)
            if gekomen is False:
                break
            if gekomen is not True:
                _zoek_arm()   # kbalance zette de arm op 0: terug op de zoekhoek voor hij verder kijkt (aan de STOP_LIJN gaat hij naar beneden)
            _bewogen()
            if gekomen == "scheef":
                continue   # bovenaan de lus centreert draai_naar_blokje opnieuw; geen zoekpoging
            if gekomen == "dichtbij":
                grens = w["stop_lijn"] - P.NADEREN_KIJK_MARGE
                kijk = _kijk_zoek(kleur)
                if kijk is None or kijk.vlek is None:
                    if not _achteruit_tot_zichtbaar(kleur):
                        kleine_stapjes, opnieuw_zoeken = True, True
                        continue
                    kijk = _laatste["z"]
                kleine_stapjes = kijk.midden[1] >= grens
                if not kleine_stapjes:
                    print(f"Weer in beeld en nog ver genoeg (y = {kijk.midden[1]:.2f} < {grens:.2f}): weer doorlopend wandelen.", flush=True)
                    _schuif_terug()
                continue
            if gekomen is None:
                opnieuw_zoeken = True
                continue
        # Na "te dichtbij" of niets zien in de kijkhouding: kleine stapjes tot vlak voor de STOP_LIJN, daar geen stap meer.
        grens = w["stop_lijn"] - P.NADEREN_KIJK_MARGE
        bij_lijn = kleine_stapjes and z.midden[1] >= grens
        if bij_lijn or doorlopend and not kleine_stapjes or not doorlopend and z.afstand == "dicht":
            print("Kijkhouding en kleine stapjes.", flush=True)
            uitkomst = _laatste_stuk(kleur, einde, arm)
            if uitkomst == "kwijt":
                _zoekhouding()
                opnieuw_zoeken = True
                continue
            if uitkomst is not None:
                return uitkomst
            niet_gezien += 1
            if niet_gezien >= P.NADEREN_KIJK_POGINGEN:
                print(f"{niet_gezien} keer niets gezien in de kijkhouding: opgeven.", flush=True)
                return False
            # Niet gezien in de kijkhouding: eerst vanuit de zoekhouding nakijken of het nog voor hem ligt of eronder.
            print("Niet gezien in de kijkhouding: nakijken in de zoekhouding.", flush=True)
            kleine_stapjes = True
            _zoekhouding()
            ver = _kijk_zoek(kleur)
            if ver is None:
                continue
            if ver.vlek is None:
                if _was_dichtbij():
                    opnieuw_zoeken = not _achteruit_tot_zichtbaar(kleur)
                else:
                    opnieuw_zoeken = True
                continue
            if ver.midden[1] >= grens:
                continue   # al vlak voor de STOP_LIJN: geen stap, meteen weer de kijkhouding
            print(f"Het ligt nog voor hem: {w['klein']:g} s vooruit.", flush=True)
            stap = w["klein"]
        else:
            stap = w["klein"] if doorlopend else w["stap"]
            print(f"{waar}: {stap:g} s vooruit.", flush=True)
        robot.vooruit(stap)
        _zoek_arm()
        _bewogen()
    print(f"Na {maximum:g} s nog niet bij het blokje.", flush=True)
    return False


def _weer_in_beeld(kleur):
    """Na een mislukte greep ligt het blokje vaak onder de klauw, buiten beeld in de zoekhouding: dan eerst achteruit, anders
    vindt naderen() het niet."""
    _zoekhouding()
    z = _kijk_zoek(kleur)
    if z is None or z.vlek is None:
        _achteruit_tot_zichtbaar(kleur)


def naderen_en_grijpen(kleur, arm=False):
    """naderen(kleur) en dan grijpen_naar_bakje(kleur), bij een mislukte greep opnieuw, hooguit NADER_POGINGEN keer.
    True = het blokje is in het bakje; False = niet gegrepen, of naderen lukte niet.
    arm=True: naderen met de arm draaien; joint 0 blijft staan tijdens het grijpen en de zwaai naar het bakje en gaat pas daarna terug naar 0."""
    try:
        poging = 0
        while poging < (pogingen := robot.naderen_instellingen()["pogingen"]):   # het schuifje werkt ook tijdens het lopen
            poging += 1
            if poging > 1:
                _weer_in_beeld(kleur)
            print(f"Naderen en grijpen, poging {poging}/{pogingen}.", flush=True)
            if not naderen(kleur, arm):
                return False
            armhoek, schuif, eind = _nek["hoek"], robot.LICHAAM_SCHUIF, _laatste["eind"]
            print(f"Grijpen met de arm (joint {P.NEK}) op {armhoek:+d} graden en het lichaam {schuif:+d} graden verschoven; "
                  f"die blijven staan tot na het bakje.", flush=True)
            gelukt = grijpen_naar_bakje.grijpen_naar_bakje(kleur, al_open=True)   # de klauw staat al open van het naderen
            _log_grijp(kleur, gelukt, armhoek, schuif, eind)
            if gelukt:
                return True
        print(f"Na {poging} keer naderen en grijpen niet in het bakje.", flush=True)
        return False
    finally:
        _nek_terug()
        _schuif_terug()


def _leg_blokje(kleur):
    """In zoekhouding wachten tot het blokje ligt, met live beeld."""
    _zoekhouding()
    robot.vraag(f"Leg het {kleur} blokje 20 tot 50 cm voor hem (recht of schuin) en druk Enter",
                tussendoor=lambda: robot.toon_live(_teken(robot.zie_blokje(kleur), robot.naderen_instellingen()["stop_lijn"])))


def _nog_eens():
    return robot.vraag("Druk Enter om opnieuw te proberen, of typ stop").strip().lower() != "stop"


def testen_grijpen(kleur, arm=False):
    goed = totaal = 0
    while True:
        _leg_blokje(kleur)
        gelukt = naderen_en_grijpen(kleur, arm)
        print(f"Resultaat: {'True (in het bakje)' if gelukt else 'False'}.", flush=True)
        totaal += 1
        goed += grijpen.vraag_ja_nee("In het bakje? j/n")
        print(f"Stand: {goed} van {totaal} keer in het bakje.", flush=True)
        if robot.BLOKJES_IN_BAKJE >= P.BAKJE_LEEG_NA:
            robot.vraag(f"Er zitten {robot.BLOKJES_IN_BAKJE} blokjes in het bakje: maak het met de hand leeg en druk Enter")
            robot.bakje_leeg()
        if not _nog_eens():
            return


def testen(kleur, arm=False):
    goed = totaal = 0
    while True:
        _leg_blokje(kleur)
        gelukt = naderen(kleur, arm)
        print(f"Resultaat: {'True (in het doelvak)' if gelukt else 'False'}" + (f", armhoek (joint {P.NEK}) {_nek['hoek']:+d} graden" if arm else "") + ".", flush=True)
        totaal += 1
        goed += grijpen.vraag_ja_nee("Ligt het blokje goed om te grijpen? j/n")
        _nek_terug()
        _schuif_terug()
        print(f"Stand: {goed} van {totaal} keer goed.", flush=True)
        if not _nog_eens():
            return


def _nek_naar(van, naar, kleur=None):
    """Joint 0 rustig van 'van' naar 'naar' in stapjes van ARM_DRAAI_TEST_STAP graden, elke ARM_DRAAI_TEST_TIK s een stapje, met live beeld."""
    hoek = van
    while hoek != naar:
        hoek = min(hoek + P.ARM_DRAAI_TEST_STAP, naar) if naar > hoek else max(hoek - P.ARM_DRAAI_TEST_STAP, naar)
        robot.stuur(f"i {P.NEK} {hoek}", P.ARM_DRAAI_TEST_TIK)
        if kleur:
            robot.toon_live(draai_naar_blokje.teken(robot.zie_blokje(kleur), robot.draai_instellingen()["marge"]))
    return hoek


def arm_draaien(kleur=None):
    """Testmodus: joint 0 naar -ARM_DRAAI_TEST_HOEK, 0, +ARM_DRAAI_TEST_HOEK en 0. Zo zie je of arm en camera links/rechts draaien en welke
    kant + is. Raakt niets anders aan. Staat 'kleur' er, dan loopt het live beeld mee met het blokje erin getekend."""
    hoek = P.ARM_DRAAI_TEST_HOEK
    _zoekhouding()
    robot.vraag("Arm in de zoekhouding. Leg eventueel een blokje voor hem en druk Enter om joint 0 te laten draaien")
    stand = 0
    for doel in (-hoek, 0, hoek, 0):
        print(f"Joint {P.NEK}: van {stand} naar {doel} graden.", flush=True)
        stand = _nek_naar(stand, doel, kleur)
        print(f"Joint {P.NEK} staat op {stand} graden.", flush=True)
        time.sleep(P.ARM_DRAAI_TEST_PAUZE)
    draaide = grijpen.vraag_ja_nee("Draaiden arm en camera echt links/rechts? j/n")
    kant = robot.vraag("Naar welke kant ging de arm bij +? links/rechts/geen") if draaide else "geen"
    print(f"Resultaat: joint {P.NEK} draait de arm {'wel' if draaide else 'niet'} links/rechts; + = {kant}.", flush=True)



def main():
    robot.controleer(robot=True, camera=True)
    keuze = ""
    try:
        while True:
            keuze = robot.vraag("n = naderen, g = naderen en grijpen, d = naderen (arm draaien), "
                                "e = naderen en grijpen (arm draaien), a = arm_draaien (test): n/g/d/e/a").strip().lower()
            if keuze in ("n", "g", "d", "e", "a"):
                break
            print("  Typ n, g, d, e of a.")
        if keuze == "a":
            arm_draaien(grijpen.vraag_kleur())
        elif keuze in ("d", "e"):
            (testen if keuze == "d" else testen_grijpen)(grijpen.vraag_kleur(), arm=True)
        else:
            {"n": testen, "g": testen_grijpen}[keuze](grijpen.vraag_kleur())
    finally:
        robot.stuur(f"i {P.NEK} 0")
        robot.rechtstaan()


if __name__ == "__main__":
    main()
