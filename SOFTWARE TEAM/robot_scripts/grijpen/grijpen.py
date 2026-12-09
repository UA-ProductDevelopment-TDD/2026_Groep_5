"""
grijpen.py  -  een blokje grijpen als één vloeiende beweging, met controle of het echt vastzit
=============================================================================================
Wat het doet: grijpen(kleur=None) gebruikt de opgeslagen grijp-instellingen (robot.grijp_instellingen(), tabblad Camera >
Grijpbeweging; opgeslagen in parameters.py) en speelt zonder stapmodus:
  1. klauw open, rustig zakken tot de grijphouding (met de extra diepte)
  2. kort stilstaan onderaan (PAUZE_ONDER), de klauw langzaam dichtknijpen
  3. NOG ONDERAAN controleren of er een blokje tussen zit, op de manier van P.KLAUW_CONTROLE:
     "camera"  (standaard) de camera zit op de grijper en ziet het blokje in de klauw. Na P.KLAUW_CONTROLE_WACHT s een foto; in de
               KLAUWZONE (rechthoek, parameters KLAUWZONE_LINKS/BOVEN/RECHTS/ONDER, fracties van het beeld) worden de pixels geteld
               die in de kleurgrenzen van 'kleur' vallen (zonder kleur: elke kleur uit KLEUR_VOLGORDE). Minstens KLAUW_MIN_OPPERVLAK
               pixels = het blokje zit vast. De foto met de zone (groen = vast, rood = niet vast) en de aantallen komen in OUTPUT.
     "servo"   de klauwhoek lezen met "f" (rijen servohoeken van de Bittle, zoals archive/v1/arm.py). Werkt niet op onze Bittle, staat
               dus uit; kiesbaar met KLAUW_CONTROLE = "servo".
  4. vast: rustig rechtstaan met de klauw dicht, geeft True.
     niet vast: klauw open en opnieuw dichtknijpen (de robot blijft onderaan), in totaal maximaal GRIJP_POGINGEN keer. Lukt het niet:
     klauw open, rechtstaan, geeft False (hij staat dus nooit recht met een lege, dichte klauw).

Twee modi (▶ Run, daarna typ je t of a):
  t  testen: kleur kiezen, GRIJP_TEST_POGINGEN keer "Leg een blokje voor de klauw en druk Enter", dan grijpen(kleur); het telt hoe vaak
     het blokje vastzat. Daarna één poging zonder blokje: grijpen() moet False geven en de klauw moet open staan.
  a  klauwzone afstellen: de robot zakt, knijpt dicht en blijft onderaan. In OUTPUT staat live het beeld met de KLAUWZONE en de pixels
     van de kleur (wit). Zet de zone met de schuifjes in tabblad Camera > Grijpbeweging rond het blokje in de klauw (de groene
     rechthoek staat ook op het live beeld van tabblad Camera), stel KLAUW_MIN_OPPERVLAK in, typ iets als je klaar bent, en klik
     Opslaan. Daarna gaat de klauw open en staat hij weer recht.

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect (de camera zit op de grijper). Eerst "a" om de KLAUWZONE af
te stellen (de kleurgrenzen van het blokje moeten kloppen: kleur/kleur_afstellen.py), daarna "t".

Klaar als: minstens GRIJP_TEST_MIN_VAST van de GRIJP_TEST_POGINGEN pogingen "vast" geven en de poging zonder blokje False geeft
met een open klauw.
"""

NODIG = ["robot", "camera"]

import os
import sys

import cv2

import parameters as P
import robot


