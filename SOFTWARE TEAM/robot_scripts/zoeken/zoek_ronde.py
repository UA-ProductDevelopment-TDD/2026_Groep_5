"""
zoek_ronde.py  -  ronddraaien, blokjes van 1 kleur zoeken en ze in het bakje leggen
====================================================================================
Wat het doet: zoek_ronde(kleur)
  1. stilstaan in de zoekhouding en kijken of er een blokje van die kleur ligt.
  2. niets gezien: ZOEKRONDE_DRAAI_S seconden naar links draaien en opnieuw kijken. Hij wandelt niet rond.
  3. wel gezien (dichtbij of ver): naderen_en_grijpen(kleur, arm=True) uit naderen.py (dezelfde als keuze "e").
  4. daarna weer vanaf 1. Mislukte het, dan eerst een stukje verder draaien.
  Hij stopt als er BAKJE_LEEG_NA blokjes in het bakje zitten of na ZOEKRONDE_MAX_S seconden. De tijd wordt tussen twee stappen
  gecontroleerd: een bezige naderen_en_grijpen wordt niet afgebroken. Stop in het paneel breekt het script meteen af.
  Geeft (aantal blokjes, reden van stoppen).

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect, maak het bakje leeg, dan ▶ Run en typ de kleur. Leg
blokjes rondom hem, dichtbij en ver, ook achter hem.

Klaar als: hij draait tot hij een blokje ziet, het in het bakje legt, het volgende zoekt en stopt bij een vol bakje.
"""

NODIG = ["robot", "camera"]

import time

import parameters as P
import robot
import naderen   # zet ook de mappen kleur en grijpen op het zoekpad
import draai_naar_blokje
import grijpen


def _kijk(kleur):
    """In de zoekhouding 1 beeld nemen van na het stilstaan. True = er ligt een blokje van deze kleur."""
    robot.zoekhouding()
    z = robot.zie_blokje(kleur, na=time.time() + robot.naderen_instellingen()["wacht"])
    robot.toon_live(draai_naar_blokje.teken(z, robot.draai_instellingen()["marge"]))
    if z.vlek is None:
        print(f"Geen {kleur} blokje gezien.", flush=True)
        return False
    print(f"{kleur} blokje gezien: zone {z.afstand}, {z.richting}.", flush=True)
    return True


def _draai():
    print(f"{P.ZOEKRONDE_DRAAI_S:g} s naar links draaien.", flush=True)
    robot.draai_links(P.ZOEKRONDE_DRAAI_S)


def zoek_ronde(kleur):
    """Zoek en ruim blokjes van 'kleur' op tot het bakje vol is of de tijd om is. Geeft (aantal, reden)."""
    einde = time.time() + P.ZOEKRONDE_MAX_S
    aantal = 0
    while True:
        if robot.BLOKJES_IN_BAKJE >= P.BAKJE_LEEG_NA:
            reden = "bakje vol"
            break
        if time.time() >= einde:
            reden = "maximale tijd voorbij"
            break
        if not _kijk(kleur):
            _draai()
            continue
        print("Naderen en grijpen.", flush=True)
        if naderen.naderen_en_grijpen(kleur, arm=True):
            aantal += 1
            print(f"Gelukt: {aantal} {kleur} blokje(s) tot nu toe.", flush=True)
        else:
            print("Mislukt: eerst verder draaien.", flush=True)
            _draai()
    print(f"Gestopt ({reden}) met {aantal} {kleur} blokje(s).", flush=True)
    return aantal, reden


def main():
    robot.controleer(robot=True, camera=True)
    kleur = grijpen.vraag_kleur()
    try:
        zoek_ronde(kleur)
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
