"""
grijp_afstellen.py  -  de KAMEEL-houding en de grondhoek van de arm afstellen
============================================================================
Bij het grijpen gaat de Bittle eerst als een kameel door zijn voorpoten, dan gaat de arm
met open klauw tot op de grond, rond het blokje. Hier stel je dat af met de echte robot.

F5 -> hij gaat rechtstaan, buigt naar de start-houding en zet de arm met open klauw op de grond.
Typ in de Shell (Enter na elk commando):

  POTEN                                   ARM / KLAUW
  voor 60       voorste schouders (8, 9)  arm -60     grondhoek van de arm (joint 1)
  voorknie -40  voorste knieen (12, 13)   arm +5      5 graden hoger   arm -5  lager
  achter 40     achterste schouders       open / dicht  klauw open of dicht
  achterknie 10 achterste knieen
  voor +10 / voor -10   graden bij / eraf    8 55   1 joint apart (8-15)

  STAP NAAR VOOR (met open klauw op de grond, net voor de klauw dicht gaat)
  stap              de stap naar voor tonen en weer terug
  stap achter -5    achterste schouders in de stap 5 graden verder (ook: voor, voorknie, achterknie, 8..15)
  stap arm -5       arm in de stap 5 graden verder

  recht     terug rechtstaan          buig     weer in de kameel-houding
  toon      huidige waarden           lees     echte hoeken van de robot
  test      de VOLLEDIGE greep (5 s om een blokje tussen de klauwen te leggen)
  opslaan   bewaren in grijp_pose.json -> elke greep gebruikt dit voortaan
  stop

Doel: de klauwpunten raken net de mat, de Bittle staat stabiel (valt niet voorover)
en de camera kijkt nog naar het blokje.
"""

import json
import os
import time

import parameters as P
from bittle_verbinding import Bittle
from arm import Arm, lees_stap
from legen import verwerk, nieuwe_waarde

HULP = __doc__.split("Typ in de Shell (Enter na elk commando):")[1].split("Doel:")[0]


def main():
    b = Bittle()
    arm = Arm(b)
    pose = arm.grijp_pose()
    poten = dict(pose["poten"]) or {j: P.GRIJP_STAND[j] for j in range(8, 16)}
    omlaag = pose["arm_omlaag"]
    stap = pose.get("stap") or lees_stap(None)
    bron = "grijp_pose.json" if os.path.exists(P.GRIJP_POSE_BESTAND) else "parameters.py"
    print(f"Start-houding uit {bron}: poten {poten}, arm {omlaag}, stap {stap}")
    print(HULP)
    gebogen = False
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        arm.rust()

        def buig():
            arm.pose_override = {"poten": poten, "arm_omlaag": omlaag, "stap": stap}
            arm.buig(True)
            arm.beweeg({P.KLAUW: P.KLAUW_OPEN})
            arm.beweeg({P.ARM: omlaag}, P.ARM_ZAK_SNELHEID)

        def recht():
            arm.beweeg({P.ARM: P.ARM_RUST})
            arm.pose_override = {"poten": poten, "arm_omlaag": omlaag, "stap": stap}
            arm.buig(False)
            arm.rust()

        buig()
        gebogen = True
        while True:
            opdracht = input("grijp-houding> ").strip().lower().split()
            if not opdracht:
                continue
            w = opdracht[0]
            if w in ("stop", "q"):
                break
            if w == "toon":
                print(f"  poten {poten}\n  arm_omlaag {omlaag}\n  stap {stap}")
            elif w == "stap":
                if not gebogen:
                    print("  Eerst 'buig'.")
                    continue
                if len(opdracht) == 3:
                    doel, waarde = opdracht[1], opdracht[2]
                    if doel == "arm":
                        nieuw = nieuwe_waarde(stap["arm"], waarde)
                        if nieuw is not None:
                            stap["arm"] = nieuw
                    else:
                        from legen import GROEPEN
                        joints = GROEPEN.get(doel) or ((int(doel),) if doel.isdigit() and 8 <= int(doel) <= 15 else ())
                        for j in joints:
                            nieuw = nieuwe_waarde(stap["poten"].get(j, 0), waarde)
                            if nieuw is not None:
                                stap["poten"][j] = nieuw
                        if not joints:
                            print("  bv.  stap achter -5   stap arm -5   stap 10 -20")
                            continue
                elif len(opdracht) != 1:
                    print("  bv.  stap   of   stap achter -5   of   stap arm -5")
                    continue
                print(f"  stap = {stap}  -> naar voor ...")
                arm.pose_override = {"poten": poten, "arm_omlaag": omlaag, "stap": stap}
                arm.poten_nu = dict(poten)
                arm.naar_voor(True)
                time.sleep(0 if b.sim else 1.0)
                arm.naar_voor(False)
                print("  ... en terug")
            elif w == "lees":
                print("  echte poten:", arm.lees_poten() or "(niets ontvangen)")
                print("  echte arm/klauw:", arm.lees_arm() or "(niets ontvangen)")
            elif w == "recht":
                if gebogen:
                    recht()
                    gebogen = False
            elif w == "buig":
                if not gebogen:
                    buig()
                    gebogen = True
            elif w == "open":
                arm.beweeg({P.KLAUW: P.KLAUW_OPEN})
            elif w == "dicht":
                arm.beweeg({P.KLAUW: P.KLAUW_DICHT})
            elif w == "arm" and len(opdracht) == 2:
                nieuw = nieuwe_waarde(omlaag, opdracht[1])
                if nieuw is None:
                    print("  bv.  arm -60   of   arm -5")
                    continue
                omlaag = max(-90, min(90, nieuw))
                arm.beweeg({P.ARM: omlaag}, P.ARM_ZAK_SNELHEID)
                print(f"  arm_omlaag = {omlaag}")
            elif w == "test":
                if gebogen:
                    recht()
                    gebogen = False
                time.sleep(0 if b.sim else 0.5)
                arm.pose_override = {"poten": poten, "arm_omlaag": omlaag, "stap": stap}
                vast = arm.grijp_en_drop(wacht_om_te_leggen=0 if b.sim else 5)
                print(f"  klauw-check: {vast}  (True = blokje vast en in het bakje)")
            elif w == "opslaan":
                with open(P.GRIJP_POSE_BESTAND, "w") as f:
                    json.dump({"poten": {str(j): a for j, a in sorted(poten.items())},
                               "arm_omlaag": omlaag,
                               "stap": {"poten": {str(j): a for j, a in sorted(stap["poten"].items())},
                                        "arm": stap["arm"]}}, f, indent=2)
                print(f"  Bewaard in grijp_pose.json. Elke greep gebruikt dit nu.")
            else:
                if not gebogen:
                    print("  Eerst 'buig'.")
                    continue
                oud = dict(poten)
                joints = verwerk(poten, opdracht)
                if joints is None:
                    print("  Dat ken ik niet." + HULP)
                    continue
                arm.beweeg_poten(oud, poten, 0.6)
                print(" ", {j: poten[j] for j in joints})
        if gebogen:
            recht()
    except KeyboardInterrupt:
        pass
    finally:
        b.sluit()


if __name__ == "__main__":
    main()
