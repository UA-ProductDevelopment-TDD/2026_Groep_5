"""
grijp_skills.py  -  de ingebouwde grijp- en leg-skills van de Bittle één voor één bekijken
=========================================================================================
Wat het doet: gaat de skills uit P.GRIJP_SKILLS_TEST af (pick, pickF, pickD, put, putF, putD; uit petoi_skills.json).
Per skill: eerst "Enter om te starten", dan speelt de robot de skill (P.GRIJP_SKILLS_WACHT s), daarna staat hij weer
recht en vraagt het script "Goed? j/n". Op het einde print het een overzicht van alle skills.
Alles via robot.skill() en robot.vraag(); typ bij "Enter" gewoon niets en druk op Stuur.

Hoe testen: tabblad Robot > Connect Bittle, dan in het tabblad Python scripts dit script kiezen en ▶ Run.
Zet de Bittle op een vrije plek met ruimte voor de arm. Volg de vragen in OUTPUT.

Klaar als: elke skill één keer gespeeld is, de robot na elke skill weer rechtstaat en het overzicht per skill
"goed" of "niet goed" toont.
"""

NODIG = ["robot"]

import parameters as P
import robot


def vraag_goed():
    """Vraagt "Goed? j/n" tot er j of n getypt is. Geeft True bij j."""
    while True:
        antwoord = robot.vraag("Goed? j/n").strip().lower()
        if antwoord in ("j", "n"):
            return antwoord == "j"
        print("  Typ j of n.")


def toon_overzicht(uitslag):
    print("\n=== Overzicht ===")
    for naam in P.GRIJP_SKILLS_TEST:
        print(f"  {naam:<8} {uitslag.get(naam, 'niet getest')}")


def main():
    robot.controleer(robot=True)
    uitslag = {}
    try:
        robot.rechtstaan()
        for nummer, naam in enumerate(P.GRIJP_SKILLS_TEST, 1):
            print(f"\n[{nummer}/{len(P.GRIJP_SKILLS_TEST)}] skill '{naam}'")
            robot.vraag(f"Skill '{naam}': Enter om te starten")
            robot.skill(naam, P.GRIJP_SKILLS_WACHT)
            robot.rechtstaan()
            uitslag[naam] = "goed" if vraag_goed() else "niet goed"
    finally:
        robot.rechtstaan()
        toon_overzicht(uitslag)


if __name__ == "__main__":
    main()
