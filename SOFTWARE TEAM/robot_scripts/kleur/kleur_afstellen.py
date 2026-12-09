"""
kleur_afstellen.py  -  de HSV-kleurgrenzen van de blokjes afstellen met schuifjes
================================================================================
Wat het doet: zet de robot eerst in zoekhouding (rechtstaan, arm op ZOEK_ARMHOEK) en neemt dan telkens een foto
en toont die boven OUTPUT, met een kader rond elk gevonden blokje en de kleurnaam (groen, rood, blauw, geel).
Voor elke foto haalt het script de nieuwste waarden van de schuifjes op, dus je ziet het effect van een schuifje
bij de eerstvolgende foto. Fotos worden niet bewaard in fotos/.

Er wordt enkel gezocht onder de gele lijn (de kijkzone). De paarse lijn deelt die zone in twee:
  VER   (boven)  stippelkader + "?"  onzeker, een hint: losser (S min en V min VER_SOEPELER lager), kleiner
                 minimum (MIN_OPPERVLAK_VER) en een eigen ruisfilter (RUIS_VER_ERODE).
  DICHT (onder)  vol kader           zeker: de normale kleurgrenzen, MIN_OPPERVLAK_DICHT en RUIS_ERODE/RUIS_DILATEER.
Een vlek hoort bij de zone waar zijn midden ligt.
Rechts naast het beeld staan de maskers van alle kleuren (MASKER_TOON): wit = pixel binnen de kleurgrenzen, nog
VOOR het ruisfilter. Zie je een ver blokje wit in het masker maar krijgt het geen kader? Dan is het te klein of
wordt het door het ruisfilter weggepoetst. Zie je het niet wit? Dan past de kleur niet: grenzen of VER_SOEPELER.
Linksboven op het beeld en in OUTPUT staat hoeveel beelden per seconde het haalt (inclusief KLEUR_AFSTEL_PAUZE).

Hoe testen:
  1. Tabblad Robot > Connect Bittle en tabblad Camera > Connect. Leg blokjes van alle kleuren voor de camera,
     ook een paar verder weg (40-50 cm).
  2. Tabblad Python scripts > dit script > Run. Het beeld verschijnt boven OUTPUT.
  3. Tabblad Camera > Kleurgrenzen: kies een kleur en versleep h, s en v min/max tot alleen het blokje een
     kader krijgt (en geen vlekken op de mat of de achtergrond). Rood heeft twee stukken: tint 0 en tint 179.
  4. Tabblad Camera > Zoekhouding en zones: stel kijkzone, scheiding, VER_SOEPELER, kleinste vlek en ruisfilter in.
     Tabblad Camera > Camera settings: resolutie en JPEG-kwaliteit (hogere resolutie = verre blokjes scherper,
     maar minder beelden per seconde).
  5. Tevreden? Druk op Opslaan (bij Kleurgrenzen, Zoekhouding en zones en Camera settings): alles komt in parameters.py.

Klaar als: elk blokje tot 40-50 cm krijgt precies 1 kader met de juiste kleurnaam (de verre met stippelkader), en er
staan geen kaders op dingen die geen blokje zijn. Doe dit met de XIAO op de plek van de arm, met het licht van de mat.
"""

NODIG = ["robot", "camera"]

import math
import time

import cv2
import numpy

import parameters as P
import robot


def ruw_masker(hsv, stukken):
    """Wit waar de kleur in een van de stukken (min, max) past."""
    masker = numpy.zeros(hsv.shape[:2], numpy.uint8)
    for laag, hoog in stukken:
        masker |= cv2.inRange(hsv, numpy.array(laag, numpy.uint8), numpy.array(hoog, numpy.uint8))
    return masker


def ruisfilter(masker, erode, dilateer):
    """Kleine vlekjes wegpoetsen: 'erode' keer eroderen, dan 'dilateer' keer dilateren (0 = die stap overslaan)."""
    kern = numpy.ones((P.KLEUR_RUIS_KERNEL, P.KLEUR_RUIS_KERNEL), numpy.uint8)
    if erode:
        masker = cv2.erode(masker, kern, iterations=erode)
    if dilateer:
        masker = cv2.dilate(masker, kern, iterations=dilateer)
    return masker


