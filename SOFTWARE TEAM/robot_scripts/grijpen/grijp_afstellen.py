"""
grijp_afstellen.py  -  de eigen grijpbeweging (afgeleid van pickD) afstellen met schuifjes
=========================================================================================
Wat het doet: zet de robot recht en speelt na elke "Enter" de eigen grijpbeweging (robot.grijp_beweging("eigen")) in 4 fases:
  1. zakken       klauw open, frame 1 t/m 3 van pickD (poten tegelijk), in frame 3 de extra diepte voor en achter
  2. klauw dicht  even stilstaan, dan de klauw in stapjes dicht, traag
  3. controle     de ECHTE klauwhoek lezen: staat de klauw nog open, dan zit het blokje vast
  4. rechtstaan   alleen als het blokje vastzit: de rest van de frames van pickD met de klauw dicht.
                  Zit er niets vast: klauw open en rechtstaan.
Daarna staat de robot weer recht en vraagt het script "Goed? j/n". Bij n pas je de schuifjes aan en probeer je opnieuw, bij j
stopt het. Dit script speelt altijd de eigen versie, ook als GRIJP_MANIER in parameters.py nog "skill" is (de originele
kpickD blijft onaangeroerd). Voor gewone scripts kies je in parameters.py: GRIJP_MANIER = "skill" (kpickD) of "eigen".

Stapmodus (j bij "Stapmodus?"): na elke fase wacht het op Enter en print wat het doet. Bij het zakken en rechtstaan per joint
(jointnummer, naam, hoek, bv. "8 linkervoor heup: 45") met daaronder het frame zoals het in petoi_skills.json staat en een
pijl bij elke joint die daarvan verschilt (de extra diepte en de klauw). Bij de klauw elk stapje en bij de controle de echte
klauwhoek.

Schuifjes (tabblad Camera > Grijpbeweging): tijd tussen de frames bij zakken en opstaan (ms, tot 1000), extra diepte voor en
achter (graden, schouders en knieën), klauw open en dicht (graden), klauwsnelheid (graden per seconde) en de pauze onderaan.
Elke wijziging werkt bij de volgende poging. Opslaan zet ze in parameters.py (ZAK_EXTRA_VOOR, ZAK_EXTRA_ACHTER, KLAUW_OPEN,
KLAUW_DICHT, KLAUW_SNELHEID, PAUZE_ONDER, ZAK_SNELHEID).

Hoe testen: tabblad Robot > Connect Bittle. Leg een blokje voor de robot, kies dit script in het tabblad Python scripts en druk
op ▶ Run. Typ bij "Enter" gewoon Stuur. Pas tussendoor de schuifjes aan in het tabblad Camera en probeer opnieuw.

Klaar als: de robot het blokje goed grijpt met de ingestelde waarden (de controle zegt "blokje zit vast") en je die hebt
opgeslagen met Opslaan.
"""

NODIG = ["robot"]

import robot


def vraag_ja_nee(tekst):
    """Stelt de vraag tot er j of n getypt is. Geeft True bij j."""
    while True:
        antwoord = robot.vraag(tekst).strip().lower()
        if antwoord in ("j", "n"):
            return antwoord == "j"
        print("  Typ j of n.")


def toon_instellingen():
    w = robot.grijp_instellingen()
    print(f"  schuifjes: zakken {round(w['zak_snelheid'] * 1000)} ms per frame | extra diepte voor {w['zak_voor']}, achter {w['zak_achter']} | "
          f"klauw open {w['klauw_open']}, dicht {w['klauw_dicht']}, {w['klauw_snelheid']} graden/s | pauze onderaan {w['pauze_onder']:g} s")


def stapmodus():
    """Elke fase na een Enter, met wat hij doet."""
    w = robot.grijp_instellingen()
    toon_instellingen()
    robot.vraag("Fase 1, zakken: Enter")
    robot.grijp_fase_zakken(w, uitgebreid=True)
    robot.vraag("Fase 2, klauw dicht: Enter")
    robot.grijp_fase_klauw_dicht(w)
    robot.vraag("Fase 3, controle (echte klauwhoek lezen): Enter")
    vast = robot.grijp_fase_controle(w)
    robot.vraag("Fase 4, " + ("rechtstaan met het blokje" if vast else "klauw open en rechtstaan") + ": Enter")
    robot.grijp_fase_rechtstaan(w, vast, uitgebreid=True)
    print(f"\nKlaar: blokje {'vast' if vast else 'niet vast'}.")


def beweging():
    poging = 0
    while True:
        poging += 1
        print(f"\nPoging {poging}")
        toon_instellingen()
        robot.vraag("Enter om te starten")
        vast = robot.grijp_beweging("eigen")
        print(f"Blokje {'vast' if vast else 'niet vast'}.")
        robot.rechtstaan()
        if vraag_ja_nee("Goed? j/n"):
            print("Goed. Klik in tabblad Camera > Grijpbeweging op Opslaan om de waarden in parameters.py te zetten.")
            return
        print("Pas de schuifjes aan (tabblad Camera > Grijpbeweging) en probeer opnieuw.")


def main():
    robot.controleer(robot=True)
    try:
        robot.rechtstaan()
        if vraag_ja_nee("Stapmodus? j/n"):
            stapmodus()
        else:
            beweging()
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
