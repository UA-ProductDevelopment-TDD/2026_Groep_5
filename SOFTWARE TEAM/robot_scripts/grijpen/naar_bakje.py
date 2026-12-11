"""
naar_bakje.py  -  het blokje uit de klauw in het bakje op de rug laten vallen
==============================================================================
Wat het doet: naar_bakje() zwaait de arm (met het blokje in de klauw) rustig naar achter, boven het bakje op de rug, opent de klauw zodat
het blokje in het bakje valt, wacht even, sluit de klauw en zwaait de arm rustig terug naar ARM_RUST. Geen Petoi-put-skill: de arm
volgt een eigen vloeiende beweging (zacht starten en stoppen, zoals archive/v1/arm.py), vanaf de echte armhoek (geen schok).
De robot staat recht tijdens de zwaai (grijpen() eindigt met rechtstaan; naar_bakje() stuurt zelf geen "kup").
De gyro gaat aan voor de zwaai (handeling "naar_bakje" in GYRO_PER_ACTIE, tabblad Robot > Gyro per handeling).

Schuifjes (tabblad Camera > Grijpbeweging, Opslaan zet ze in parameters.py):
  ARM_ACHTER          hoek van de arm boven het bakje
  ARM_ZWAAI_SNELHEID  graden per seconde van de zwaai (laag = rustig)
  KLAUW_LOS           hoe ver de klauw opengaat boven het bakje
  PAUZE_BOVEN_BAKJE   seconden stilhouden met open klauw
Verder in parameters.py: ARM_RUST (hoek in rust), ARM_ZWAAI_TIK (s tussen 2 hoeken), BAKJE_TEST_POGINGEN.

Hoe testen: tabblad Robot > Connect Bittle, dan ▶ Run. Dit script doet BAKJE_TEST_POGINGEN keer: de klauw gaat open, je legt een blokje
in de klauw en drukt Enter (de klauw sluit), naar_bakje() speelt, en je antwoordt j/n op "In het bakje?". Aan het einde staat het resultaat.
Stel de schuifjes bij tijdens het testen (ze gelden bij de volgende zwaai) en klik Opslaan.

Klaar als: het blokje elke keer in het bakje valt, de zwaai rustig en vloeiend is en de arm daarna weer in rust staat.
"""

NODIG = ["robot"]

import time

import parameters as P
import robot


def _glij(van, naar, snelheid):
    """De arm vloeiend van hoek 'van' naar hoek 'naar', met 'snelheid' graden per seconde (zacht starten en stoppen)."""
    duur = abs(naar - van) / max(snelheid, 1)
    start = time.time()
    laatste = None
    while duur > 0:
        t = (time.time() - start) / duur
        if t >= 1.0:
            break
        hoek = round(van + (naar - van) * t * t * (3 - 2 * t))
        if hoek != laatste:
            robot.stuur_stil(f"i {P.ARM} {hoek}")
            laatste = hoek
        time.sleep(P.ARM_ZWAAI_TIK)
    robot.stuur_stil(f"i {P.ARM} {round(naar)}")


def naar_bakje():
    """Zwaai de arm met het blokje naar achter, laat het in het bakje vallen en zwaai terug naar ARM_RUST.
    Gebruikt de schuifjes (robot.grijp_instellingen()). Verwacht een rechtstaande robot met het blokje in de klauw."""
    robot.gyro_voor("naar_bakje")   # gyro aan tijdens de zwaai, anders valt hij om
    w = robot.grijp_instellingen()
    start = robot.lees_hoeken()[P.ARM]
    print(f"Naar het bakje: arm van {start} naar {w['arm_achter']} met {w['arm_zwaai_snelheid']} graden per seconde.", flush=True)
    _glij(start, w["arm_achter"], w["arm_zwaai_snelheid"])
    print(f"Klauw los op {w['klauw_los']}, {w['pauze_boven_bakje']:g} s boven het bakje.", flush=True)
    robot.stuur(f"i {P.KLAUW} {w['klauw_los']}", w["pauze_boven_bakje"])
    robot.stuur(f"i {P.KLAUW} {w['klauw_dicht']}", P.GRIJP_PAUZE)
    print(f"Terug naar rust ({P.ARM_RUST}).", flush=True)
    _glij(w["arm_achter"], P.ARM_RUST, w["arm_zwaai_snelheid"])


def vraag_ja_nee(tekst):
    while True:
        antwoord = robot.vraag(tekst).strip().lower()
        if antwoord in ("j", "n"):
            return antwoord == "j"
        print("  Typ j of n.")


def testen():
    totaal = P.BAKJE_TEST_POGINGEN
    gelukt = 0
    for nummer in range(1, totaal + 1):
        print(f"\nTest {nummer}/{totaal}", flush=True)
        robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_open']}", P.GRIJP_PAUZE)
        robot.vraag(f"Test {nummer}/{totaal}: leg een blokje in de klauw en druk Enter")
        robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_dicht']}", P.GRIJP_PAUZE)
        naar_bakje()
        if vraag_ja_nee("In het bakje? j/n"):
            gelukt += 1
    print(f"\nResultaat: {gelukt} van {totaal} keer in het bakje.", flush=True)


def main():
    robot.controleer(robot=True, camera=False)
    try:
        robot.rechtstaan()
        robot.stuur(f"i {P.ARM} {P.ARM_RUST}", P.ZOEK_ARM_WACHT)
        testen()
    finally:
        robot.stuur(f"i {P.ARM} {P.ARM_RUST}", P.ZOEK_ARM_WACHT)
        robot.rechtstaan()


if __name__ == "__main__":
    main()