def soepeler(stukken, min_lager):
    """Dezelfde stukken met S min en V min 'min_lager' lager (verre blokjes zijn bleker of donkerder)."""
    return [((laag[0], max(0, laag[1] - min_lager), max(0, laag[2] - min_lager)), hoog) for laag, hoog in stukken]


def zone_lijnen(hoogte, inst):
    """(y van de kijkzone, y van de scheiding ver/dicht) in pixels. inst = robot.zoekinstellingen()."""
    boven = int(round(hoogte * (1 - inst["zone"])))
    return boven, boven + int(round((hoogte - boven) * inst["scheiding"]))


def zoek_blokje(beeld, grenzen, inst, maskers=None):
    """[(kleur, x, y, breedte, hoogte, zone)] van elke vlek groot genoeg voor zijn zone, binnen de kijkzone.
    zone is "ver" (onzeker, een hint) of "dicht" (zeker). Coordinaten gelden voor het hele beeld.
    Geef een lege dict als 'maskers' mee: die wordt gevuld met {kleur: masker van het hele beeld} (zonder ruisfilter)."""
    hoogte, breedte = beeld.shape[:2]
    boven, scheiding = zone_lijnen(hoogte, inst)
    hsv = cv2.cvtColor(beeld[boven:], cv2.COLOR_BGR2HSV)
    gevonden = []
    for kleur, stukken in grenzen.items():
        ruw = {}
        for zone, zone_stukken, erode, dilateer, minimum in (
                ("ver", soepeler(stukken, inst["soepeler"]), inst["ver_erode"], inst["ver_erode"], inst["min_ver"]),
                ("dicht", stukken, inst["erode"], inst["dilateer"], inst["min_dicht"])):
            ruw[zone] = ruw_masker(hsv, zone_stukken)
            omtrekken, _ = cv2.findContours(ruisfilter(ruw[zone], erode, dilateer), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for omtrek in omtrekken:
                if cv2.contourArea(omtrek) < minimum * hoogte * breedte:
                    continue
                x, y, b, h = cv2.boundingRect(omtrek)
                y += boven
                if (y + h / 2 < scheiding) == (zone == "ver"):
                    gevonden.append((kleur, x, y, b, h, zone))
        if maskers is not None:
            samen = numpy.zeros((hoogte, breedte), numpy.uint8)
            samen[boven:] = ruw["dicht"]
            samen[boven:scheiding] = ruw["ver"][:scheiding - boven]
            maskers[kleur] = samen
    return gevonden


def _stippellijn(beeld, begin, einde, bgr):
    """Een stippellijn (alleen horizontaal of verticaal) van begin naar einde."""
    lengte = max(abs(einde[0] - begin[0]), abs(einde[1] - begin[1]))
    for start in range(0, lengte, P.STIPPEL_STUK + P.STIPPEL_GAT):
        stop = min(start + P.STIPPEL_STUK, lengte)
        punten = [(int(begin[0] + (einde[0] - begin[0]) * t / max(lengte, 1)), int(begin[1] + (einde[1] - begin[1]) * t / max(lengte, 1)))
                  for t in (start, stop)]
        cv2.line(beeld, punten[0], punten[1], bgr, P.KADER_DIKTE)


def teken(beeld, blokjes):
    """Een kader en de kleurnaam bij elk blokje: vol kader = dicht (zeker), stippelkader met "?" = ver (onzeker)."""
    for kleur, x, y, b, h, zone in blokjes:
        bgr = P.KADER_KLEUREN.get(kleur, (255, 255, 255))
        if zone == "dicht":
            cv2.rectangle(beeld, (x, y), (x + b, y + h), bgr, P.KADER_DIKTE)
        else:
            for begin, einde in (((x, y), (x + b, y)), ((x + b, y), (x + b, y + h)), ((x + b, y + h), (x, y + h)), ((x, y + h), (x, y))):
                _stippellijn(beeld, begin, einde, bgr)
        cv2.putText(beeld, kleur + ("?" if zone == "ver" else ""), (x, max(12, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, bgr, 1, cv2.LINE_AA)
    return beeld


def teken_lijnen(beeld, boven, scheiding):
    """De kijkzone (geel) en de scheiding ver/dicht (paars) over het beeld."""
    breedte = beeld.shape[1]
    cv2.line(beeld, (0, boven), (breedte, boven), P.KIJKZONE_LIJN_KLEUR, P.KADER_DIKTE)
    cv2.line(beeld, (0, scheiding), (breedte, scheiding), P.SCHEIDING_LIJN_KLEUR, P.KADER_DIKTE)
    return beeld


def maskerbeeld(maskers, boven, scheiding, hoogte, breedte):
    """Alle maskers als raster (2 kolommen) in een beeld van hoogte x breedte, elk met de kleurnaam en de twee lijnen."""
    kolommen = 2
    rijen = max(1, math.ceil(len(maskers) / kolommen))
    cel_h, cel_b = hoogte // rijen, breedte // kolommen
    canvas = numpy.zeros((hoogte, breedte, 3), numpy.uint8)
    for nummer, (kleur, masker) in enumerate(maskers.items()):
        cel = teken_lijnen(cv2.cvtColor(masker, cv2.COLOR_GRAY2BGR), boven, scheiding)
        cel = cv2.resize(cel, (cel_b, cel_h), interpolation=cv2.INTER_NEAREST)
        cv2.putText(cel, kleur, (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, P.KADER_KLEUREN.get(kleur, (255, 255, 255)), 1, cv2.LINE_AA)
        rij, kolom = divmod(nummer, kolommen)
        canvas[rij * cel_h:(rij + 1) * cel_h, kolom * cel_b:(kolom + 1) * cel_b] = cel
    return canvas


def main():
    robot.controleer(robot=True, camera=True)
    print("Zoekhouding: rechtstaan en de arm naar ZOEK_ARMHOEK.")
    robot.zoekhouding()
    print("Kleuren afstellen: pas de schuifjes aan in het tabblad Camera. Stop met de knop Stop.")
    vorige = None
    beelden, sinds, snelheid = 0, time.time(), None
    while True:
        grenzen = robot.kleurgrenzen() or P.KLEURGRENZEN
        inst = robot.zoekinstellingen()
        beeld = robot.foto(bewaar=False)
        hoogte, breedte = beeld.shape[:2]
        maskers = {} if inst["masker"] else None
        blokjes = zoek_blokje(beeld, grenzen, inst, maskers)
        boven, scheiding = zone_lijnen(hoogte, inst)
        toon = teken_lijnen(teken(beeld.copy(), blokjes), boven, scheiding)
        if snelheid is not None:
            cv2.putText(toon, f"{snelheid:.1f}/s", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
        if maskers is not None:
            toon = numpy.hstack([toon, maskerbeeld(maskers, boven, scheiding, hoogte, breedte)])
        robot.toon_live(toon)
        telling = {kleur: (sum(1 for b in blokjes if b[0] == kleur and b[5] == "dicht"),
                           sum(1 for b in blokjes if b[0] == kleur and b[5] == "ver")) for kleur in grenzen}
        if telling != vorige:
            print("  gevonden:", ", ".join(f"{kleur} {dicht}" + (f" (+{ver} ver?)" if ver else "") for kleur, (dicht, ver) in telling.items()))
            vorige = telling
        beelden += 1
        nu = time.time()
        if nu - sinds >= P.FPS_TOON_ELKE:
            snelheid = beelden / (nu - sinds)
            print(f"  {snelheid:.1f} beelden per seconde ({breedte}x{hoogte})")
            beelden, sinds = 0, nu
        time.sleep(P.KLEUR_AFSTEL_PAUZE)


if __name__ == "__main__":
    main()
