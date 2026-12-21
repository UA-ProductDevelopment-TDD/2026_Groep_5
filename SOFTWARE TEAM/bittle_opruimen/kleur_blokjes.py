"""
kleur_blokjes.py  -  blokjes vinden op kleur (blauw, rood, groen, geel)
======================================================================
Zelfde methode als zoek_en_grijp_rood en lego_kleur: HSV-grenzen -> masker -> grootste vlek.

Wat erin zit:
  * zoek_blokje(beeld, kleur)  -> grootste vlek van die kleur: positie, grootte (of None)
                                  (negeer=... laat vlekken weg, bv. blokjes in een dropzone)
  * beoordeel(blok, ...)       -> LINKS / RECHTS / NADEREN / GRIJPEN / ZOEKEN
  * afstellen met schuifjes en de grijppositie aflezen

TEST (F5) - kies hieronder de MODUS:
  "live"       alle 4 kleuren live in beeld. Leg een blokje onder de klauw en lees "y" af
               -> dat getal wordt GRIJP_Y in parameters.py
  "afstellen"  schuifjes voor 1 kleur (AFSTEL_KLEUR). Druk p om de grenzen te printen
               en kopieer ze naar KLEUREN in parameters.py
  "fotos"      alle foto's in een map nakijken (FOTO_MAP_TEST): per foto welke kleur hij ziet
Klaar als: 9 op 10 juist op 10-50 cm, en geen vals blokje op de lege mat of de tape.
"""

MODUS = "live"
AFSTEL_KLEUR = "blauw"
RECHT_STAAN = True          # Bittle eerst rechtop + arm in zoekstand (ARM_RUST): zo kijkt de camera zoals bij het zoeken
FOTO_MAP_TEST = None        # None = de map "fotos" naast de scripts

import glob
import os

import parameters as P

try:
    import cv2
    import numpy as np
except ImportError:
    raise SystemExit("OpenCV ontbreekt. Typ in cmd:  py -m pip install opencv-python numpy")

TEKENKLEUR = {"rood": (0, 0, 255), "geel": (0, 220, 255), "groen": (0, 200, 0), "blauw": (255, 80, 0)}


def maak_masker(hsv, kleur, grenzen=None):
    masker = None
    for laag, hoog in (grenzen or P.KLEUREN[kleur]):
        m = cv2.inRange(hsv, np.array(laag), np.array(hoog))
        masker = m if masker is None else cv2.bitwise_or(masker, m)
    kern = np.ones((3, 3), np.uint8)
    masker = cv2.morphologyEx(masker, cv2.MORPH_OPEN, kern)
    return cv2.morphologyEx(masker, cv2.MORPH_CLOSE, kern)


