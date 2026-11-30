"""
legen.py  -  het bakje leegmaken op de stapelplek
=================================================
De Bittle staat al met zijn rug naar de bovenrand (dat doet navigatie.naar_stapelplek).
Hij kantelt naar achter zodat de blokjes uit het bakje achter hem op de stapel vallen.

Twee manieren (parameters.py, LEGEN_METHODE):
  "pose"   eigen houding LEGEN_POSE (start = Petoi-houding "dropped": 75 graden naar achter)
  "skill"  een bestaand commando, bv. "ksit" (zitten: 30 graden naar achter)
De poten gaan vloeiend naar de houding, blijven LEGEN_HOUDEN seconden staan en gaan terug.

TEST (F5): legt 1 keer het bakje leeg. Doe er eerst 3 blokjes in.
Klaar als: het bakje is leeg en de blokjes liggen binnen 10 cm van de plek, zonder dat hij omvalt.
Valt hij om of blijft er iets liggen? Pas LEGEN_POSE aan (telkens 10 graden) en test opnieuw.
"""

import time

import parameters as P

STAND = {j: 30 for j in range(8, 16)}          # poten in "balance"/"up" (uit petoi_skills.json)


def legen(bittle, arm=None, wereld=None, duur=1.5):
    if arm is not None:
        arm.rust()
    bittle.stuur(P.CMD_STIL)
    time.sleep(0 if bittle.sim else 0.5)
    if P.LEGEN_METHODE == "skill":
        bittle.stuur(P.LEGEN_SKILL)
        time.sleep(0 if bittle.sim else P.LEGEN_HOUDEN + 1)
    else:
        for heen in (True, False):
            van, naar = (STAND, P.LEGEN_POSE) if heen else (P.LEGEN_POSE, STAND)
            t0 = time.time()
            while not bittle.sim:
                t = (time.time() - t0) / duur
                if t >= 1:
                    break
                f = t * t * (3 - 2 * t)
                bittle.zet_hoeken({j: van[j] + (naar[j] - van[j]) * f for j in naar})
                time.sleep(0.03)
            bittle.zet_hoeken(naar)
            if heen:
                time.sleep(0 if bittle.sim else P.LEGEN_HOUDEN)
    if wereld is not None:
        wereld.legen()
    bittle.stuur(P.CMD_STIL)
    time.sleep(0 if bittle.sim else 0.8)


def test():
    from bittle_verbinding import Bittle
    b = Bittle()
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        input("Doe 3 blokjes in het bakje en zet de Bittle met zijn rug naar de rand. Enter = legen")
        legen(b)
        print("Klaar. Is het bakje leeg en staat hij nog recht? Noteer het in het testlog.")
    finally:
        b.sluit()


if __name__ == "__main__":
    test()
