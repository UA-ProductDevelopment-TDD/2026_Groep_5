"""
o_test.py  -  traag armbewegen met de signaalgenerator "o" van de firmware, zonder blokje
==========================================================================================
Wat het doet: test of de arm (joint 1) met het OpenCat-commando "o <resolutie> <snelheid>,1 <hoek> 0 1 0" traag en vloeiend naar
ARM_ACHTER en terug naar ARM_RUST gaat, zonder tussenstappen vanuit Python (een enkel commando per beweging). Amplitude 0 betekent: geen
schommeling, de joint gaat naar het midden (= de hoek); "snelheid" is ARM_SNELHEID_STAP, het aantal graden per stap van de firmware.
Het script past naar_bakje.py nog NIET aan: het meet alleen of "o" op jullie firmware werkt, en hoe je het stopt.

Wat er gebeurt, met per stap een printregel in OUTPUT:
  1. De arm gaat met een gewoon "i 1 <ARM_RUST>" naar rust (beginstand).
  2. OMHOOG: een o-commando naar ARM_ACHTER. Na O_TEST_WACHT s leest het script de ECHTE armhoek (lees_hoeken("fp")), dan nog
     O_TEST_METINGEN keer (O_TEST_METING_PAUZE s tussen): blijft de arm stil staan (binnen O_TEST_TOLERANTIE graden) of schommelt hij?
  3. TERUG: hetzelfde naar ARM_RUST.
  4. STOPPEN: o weet zelf niet wanneer het klaar is (de Petoi-docs zeggen er niets over). Daarom stuurt het script eerst een o naar
     ARM_ACHTER, wacht tot de arm daar is, en probeert dan elk commando uit O_STOP_COMMANDOS (in die volgorde, standaard eerst een gewoon
     "i 1 <ARM_RUST>", dan "kbalance") en meet of de arm op ARM_RUST blijft. Het eerste commando dat werkt wordt gemeld. Zo weet je of een
     direct commando de generator overstemt, of dat je hem moet stoppen.
  5. Aan het einde gaat de arm met een gewoon "i 1 <ARM_RUST>" naar rust en staat de robot recht.
Het eindoordeel staat in OUTPUT: "o werkt / werkt niet", "arm blijft stil / schommelt" en "stoppen lukt met: ...".

Schuifje (tabblad Camera > Grijpbeweging, Opslaan zet het in parameters.py): ARM_SNELHEID_STAP (graden per stap, 1 = traag, 125 = snel).
Verder in parameters.py: ARM_RUST, ARM_ACHTER (schuifje), O_RESOLUTIE, O_TEST_WACHT, O_TEST_METINGEN, O_TEST_METING_PAUZE,
O_TEST_TOLERANTIE, O_STOP_COMMANDOS.

Hoe testen: tabblad Robot > Connect Bittle, de robot staat recht en vrij (niets in de klauw), dan ▶ Run. Kijk naar de arm: gaat hij traag en
vloeiend, en blijft hij daarna stil? Bij een arm die te snel of te traag is: schuifje ARM_SNELHEID_STAP, en zo nodig O_TEST_WACHT groter.
Is de arm lang onderweg (traag = lang), dan kan het eerste meetpunt nog onderweg zijn; het script meldt dat.

Klaar als: OUTPUT zegt of "o" op deze firmware werkt, of de arm stil blijft staan, en hoe je het stopt.
"""

NODIG = ["robot"]

import time

import parameters as P
import robot


def _arm():
    """De echte armhoek (lees_hoeken("fp") geeft de werkelijke hoeken, niet de laatst bevolen)."""
    return robot.lees_hoeken("fp")[P.ARM]


