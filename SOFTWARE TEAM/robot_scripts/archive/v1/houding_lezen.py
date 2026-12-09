"""
houding_lezen.py  -  de ECHTE houding van de Bittle uitlezen en bewaren als grijphouding
======================================================================================
Zet de Bittle in de houding die je wil (zoals op de foto: door de voorpoten, klauw op de grond),
druk F5. Het script NIET eerst laten rechtstaan: het leest gewoon de hoeken zoals ze nu zijn.

Het leest met 'f' (echte servo-hoeken, ook als je ze met de hand gezet hebt) en anders met 'j'
(laatste bevolen hoeken). Daarna kan je ze bewaren in grijp_pose.json:
  poten (joints 8-15)  -> de kameel-houding
  arm   (joint 1)      -> arm_omlaag (de arm op de grond)
"""

import json
import time

import parameters as P
from bittle_verbinding import Bittle


def tabel(regels):
    """Zoek een kopregel '0 1 2 ...' met daaronder de hoeken. Geeft {joint: hoek} of {}."""
    rijen = []
    for r in regels:
        try:
            rijen.append([int(float(x)) for x in r.replace(",", " ").replace("\t", " ").split()])
        except ValueError:
            continue
    beste = {}
    for i in range(len(rijen) - 1):
        kop, w = rijen[i], rijen[i + 1]
        if len(kop) >= 3 and kop[:3] == [0, 1, 2] and len(kop) == len(w):
            beste = dict(zip(kop, w))                 # de laatste is de nieuwste
    if not beste and rijen and len(rijen[-1]) >= 16:
        beste = dict(enumerate(rijen[-1]))
    return beste


def main():
    b = Bittle()
    try:
        time.sleep(1)
        hoeken, bron, ruw = {}, "", []
        for cmd, sec, uitleg in (("j", 1.5, "laatste bevolen hoeken"), ("f", 2.0, "echte servo-hoeken")):
            print(f"Hoeken lezen met '{cmd}' ...")
            regels = b.vraag(cmd, sec)
            ruw.append((cmd, regels))
            if cmd == "f":
                b.stuur("j")                          # stopt een eventuele 'f'-stroom
            gelezen = tabel(regels)
            if all(j in gelezen for j in list(range(8, 16)) + [P.ARM]):
                hoeken, bron = gelezen, f"{cmd} ({uitleg})"
                if cmd == "j" and not input("  Gelezen met 'j'. Heb je de poten met de HAND gezet? "
                                            "(j = ook 'f' proberen / n = goed zo) ").strip().lower().startswith("j"):
                    break
        if not hoeken:
            print("\nGeen hoeken herkend. Dit stuurde de Bittle terug (stuur dit door):")
            for cmd, regels in ruw:
                print(f"  --- na '{cmd}': {len(regels)} regels")
                for r in regels[:25]:
                    print("   ", r)
            return
        print(f"\nGelezen via {bron}:")
        for j in sorted(hoeken):
            print(f"  joint {j:2d}: {hoeken[j]}")
        poten = {j: hoeken[j] for j in range(8, 16) if j in hoeken}
        if len(poten) < 8 or P.ARM not in hoeken:
            print("Niet alle poten/arm gelezen, ik bewaar niets.")
            return
        if input("\nDeze houding bewaren als grijphouding? (j/n) ").strip().lower().startswith("j"):
            with open(P.GRIJP_POSE_BESTAND, "w") as f:
                json.dump({"poten": {str(j): a for j, a in sorted(poten.items())},
                           "arm_omlaag": hoeken[P.ARM]}, f, indent=2)
            print(f"Bewaard in grijp_pose.json: poten {poten}, arm_omlaag {hoeken[P.ARM]}")
    finally:
        b.sluit()


if __name__ == "__main__":
    main()
