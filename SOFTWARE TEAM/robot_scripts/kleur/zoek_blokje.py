"""
zoek_blokje.py  -  zoek een blokje van een bepaalde kleur in de zoekhouding (en test of dat goed gaat)
=======================================================================================================
Wat het doet: bevat de zoeklogica voor blokjes, op 1 plek (ook kleur_afstellen.py gebruikt ze):
  zoek_blokje(kleur) -> (gevonden, afstand, richting, grootte)
    neemt een foto en zoekt een blokje van die kleur onder de kijkzone, met de kleurgrenzen en de zoekinstellingen
    (zones VER/DICHT, soepeler, minimum, ruisfilter) van het paneel. De robot moet al in zoekhouding staan.
    afstand  "dicht" (zeker) of "ver" (onzeker, een hint). Dicht wint boven ver; ver wordt ook teruggegeven,
             want de robot navigeert naar een ver blokje tot het in de dichte zone komt.
    richting "links", "midden" of "rechts" (midden = binnen +-MIDDEN_MARGE van het midden van het beeld)
    grootte  oppervlak van het kader als fractie van het beeld (zelfde eenheid als MIN_OPPERVLAK_VER/DICHT)
    Niets gevonden: (False, None, None, 0.0).

De testmodus (▶ Run): bij elke vraag staat het live beeld (met kaders en de lijnen kijkzone en ver | dicht) boven OUTPUT,
zodat je ziet waar het blokje moet liggen. Per kleur vraagt het eerst een blokje VER te leggen, dan DICHTBIJ, en neemt telkens
TEST_FOTOS foto's. Een foto is juist als de gevraagde kleur in de gevraagde zone gevonden is EN er geen andere kleur
aanslaat. Daarna vraagt het om alles weg te nemen en controleert het de lege mat: een dicht-vondst is altijd fout,
ver-hints mogen op maximaal TEST_MAX_VALS_VER foto's voorkomen.

Hoe testen:
  1. Tabblad Robot > Connect Bittle en tabblad Camera > Connect. Maak de mat leeg.
  2. Tabblad Python scripts > dit script > Run en volg de vragen in OUTPUT (typ iets en bevestig als het blokje ligt).
     Ver = boven de paarse lijn in het beeld, dichtbij = eronder.
  3. Mislukt een kleur? Stel die bij in kleur_afstellen.py (kleurgrenzen, zones) en test opnieuw.

Klaar als: elke kleur ver en dicht minstens TEST_MIN_JUIST op TEST_FOTOS juist heeft en de lege mat geen dicht-vondst
en hoogstens TEST_MAX_VALS_VER ver-hints geeft.
"""

NODIG = ["robot", "camera"]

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


