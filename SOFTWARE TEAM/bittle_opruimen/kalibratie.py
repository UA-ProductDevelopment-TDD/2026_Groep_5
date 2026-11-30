"""
kalibratie.py  -  hoe snel wandelt en draait de Bittle op JULLIE mat?
====================================================================
De robot weet waar hij is door te rekenen: afstand = snelheid x tijd, draaihoek = draaisnelheid x tijd.
Daarvoor meet je hier (op de echte mat, met volle batterij):
  * snelheid vooruit (cm/s), 2 metingen
  * afwijking: hoeveel hij al wandelend naar rechts (of links) draait
  * draaisnelheid links en rechts (graden/s)
Resultaat -> kalibratie.json (naast de scripts). Andere gang in parameters.py? Dan opnieuw kalibreren.
Overgenomen uit bittle_zone_v5, met de afwijking erbij.

TEST (F5): kalibreren en daarna een controle: 1 m rechtdoor en 90 graden draaien.
Klaar als: 1 m eindigt binnen +-5 cm en 90 graden binnen +-10 graden.
"""

TEST_TIJD = 5.0             # s per meting

import json
import os
import time

import parameters as P


def laad_kalibratie(stil=False):
    """Kalibratie uit kalibratie.json, of de standaardwaarden als die er (nog) niet is."""
    try:
        with open(P.KALIBRATIE_BESTAND) as f:
            k = json.load(f)
        gang = [P.CMD_VOORUIT, P.CMD_LINKS, P.CMD_RECHTS]
        if k.get("gang", gang) != gang:
            print(f"!! kalibratie.json is gemaakt met {k.get('gang')}, nu staat {gang} ingesteld: opnieuw kalibreren.")
        uit = dict(P.STANDAARD_KALIBRATIE)
        uit.update(k)
        return uit
    except (OSError, ValueError):
        if not stil:
            print("!! Nog geen kalibratie.json: ik gebruik de standaardwaarden uit parameters.py.")
        return dict(P.STANDAARD_KALIBRATIE)


def vraag_getal(tekst, mag_nul_of_negatief=False):
    while True:
        s = input(tekst).strip().replace(",", ".")
        try:
            g = float(s)
            if mag_nul_of_negatief or g > 0:
                return g
        except ValueError:
            pass
        print("   Geef een getal" + ("." if mag_nul_of_negatief else " groter dan 0."))


def kalibreer(b):
    print("=" * 60)
    print(f"KALIBRATIE met {P.CMD_VOORUIT} / {P.CMD_LINKS} / {P.CMD_RECHTS}  (op de echte mat!)")
    print("=" * 60)
    b.stuur(P.CMD_STIL)
    time.sleep(1.5)

    snelheden, afwijkingen = [], []
    for i in (1, 2):
        print(f"\n1.{i}) VOORUIT - leg de Bittle met zijn neus op een lijn, recht langs een tweede lijn.")
        input("      Enter om te starten...")
        b.stuur(P.CMD_VOORUIT); time.sleep(TEST_TIJD); b.stuur(P.CMD_STIL)
        time.sleep(P.PAUZE_NA_STOP)
        cm = vraag_getal(f"      Hoeveel cm is de neus vooruit gegaan in {TEST_TIJD:.0f} s? ")
        opzij = vraag_getal("      Hoeveel cm naar RECHTS is hij uitgekomen? (links = min, bv. -3; recht = 0) ",
                            mag_nul_of_negatief=True)
        snelheden.append(cm / 100 / TEST_TIJD)
        # zijwaartse afwijking -> draaihoek: bij een rustige bocht is de hoek ongeveer 2 x opzij / afstand
        hoek = 2 * opzij / cm * 57.3 if cm > 0 else 0.0
        afwijkingen.append(hoek / TEST_TIJD)

    draai = {}
    for naam, cmd in (("links", P.CMD_LINKS), ("rechts", P.CMD_RECHTS)):
        print(f"\n2) DRAAIEN {naam.upper()} - leg een stuk tape in de richting van de kop.")
        input("      Enter om te starten...")
        b.stuur(cmd); time.sleep(TEST_TIJD); b.stuur(P.CMD_STIL)
        time.sleep(P.PAUZE_NA_STOP)
        gr = vraag_getal(f"      Hoeveel graden gedraaid in {TEST_TIJD:.0f} s? (1 rondje = 360) ")
        draai[naam] = gr / TEST_TIJD

    k = {"snelheid": round(sum(snelheden) / 2, 4),
         "draai_links": round(draai["links"], 2), "draai_rechts": round(draai["rechts"], 2),
         "afwijking": round(sum(afwijkingen) / 2, 3),
         "gang": [P.CMD_VOORUIT, P.CMD_LINKS, P.CMD_RECHTS]}
    with open(P.KALIBRATIE_BESTAND, "w") as f:
        json.dump(k, f, indent=2)
    print(f"\nBewaard in {os.path.basename(P.KALIBRATIE_BESTAND)}: vooruit {k['snelheid']*100:.1f} cm/s, "
          f"links {k['draai_links']:.1f} °/s, rechts {k['draai_rechts']:.1f} °/s, "
          f"afwijking {k['afwijking']:+.2f} °/s (+ = naar rechts)")
    if abs(k["afwijking"]) > 1.5:
        print("   Hij wijkt flink af. Tip: pootjes herkalibreren in de Petoi Desktop App, of kwkArmF proberen.")
    return k


def controle(b, k):
    print("\nCONTROLE 1 - 1 meter rechtdoor.")
    input("      Enter om te starten...")
    b.stuur(P.CMD_VOORUIT); time.sleep(1.0 / k["snelheid"]); b.stuur(P.CMD_STIL)
    cm = vraag_getal("      Hoeveel cm heeft hij afgelegd? ")
    print(f"      {'OK' if abs(cm - 100) <= 5 else 'Te veel verschil'}: {cm - 100:+.0f} cm")
    print("\nCONTROLE 2 - 90 graden naar links.")
    input("      Enter om te starten...")
    b.stuur(P.CMD_LINKS); time.sleep(90 / k["draai_links"]); b.stuur(P.CMD_STIL)
    gr = vraag_getal("      Hoeveel graden heeft hij gedraaid? ")
    print(f"      {'OK' if abs(gr - 90) <= 10 else 'Te veel verschil'}: {gr - 90:+.0f} graden")


def test():
    from bittle_verbinding import Bittle
    b = Bittle()
    if b.sim:
        print("Kalibreren kan niet in simulatie: zet VERBINDING op 'ble' of 'serieel'.")
        return
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(2)
        k = kalibreer(b)
        controle(b, k)
    except KeyboardInterrupt:
        print("\nAfgebroken.")
    finally:
        b.sluit()


if __name__ == "__main__":
    test()
