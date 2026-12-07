"""
houding_zoeken.py  -  automatisch een knielhouding zoeken waarbij de VOORPOTEN OP DE GROND staan
===============================================================================================
Het script probeert na elkaar een aantal houdingen. Per houding:
  1. hij knielt (arm in rust, klauw dicht)
  2. vraag: staan de voorpoten op de grond?   j = ja  /  n = volgende houding  /  q = stoppen
  3. bij ja: arm zakken tot de klauw de grond raakt
        Enter = arm 5 graden lager   h = 5 graden hoger   k = klaar (klauw raakt net de grond)
  4. vraag: staan de voorpoten NOG op de grond?  j = bewaren in grijp_pose.json
De arm mag NIET duwen: zodra hij duwt, komen de voorpoten los. Dus 'k' bij de eerste aanraking.
"""

import json
import time

import parameters as P
from bittle_verbinding import Bittle
from arm import Arm

# (uitleg, voorste schouder, voorste knie, achterste schouder, achterste knie)
HOUDINGEN = [
    ("licht knielen, achter normaal",            30, -30,  0,   0),
    ("dieper knielen, achter normaal",           45, -45,  0,   0),
    ("licht knielen, achter iets lager",         30, -30,  0, -20),
    ("dieper knielen, achter iets lager",        45, -45,  0, -20),
    ("heel diep knielen, achter iets lager",     60, -60,  0, -20),
    ("voor kalibratie, achter lager",             0,   0,  0, -30),
    ("knielen, achter half zitten",              45, -45, 45, -45),
    ("voor iets gestrekt, achter lager",          0,  20,  0, -30),
]


def pose_van(vs, vk, as_, ak):
    return {8: vs, 9: vs, 12: vk, 13: vk, 10: as_, 11: as_, 14: ak, 15: ak}


def main():
    b = Bittle()
    arm = Arm(b)
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        arm.rust()
        for i, (uitleg, vs, vk, as_, ak) in enumerate(HOUDINGEN, 1):
            poten = pose_van(vs, vk, as_, ak)
            print(f"\nHouding {i}/{len(HOUDINGEN)}: {uitleg}")
            arm.pose_override = {"poten": poten, "arm_omlaag": P.ARM_RUST, "stap": {"poten": {}, "arm": 0}}
            arm.buig(True)
            antw = input("  Staan de VOORPOTEN op de grond?  j / n / q: ").strip().lower()
            if antw.startswith("q"):
                arm.buig(False); arm.rust()
                break
            if not antw.startswith("j"):
                arm.buig(False); arm.rust()
                continue
            hoek = P.ARM_RUST
            print("  Nu de arm: Enter = 5 graden lager,  h = 5 hoger,  k = klauw raakt net de grond")
            while True:
                t = input(f"  arm {hoek}> ").strip().lower()
                if t.startswith("k"):
                    break
                hoek += 5 if t.startswith("h") else -5
                hoek = max(-90, min(90, hoek))
                arm.beweeg({P.ARM: hoek}, P.ARM_ZAK_SNELHEID)
            nog = input("  Staan de voorpoten NOG op de grond? j = bewaren / n = volgende houding: ").strip().lower()
            if nog.startswith("j"):
                with open(P.GRIJP_POSE_BESTAND, "w") as f:
                    json.dump({"poten": {str(j): a for j, a in sorted(poten.items())}, "arm_omlaag": hoek},
                              f, indent=2)
                print(f"\nBewaard: houding {i} ({uitleg}), arm {hoek}. Elke greep gebruikt dit nu.")
                arm.beweeg({P.ARM: P.ARM_RUST})
                arm.buig(False); arm.rust()
                break
            arm.beweeg({P.ARM: P.ARM_RUST})
            arm.buig(False); arm.rust()
        else:
            print("\nGeen enkele houding was goed. Zeg aan Claude wat je zag.")
    except KeyboardInterrupt:
        pass
    finally:
        b.sluit()


if __name__ == "__main__":
    main()
