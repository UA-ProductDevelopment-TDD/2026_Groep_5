"""
test_basis.py  -  test alle functies van robot.py, elk één keer
==============================================================
Wat het doet: rechtstaan, vooruit, links en rechts draaien, stil, een skill, de hoeken en de klauwhoek lezen, een foto
nemen en tonen in OUTPUT, een vraag stellen en het antwoord terugprinten, en tot slot zitten. Bij elke stap print het
wat het doet en wat eruit komt.

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect, dan in het tabblad Python scripts dit script
kiezen en ▶ Run. Zet de Bittle op een vrije plek: hij wandelt en draait even. Typ bij de vraag iets in het
invoerveld onder OUTPUT en druk op Stuur.

Klaar als: de Bittle staat op, wandelt, draait links en rechts, speelt de skill en gaat zitten; OUTPUT toont 16 hoeken,
de klauwhoek, de foto en je getypte antwoord.
"""

NODIG = ["robot", "camera"]

import parameters as P
import robot


def main():
    robot.controleer(robot=True, camera=True)

    print("1. rechtstaan()")
    robot.rechtstaan()
    print(f"2. vooruit({P.TEST_BEWEEG_TIJD})")
    robot.vooruit(P.TEST_BEWEEG_TIJD)
    print(f"3. draai_links({P.TEST_BEWEEG_TIJD})")
    robot.draai_links(P.TEST_BEWEEG_TIJD)
    print(f"4. draai_rechts({P.TEST_BEWEEG_TIJD})")
    robot.draai_rechts(P.TEST_BEWEEG_TIJD)
    print("5. stil()")
    robot.stil()
    print(f"6. skill('{P.TEST_SKILL}')")
    robot.skill(P.TEST_SKILL)

    print("7. lees_hoeken()")
    hoeken = robot.lees_hoeken()
    print("   hoeken:", hoeken)
    print("8. klauwhoek()")
    print("   klauw:", robot.klauwhoek())

    print("9. foto()")
    beeld = robot.foto()
    print("   foto:", beeld.shape[1], "x", beeld.shape[0], "pixels")
    print("10. toon(foto)")
    robot.toon(beeld)

    print("11. vraag()")
    antwoord = robot.vraag("Typ iets en druk op Stuur:")
    print(f"   antwoord: {antwoord!r}")

    print("12. zitten()")
    robot.zitten()
    print("Klaar: alle functies van robot.py zijn één keer gebruikt.")


if __name__ == "__main__":
    main()
