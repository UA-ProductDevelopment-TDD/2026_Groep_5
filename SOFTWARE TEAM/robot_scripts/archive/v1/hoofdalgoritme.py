"""
hoofdalgoritme.py  -  het hoofdprogramma dat ▶ in het bedieningspaneel start
============================================================================
Een EENVOUDIG voorbeeld om mee te beginnen: rondkijken, kleuren zoeken en naar het grootste blokje toe draaien.

Vooraf in het bedieningspaneel:  tabblad Robot > Connect Bittle,  tabblad Camera > Connect.
Dan tabblad Python scripts > ▶ Run.  ■ Stop zet de robot stil (kbalance).

Wat het doet:
  1. rechtstaan
  2. RONDES keer: foto nemen, de 4 kleuren zoeken (kleur_blokjes.py, grenzen uit parameters.py)
       * geen blokje  -> een stukje vooruit wandelen
       * blokje links/rechts van het midden -> een beetje die kant op draaien
       * blokje in het midden -> een stukje ernaartoe wandelen
  3. stilstaan en rusten

Bijsturen: de getallen hieronder. Kleuren afstellen: kleur_blokjes.py (MODUS = "afstellen").
"""

RONDES = 6                 # hoeveel keer kijken en bewegen
STAP_SECONDEN = 1.5        # zo lang wandelen per stap
DRAAI_SECONDEN = 0.8       # zo lang draaien per stap
WACHT_NA_STAP = 1.0        # even stilstaan, zodat de foto niet bewogen is

import parameters as P
import kleur_blokjes
import paneel


def grootste_blokje(beeld):
    """Het grootste gevonden blokje (dict uit kleur_blokjes) of None; drukt ook af wat hij ziet."""
    gevonden = {kleur: blok for kleur, blok in kleur_blokjes.zoek_alle(beeld).items() if blok}
    if not gevonden:
        print("  ziet: geen blokjes")
        return None
    for kleur, blok in gevonden.items():
        kant = "links" if blok["x_afw"] < -P.MIDDEN_MARGE else "rechts" if blok["x_afw"] > P.MIDDEN_MARGE else "midden"
        print(f"  ziet: {kleur:5s}  {kant:6s}  {blok['deel'] * 100:4.1f}% van het beeld")
    return max(gevonden.values(), key=lambda blok: blok["oppervlak"])


def beweeg(cmd, seconden):
    paneel.stuur(cmd, seconden)
    paneel.stuur("kbalance", WACHT_NA_STAP)


def main():
    paneel.controleer(robot=True, camera=True)
    print("Robot en camera zijn verbonden.")
    paneel.stuur("kup", 2)

    for ronde in range(1, RONDES + 1):
        print(f"\nRonde {ronde} van {RONDES}")
        beeld = paneel.foto()
        print(f"  foto: {beeld.shape[1]} x {beeld.shape[0]} pixels")
        blok = grootste_blokje(beeld)
        if blok is None:
            print("  -> vooruit, verder zoeken")
            beweeg(P.CMD_VOORUIT, STAP_SECONDEN)
        elif blok["x_afw"] < -P.MIDDEN_MARGE:
            print(f"  -> {blok['kleur']} blokje links: naar links draaien")
            beweeg(P.CMD_LINKS, DRAAI_SECONDEN)
        elif blok["x_afw"] > P.MIDDEN_MARGE:
            print(f"  -> {blok['kleur']} blokje rechts: naar rechts draaien")
            beweeg(P.CMD_RECHTS, DRAAI_SECONDEN)
        else:
            print(f"  -> {blok['kleur']} blokje recht voor: ernaartoe")
            beweeg(P.CMD_VOORUIT, STAP_SECONDEN)

    print("\nKlaar: stilstaan en rusten.")
    paneel.stuur("kbalance", 1)
    paneel.stuur("krest")


if __name__ == "__main__":
    main()