def _meet(doel, naam):
    """Wacht O_TEST_WACHT s, lees dan de arm en daarna nog O_TEST_METINGEN keer. Print alles; geeft (aangekomen, stil)."""
    time.sleep(P.O_TEST_WACHT)
    metingen = []
    for nummer in range(P.O_TEST_METINGEN + 1):
        if nummer:
            time.sleep(P.O_TEST_METING_PAUZE)
        metingen.append(_arm())
        print(f"  {naam}: meting {nummer + 1}: arm op {metingen[-1]} (doel {doel})", flush=True)
    aangekomen = abs(metingen[-1] - doel) <= P.O_TEST_TOLERANTIE
    stil = max(metingen[1:]) - min(metingen[1:]) <= P.O_TEST_TOLERANTIE
    print(f"  {naam}: {'aangekomen' if aangekomen else 'NIET aangekomen'}, {'stil' if stil else 'schommelt of beweegt nog'}", flush=True)
    return aangekomen, stil


def _o_naar(doel, naam):
    """Stuur 1 o-commando naar 'doel' en meet het resultaat."""
    snelheid = robot.grijp_instellingen()["arm_snelheid_stap"]
    cmd = robot.signaal_commando(P.ARM, doel, snelheid)
    print(f"{naam}: arm naar {doel} met {snelheid} graden per stap", flush=True)
    robot.stuur(cmd)
    robot.wacht_klaar()
    return _meet(doel, naam)


def _stoptest(achter):
    """o naar 'achter', dan elk stopcommando proberen. Geeft het eerste dat de arm op ARM_RUST laat blijven, of None."""
    print("\nStoppen: eerst weer o naar achteren", flush=True)
    robot.stuur(robot.signaal_commando(P.ARM, achter, robot.grijp_instellingen()["arm_snelheid_stap"]))
    robot.wacht_klaar()
    time.sleep(P.O_TEST_WACHT)
    for sjabloon in P.O_STOP_COMMANDOS:
        cmd = sjabloon.format(rust=P.ARM_RUST)
        print(f"  probeer te stoppen met: {cmd}", flush=True)
        robot.stuur(cmd)
        robot.wacht_klaar()
        time.sleep(P.O_TEST_WACHT)
        hoeken = []
        for nummer in range(P.O_TEST_METINGEN):
            if nummer:
                time.sleep(P.O_TEST_METING_PAUZE)
            hoeken.append(_arm())
        print(f"  armhoeken daarna: {hoeken}", flush=True)
        if all(abs(h - P.ARM_RUST) <= P.O_TEST_TOLERANTIE for h in hoeken):
            print(f"  gelukt: de arm blijft op {P.ARM_RUST} na '{cmd}'", flush=True)
            return cmd
        print(f"  niet gelukt: de arm is niet (stil) op {P.ARM_RUST}", flush=True)
        robot.stuur(robot.signaal_commando(P.ARM, achter, robot.grijp_instellingen()["arm_snelheid_stap"]))
        robot.wacht_klaar()
        time.sleep(P.O_TEST_WACHT)
    return None


def testen():
    achter = robot.grijp_instellingen()["arm_achter"]
    print(f"Beginstand: arm naar rust ({P.ARM_RUST}) met een gewoon commando", flush=True)
    robot.stuur(f"i {P.ARM} {P.ARM_RUST}", P.ZOEK_ARM_WACHT)
    op_aankomst, op_stil = _o_naar(achter, "Omhoog")
    terug_aankomst, terug_stil = _o_naar(P.ARM_RUST, "Terug")
    stop = _stoptest(achter)
    print("\n===== Resultaat =====", flush=True)
    print(f"o werkt: {'ja' if op_aankomst and terug_aankomst else 'NEE (de arm kwam niet aan)'}", flush=True)
    print(f"arm blijft stil na o: {'ja' if op_stil and terug_stil else 'NEE (schommelt of beweegt nog)'}", flush=True)
    print(f"stoppen lukt met: {stop if stop else 'GEEN van de geprobeerde commando' + chr(39) + 's'}", flush=True)


def main():
    robot.controleer(robot=True, camera=False)
    robot.gyro_voor("naar_bakje")
    try:
        robot.rechtstaan()
        testen()
    finally:
        robot.stuur(f"i {P.ARM} {P.ARM_RUST}", P.ZOEK_ARM_WACHT)
        robot.rechtstaan()


if __name__ == "__main__":
    main()
