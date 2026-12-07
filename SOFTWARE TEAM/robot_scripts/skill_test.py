"""
skill_test.py  -  de standaard Petoi-grijpskills uitproberen (kpickF, kpickD, khunt ...)
=======================================================================================
Nodig: de Bittle X+Arm-firmware op de BiBoard. Verbinding zoals in parameters.py (VERBINDING).

Druk F5 en typ in de Shell:
  1  = kpickF   (oppakken VOOR de arm)
  2  = kpickD   (oppakken ONDER de arm)
  3  = khunt    (snel grijpen wat voor hem ligt)
  b  = bakje: arm naar achter zwaaien, klauw open, arm terug (na een geslaagde pick)
  r  = rechtstaan (kup) + arm in rust
  of typ zelf een commando, bv.  kputD   kshowOff   kbalance   i1 -40
  q  = stoppen (Bittle gaat liggen)

Meet bij elke pick: op hoeveel cm voor de Bittle moet het blokje liggen om het goed te pakken?
"""

import time

import parameters as P
from bittle_verbinding import Bittle
from arm import Arm

SNEL = {"1": "kpickF", "2": "kpickD", "3": "khunt"}
SKILL_WACHT = 5.0       # s wachten tot een skill klaar is


def lees_arm(b):
    """Echte hoeken van arm (joint 1) en klauw (joint 2) met 'j', of None."""
    rijen = []
    for regel in b.vraag("j", 1.0):
        try:
            rijen.append([int(float(x)) for x in regel.replace(",", " ").replace("\t", " ").split()])
        except ValueError:
            continue
    for i in range(len(rijen) - 1):
        kop, w = rijen[i], rijen[i + 1]
        if kop[:3] == [0, 1, 2] and len(kop) == len(w):
            d = dict(zip(kop, w))
            return {P.ARM: d.get(P.ARM), P.KLAUW: d.get(P.KLAUW)}
    if rijen and len(rijen[-1]) >= 3:
        return {P.ARM: rijen[-1][1], P.KLAUW: rijen[-1][2]}
    return None


def naar_bakje(b, arm):
    nu = lees_arm(b)
    if nu and None not in nu.values():
        arm.hoeken.update(nu)                  # vertrek vanaf de echte stand (geen schok)
        print(f"  arm staat nu op {nu[P.ARM]}, klauw op {nu[P.KLAUW]}")
    else:
        print("  (kon de armhoek niet lezen, ik ga ervan uit dat hij laag staat)")
        arm.hoeken.update({P.ARM: P.ARM_OMLAAG, P.KLAUW: P.KLAUW_DICHT})
    arm.beweeg({P.ARM: P.ARM_ACHTER}, P.ARM_SNELHEID * 0.6)
    arm.beweeg({P.KLAUW: P.KLAUW_OPEN})
    time.sleep(0.6)
    arm.rust()
    print("  gedropt, arm terug in rust")


def main():
    b = Bittle()
    arm = Arm(b)
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(2)
        arm.rust()
        print(__doc__.split("Druk F5")[1])
        while True:
            c = input("commando> ").strip()
            if not c:
                continue
            if c == "q":
                break
            if c == "b":
                naar_bakje(b, arm)
                continue
            if c == "r":
                b.stuur(P.CMD_RECHT); time.sleep(2); arm.rust()
                continue
            cmd = SNEL.get(c, c)
            print(f"  -> {cmd}")
            b.stuur(cmd)
            if cmd.startswith("k"):
                time.sleep(SKILL_WACHT)
                print("  klaar. Blokje vast? Typ b om het in het bakje te droppen.")
    except KeyboardInterrupt:
        pass
    finally:
        b.sluit()


if __name__ == "__main__":
    main()
