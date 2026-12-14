"""
naderen.py  -  naar een blokje wandelen tot het in het DOELVAK ligt, en het dan grijpen
=======================================================================================
Wat het doet: naderen_en_grijpen(kleur) doet naderen(kleur) en daarna meteen grijpen_naar_bakje(kleur) uit
grijpen/grijpen_naar_bakje.py (hetzelfde grijpen als de testmodus van grijpen.py). Mislukt het grijpen, dan kijkt hij of hij het blokje
nog ziet (zo niet: stapjes achteruit) en nadert en grijpt opnieuw, in totaal hooguit NADER_POGINGEN keer. True = het blokje is in het
bakje. False = niet, of naderen lukte niet.
naderen(kleur), de hele tijd met de klauw DICHT (hij gaat pas open als het grijpen begint):
  Verre stuk (zoekhouding), op een van twee manieren (NADEREN_MANIER):
    1. draai_naar_blokje(kleur): op de plaats draaien tot het blokje recht voor hem ligt.
    "doorlopend": 2. hij wandelt (CMD_VOORUIT) en kijkt intussen. Ligt het blokje meer dan MIDDEN_MARGE opzij, dan stuurt hij
       bij met CMD_BOCHT_LINKS/RECHTS zonder te stoppen. Hij stopt voorspellend: als y + (zakken per beeld x
       STOP_VOORUITKIJK) de STOP_LIJN (oranje) haalt: verder bij 3.
       Verdwijnt het terwijl het al onder NADEREN_DICHTBIJ_Y lag, dan is het te dichtbij: meteen stoppen, stapjes
       ACHTERUIT_STAP_S tot hij het weer ziet (hooguit NADEREN_ACHTERUIT_MAX), dan alleen nog kleine stapjes.
       Komt er NADEREN_WAAKHOND_S s geen beeld, dan staat hij stil.
    "stapjes":    2. VOORUIT_STAP_S vooruit, stilstaan, arm terug op de zoekhoek, nieuw beeld, en opnieuw vanaf 1, tot het
       blokje in de dichte zone ligt.
  Dichte zone (dezelfde kijkhouding en hetzelfde DOELVAK als grijpen.py: rechtstaan, arm op NADER_ARMHOEK):
    3. hoe dichter bij het doelvak (hoogte van het blokje in beeld), hoe kleiner de stapjes en hoe strenger hij centreert:
       vooruit van VOORUIT_STAP_KLEIN_S naar VOORUIT_STAP_MIN_S, draaien van DRAAI_STAP_S naar DRAAI_STAP_MIN_S, zijafwijking
       van MIDDEN_MARGE naar NADEREN_MIDDEN_MARGE_MIN. Voorbij het vak (of na een stapje vooruit onderaan uit beeld):
       ACHTERUIT_STAP_S achteruit.
       Ziet hij het blokje in de kijkhouding niet, dan kijkt hij eerst in de zoekhouding: nog voor hem = klein stapje vooruit;
       ook daar niet en het was net dichtbij = achteruit.
  Kwijt (na DRAAI_KWIJT_BEELDEN beelden), hooguit NADEREN_ZOEKDRAAIEN keer: naar de kant waar het blokje het LAATST lag draaien;
    lag het in het midden, dan eerst achteruit.
    4. ligt het DOELVAK_STABIEL keer na elkaar goed (groen kader): stoppen, True.
  Beelden: na een beweging wacht hij NA_BEWEGING_WACHT s, gooit 1 beeld weg en beweegt pas weer als 2 beelden na elkaar hetzelfde
  zeggen (middelpunt binnen NADEREN_ZELFDE_PIXELS pixels). OUTPUT zegt hoeveel s na de beweging het gebruikte beeld kwam.
  False na NADEREN_MAX_SECONDEN (gecontroleerd tussen twee bewegingen) of als hij het blokje ook na het zoeken niet vindt.
De gyro volgt GYRO_PER_ACTIE bij wandelen, draaien en stilstaan. In de kijkhouding staat hij zoals bij "grijpen", net als
waarmee het DOELVAK is afgesteld.

Keuze en schuifjes (tabblad Python scripts, boven de uitleg; Opslaan zet ze in parameters.py): NADEREN_MANIER, STOP_LIJN, STOP_VOORUITKIJK, ACHTERUIT_STAP_S, VOORUIT_STAP_S, VOORUIT_STAP_KLEIN_S,
VOORUIT_STAP_MIN_S, DRAAI_STAP_MIN_S, NA_BEWEGING_WACHT, NADEREN_MAX_SECONDEN, NADER_POGINGEN, en de schuifjes van "Draaien". Ze werken ook
terwijl het script loopt (de maximale tijd vanaf de volgende poging).

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect, dan ▶ Run. Kies n (enkel naderen) of g (naderen en grijpen),
typ de kleur, leg het blokje 20 tot 50 cm voor hem (recht of schuin) en druk Enter.
  n: als hij stopt: "Ligt het blokje goed om te grijpen? j/n".
  g: hij nadert, grijpt en legt het blokje in het bakje, daarna "In het bakje? j/n". Zitten er BAKJE_LEEG_NA blokjes in, dan vraagt
     hij om het bakje met de hand leeg te maken.

Klaar als: n: recht en schuin telkens minstens 4 van de 5 keer j. g: de meeste keren j.
"""

