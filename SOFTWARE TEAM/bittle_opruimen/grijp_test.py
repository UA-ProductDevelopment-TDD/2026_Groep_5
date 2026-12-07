"""
grijp_test.py  -  STILSTAAN en grijpen zodra het blokje centraal en dichtbij genoeg ligt
=====================================================================================
Geen wandelen. De Bittle staat recht, de arm staat op ARM_RUST (camerahoek) en hij kijkt.
Schuif het blokje met de hand naar hem toe. Ligt het 5 beelden na elkaar op de grijpplek
(centraal + dichtbij genoeg), dan grijpt hij en dropt hij het in het bakje.

In beeld zie je per blokje: kleur, deel (% van het beeld), y en wat hij zou doen
(LINKS / RECHTS / NADEREN / GRIJPEN).
  * Grijpt hij TE VROEG (blokje nog te ver)?  -> GRIJP_Y hoger zetten (of DICHTBIJ hoger)
  * Grijpt hij TE LAAT of nooit?              -> GRIJP_Y lager zetten  (of DICHTBIJ lager)
Zolang GRIJP_Y = None in parameters.py, beslist hij op grootte: DICHTBIJ (6% van het beeld).

Toetsen in het beeld (eerst in het venster klikken):  q = stoppen,  s = foto
"""

KLEUR = None        # None = elke kleur, of bv. "rood" om alleen rood te grijpen

import time

import parameters as P
from kleur_blokjes import zoek_alle, zoek_blokje, beoordeel, teken


def test():
    from bittle_verbinding import Bittle
    from camera_xiao import Camera
    from arm import Arm
    b = Bittle()
    b.stuur(P.CMD_RECHT)
    time.sleep(0 if b.sim else 2)
    arm = Arm(b)
    arm.rust()
    cam = Camera()
    print(f"Klaar. Arm op {P.ARM_RUST} graden, GRIJP_Y = {P.GRIJP_Y}, DICHTBIJ = {P.DICHTBIJ}.")
    print("Schuif een blokje naar hem toe.  q = stoppen")
    op_plek, keer = 0, 0
    try:
        while True:
            if not arm.camera_mag_kijken():
                time.sleep(0.02)
                continue
            beeld = cam.lees(na=cam.tijd)
            if beeld is None:
                continue
            if KLEUR:
                blokken = {KLEUR: zoek_blokje(beeld, KLEUR)}
            else:
                blokken = zoek_alle(beeld)
            gezien = {k: v for k, v in blokken.items() if v}
            # het blokje dat het dichtst bij ligt (laagst in beeld)
            doel = max(gezien.items(), key=lambda kv: kv[1]["y"]) if gezien else None
            teken(beeld, blokken)
            if doel:
                kleur, blok = doel
                oordeel = beoordeel(blok)
                tekst = f"{kleur}: {oordeel}  deel={blok['deel']*100:.1f}%  y={blok['y']:.2f}  x={blok['x_afw']:+.2f}"
            else:
                oordeel, tekst = "ZOEKEN", "geen blokje"
            op_plek = op_plek + 1 if oordeel == "GRIJPEN" else 0
            if cam.toon(beeld, tekst + "   q=stop") == ord("s"):
                print("Opgeslagen:", cam.foto(beeld, "grijp"))
            if op_plek >= P.GRIJP_BEELDEN:
                op_plek = 0
                keer += 1
                print(f"\nGreep {keer}: {tekst}")
                vast = arm.grijp_en_drop()
                print("  klauw-check:", {True: "iets vast", False: "niets vast", None: "onbekend"}[vast])
                input("  Ligt het in het bakje? Haal het eruit en druk Enter voor de volgende greep ...")
    except KeyboardInterrupt:
        pass
    finally:
        cam.sluit()
        b.sluit()


if __name__ == "__main__":
    test()
