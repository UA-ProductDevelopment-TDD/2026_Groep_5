"""
rand_herkennen.py  -  de zwarte tape-rand herkennen op licht en donker
=====================================================================
Wat erin zit (analyseer(beeld)):
  * soort   "geen" / "enkel" (gewone rand = muur) / "dubbel" (bovenrand)
  * dichtbij  True als de lijn in het onderste stuk van het beeld zit -> reageren
  * y       hoe laag de lijn in beeld staat (0 = boven, 1 = onder = vlak voor de robot)
  * scheef  hoek van de lijn in graden (0 = recht voor hem; + = rechts dichterbij)
  * hoek    True als er ook een lijn opzij omhoog loopt (hij staat in een hoek)

Hoe: het onderste deel van het beeld in zwart-wit, en in 24 verticale kolommen van onder naar
boven tellen hoeveel donkere stroken er zijn. Een rand moet over het grootste deel van de
breedte lopen; zo telt een donker (blauw) blokje niet als rand.

TEST (F5) - kies MODUS:
  "live"   live beeld met wat hij ziet. Zet de Bittle zo dat hij net moet reageren en lees "y"
           af -> dat wordt RAND_REAGEER in parameters.py. Meet ook de afstand tot de tape -> RAND_AFSTAND
  "fotos"  alle foto's in de map fotos nakijken
  "zelf"   nagemaakte beelden (geen camera nodig): controleert of de code werkt
Klaar als: enkel/dubbel 19 op 20 juist en hij stopt telkens voor de tape.
"""

MODUS = "live"

import glob
import math
import os

import parameters as P

try:
    import cv2
    import numpy as np
except ImportError:
    raise SystemExit("OpenCV ontbreekt. Typ in cmd:  py -m pip install opencv-python numpy")

KOLOMMEN = 24
MIN_DEKKING = 0.40          # in minstens 40% van de kolommen moet een lijn zitten (schuine rand)


def _stroken(kolom, min_dikte):
    """Donkere stroken in 1 kolom (True = donker), van ONDER naar boven: lijst (onder, boven)."""
    stroken, i = [], len(kolom) - 1
    while i >= 0:
        if kolom[i]:
            onder = i
            while i >= 0 and kolom[i]:
                i -= 1
            if onder - i >= min_dikte:
                stroken.append((onder, i + 1))
        else:
            i -= 1
    return stroken


def analyseer(beeld):
    h, b = beeld.shape[:2]
    zacht = cv2.GaussianBlur(beeld, (5, 5), 0)
    grijs = cv2.cvtColor(zacht, cv2.COLOR_BGR2GRAY)
    verz = cv2.cvtColor(zacht, cv2.COLOR_BGR2HSV)[:, :, 1]
    y0 = int(h * (1 - P.RAND_ZONE))
    # tape = donker EN grijs/zwart (weinig kleur): zo telt een donkerblauw blokje niet mee
    donker = (grijs[y0:, :] < P.DONKER_DREMPEL) & (verz[y0:, :] < P.DONKER_MAX_VERZADIGING)
    zh = h - y0
    min_dikte = max(2, int(P.LIJN_MIN_DIKTE * h))
    max_gat = int(P.DUBBEL_MAX_GAT * h)

    xs, ys, dubbel, lang_links, lang_rechts = [], [], 0, 0, 0
    for k in range(KOLOMMEN):
        x = int((k + 0.5) * b / KOLOMMEN)
        stroken = _stroken(donker[:, x], min_dikte)
        if not stroken:
            continue
        onder, boven = stroken[0]
        xs.append(x)
        ys.append(y0 + onder)
        if len(stroken) >= 2 and boven - stroken[1][0] <= max_gat:
            dubbel += 1
        if onder - boven > 0.6 * zh:                   # strook loopt bijna het hele stuk omhoog
            if k < KOLOMMEN // 4:
                lang_links += 1
            elif k >= KOLOMMEN - KOLOMMEN // 4:
                lang_rechts += 1

    uit = {"soort": "geen", "dichtbij": False, "y": 0.0, "scheef": 0.0, "hoek": False,
           "dekking": len(xs) / KOLOMMEN, "punten": list(zip(xs, ys))}
    if len(xs) < MIN_DEKKING * KOLOMMEN:
        return uit
    # rechte lijn door de punten; punten die er ver naast liggen (bv. een blokje) weggooien
    xa, ya = np.array(xs, float), np.array(ys, float)
    goed = np.ones(len(xa), bool)
    for _ in range(2):
        a, c = np.polyfit(xa[goed], ya[goed], 1)
        goed = np.abs(ya - (a * xa + c)) < 0.06 * h
        if goed.sum() < MIN_DEKKING * KOLOMMEN:
            return uit
    a, c = np.polyfit(xa[goed], ya[goed], 1)
    uit["punten"] = list(zip(xa[goed].astype(int), ya[goed].astype(int)))
    uit["dekking"] = goed.sum() / KOLOMMEN
    uit["soort"] = "dubbel" if dubbel > goed.sum() / 2 else "enkel"
    uit["y"] = float(a * b / 2 + c) / h                 # hoogte van de lijn in het midden van het beeld
    uit["scheef"] = math.degrees(math.atan(a))
    uit["hoek"] = lang_links >= 2 or lang_rechts >= 2
    dichtste = max(c, a * b + c) / h                    # laagste punt van de lijn = dichtst bij de robot
    uit["dichtbij"] = dichtste >= P.RAND_REAGEER or (uit["hoek"] and uit["y"] >= P.RAND_REAGEER - 0.1)
    return uit


