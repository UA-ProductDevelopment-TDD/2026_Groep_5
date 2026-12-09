"""
kleur_afstellen.py  -  de HSV-kleurgrenzen van de blokjes afstellen met schuifjes
================================================================================
Wat het doet: neemt telkens een foto en toont die boven OUTPUT met een kader rond elk gevonden blokje en de
kleurnaam (groen, rood, blauw, geel). Voor elke foto haalt het script de nieuwste waarden van de schuifjes op,
dus je ziet het effect van een schuifje bij de eerstvolgende foto. Fotos worden niet bewaard in fotos/.
Draait tot je op Stop drukt.

Hoe testen:
  1. Tabblad Camera > Connect. Leg blokjes van alle kleuren voor de camera.
  2. Tabblad Python scripts > dit script > Run. Het beeld verschijnt boven OUTPUT.
  3. Tabblad Camera > Kleurgrenzen: kies een kleur en versleep h, s en v min/max tot alleen het blokje een
     kader krijgt (en geen vlekken op de mat of de achtergrond). Rood heeft twee stukken: tint 0 en tint 179.
  4. Tevreden? Druk op Opslaan: de waarden komen als KLEURGRENZEN in parameters.py.

Klaar als: elk blokje op de mat krijgt precies 1 kader met de juiste kleurnaam, en er staan geen kaders op
dingen die geen blokje zijn. Doe dit met de XIAO op de plek van de arm, met het licht van de echte mat.
"""

NODIG = ["camera"]

import time

import cv2
import numpy

import parameters as P
import robot


def maak_masker(hsv, stukken):
    """Wit waar de kleur in een van de stukken (min, max) past."""
    masker = numpy.zeros(hsv.shape[:2], numpy.uint8)
    for laag, hoog in stukken:
        masker |= cv2.inRange(hsv, numpy.array(laag, numpy.uint8), numpy.array(hoog, numpy.uint8))
    kern = numpy.ones((P.KLEUR_RUIS_KERNEL, P.KLEUR_RUIS_KERNEL), numpy.uint8)
    return cv2.morphologyEx(masker, cv2.MORPH_OPEN, kern)


def vind_blokjes(beeld, grenzen):
    """[(kleur, x, y, breedte, hoogte)] van elke vlek die groter is dan P.MIN_DEEL van het beeld."""
    hsv = cv2.cvtColor(beeld, cv2.COLOR_BGR2HSV)
    minimum = P.MIN_DEEL * beeld.shape[0] * beeld.shape[1]
    gevonden = []
    for kleur, stukken in grenzen.items():
        omtrekken, _ = cv2.findContours(maak_masker(hsv, stukken), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for omtrek in omtrekken:
            if cv2.contourArea(omtrek) >= minimum:
                gevonden.append((kleur, *cv2.boundingRect(omtrek)))
    return gevonden


def teken(beeld, blokjes):
    """Een kader en de kleurnaam bij elk blokje."""
    for kleur, x, y, b, h in blokjes:
        bgr = P.KADER_KLEUREN.get(kleur, (255, 255, 255))
        cv2.rectangle(beeld, (x, y), (x + b, y + h), bgr, P.KADER_DIKTE)
        cv2.putText(beeld, kleur, (x, max(12, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, bgr, 1, cv2.LINE_AA)
    return beeld


def main():
    robot.controleer(robot=False, camera=True)
    print("Kleuren afstellen: pas de schuifjes aan in het tabblad Camera. Stop met de knop Stop.")
    vorige = None
    while True:
        grenzen = robot.kleurgrenzen() or P.KLEURGRENZEN
        beeld = robot.foto(bewaar=False)
        blokjes = vind_blokjes(beeld, grenzen)
        robot.toon_live(teken(beeld, blokjes))
        telling = {kleur: sum(1 for b in blokjes if b[0] == kleur) for kleur in grenzen}
        if telling != vorige:
            print("  gevonden:", ", ".join(f"{kleur} {n}" for kleur, n in telling.items()))
            vorige = telling
        time.sleep(P.KLEUR_AFSTEL_PAUZE)


if __name__ == "__main__":
    main()
