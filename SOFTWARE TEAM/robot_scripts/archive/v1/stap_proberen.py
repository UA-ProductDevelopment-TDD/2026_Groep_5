"""
stap_proberen.py  -  zelf verschillende manieren proberen om met open klauw NAAR VOOR te gaan
==========================================================================================
Het script probeert na elkaar een aantal bewegingen. Telkens:
  1. kameel-houding (uit grijp_pose.json), klauw open, arm op de grond
  2. de beweging naar voor
  3. klauw dicht
Daarna vraagt het: is het blokje gepakt?  j = ja (bewaren en stoppen) / n = volgende / q = stoppen
Leg voor elke poging het blokje net VOOR de open klauw (zoals het zou liggen na het naderen).

Houding: voorpoten in kalibratiestand, achterpoten recht/gestrekt (de achterkant hoog).
Bewaren = houding + 'stap' komen in grijp_pose.json; de armhoek op de grond blijft zoals hij is.
Gaan de achterpoten bij 'gestrekt' de VERKEERDE kant op (meer plooien)? Stop meteen (q) en zeg het.
"""

import json
import time

import parameters as P
from bittle_verbinding import Bittle
from arm import Arm

# Houding: voorpoten in kalibratiestand (0), achterpoten RECHT naar beneden (schouder 0).
# Achterknie: 0 = onderbeen haaks (kalibratie), ~80 = helemaal gestrekt.
# (uitleg, achterknie in de houding, stap)   stap: poten = graden erbij, arm = graden erbij
POGINGEN = [
    ("achterpoten gestrekt; stap = achterpoten strekken van 40 naar 80",  40, {"poten": {14: 40, 15: 40}, "arm": 0}),
    ("achterpoten gestrekt; stap = strekken 40->80 + arm -10",            40, {"poten": {14: 40, 15: 40}, "arm": -10}),
    ("achterpoten gestrekt; stap = strekken 20->80 (grotere stap)",       20, {"poten": {14: 60, 15: 60}, "arm": 0}),
    ("achterpoten gestrekt; stap = achterpoten naar achter (-20)",        80, {"poten": {10: -20, 11: -20}, "arm": 0}),
    ("achterpoten gestrekt; stap = achterpoten naar voor (+20)",          80, {"poten": {10: 20, 11: 20}, "arm": 0}),
    ("achterpoten gestrekt; stap = arm -15",                              80, {"poten": {}, "arm": -15}),
    ("achterpoten gestrekt; stap = arm +15",                              80, {"poten": {}, "arm": 15}),
]
ACHTERKNIE_GESTREKT = 80


def maak_pose(pose, achterknie):
    poten = {8: 0, 9: 0, 12: 0, 13: 0, 10: 0, 11: 0, 14: achterknie, 15: achterknie}
    return {"poten": poten, "arm_omlaag": pose["arm_omlaag"]}


def een_poging(b, arm, pose, stap):
    arm.pose_override = {"poten": pose["poten"], "arm_omlaag": pose["arm_omlaag"], "stap": stap}
    omlaag = pose["arm_omlaag"]
    arm.buig(True)
    arm.beweeg({P.ARM: omlaag + P.ARM_BOVEN_MARGE})
    arm.beweeg({P.KLAUW: P.KLAUW_OPEN})
    arm.beweeg({P.ARM: omlaag}, P.ARM_ZAK_SNELHEID)
    time.sleep(0.5)
    print("  -> naar voor")
    arm.naar_voor(True)
    time.sleep(0.5)
    print("  -> klauw dicht")
    arm.beweeg({P.KLAUW: P.KLAUW_DICHT}, P.ARM_SNELHEID * 0.5)
    antw = input("  Blokje gepakt?  j = ja (bewaren)  /  n = volgende  /  q = stoppen: ").strip().lower()
    # loslaten en terug rechtstaan
    arm.beweeg({P.KLAUW: P.KLAUW_OPEN})
    arm.naar_voor(False)
    arm.beweeg({P.ARM: P.ARM_RUST})
    arm.buig(False)
    arm.rust()
    return antw


def main():
    b = Bittle()
    arm = Arm(b)
    pose = arm.grijp_pose()
    print(f"Arm op de grond: {pose['arm_omlaag']}")
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        arm.rust()
        for i, (uitleg, knie, stap) in enumerate(POGINGEN, 1):
            input(f"\nPoging {i}/{len(POGINGEN)}: {uitleg}\n  Leg het blokje voor de klauw en druk Enter ...")
            pose_i = maak_pose(pose, knie)
            antw = een_poging(b, arm, pose_i, stap)
            if antw.startswith("j"):
                d = {"poten": {str(j): a for j, a in sorted(pose_i["poten"].items())},
                     "arm_omlaag": pose_i["arm_omlaag"]}
                d["stap"] = {"poten": {str(j): a for j, a in stap["poten"].items()}, "arm": stap["arm"]}
                with open(P.GRIJP_POSE_BESTAND, "w") as f:
                    json.dump(d, f, indent=2)
                print(f"\nBewaard: poging {i} ({uitleg}). Elke greep gebruikt dit nu.")
                break
            if antw.startswith("q"):
                break
        else:
            print("\nGeen enkele poging werkte. Zeg aan Claude wat je zag bij elke poging.")
    except KeyboardInterrupt:
        pass
    finally:
        b.sluit()


if __name__ == "__main__":
    main()
