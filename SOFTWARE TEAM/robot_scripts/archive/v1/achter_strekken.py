"""
achter_strekken.py  -  vanuit de bewaarde knielhouding de ACHTERPOTEN strekken
=============================================================================
Start van grijp_pose.json (voorpoten knielen). Toetsen in de Shell (+ Enter):
  s = achterpoten 10 graden meer gestrekt        m = 10 graden minder gestrekt
  v = voorpoten dieper knielen (10 graden)       w = minder diep knielen
  l = arm 5 graden lager                         h = arm 5 graden hoger
  o = klauw open / dicht
  k = klaar: bewaren in grijp_pose.json          q = stoppen zonder bewaren
Doel: achterpoten gestrekt, voorpoten op de grond, klauw raakt net de grond (niet duwen).
Plooien de achterpoten bij 's' juist MEER? Gebruik dan 'm' om te strekken.
"""

import json
import time

import parameters as P
from bittle_verbinding import Bittle
from arm import Arm


def main():
    b = Bittle()
    arm = Arm(b)
    pose = arm.grijp_pose()
    poten, hoek = dict(pose["poten"]), pose["arm_omlaag"]
    open_ = False
    print(__doc__.split("Shell (+ Enter):")[1])
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        arm.rust()
        arm.pose_override = {"poten": poten, "arm_omlaag": hoek, "stap": {"poten": {}, "arm": 0}}
        arm.buig(True)
        arm.beweeg({P.ARM: hoek}, P.ARM_ZAK_SNELHEID)
        while True:
            print(f"  achterknie {poten[14]}  voor {poten[8]}/{poten[12]}  arm {hoek}")
            t = input("> ").strip().lower()
            oud = dict(poten)
            if t == "q":
                break
            if t == "k":
                with open(P.GRIJP_POSE_BESTAND, "w") as f:
                    json.dump({"poten": {str(j): a for j, a in sorted(poten.items())}, "arm_omlaag": hoek},
                              f, indent=2)
                print(f"Bewaard: poten {poten}, arm {hoek}")
                break
            if t in ("s", "m"):
                d = 10 if t == "s" else -10
                for j in (14, 15):
                    poten[j] = max(-90, min(90, poten[j] + d))
            elif t in ("v", "w"):
                d = 10 if t == "v" else -10
                for j in (8, 9):
                    poten[j] = max(-90, min(90, poten[j] + d))
                for j in (12, 13):
                    poten[j] = max(-90, min(90, poten[j] - d))
            elif t in ("l", "h"):
                hoek = max(-90, min(90, hoek + (-5 if t == "l" else 5)))
                arm.beweeg({P.ARM: hoek}, P.ARM_ZAK_SNELHEID)
                continue
            elif t == "o":
                open_ = not open_
                arm.beweeg({P.KLAUW: P.KLAUW_OPEN if open_ else P.KLAUW_DICHT})
                continue
            else:
                print("  s / m / v / w / l / h / o / k / q")
                continue
            arm.beweeg_poten(oud, poten, 0.6)
            arm.poten_nu = dict(poten)
        arm.beweeg({P.ARM: P.ARM_RUST})
        arm.buig(False)
        arm.rust()
    except KeyboardInterrupt:
        pass
    finally:
        b.sluit()


if __name__ == "__main__":
    main()
