"""
test_paneel.py  -  test of het tabblad Python scripts de robot bereikt
=====================================================================
Wat het doet: stuurt "kup" (rechtstaan), wacht even, en stuurt dan "kbalance" (stilstaan).

Hoe testen: tabblad Robot > Connect Bittle, daarna in het tabblad Python scripts dit script kiezen en ▶ Run.
Zonder verbonden robot staat ▶ Run grijs. Koppel de robot los tijdens het wachten: het script stopt dan zelf.

Klaar als: de Bittle gaat rechtstaan en daarna in balans staan, en de uitvoer toont "kup" en "kbalance".
"""

NODIG = ["robot"]

import parameters as P
import robot


def main():
    robot.controleer(robot=True)
    robot.stuur(P.CMD_RECHT, P.WACHT_NA_KUP)
    robot.stuur(P.CMD_STIL)
    print("Klaar: kup en kbalance gestuurd.")


if __name__ == "__main__":
    main()