def teken(beeld, rand):
    h, b = beeld.shape[:2]
    y0 = int(h * (1 - P.RAND_ZONE))
    cv2.line(beeld, (0, y0), (b, y0), (120, 120, 120), 1)
    yr = int(P.RAND_REAGEER * h)
    cv2.line(beeld, (0, yr), (b, yr), (0, 0, 255), 1)
    for x, y in rand["punten"]:
        cv2.circle(beeld, (x, y), 3, (0, 255, 0) if rand["soort"] == "enkel" else (255, 0, 255), -1)


def tekst(rand):
    if rand["soort"] == "geen":
        return "geen rand"
    return (f"{rand['soort']} y={rand['y']:.2f} scheef={rand['scheef']:+.0f}"
            + (" HOEK" if rand["hoek"] else "") + ("  -> REAGEREN" if rand["dichtbij"] else ""))


# ---------------------------------------------------------------------- nagemaakte beelden
def maak_testbeeld(soort="enkel", y=0.75, scheef=0.0, hoek=False, blok=False, b=400, h=296):
    """Lichte mat met tape zoals de camera hem ongeveer ziet (voor 'zelf' en voor de simulatie)."""
    beeld = np.full((h, b, 3), 205, np.uint8)
    dikte = int(0.05 * h)
    def lijn(yc):
        dy = math.tan(math.radians(scheef)) * b / 2
        pts = np.array([[0, yc - dy - dikte / 2], [b, yc + dy - dikte / 2],
                        [b, yc + dy + dikte / 2], [0, yc - dy + dikte / 2]], np.int32)
        cv2.fillPoly(beeld, [pts], (35, 35, 35))
    if soort in ("enkel", "dubbel"):
        lijn(y * h)
        if soort == "dubbel":
            lijn(y * h - dikte - int(0.06 * h))
    if hoek:
        cv2.rectangle(beeld, (0, 0), (dikte * 2, h), (35, 35, 35), -1)
    if blok:
        cv2.rectangle(beeld, (b // 2 - 25, h - 120), (b // 2 + 25, h - 80), (140, 60, 40), -1)   # donkerblauw
    return beeld


def test_zelf():
    gevallen = [("geen", {}), ("enkel", {}), ("dubbel", {}), ("enkel", {"y": 0.5}),
                ("enkel", {"scheef": 12}), ("dubbel", {"scheef": -10}), ("enkel", {"hoek": True}),
                ("geen", {"blok": True})]
    fout = 0
    for soort, opties in gevallen:
        r = analyseer(maak_testbeeld(soort if soort != "geen" else "geen", **opties))
        ok = r["soort"] == soort and (not opties.get("hoek") or r["hoek"])
        fout += not ok
        print(f"{'OK  ' if ok else 'FOUT'} verwacht {soort:6s} {opties}  ->  {tekst(r)}")
    print("Alles juist." if fout == 0 else f"{fout} fout(en).")
    return fout


def test_live():
    from camera_xiao import Camera
    cam = Camera()
    try:
        while True:
            beeld = cam.lees(na=cam.tijd)
            if beeld is None:
                continue
            r = analyseer(beeld)
            teken(beeld, r)
            if cam.toon(beeld, tekst(r) + "   (s = foto)") == ord("s"):
                print("Opgeslagen:", cam.foto(beeld, "rand"))
    except KeyboardInterrupt:
        pass
    finally:
        cam.sluit()


def test_fotos():
    for f in sorted(glob.glob(os.path.join(P.FOTO_MAP, "**", "*.jpg"), recursive=True)):
        beeld = cv2.imread(f)
        if beeld is not None:
            print(f"{os.path.relpath(f, P.FOTO_MAP):40s} {tekst(analyseer(beeld))}")


if __name__ == "__main__":
    {"live": test_live, "fotos": test_fotos, "zelf": test_zelf}[MODUS]()
