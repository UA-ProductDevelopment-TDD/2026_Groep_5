"""
draai_naar_blokje.py  -  op de plaats draaien tot het blokje recht voor hem ligt
=================================================================================
Wat het doet: draai_naar_blokje(kleur), met de robot al in zoekhouding (robot.zoekhouding()):
  1. foto en het blokje van die kleur zoeken (robot.zie_blokje: de zoeklogica van kleur/zoek_blokje.py).
  2. ligt het middelpunt in de middenzone: True.
  3. ligt het links of rechts: DRAAI_STAP_S seconden die kant op draaien, stilstaan, de arm terug op de zoekhoek
     (stilstaan = kbalance zet de arm op 0), nieuwe foto, en opnieuw vanaf 2.
  False als hij het blokje DRAAI_KWIJT_BEELDEN beelden na elkaar niet ziet, of na DRAAI_MAX_POGINGEN draaien nog niet in het midden.
De middenzone ligt rond DOELVAK_X (waar het blokje ligt om te grijpen), niet rond het midden van het beeld:
DOELVAK_X - MIDDEN_MARGE tot DOELVAK_X + MIDDEN_MARGE.
De gyro volgt GYRO_PER_ACTIE: "draaien" tijdens het draaien, "stilstaan" daarna en bij de foto's.

Schuifjes (tabblad Python scripts, boven de uitleg; Opslaan zet ze in parameters.py): DRAAI_STAP_S, MIDDEN_MARGE,
DRAAI_MAX_POGINGEN. Ze werken meteen, ook terwijl het script loopt.

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect, dan ▶ Run. Typ de kleur, leg het blokje schuin
links of rechts voor hem en druk Enter. Het live beeld toont het kader en de middenzone (twee verticale lijnen);
OUTPUT zegt bij elke stap waar het blokje ligt en welke kant hij draait. Daarna Enter om opnieuw te proberen, of typ stop.

Klaar als: het blokje schuin links en schuin rechts telkens in de middenzone eindigt (True) zonder heen en weer te
slingeren, en False komt als je het blokje wegneemt.
"""

NODIG = ["robot", "camera"]

import os
import sys
import time

import parameters as P
import robot

for _map in ("kleur", "grijpen"):
    _pad = os.path.join(P.MAP, _map)
    if _pad not in sys.path:
        sys.path.append(_pad)
import cv2
import grijpen
import zoek_blokje

MIDDENZONE_KLEUR = (255, 255, 255)   # BGR, wit: de twee lijnen van de middenzone


def middenzone(z, marge):
    """(links, rechts) van de middenzone als fracties van de beeldbreedte, rond DOELVAK_X (z = robot.Zicht)."""
    return z.w["doelvak_x"] - marge, z.w["doelvak_x"] + marge


def richting(z, marge):
    """"links" / "midden" / "rechts": waar het middelpunt van het blokje ligt ten opzichte van de middenzone. None = niet gezien."""
    if z.vlek is None:
        return None
    return robot.richting_t_o_v_doelvak(z.midden[0], {"doelvak_x": z.w["doelvak_x"], "doelvak_b": 2 * marge})


def teken(z, marge):
    """Het beeld met de kaders, de lijnen kijkzone en ver | dicht, de middenzone en een kruisje op het gekozen blokje."""
    hoogte, breedte = z.beeld.shape[:2]
    uit = zoek_blokje.teken(z.beeld.copy(), z.vlekken)
    zoek_blokje.teken_lijnen(uit, *zoek_blokje.zone_lijnen(hoogte, z.w))
    for x in middenzone(z, marge):
        cv2.line(uit, (int(x * breedte), 0), (int(x * breedte), hoogte), MIDDENZONE_KLEUR, P.KADER_DIKTE)
    if z.vlek is not None:
        cv2.drawMarker(uit, (int(z.midden[0] * breedte), int(z.midden[1] * hoogte)), MIDDENZONE_KLEUR, cv2.MARKER_CROSS, 12,
                       P.KADER_DIKTE)
    return uit


def draai_naar_blokje(kleur, kijk=None, bewogen=None):
    """Draai op de plaats tot het blokje van 'kleur' in de middenzone ligt. De robot moet al in zoekhouding staan.
    True = in het midden; False = kwijt, of na DRAAI_MAX_POGINGEN nog niet in het midden.
    Voor naderen.py: kijk(kleur) neemt het beeld in plaats van robot.zie_blokje en mag None geven (nog geen betrouwbaar beeld: dan
    geeft deze functie None terug, zonder te bewegen); bewogen() wordt na elke draai aangeroepen."""
    robot.gyro_voor("stilstaan")
    pogingen = kwijt = 0
    while True:
        w = robot.draai_instellingen()
        z = (kijk or robot.zie_blokje)(kleur)
        if z is None:
            return None
        robot.toon_live(teken(z, w["marge"]))
        kant = richting(z, w["marge"])
        if kant is None:
            kwijt += 1
            print(f"Geen {z.kleur} blokje gezien ({kwijt}/{P.DRAAI_KWIJT_BEELDEN}).", flush=True)
            if kwijt >= P.DRAAI_KWIJT_BEELDEN:
                print("Blokje kwijt.", flush=True)
                return False
            time.sleep(P.NADER_WACHT)
            continue
        kwijt = 0
        links, rechts = middenzone(z, w["marge"])
        print(f"Blokje ({z.afstand}) ligt {kant}: x = {z.midden[0]:.2f}, middenzone {links:.2f} tot {rechts:.2f}.", flush=True)
        if kant == "midden":
            return True
        if pogingen >= w["pogingen"]:
            print(f"Na {pogingen} keer draaien nog niet in het midden. Draait hij er telkens voorbij? Zet DRAAI_STAP_S kleiner.",
                  flush=True)
            return False
        pogingen += 1
        print(f"Draai {pogingen}/{w['pogingen']}: {w['stap']:g} s naar {kant}.", flush=True)
        (robot.draai_links if kant == "links" else robot.draai_rechts)(w["stap"])
        # De arm blijft staan: de firmware (skill.h) laat kbalance de arm, nek en klauw vasthouden. Geen "i"-commando meer na een draai,
        # maar wel dezelfde rustpauze als voorheen: de camera wiebelt nog even na het stilstaan.
        time.sleep(P.NADER_WACHT)
        if bewogen:
            bewogen()


def toon_nu(kleur):
    """Alleen het live beeld verversen, tijdens het wachten op een antwoord."""
    robot.toon_live(teken(robot.zie_blokje(kleur), robot.draai_instellingen()["marge"]))


def testen(kleur):
    while True:
        robot.vraag(f"Leg het {kleur} blokje schuin links of rechts voor hem en druk Enter", tussendoor=lambda: toon_nu(kleur))
        gelukt = draai_naar_blokje(kleur)
        print(f"Resultaat: {'True (in het midden)' if gelukt else 'False'}.", flush=True)
        verder = robot.vraag("Pas de schuifjes aan en druk Enter om opnieuw te proberen, of typ stop",
                             tussendoor=lambda: toon_nu(kleur))
        if verder.strip().lower() == "stop":
            return


def main():
    robot.controleer(robot=True, camera=True)
    try:
        kleur = grijpen.vraag_kleur()
        robot.zoekhouding()
        testen(kleur)
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