def zoek_blokje(beeld, kleur, hsv=None, grenzen=None, bij=None, negeer=None):
    """Grootste vlek van deze kleur, of None. bij = (x_afw, y) van het blokje dat je volgt:
    dan kiest hij de vlek die daar het dichtst bij ligt (zo springt hij niet tussen 2 blokjes).
    negeer = functie(vlek) -> True als die vlek niet mag (bv. een stapel in een dropzone).
    Die vlekken vallen EERST weg, pas daarna kiest hij de grootste/dichtste. Zo verbergt een
    grote stapel nooit een echt blokje in hetzelfde beeld.
    Geeft: kader (x,y,b,h), midden (px), deel (oppervlak/beeld), x_afw (-0.5 links .. +0.5 rechts),
           y (0 = boven .. 1 = onder, midden van het blokje)."""
    if hsv is None:
        hsv = cv2.cvtColor(cv2.GaussianBlur(beeld, (5, 5), 0), cv2.COLOR_BGR2HSV)
    masker = maak_masker(hsv, kleur, grenzen)
    contouren, _ = cv2.findContours(masker, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    h, b = beeld.shape[:2]
    kandidaten, min_opp = [], P.MIN_DEEL * h * b
    for c in contouren:
        opp = cv2.contourArea(c)
        if opp >= min_opp:
            x, y, bb, hh = cv2.boundingRect(c)
            kandidaten.append({"kleur": kleur, "kader": (x, y, bb, hh), "midden": (x + bb // 2, y + hh // 2),
                               "oppervlak": opp, "deel": opp / (h * b),
                               "x_afw": (x + bb / 2 - b / 2) / b, "y": (y + hh / 2) / h})
    if negeer is not None:
        kandidaten = [k for k in kandidaten if not negeer(k)]
    if not kandidaten:
        return None
    if bij is not None:
        return min(kandidaten, key=lambda k: (k["x_afw"] - bij[0]) ** 2 + (k["y"] - bij[1]) ** 2)
    return max(kandidaten, key=lambda k: k["oppervlak"])


def zoek_alle(beeld):
    hsv = cv2.cvtColor(cv2.GaussianBlur(beeld, (5, 5), 0), cv2.COLOR_BGR2HSV)
    return {k: zoek_blokje(beeld, k, hsv) for k in P.KLEUREN}


def beoordeel(blok):
    """Wat moet de robot doen met dit blokje?"""
    if blok is None:
        return "ZOEKEN"
    if blok["x_afw"] < -P.MIDDEN_MARGE:
        return "LINKS"
    if blok["x_afw"] > P.MIDDEN_MARGE:
        return "RECHTS"
    if P.GRIJP_Y is not None:                          # gemeten grijppositie
        return "NADEREN" if blok["y"] < P.GRIJP_Y - P.GRIJP_Y_MARGE else "GRIJPEN"
    return "NADEREN" if blok["deel"] < P.DICHTBIJ else "GRIJPEN"


def op_grijpplek(blok):
    return blok is not None and beoordeel(blok) == "GRIJPEN"


def teken(beeld, blokken):
    h, b = beeld.shape[:2]
    x1, x2 = int(b * (0.5 - P.MIDDEN_MARGE)), int(b * (0.5 + P.MIDDEN_MARGE))
    cv2.line(beeld, (x1, 0), (x1, h), (200, 200, 200), 1)
    cv2.line(beeld, (x2, 0), (x2, h), (200, 200, 200), 1)
    if P.GRIJP_Y is not None:
        y = int(P.GRIJP_Y * h)
        cv2.line(beeld, (x1, y), (x2, y), (0, 255, 255), 1)
    for kleur, blok in blokken.items():
        if blok:
            x, y, bb, hh = blok["kader"]
            cv2.rectangle(beeld, (x, y), (x + bb, y + hh), TEKENKLEUR.get(kleur, (255, 255, 255)), 2)
            cv2.putText(beeld, f"{kleur} {blok['deel']*100:.1f}% y={blok['y']:.2f}", (x, max(14, y - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, TEKENKLEUR.get(kleur, (255, 255, 255)), 1)


# ---------------------------------------------------------------------- TESTS
def _bittle_klaar():
    """Bittle rechtop en arm in ARM_RUST, zodat de camera kijkt zoals tijdens het zoeken."""
    if not RECHT_STAAN:
        return None
    import time
    from bittle_verbinding import Bittle
    from arm import Arm
    print("Verbinden met de Bittle ...")
    b = Bittle()
    b.stuur(P.CMD_RECHT)
    time.sleep(0 if b.sim else 2)
    Arm(b).rust()
    print(f"Bittle staat recht, arm op ARM_RUST = {P.ARM_RUST} graden.")
    return b


def test_live():
    from camera_xiao import Camera
    bittle = _bittle_klaar()
    cam = Camera()
    try:
        while True:
            beeld = cam.lees(na=cam.tijd)
            if beeld is None:
                continue
            blokken = zoek_alle(beeld)
            teken(beeld, blokken)
            gezien = [f"{k}:{beoordeel(v)}" for k, v in blokken.items() if v]
            toets = cam.toon(beeld, "  ".join(gezien) or "geen blokje   (s = foto, q = stop)")
            if toets == ord("s"):
                print("Opgeslagen:", cam.foto(beeld, "kleur"))
    except KeyboardInterrupt:
        pass
    finally:
        cam.sluit()
        if bittle:
            bittle.sluit()


def test_afstellen(kleur=AFSTEL_KLEUR):
    from camera_xiao import Camera
    bittle = _bittle_klaar()
    cam = Camera()
    grenzen = [list(map(list, g)) for g in P.KLEUREN[kleur]]
    cv2.namedWindow("afstellen")
    for i, (laag, hoog) in enumerate(grenzen):
        for j, naam in enumerate("HSV"):
            maxi = 179 if naam == "H" else 255
            cv2.createTrackbar(f"{naam}min{i}", "afstellen", laag[j], maxi, lambda v: None)
            cv2.createTrackbar(f"{naam}max{i}", "afstellen", hoog[j], maxi, lambda v: None)
    print(f"Afstellen van {kleur}: schuif tot alleen het blokje wit is.  p = printen,  q = stoppen")
    try:
        while True:
            beeld = cam.lees(na=cam.tijd)
            if beeld is None:
                continue
            nu = [((cv2.getTrackbarPos(f"Hmin{i}", "afstellen"), cv2.getTrackbarPos(f"Smin{i}", "afstellen"),
                    cv2.getTrackbarPos(f"Vmin{i}", "afstellen")),
                   (cv2.getTrackbarPos(f"Hmax{i}", "afstellen"), cv2.getTrackbarPos(f"Smax{i}", "afstellen"),
                    cv2.getTrackbarPos(f"Vmax{i}", "afstellen"))) for i in range(len(grenzen))]
            hsv = cv2.cvtColor(cv2.GaussianBlur(beeld, (5, 5), 0), cv2.COLOR_BGR2HSV)
            cv2.imshow("masker", maak_masker(hsv, kleur, nu))
            teken(beeld, {kleur: zoek_blokje(beeld, kleur, hsv, nu)})
            if cam.toon(beeld, f"{kleur}: p = grenzen printen, q = stop") == ord("p"):
                print(f'    "{kleur}": {nu},')
    except KeyboardInterrupt:
        pass
    finally:
        cam.sluit()
        if bittle:
            bittle.sluit()


def test_fotos(map_=FOTO_MAP_TEST):
    map_ = map_ or P.FOTO_MAP
    fotos = sorted(glob.glob(os.path.join(map_, "**", "*.jpg"), recursive=True))
    if not fotos:
        print(f"Geen foto's in {map_}. Maak er met camera_xiao.py (toets s).")
        return
    for f in fotos:
        beeld = cv2.imread(f)
        if beeld is None:
            continue
        gezien = {k: v for k, v in zoek_alle(beeld).items() if v}
        uitleg = ", ".join(f"{k} {v['deel']*100:.1f}%" for k, v in gezien.items()) or "niets"
        print(f"{os.path.relpath(f, map_):40s} {uitleg}")


if __name__ == "__main__":
    {"live": test_live, "afstellen": test_afstellen, "fotos": test_fotos}[MODUS]()