def beoordeel_vlekken(beeld, grenzen, inst, maskers=None, alles=False):
    """[(kleur, x, y, breedte, hoogte, zone, fractie, reden)] van de vlekken in beeld; reden None = goedgekeurd.
    fractie = oppervlak als deel van het hele beeld. Dit is DE plek waar de beslissing valt: vind_vlekken geeft precies de goedgekeurde.
    Zonder 'alles' komen alleen de goedgekeurde vlekken terug. Met alles=True ook de afgekeurde, met de reden: "te klein", "midden in de
    verkeerde helft" (ver of dicht) en, voor vlekken boven de kijkzone (die niet doorzocht wordt), "boven de kijkzone".
    Geef een lege dict als 'maskers' mee: die wordt gevuld met {kleur: masker van het hele beeld} (zonder ruisfilter)."""
    hoogte, breedte = beeld.shape[:2]
    boven, scheiding = zone_lijnen(hoogte, inst)
    hsv = cv2.cvtColor(beeld[boven:], cv2.COLOR_BGR2HSV)
    uit = []
    for kleur, stukken in grenzen.items():
        ruw = {}
        for zone, zone_stukken, erode, dilateer, minimum in (
                ("ver", soepeler(stukken, inst["soepeler"]), inst["ver_erode"], inst["ver_erode"], inst["min_ver"]),
                ("dicht", stukken, inst["erode"], inst["dilateer"], inst["min_dicht"])):
            ruw[zone] = ruw_masker(hsv, zone_stukken)
            omtrekken, _ = cv2.findContours(ruisfilter(ruw[zone], erode, dilateer), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for omtrek in omtrekken:
                oppervlak = cv2.contourArea(omtrek)
                fractie = oppervlak / (hoogte * breedte)
                x, y, b, h = cv2.boundingRect(omtrek)
                y += boven
                if oppervlak < minimum * hoogte * breedte:
                    reden = f"te klein: {fractie * 100:.3f}% van het beeld, {zone} vraagt minstens {minimum * 100:.3f}%"
                elif (y + h / 2 < scheiding) != (zone == "ver"):
                    reden = (f"de vlek ligt in de VERRE helft (midden y {y + h / 2:.0f} boven de scheiding y {scheiding}): geen dichte vlek"
                             if zone == "dicht" else
                             f"de vlek ligt in de DICHTE helft (midden y {y + h / 2:.0f} onder de scheiding y {scheiding}): geen verre vlek")
                else:
                    reden = None
                if reden is None or alles:
                    uit.append((kleur, x, y, b, h, zone, fractie, reden))
        if alles and boven > 0:   # boven de kijkzone wordt normaal niet gekeken: toch laten zien wat daar zit
            laag = cv2.cvtColor(beeld[:boven], cv2.COLOR_BGR2HSV)
            omtrekken, _ = cv2.findContours(ruisfilter(ruw_masker(laag, stukken), inst["erode"], inst["dilateer"]), cv2.RETR_EXTERNAL,
                                            cv2.CHAIN_APPROX_SIMPLE)
            for omtrek in omtrekken:
                fractie = cv2.contourArea(omtrek) / (hoogte * breedte)
                if fractie >= inst["min_dicht"] / 4:
                    x, y, b, h = cv2.boundingRect(omtrek)
                    uit.append((kleur, x, y, b, h, "dicht", fractie, f"boven de kijkzone (die begint op y {boven}): wordt niet doorzocht"))
        if maskers is not None:
            samen = numpy.zeros((hoogte, breedte), numpy.uint8)
            samen[boven:] = ruw["dicht"]
            samen[boven:scheiding] = ruw["ver"][:scheiding - boven]
            maskers[kleur] = samen
    return uit


def vind_vlekken(beeld, grenzen, inst, maskers=None):
    """[(kleur, x, y, breedte, hoogte, zone)] van elke vlek groot genoeg voor zijn zone, binnen de kijkzone.
    zone is "ver" (onzeker, een hint) of "dicht" (zeker). Coordinaten gelden voor het hele beeld.
    Zie beoordeel_vlekken voor de afgekeurde vlekken en de redenen.
    Geef een lege dict als 'maskers' mee: die wordt gevuld met {kleur: masker van het hele beeld} (zonder ruisfilter)."""
    return [v[:6] for v in beoordeel_vlekken(beeld, grenzen, inst, maskers)]

def kies_blokje(vlekken, kleur, hoogte, breedte):
    """Uit de vlekken van vind_vlekken het beste blokje van 'kleur': (gevonden, afstand, richting, grootte).
    Dicht wint boven ver; binnen dezelfde zone de grootste."""
    eigen = [v for v in vlekken if v[0] == kleur]
    if not eigen:
        return False, None, None, 0.0
    _, x, y, b, h, zone = max(eigen, key=lambda v: (v[5] == "dicht", v[3] * v[4]))
    midden = (x + b / 2) / breedte
    richting = "links" if midden < 0.5 - P.MIDDEN_MARGE else "rechts" if midden > 0.5 + P.MIDDEN_MARGE else "midden"
    return True, zone, richting, b * h / (breedte * hoogte)


def zoek_blokje(kleur):
    """Neem een foto en zoek een blokje van 'kleur': (gevonden, "ver"/"dicht", "links"/"midden"/"rechts", grootte).
    Zie de docstring bovenaan. Robot en camera moeten verbonden zijn, de robot in zoekhouding."""
    grenzen = robot.kleurgrenzen() or P.KLEURGRENZEN
    beeld = robot.foto(bewaar=False)
    hoogte, breedte = beeld.shape[:2]
    return kies_blokje(vind_vlekken(beeld, grenzen, robot.zoekinstellingen()), kleur, hoogte, breedte)


# ------------------------------------------------------------------ tekenen (ook gebruikt door kleur_afstellen.py)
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


def teken_lijnen(beeld, boven, scheiding, labels=True):
    """De kijkzone (geel) en de scheiding ver/dicht (paars) over het beeld, elk met een klein label rechts boven de lijn."""
    breedte = beeld.shape[1]
    for y, bgr, naam in ((boven, P.KIJKZONE_LIJN_KLEUR, "kijkzone"), (scheiding, P.SCHEIDING_LIJN_KLEUR, "ver | dicht")):
        cv2.line(beeld, (0, y), (breedte, y), bgr, P.KADER_DIKTE)
        if labels:
            (tekst_b, _), _ = cv2.getTextSize(naam, cv2.FONT_HERSHEY_SIMPLEX, P.LIJN_LABEL_SCHAAL, 1)
            cv2.putText(beeld, naam, (max(0, breedte - tekst_b - 4), max(10, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, P.LIJN_LABEL_SCHAAL, bgr, 1, cv2.LINE_AA)
    return beeld


def _toon_beeld(beeld, vlekken, inst):
    """Het beeld met kaders en lijnen als live beeld boven OUTPUT."""
    boven, scheiding = zone_lijnen(beeld.shape[0], inst)
    robot.toon_live(teken_lijnen(teken(beeld.copy(), vlekken), boven, scheiding))


def _toon_nu():
    """Neem een foto en toon ze live (tijdens het wachten op een antwoord, om te zien waar het blokje moet liggen)."""
    inst = robot.zoekinstellingen()
    beeld = robot.foto(bewaar=False)
    _toon_beeld(beeld, vind_vlekken(beeld, robot.kleurgrenzen() or P.KLEURGRENZEN, inst), inst)


def _vraag(tekst):
    """robot.vraag, maar met een live beeld dat blijft verversen tot je antwoordt."""
    return robot.vraag(tekst, tussendoor=_toon_nu)


# ------------------------------------------------------------------ testmodus
def _fotos():
    """TEST_FOTOS keer (vlekken, hoogte, breedte): een foto met alle kleuren (ook live getoond)."""
    grenzen = robot.kleurgrenzen() or P.KLEURGRENZEN
    inst = robot.zoekinstellingen()
    for _ in range(P.TEST_FOTOS):
        beeld = robot.foto(bewaar=False)
        vlekken = vind_vlekken(beeld, grenzen, inst)
        _toon_beeld(beeld, vlekken, inst)
        yield vlekken, beeld.shape[0], beeld.shape[1]
        time.sleep(P.TEST_FOTO_PAUZE)


def _test_blokje(kleur, zone):
    """Vraag een blokje in 'zone' te leggen, neem de foto's en geef het aantal juiste foto's terug."""
    plek = "VER (boven de paarse lijn)" if zone == "ver" else "DICHTBIJ (onder de paarse lijn)"
    _vraag(f"Leg ÉÉN {kleur} blokje {plek} en typ iets om te starten.")
    juist, fouten = 0, []
    for vlekken, hoogte, breedte in _fotos():
        gevonden, afstand, richting, grootte = kies_blokje(vlekken, kleur, hoogte, breedte)
        anderen = sorted({v[0] for v in vlekken if v[0] != kleur})
        if gevonden and afstand == zone and not anderen:
            juist += 1
        else:
            fouten.append("niet gezien" if not gevonden else f"zone {afstand}" if afstand != zone else "ook " + "/".join(anderen))
    if fouten:
        print(f"    {kleur} {zone}: fout bij {len(fouten)} foto's ({', '.join(sorted(set(fouten)))})")
    return juist


def _test_lege_mat():
    """Controleer de lege mat: (aantal foto's met een dicht-vondst, aantal foto's met een ver-hint)."""
    _vraag("Neem ALLE blokjes van de mat en typ iets om te starten.")
    dicht = ver = 0
    for vlekken, _, _ in _fotos():
        dicht += any(v[5] == "dicht" for v in vlekken)
        ver += any(v[5] == "ver" for v in vlekken)
    return dicht, ver


def main():
    robot.controleer(robot=True, camera=True)
    print("Zoekhouding: rechtstaan en de arm naar ZOEK_ARMHOEK.")
    robot.zoekhouding()
    alles_goed = True
    for kleur in P.KLEUR_VOLGORDE:
        delen = []
        for zone in ("ver", "dicht"):
            juist = _test_blokje(kleur, zone)
            goed = juist >= P.TEST_MIN_JUIST
            alles_goed &= goed
            delen.append(f"{zone} {juist}/{P.TEST_FOTOS} {'✓' if goed else '✗'}")
        print(f"{kleur} " + ", ".join(delen))
    dicht, ver = _test_lege_mat()
    goed = dicht == 0 and ver <= P.TEST_MAX_VALS_VER
    alles_goed &= goed
    print(f"lege mat: dicht-vondsten op {dicht}/{P.TEST_FOTOS} foto's (moet 0), ver-hints op {ver}/{P.TEST_FOTOS} "
          f"(max {P.TEST_MAX_VALS_VER}) {'✓' if goed else '✗'}")
    print("GESLAAGD" if alles_goed else "NIET GESLAAGD: stel de kleur of zone bij die een ✗ kreeg.")


if __name__ == "__main__":
    main()