NODIG = ["robot", "camera"]

import os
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

# stil = laatste beweging, z = laatst gebruikte beeld; x en doelvak_x = waar het blokje het laatst opzij lag (beide houdingen);
# y = de hoogte waarop het het laatst in de ZOEKHOUDING gezien is.
_laatste = {"stil": 0.0, "z": None, "x": None, "y": None, "doelvak_x": None}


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
    False = de tijd is om. Hij staat in alle gevallen stil na afloop."""
    robot.gyro_voor("wandelen")
    hond = _Waakhond()
    gang, gewisseld, kwijt = None, 0.0, 0
    vorige_y = None
    try:
        hond.voed()
        robot.start_lopen(P.CMD_VOORUIT)
        gang, gewisseld = P.CMD_VOORUIT, time.time()
        while time.time() < einde:
            w = robot.naderen_instellingen()
            marge = robot.draai_instellingen()["marge"]
            begin = time.time()
            z = robot.zie_blokje(kleur)
            duur = time.time() - begin
            hond.voed()
            robot.toon_live(_teken(z, w["stop_lijn"]))
            if hond.gebeten:
                hond.gebeten, gang = False, None   # hij staat stil: de gang opnieuw sturen
            if z.vlek is None:
                if _was_dichtbij():
                    print(f"Uit beeld terwijl het dichtbij was (y = {_laatste['y']:.2f}): te dichtbij, meteen stoppen.", flush=True)
                    return "dichtbij"
                kwijt += 1
                print(f"Tijdens het wandelen geen {kleur} blokje ({kwijt}/{P.DRAAI_KWIJT_BEELDEN}).", flush=True)
                if kwijt >= P.DRAAI_KWIJT_BEELDEN:
                    print("Kwijt: stoppen en opnieuw zoeken.", flush=True)
                    return None
                continue
            x, y = z.midden
            scheef = x - z.w["doelvak_x"]
            zakt = 0.0 if vorige_y is None else max(0.0, (y - vorige_y) / (kwijt + 1))   # per beeld, ook over gemiste beelden
            vorige_y, kwijt = y, 0
            _onthoud(z)
            straks = y + zakt * w["vooruitkijk"]
            print(f"  Wandelen: y = {y:.2f}, zakt {zakt:.2f} per beeld, straks {straks:.2f} (STOP_LIJN {w['stop_lijn']:.2f}), "
                  f"zijafwijking {scheef:+.2f}, beeld in {duur:.2f} s.", flush=True)
            if straks >= w["stop_lijn"]:
                print("Haalt de STOP_LIJN: stoppen, dan kleine stapjes.", flush=True)
                return True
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


def _zelfde(a, b):
    """Zeggen twee beelden hetzelfde? Allebei niets gezien, of het middelpunt hooguit NADEREN_ZELFDE_PIXELS pixels verschoven."""
    if a.vlek is None or b.vlek is None:
        return a.vlek is None and b.vlek is None
    hoogte, breedte = b.beeld.shape[:2]
    return (abs(a.midden[0] - b.midden[0]) * breedte <= P.NADEREN_ZELFDE_PIXELS
            and abs(a.midden[1] - b.midden[1]) * hoogte <= P.NADEREN_ZELFDE_PIXELS)


def _kijk(kleur):
    """Een betrouwbaar beeld: wachten tot NA_BEWEGING_WACHT s na de laatste beweging, 1 beeld weggooien (kan nog van voor het
    stoppen zijn), dan beelden tot 2 na elkaar hetzelfde zeggen. Geeft dat Zicht, of None na NADEREN_BEELDEN_MAX beelden."""
    wacht = robot.naderen_instellingen()["wacht"]
    time.sleep(max(0.0, _laatste["stil"] + wacht - time.time()))
    robot.foto(bewaar=False)
    vorige = robot.zie_blokje(kleur)
    for _ in range(P.NADEREN_BEELDEN_MAX - 1):
        z = robot.zie_blokje(kleur)
        if _zelfde(vorige, z):
            print(f"  Twee beelden komen overeen; gebruikt beeld {time.time() - _laatste['stil']:.2f} s na stil.", flush=True)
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


def _zoekhouding():
    robot.zoekhouding()
    robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_dicht']}")
    _bewogen()


def _kijkhouding():
    """Dezelfde houding als grijpen.py voor het doelvak: rechtstaan, arm op NADER_ARMHOEK. De klauw blijft dicht."""
    robot.rechtstaan()
    robot.kijkhouding(klauw_dicht=True)
    _bewogen()


def _kijk_zoek(kleur):
    """_kijk() in de zoekhouding: onthoudt ook op welke hoogte het blokje lag."""
    z = _kijk(kleur)
    _onthoud(z)
    return z


def _achteruit_tot_zichtbaar(kleur):
    """Te dichtbij (onder de klauw uit beeld): stapjes achteruit tot het in de zoekhouding weer te zien is. True = gezien."""
    for nummer in range(1, P.NADEREN_ACHTERUIT_MAX + 1):
        print(f"Te dichtbij: {_achter():g} s achteruit ({nummer}/{P.NADEREN_ACHTERUIT_MAX}).", flush=True)
        robot.achteruit(_achter())
        _zoek_arm()
        _bewogen()
        z = _kijk_zoek(kleur)
        if z is not None and z.vlek is not None:
            print("Weer in beeld: verder met kleine stapjes.", flush=True)
            return True
    print("Ook na het achteruitgaan niet gezien.", flush=True)
    return False


def _zoeken(poging):
    """Na "kwijt": naar de kant waar het blokje het LAATST lag. Lag het in het midden: eerst achteruit, daarna bijdraaien."""
    scheef = _laatste["x"] - _laatste["doelvak_x"]
    kant = "links" if scheef < 0 else "rechts"
    print(f"Zoeken {poging}/{P.NADEREN_ZOEKDRAAIEN}: het lag laatst op x = {_laatste['x']:.2f} "
          f"(zijafwijking {scheef:+.2f}).", flush=True)
    if poging == 1 and abs(scheef) <= robot.draai_instellingen()["marge"]:
        print(f"Het lag in het midden: eerst {_achter():g} s achteruit.", flush=True)
        robot.achteruit(_achter())
    else:
        print(f"Bijdraaien naar {kant}.", flush=True)
        (robot.draai_links if kant == "links" else robot.draai_rechts)(robot.draai_instellingen()["stap"])
    _zoek_arm()
    _bewogen()


def _laatste_stuk(kleur, einde):
    """Het stuk in de dichte zone, met steeds kleinere stapjes. True = het blokje ligt in het DOELVAK; False = de tijd is om;
    "kwijt" = het was te zien en is nu weg; None = in de kijkhouding nog niet gezien."""
    _kijkhouding()
    gezien, vorige = False, None
    goed = kwijt = 0
    while time.time() < einde:
        w = robot.naderen_instellingen()
        z = _kijk(kleur)
        if z is None:
            goed = 0
            continue
        if z.vlek is None:
            goed = 0
            if gezien and vorige == "vooruit":
                print(f"Na het stapje vooruit uit beeld: {_achter():g} s achteruit.", flush=True)
                robot.achteruit(_achter())
                vorige = "achteruit"
                _kijkhouding()
                continue
            kwijt += 1
            print(f"Geen {kleur} blokje in de kijkhouding ({kwijt}/{P.DRAAI_KWIJT_BEELDEN}).", flush=True)
            if kwijt >= P.DRAAI_KWIJT_BEELDEN:
                if not gezien:
                    return None
                print("Blokje kwijt.", flush=True)
                return "kwijt"
            continue
        gezien, kwijt = True, 0
        _onthoud(z, zoekhouding=False)
        _, stand, _ = grijpen.kijk_doelvak(kleur, z)
        draaien = robot.draai_instellingen()
        fractie = _fractie(z)
        marge = min(_schaal(fractie, P.NADEREN_MIDDEN_MARGE_MIN, draaien["marge"]), z.w["doelvak_b"] / 2)
        scheef = z.midden[0] - z.w["doelvak_x"]
        plek = robot.plek_t_o_v_doelvak(z.midden[1], z.w)
        waar = f"Afstand: zone {z.afstand}, hoogte in beeld y = {z.midden[1]:.2f}, zijafwijking {scheef:+.2f} (mag {marge:.2f})"
        if abs(scheef) > marge:
            goed = 0
            kant = "links" if scheef < 0 else "rechts"
            stap = _schaal(fractie, w["draai_min"], draaien["stap"])
            print(f"{waar}: {stap:.2f} s draaien naar {kant}.", flush=True)
            (robot.draai_links if kant == "links" else robot.draai_rechts)(stap)
            vorige = "draai"
        elif plek == "te ver":
            goed = 0
            stap = _schaal(fractie, w["stap_min"], w["klein"])
            print(f"{waar}: {stap:.2f} s vooruit.", flush=True)
            robot.vooruit(stap)
            vorige = "vooruit"
        elif plek == "te dichtbij":
            goed = 0
            print(f"{waar}: voorbij het doelvak, {_achter():g} s achteruit.", flush=True)
            robot.achteruit(_achter())
            vorige = "achteruit"
        else:
            goed += 1
            print(f"{waar}: in het doelvak ({goed}/{P.DOELVAK_STABIEL}), niet bewegen.", flush=True)
            if goed >= P.DOELVAK_STABIEL:
                return True
            continue
        _kijkhouding()
    print("De tijd is om in de dichte zone.", flush=True)
    return False


def naderen(kleur):
    """Draai en wandel naar het blokje van 'kleur' tot zijn middelpunt in het DOELVAK ligt. Grijpt niet.
    True = het ligt goed om te grijpen (hij staat in de kijkhouding met DICHTE klauw); False = kwijt of niet binnen de tijd."""
    maximum = robot.naderen_instellingen()["max"]
    einde = time.time() + maximum
    _laatste.update(z=None, x=None, y=None, doelvak_x=None)
    _zoekhouding()
    zoekpogingen, kleine_stapjes, opnieuw_zoeken = 0, False, False
    while time.time() < einde:
        if opnieuw_zoeken:
            opnieuw_zoeken = False
            if _laatste["x"] is None or zoekpogingen >= P.NADEREN_ZOEKDRAAIEN:
                return False
            zoekpogingen += 1
            _zoeken(zoekpogingen)
        gedraaid = draai_naar_blokje.draai_naar_blokje(kleur, kijk=_kijk_zoek, bewogen=_bewogen)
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
            _zoek_arm()   # stilstaan zette de arm op 0
            _bewogen()
            if gekomen == "dichtbij":
                kleine_stapjes = True
                opnieuw_zoeken = not _achteruit_tot_zichtbaar(kleur)
                continue
            if gekomen is None:
                opnieuw_zoeken = True
                continue
        if doorlopend or z.afstand == "dicht":
            print("Kijkhouding en kleine stapjes.", flush=True)
            uitkomst = _laatste_stuk(kleur, einde)
            if uitkomst == "kwijt":
                _zoekhouding()
                opnieuw_zoeken = True
                continue
            if uitkomst is not None:
                return uitkomst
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
            print(f"Het ligt nog voor hem: {w['klein']:g} s vooruit.", flush=True)
            stap = w["klein"]
        else:
            stap = w["stap"]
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


def naderen_en_grijpen(kleur):
    """naderen(kleur) en dan grijpen_naar_bakje(kleur), bij een mislukte greep opnieuw, hooguit NADER_POGINGEN keer.
    True = het blokje is in het bakje; False = niet gegrepen, of naderen lukte niet."""
    poging = 0
    while poging < (pogingen := robot.naderen_instellingen()["pogingen"]):   # het schuifje werkt ook tijdens het lopen
        poging += 1
        if poging > 1:
            _weer_in_beeld(kleur)
        print(f"Naderen en grijpen, poging {poging}/{pogingen}.", flush=True)
        if not naderen(kleur):
            return False
        if grijpen_naar_bakje.grijpen_naar_bakje(kleur):
            return True
    print(f"Na {poging} keer naderen en grijpen niet in het bakje.", flush=True)
    return False


def _leg_blokje(kleur):
    """In zoekhouding wachten tot het blokje ligt, met live beeld."""
    _zoekhouding()
    robot.vraag(f"Leg het {kleur} blokje 20 tot 50 cm voor hem (recht of schuin) en druk Enter",
                tussendoor=lambda: robot.toon_live(_teken(robot.zie_blokje(kleur), robot.naderen_instellingen()["stop_lijn"])))


def _nog_eens():
    return robot.vraag("Druk Enter om opnieuw te proberen, of typ stop").strip().lower() != "stop"


def testen_grijpen(kleur):
    goed = totaal = 0
    while True:
        _leg_blokje(kleur)
        gelukt = naderen_en_grijpen(kleur)
        print(f"Resultaat: {'True (in het bakje)' if gelukt else 'False'}.", flush=True)
        totaal += 1
        goed += grijpen.vraag_ja_nee("In het bakje? j/n")
        print(f"Stand: {goed} van {totaal} keer in het bakje.", flush=True)
        if robot.BLOKJES_IN_BAKJE >= P.BAKJE_LEEG_NA:
            robot.vraag(f"Er zitten {robot.BLOKJES_IN_BAKJE} blokjes in het bakje: maak het met de hand leeg en druk Enter")
            robot.bakje_leeg()
        if not _nog_eens():
            return


def testen(kleur):
    goed = totaal = 0
    while True:
        _leg_blokje(kleur)
        gelukt = naderen(kleur)
        print(f"Resultaat: {'True (in het doelvak)' if gelukt else 'False'}.", flush=True)
        totaal += 1
        goed += grijpen.vraag_ja_nee("Ligt het blokje goed om te grijpen? j/n")
        print(f"Stand: {goed} van {totaal} keer goed.", flush=True)
        if not _nog_eens():
            return


def main():
    robot.controleer(robot=True, camera=True)
    try:
        while True:
            keuze = robot.vraag("n = enkel naderen, g = naderen en grijpen: n/g").strip().lower()
            if keuze in ("n", "g"):
                break
            print("  Typ n of g.")
        {"n": testen, "g": testen_grijpen}[keuze](grijpen.vraag_kleur())
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
