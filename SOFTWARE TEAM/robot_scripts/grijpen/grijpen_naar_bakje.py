"""
grijpen_naar_bakje.py  -  een blokje grijpen en in het bakje op de rug leggen
=============================================================================
Wat het doet: grijpen_naar_bakje(kleur) doet
  1. grijpen(kleur) uit grijpen.py (met de cameracontrole in de KLAUWZONE en maximaal GRIJP_POGINGEN pogingen)
  2. lukt dat: naar_bakje() uit naar_bakje.py, met de armhoek die grijpen() als laatste stuurde (geen "j"), de teller
     robot.BLOKJES_IN_BAKJE gaat +1 (en wordt geprint), geeft True
  3. lukt het niet: geeft False (de klauw staat open, de robot staat recht, de teller blijft gelijk)
De teller BLOKJES_IN_BAKJE staat in robot.py (robot.bakje_plus() / robot.bakje_leeg()) en telt zolang het script draait.
Een ontbrekend antwoord van de Bittle laat het script nooit stoppen: naar_bakje() wacht dan hooguit KLAAR_TIMEOUT s, waarschuwt in OUTPUT
en gaat door.

Testmodus (▶ Run): PRECIES de testmodus van grijpen.py (modus t): dezelfde kleurvraag, dezelfde regel "Controle: ...", GRIJP_TEST_POGINGEN
keer grijpen.leg_blokje_in_doelvak(kleur) (arm naar de kijkhouding met dichte klauw,live beeld met het doelvak, "Goed, druk Enter") en dan
grijpen(kleur) met dezelfde instellingen. Het enige verschil: lukt het grijpen, dan volgt naar_bakje() en de vraag "In het bakje? j/n"
(in plaats van "Haal het blokje uit de klauw"). Zodra er BAKJE_LEEG_NA blokjes in het bakje zitten, vraagt het om het bakje met de hand leeg
te maken (voorlopig, tot de balans opgelost is); daarna gaat de teller terug naar 0. Op het einde: hoeveel keer het lukte.

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect (de camera zit op de grijper). Eerst moet grijpen.py modus t
goed gaan. Dan ▶ Run, kies de kleur en volg de vragen.

Klaar als: de meeste van de pogingen eindigen met het blokje in het bakje (j), de teller klopt, en na BAKJE_LEEG_NA blokjes vraagt het
om het bakje leeg te maken.
"""

NODIG = ["robot", "camera"]

import parameters as P
import robot
import grijpen
import naar_bakje


def grijpen_naar_bakje(kleur, al_open=False):
    """Grijp een blokje van deze kleur en leg het in het bakje. True = in het bakje gebracht, False = grijpen mislukt.
    al_open=True: de klauw staat al open (zie grijpen.grijpen)."""
    if not grijpen.grijpen(kleur, al_open):
        print("Grijpen mislukt: niet naar het bakje.", flush=True)
        return False
    naar_bakje.naar_bakje(arm=robot.laatste_hoek(P.ARM))   # de armhoek die grijpen() als laatste stuurde (frame 5), geen "j" nodig
    robot.bakje_plus()
    return True


def testen():
    """Dezelfde stappen als grijpen.testen(); alleen na een gelukt grijpen: naar_bakje() en "In het bakje? j/n"."""
    kleur = grijpen.vraag_kleur()
    totaal = P.GRIJP_TEST_POGINGEN
    gelukt = 0
    print(f"Controle: {P.KLAUW_CONTROLE}, kleur: {kleur}", flush=True)
    for nummer in range(1, totaal + 1):
        print(f"Test {nummer}/{totaal}", flush=True)
        grijpen.leg_blokje_in_doelvak(kleur)
        if grijpen_naar_bakje(kleur):
            if grijpen.vraag_ja_nee("In het bakje? j/n"):
                gelukt += 1
            if robot.BLOKJES_IN_BAKJE >= P.BAKJE_LEEG_NA:
                robot.vraag(f"Er zitten {robot.BLOKJES_IN_BAKJE} blokjes in het bakje: maak het met de hand leeg en druk Enter")
                robot.bakje_leeg()
    print(f"\nResultaat: {gelukt} van {totaal} keer in het bakje.", flush=True)


def main():
    robot.controleer(robot=True, camera=True)
    try:
        robot.rechtstaan()
        testen()
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
