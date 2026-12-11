"""
naar_bakje.py  -  het blokje uit de klauw in het bakje op de rug laten vallen
==============================================================================
Wat het doet: naar_bakje() brengt de arm (met het blokje in de klauw) naar achter, boven het bakje op de rug, laat het blokje vallen en
zwaait terug. Geen skill en geen Petoi-put-skill: elke beweging is robot.beweeg() (zoals archive/v1/arm.py beweeg(): arm en klauw
samen per tik, zacht starten en stoppen met t*t*(3-2t)), vanaf de echte armhoek. Volgorde, met een printregel per fase:
  1. zwaai omhoog: de arm gaat vloeiend naar ARM_ACHTER, de klauw blijft KLAUW_DICHT (het blokje blijft vast).
  2. klauw opent: pas als de arm daar echt is, gaat de klauw vloeiend open naar KLAUW_LOS (zelfde snelheid).
  3. pauze: PAUZE_BOVEN_BAKJE s wachten met open klauw, zodat het blokje kan vallen.
  4. terug: de arm gaat vloeiend naar ARM_RUST, de klauw sluit onderweg naar KLAUW_DICHT.
Elke stap is echt uitgevoerd voor de volgende begint: na elke beweging wacht robot.wacht_klaar() tot de wachtrij van het paneel leeg is
(het tabblad Robot heeft alle commando's naar de Bittle geschreven) en nog KLAAR_NAZET s voor de servo's; een vaste wachttijd
alleen zou dat niet weten. Lukt dat niet binnen KLAAR_TIMEOUT s, dan stopt het script met een melding.
De robot staat recht tijdens de zwaai (grijpen() eindigt met rechtstaan; naar_bakje() stuurt zelf geen "kup").
De gyro volgt de handeling "naar_bakje" in GYRO_PER_ACTIE (tabblad Robot > Gyro per handeling): aan. robot.gyro() stuurt gB/gb altijd
en print het in OUTPUT ("gyro aan (naar_bakje)").

Schuifjes (tabblad Camera > Grijpbeweging, Opslaan zet ze in parameters.py):
  ARM_ACHTER          hoek van de arm boven het bakje
  ARM_ZWAAI_SNELHEID  graden per seconde van de zwaai en van het openen van de klauw (laag = rustig)
  ARM_ZWAAI_TIK       seconden tussen twee hoeken (laag = vloeiender; te laag = Bluetooth loopt achter, kijk naar de gemeten duur)
  KLAUW_LOS           hoe ver de klauw opengaat boven het bakje
  PAUZE_BOVEN_BAKJE   seconden stilhouden met open klauw
Verder in parameters.py: ARM_RUST, KLAUW_DICHT, KLAAR_NAZET, KLAAR_TIMEOUT, BAKJE_TEST_POGINGEN.

Hoe testen: tabblad Robot > Connect Bittle, dan ▶ Run. Dit script doet BAKJE_TEST_POGINGEN keer: de klauw gaat open, je legt een blokje
in de klauw en drukt Enter (de klauw sluit), naar_bakje() speelt, en je antwoordt j/n op "In het bakje?". Aan het einde staat het resultaat.
Per fase staat in OUTPUT wat er gebeurt en hoe lang het duurde, zodat je ziet op welk moment het blokje wegvliegt.
Stel de schuifjes bij tijdens het testen (ze gelden bij de volgende zwaai) en klik Opslaan.

Klaar als: het blokje elke keer in het bakje valt, de volgorde klopt (eerst de arm helemaal boven, dan pas de klauw open), de zwaai
rustig en vloeiend is en de arm daarna weer in rust staat.
"""

NODIG = ["robot"]

import time

import parameters as P
import robot


def _fase(naam, tekst):
    print(f"{naam}: {tekst}", flush=True)


def _klaar(meting):
    print(f"  klaar: {meting['duur']:.2f} s, {meting['commandos']} commando's", flush=True)


def naar_bakje():
    """Zwaai de arm met het blokje naar achter, laat het in het bakje vallen en zwaai terug naar ARM_RUST (de 4 fases hierboven).
    Gebruikt de schuifjes (robot.grijp_instellingen()). Verwacht een rechtstaande robot met het blokje in de klauw."""
    robot.gyro_voor("naar_bakje")   # gyro aan tijdens de zwaai, anders valt hij om; het commando gaat altijd
    w = robot.grijp_instellingen()
    snelheid = w["arm_zwaai_snelheid"]
    arm = robot.lees_hoeken()[P.ARM]
    stand = {P.ARM: arm, P.KLAUW: w["klauw_dicht"]}
    _fase("Zwaai omhoog", f"arm van {arm} naar {w['arm_achter']} met {snelheid} graden per seconde, klauw blijft dicht op {w['klauw_dicht']}")
    _klaar(robot.beweeg({P.ARM: w["arm_achter"], P.KLAUW: w["klauw_dicht"]}, stand, snelheid))
    stand = {P.ARM: w["arm_achter"], P.KLAUW: w["klauw_dicht"]}
    _fase("Klauw opent", f"van {w['klauw_dicht']} naar {w['klauw_los']}, arm staat op {w['arm_achter']}")
    _klaar(robot.beweeg({P.KLAUW: w["klauw_los"]}, stand, snelheid))
    _fase("Pauze", f"{w['pauze_boven_bakje']:g} s met open klauw boven het bakje")
    time.sleep(w["pauze_boven_bakje"])
    stand = {P.ARM: w["arm_achter"], P.KLAUW: w["klauw_los"]}
    _fase("Terug", f"arm naar rust ({P.ARM_RUST}), klauw sluit onderweg naar {w['klauw_dicht']}")
    _klaar(robot.beweeg({P.ARM: P.ARM_RUST, P.KLAUW: w["klauw_dicht"]}, stand, snelheid))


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
        robot.wacht_klaar()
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
