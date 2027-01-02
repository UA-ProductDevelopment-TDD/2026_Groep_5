"""
zoek_ronde.py  -  ronddraaien, blokjes van 1 kleur zoeken en ze in het bakje leggen
====================================================================================
Wat het doet: zoek_ronde(kleur)
  1. stilstaan in de zoekhouding en kijken of er een blokje van die kleur ligt.
  2. niets gezien: ZOEKRONDE_DRAAI_S seconden naar links draaien en opnieuw kijken. Hij wandelt niet rond.
  3. wel gezien (dichtbij of ver): naderen_en_grijpen(kleur, arm=True) uit naderen.py (dezelfde als keuze "e").
  4. daarna weer vanaf 1. Mislukte het, dan eerst een stukje verder draaien.
  Voor opruimen.py: overslaan(kleur, midden) = True betekent dat het blokje dat hij op midden = (x, y) ziet moet blijven liggen, en
  met stop_na_ronde=True stopt hij na ZOEKRONDE_VOL_S s draaien zonder een blokje te pakken.
  Hij stopt als er BAKJE_LEEG_NA blokjes in het bakje zitten of na ZOEKRONDE_MAX_S seconden. De tijd wordt tussen twee stappen
  gecontroleerd: een bezige naderen_en_grijpen wordt niet afgebroken. Stop in het paneel breekt het script meteen af.
  Geeft (aantal blokjes, reden van stoppen).
  ZOEK_ARM_STIL = True: de zoekhouding neemt hij 1 keer bij de start en opnieuw na elke naderen_en_grijpen (en na overslaan(), dat de arm
  beweegt). Daartussen alleen robot.draai_arm_stil(), stilstaan, nieuw beeld, kijken. False: draaien met kvtL en voor elk beeld opnieuw
  de zoekhouding.

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect, maak het bakje leeg, dan ▶ Run en typ de kleur. Leg
blokjes rondom hem, dichtbij en ver, ook achter hem.
Testkeuze t: hij draait ZOEK_TEST_DRAAIEN keer zonder te zoeken, met ZOEK_TEST_PAUZE s ertussen. Kijk of de arm stil blijft.

Klaar als: hij draait tot hij een blokje ziet, het in het bakje legt, het volgende zoekt en stopt bij een vol bakje.
"""

NODIG = ["robot", "camera"]

import time

import parameters as P
import robot
import naderen   # zet ook de mappen kleur en grijpen op het zoekpad
import draai_naar_blokje
import grijpen

BAKJE_VOL, RONDE_LEEG = "bakje vol", "een volledige ronde niets gevonden"   # redenen van stoppen; opruimen.py kijkt ernaar


def _kijk(kleur):
    """In de zoekhouding (ZOEK_ARM_STIL: daar staat hij al) 1 beeld nemen van na het stilstaan. Waar een blokje van deze kleur ligt
    ((x, y) in beeld, van 0 tot 1), of None."""
    if not P.ZOEK_ARM_STIL:
        robot.zoekhouding()
    z = robot.zie_blokje(kleur, na=time.time() + robot.naderen_instellingen()["wacht"])
    robot.toon_live(draai_naar_blokje.teken(z, robot.draai_instellingen()["marge"]))
    if z.vlek is None:
        print(f"Geen {kleur} blokje gezien.", flush=True)
        return None
    print(f"{kleur} blokje gezien: zone {z.afstand}, {z.richting}.", flush=True)
    return z.midden


def _draai():
    print(f"{P.ZOEKRONDE_DRAAI_S:g} s naar links draaien.", flush=True)
    if P.ZOEK_ARM_STIL:
        robot.draai_arm_stil("links", P.ZOEKRONDE_DRAAI_S)
    else:
        robot.draai_links(P.ZOEKRONDE_DRAAI_S)


def zoek_ronde(kleur, overslaan=None, stop_na_ronde=False):
    """Zoek en ruim blokjes van 'kleur' op tot het bakje vol is of de tijd om is. Geeft (aantal, reden).
    overslaan en stop_na_ronde: zie bovenaan."""
    einde = time.time() + P.ZOEKRONDE_MAX_S
    aantal = 0
    gedraaid = 0.0   # s draaien sinds het laatste blokje dat hij pakte
    if P.ZOEK_ARM_STIL:
        robot.zoekhouding()
    while True:
        if robot.BLOKJES_IN_BAKJE >= P.BAKJE_LEEG_NA:
            reden = BAKJE_VOL
            break
        if time.time() >= einde:
            reden = "maximale tijd voorbij"
            break
        if stop_na_ronde and gedraaid >= P.ZOEKRONDE_VOL_S:
            reden = RONDE_LEEG
            break
        gezien = _kijk(kleur)
        if gezien is not None and overslaan is not None:
            blijft = overslaan(kleur, gezien)
            if P.ZOEK_ARM_STIL or not blijft:
                robot.zoekhouding()   # overslaan() heeft de arm bewogen
            if blijft:
                print("Dat blokje blijft liggen.", flush=True)
                gezien = None
        if gezien is None:
            _draai()
            gedraaid += P.ZOEKRONDE_DRAAI_S
            continue
        print("Naderen en grijpen.", flush=True)
        gelukt = naderen.naderen_en_grijpen(kleur, arm=True)
        if P.ZOEK_ARM_STIL:
            robot.zoekhouding()   # naderen en grijpen heeft de arm bewogen
        if gelukt:
            aantal += 1
            gedraaid = 0.0
            print(f"Gelukt: {aantal} {kleur} blokje(s) tot nu toe.", flush=True)
        else:
            print("Mislukt: eerst verder draaien.", flush=True)
            _draai()
            gedraaid += P.ZOEKRONDE_DRAAI_S
    print(f"Gestopt ({reden}) met {aantal} {kleur} blokje(s).", flush=True)
    return aantal, reden


def test_draaien():
    """Testkeuze t: alleen draaien met stille arm, niet zoeken."""
    robot.zoekhouding()
    robot.vraag(f"Zet hem met vrije ruimte rondom en druk Enter: hij draait {P.ZOEK_TEST_DRAAIEN} keer {P.ZOEKRONDE_DRAAI_S:g} s naar links")
    for nummer in range(1, P.ZOEK_TEST_DRAAIEN + 1):
        print(f"Draai {nummer}/{P.ZOEK_TEST_DRAAIEN}.", flush=True)
        robot.draai_arm_stil("links", P.ZOEKRONDE_DRAAI_S)
        time.sleep(P.ZOEK_TEST_PAUZE)
    stil = grijpen.vraag_ja_nee("Bleef de arm de hele tijd stil en stond hij na elke draai stil? j/n")
    print(f"Resultaat: {'goed' if stil else 'NIET goed'}.", flush=True)


def main():
    robot.controleer(robot=True, camera=True)
    if robot.vraag("Druk Enter om te zoeken, of typ t om alleen het draaien te testen").strip().lower() == "t":
        try:
            test_draaien()
        finally:
            robot.rechtstaan()
        return
    kleur = grijpen.vraag_kleur()
    try:
        zoek_ronde(kleur)
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