# ------------------------------------------------------------------ controle met de servo (staat uit)
def _f_rijen(tekst):
    """De klauwhoek uit de rijen die de Bittle na "f" teruggeeft (kopregel '0 1 2 ...' + rijen hoeken), of None."""
    rijen = []
    for regel in tekst.splitlines():
        try:
            rijen.append([int(float(x)) for x in regel.replace(",", " ").split()])
        except ValueError:
            continue
    kop = next((r for r in rijen if len(r) >= 3 and r[:3] == [0, 1, 2]), None)
    data = [r for r in rijen if r is not kop and r and (kop is None or len(r) == len(kop))]
    if not data:
        return None
    laatste = data[-1]
    if kop and P.KLAUW_JOINT in kop:
        return laatste[kop.index(P.KLAUW_JOINT)]
    return laatste[P.KLAUW_JOINT] if len(laatste) > P.KLAUW_JOINT else None


def _echte_klauw(w):
    """De gemeten klauwhoek, zoals archive/v1/arm.py klauw_vast: P.KLAUW_CONTROLE_WACHT s wachten, "f" sturen, P.KLAUW_F_STROOM s ALLE
    regels verzamelen, dan "i 2 <bevolen hoek>" om de f-stroom te stoppen. Geeft (hoek of None, ruwe tekst)."""
    robot.time.sleep(P.KLAUW_CONTROLE_WACHT)
    tekst = robot.ruw_antwoord("f")
    robot.stuur(f"i {P.KLAUW} {w['klauw_dicht']}")   # stopt de f-stroom, zet de servo's weer aan, de klauw blijft dicht
    return _f_rijen(tekst), tekst


def _toon_ruw(tekst):
    if not P.KLAUW_RUW_TONEN:
        return
    regels = [r for r in tekst.splitlines() if r.strip()]
    print(f"  Ruw antwoord op 'f' ({len(regels)} regels, verbinding: {robot.verbinding()}):", flush=True)
    for regel in regels or ["(niets ontvangen)"]:
        print(f"    {regel.strip()!r}", flush=True)


def _servo_vast(w):
    hoek, tekst = _echte_klauw(w)
    _toon_ruw(tekst)
    if hoek is None:
        print("  geen kopregel en rijen ontvangen op 'f': de Bittle stuurt de servohoeken niet terug (kies KLAUW_CONTROLE = 'camera'). "
              "Dit telt als niet vast.", flush=True)
        return False
    vast = hoek - w["klauw_dicht"] > w["klauw_vast_marge"]
    print(f"  klauwhoek {hoek} uit de laatste f-rij (dicht = {w['klauw_dicht']}, marge {w['klauw_vast_marge']}) -> "
          f"{'blokje zit vast' if vast else 'niet vast'}", flush=True)
    return vast


# ------------------------------------------------------------------ controle met de camera (KLAUWZONE)
def _zoek_blokje():
    """De module kleur/zoek_blokje.py (de zoeklogica staat op 1 plek)."""
    kleurmap = os.path.join(P.MAP, "kleur")
    if kleurmap not in sys.path:
        sys.path.append(kleurmap)
    import zoek_blokje
    return zoek_blokje


def klauwzone_pixels(beeld, w):
    """De KLAUWZONE in pixels (links, boven, rechts, onder) voor dit beeld, uit de schuifjes w."""
    hoogte, breedte = beeld.shape[:2]
    links, rechts = int(round(w["klauwzone_links"] * breedte)), int(round(w["klauwzone_rechts"] * breedte))
    boven, onder = int(round(w["klauwzone_boven"] * hoogte)), int(round(w["klauwzone_onder"] * hoogte))
    return links, boven, max(rechts, links + 1), max(onder, boven + 1)


def tel_in_zone(beeld, w, kleuren):
    """({kleur: aantal pixels in de KLAUWZONE binnen de kleurgrenzen van die kleur}, {kleur: masker van de zone}).
    Dezelfde kleurgrenzen en hetzelfde ruisfilter (erosie/dilatatie) als het zoeken van blokjes."""
    zoek = _zoek_blokje()
    inst = robot.zoekinstellingen()
    grenzen = robot.kleurgrenzen() or P.KLEURGRENZEN
    links, boven, rechts, onder = klauwzone_pixels(beeld, w)
    hsv = cv2.cvtColor(beeld[boven:onder, links:rechts], cv2.COLOR_BGR2HSV)
    aantallen, maskers = {}, {}
    for kleur in kleuren:
        masker = zoek.ruisfilter(zoek.ruw_masker(hsv, grenzen[kleur]), inst["erode"], inst["dilateer"])
        aantallen[kleur], maskers[kleur] = int(cv2.countNonZero(masker)), masker
    return aantallen, maskers


def teken_zone(beeld, w, aantallen, maskers, vast=None):
    """Kopie van het beeld met de KLAUWZONE (groen = vast, rood = niet vast, geel = nog geen oordeel), de gevonden pixels wit en de aantallen."""
    uit = beeld.copy()
    links, boven, rechts, onder = klauwzone_pixels(beeld, w)
    for masker in maskers.values():
        uit[boven:onder, links:rechts][masker > 0] = (255, 255, 255)
    kleur = (0, 212, 255) if vast is None else P.KLAUWZONE_KLEUR_OK if vast else P.KLAUWZONE_KLEUR_FOUT
    cv2.rectangle(uit, (links, boven), (rechts, onder), kleur, P.KADER_DIKTE)
    tekst = "  ".join(f"{k} {n}px" for k, n in aantallen.items()) + f"  (min {w['klauw_min_oppervlak']})"
    cv2.putText(uit, tekst, (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, kleur, 1, cv2.LINE_AA)
    return uit


def _kleuren(kleur):
    return [kleur] if kleur else list(P.KLEUR_VOLGORDE)


def _camera_vast(w, kleur):
    """Foto onderaan, na P.KLAUW_CONTROLE_WACHT s: staat de kleur met minstens w['klauw_min_oppervlak'] pixels in de KLAUWZONE?"""
    robot.time.sleep(P.KLAUW_CONTROLE_WACHT)
    beeld = robot.foto(bewaar=False)
    aantallen, maskers = tel_in_zone(beeld, w, _kleuren(kleur))
    beste = max(aantallen, key=aantallen.get)
    vast = aantallen[beste] >= w["klauw_min_oppervlak"]
    robot.toon(teken_zone(beeld, w, aantallen, maskers, vast))
    zone = klauwzone_pixels(beeld, w)
    print(f"  KLAUWZONE {zone}: " + ", ".join(f"{k} {n} px" for k, n in aantallen.items()) + f" (minimaal {w['klauw_min_oppervlak']}) -> "
          f"{'blokje zit vast' if vast else 'niet vast'}", flush=True)
    return vast


# ------------------------------------------------------------------ grijpen
def grijpen(kleur=None):
    """Grijp een blokje voor de klauw. kleur = de kleur van het blokje (naam in KLEURGRENZEN); zonder kleur telt elke kleur.
    Geeft True (blokje vast, klauw dicht, robot staat recht) of False (niets vast, klauw open, robot staat recht)."""
    w = robot.grijp_instellingen()
    pogingen = max(1, int(w["grijp_pogingen"]))
    manier = P.KLAUW_CONTROLE
    if manier not in ("servo", "camera"):
        raise SystemExit(f"KLAUW_CONTROLE moet 'servo' of 'camera' zijn, niet {manier!r}.")
    if manier == "camera":
        robot.controleer(robot=True, camera=True)
    for poging in range(1, pogingen + 1):
        print(f"Poging {poging}/{pogingen} ({manier}-controle{', ' + kleur if kleur else ''})", flush=True)
        if poging == 1:   # na een mislukte poging blijft hij onderaan: alleen het sluiten herhalen
            robot.grijp_fase_zakken(w)
        robot.grijp_fase_klauw_dicht(w)
        if (_camera_vast(w, kleur) if manier == "camera" else _servo_vast(w)):
            return robot.grijp_fase_rechtstaan(w, True)
        if poging < pogingen:
            print("  klauw open en opnieuw proberen.", flush=True)
            robot.stuur(f"i {P.KLAUW} {w['klauw_open']}", P.GRIJP_PAUZE)
    return robot.grijp_fase_rechtstaan(w, False)   # klauw open, rechtstaan, False


# ------------------------------------------------------------------ modi
def vraag_kleur():
    """Vraagt de kleur van het blokje tot het een bekende kleur is."""
    bekend = list(robot.kleurgrenzen() or P.KLEURGRENZEN)
    while True:
        antwoord = robot.vraag(f"Welke kleur is het blokje? ({', '.join(bekend)})").strip().lower()
        if antwoord in bekend:
            return antwoord
        print(f"  Onbekende kleur '{antwoord}'.")


def vraag_ja_nee(tekst):
    while True:
        antwoord = robot.vraag(tekst).strip().lower()
        if antwoord in ("j", "n"):
            return antwoord == "j"
        print("  Typ j of n.")


def testen():
    kleur = vraag_kleur()
    totaal = P.GRIJP_TEST_POGINGEN
    vast = 0
    print(f"Controle: {P.KLAUW_CONTROLE}, kleur: {kleur}", flush=True)
    for nummer in range(1, totaal + 1):
        robot.vraag(f"Test {nummer}/{totaal}: leg een blokje voor de klauw en druk Enter")
        if grijpen(kleur):
            vast += 1
            robot.vraag("Haal het blokje uit de klauw en druk Enter")
            robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_open']}", P.GRIJP_PAUZE)
    print(f"\nMet blokje: {vast} van {totaal} keer vast (nodig: {P.GRIJP_TEST_MIN_VAST}).")

    robot.vraag("Laatste test, ZONDER blokje: haal alles voor de klauw weg en druk Enter")
    leeg_vast = grijpen(kleur)
    open_ok = robot.klauwhoek() >= robot.grijp_instellingen()["klauw_open"] - P.GRIJP_TOLERANTIE
    print(f"Zonder blokje: {'FOUT, hij zegt vast' if leeg_vast else 'niet vast, zoals bedoeld'}; klauw {'open' if open_ok else 'NIET open'}.")
    goed = vast >= P.GRIJP_TEST_MIN_VAST and not leeg_vast and open_ok
    print("\nKlaar: " + ("GESLAAGD." if goed else "NIET GESLAAGD, stel de KLAUWZONE of de kleurgrenzen bij."))


def klauwzone_afstellen():
    """Zakken, dichtknijpen en live het beeld met de KLAUWZONE tonen tot je iets typt."""
    kleur = vraag_kleur()
    while True:
        robot.vraag("Leg een blokje voor de klauw en druk Enter")
        w = robot.grijp_instellingen()
        robot.grijp_fase_zakken(w)
        robot.grijp_fase_klauw_dicht(w)

        def live():
            nu = robot.grijp_instellingen()   # de schuifjes van het paneel, elke keer opnieuw
            beeld = robot.foto(bewaar=False)
            aantallen, maskers = tel_in_zone(beeld, nu, [kleur])
            robot.toon_live(teken_zone(beeld, nu, aantallen, maskers, aantallen[kleur] >= nu["klauw_min_oppervlak"]))

        robot.vraag("Zet de KLAUWZONE rond het blokje (schuifjes in tabblad Camera > Grijpbeweging), typ iets als je klaar bent", tussendoor=live)
        robot.grijp_fase_rechtstaan(w, False)   # klauw open en rechtstaan
        print("Klik in tabblad Camera > Grijpbeweging op Opslaan om de KLAUWZONE in parameters.py te zetten.")
        if not vraag_ja_nee("Nog een keer? j/n"):
            return


def main():
    robot.controleer(robot=True, camera=True)
    try:
        robot.rechtstaan()
        while True:
            keuze = robot.vraag("t = testen, a = klauwzone afstellen: t/a").strip().lower()
            if keuze in ("t", "a"):
                break
            print("  Typ t of a.")
        (testen if keuze == "t" else klauwzone_afstellen)()
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
