"""
grijpplek_afstellen.py  -  uitzoeken waar een blokje in beeld moet liggen om het te kunnen grijpen (de GRIJPPLEK)
===================================================================================================================
Wat het doet: zet de robot in naderhouding (rechtstaan, arm op NADER_ARMHOEK: de camera kijkt schuin naar beneden en een blokje
vlak voor de klauw is nog in beeld) en toont live het beeld met de kaders van zoek_blokje, de huidige GRIJPPLEK (blauwe rechthoek)
en de punten van eerdere pogingen (groen = gelukt, rood = mislukt). Jij legt een blokje op een plek; per keer:
  1. Enter  -> hij onthoudt waar het MIDDEN van het blokje in beeld ligt (fractie van breedte en hoogte)
  2. grijpen(kleur) uit grijpen.py (met de cameracontrole via de KLAUWZONE)
  3. gelukt: klauw open (het blokje komt terug op de mat), daarna weer naderhouding
Typ k (klaar) in plaats van Enter als je genoeg plekken hebt geprobeerd. Hij stelt dan de GRIJPPLEK voor: de rechthoek om alle
plekken waar grijpen() True gaf (minstens GRIJPPLEK_MIN breed en hoog). Hij toont de punten en het voorstel, waarschuwt als een
mislukte plek binnen het voorstel valt, en zet het (als je j typt) in de schuifjes van tabblad Camera > Grijpbeweging. Daar kun je
het nog bijstellen; Opslaan zet het in parameters.py (GRIJPPLEK_LINKS/BOVEN/RECHTS/ONDER). Dit script schrijft zelf niets weg.

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect. Stel eerst de kleurgrenzen af (kleur/kleur_afstellen.py), de
Nader-armhoek (tabblad Camera > Zoekhouding en zones) en de KLAUWZONE (grijpen/grijpen.py, a). Kies dit script, ▶ Run, typ de kleur
en leg het blokje op verschillende plekken vlak voor de klauw (links, rechts, dichtbij, iets verder).

Klaar als: er minstens GRIJPPLEK_TEST_MIN_PLEKKEN plekken gelukt zijn, het voorstel geen mislukte plek bevat en je het in het
tabblad Camera hebt opgeslagen met Opslaan.
"""

NODIG = ["robot", "camera"]

import os
import sys

import cv2

import parameters as P
import robot

for _map in ("kleur", "grijpen"):
    _pad = os.path.join(P.MAP, _map)
    if _pad not in sys.path:
        sys.path.append(_pad)
import grijpen
import zoek_blokje


# ------------------------------------------------------------------ rekenwerk (zonder robot)
def blok_midden(vlekken, kleur, hoogte, breedte):
    """(x, y) van het midden van het grootste blokje van 'kleur', als fracties van het beeld (0-1), of None.
    vlekken = uitvoer van zoek_blokje.vind_vlekken."""
    eigen = [v for v in vlekken if v[0] == kleur]
    if not eigen:
        return None
    _, x, y, b, h, _ = max(eigen, key=lambda v: v[3] * v[4])
    return (x + b / 2) / breedte, (y + h / 2) / hoogte


def grijpplek_voorstel(punten, minimum):
    """(links, boven, rechts, onder) rond alle punten waar grijpen() lukte, of None als er geen is.
    punten = [(x, y, gelukt)]. Is de rechthoek smaller of lager dan 'minimum', dan wordt hij rond zijn midden groter gemaakt
    (binnen het beeld 0-1)."""
    goed = [(x, y) for x, y, gelukt in punten if gelukt]
    if not goed:
        return None
    xs, ys = [p[0] for p in goed], [p[1] for p in goed]
    zijden = []
    for laag, hoog in ((min(xs), max(xs)), (min(ys), max(ys))):
        if hoog - laag < minimum:
            midden = (laag + hoog) / 2
            laag, hoog = midden - minimum / 2, midden + minimum / 2
        laag, hoog = max(0.0, laag), min(1.0, hoog)
        zijden += [round(laag, 2), round(hoog, 2)]
    links, rechts, boven, onder = zijden
    return links, boven, rechts, onder


def mislukt_binnen(punten, plek):
    """De mislukte punten die binnen de rechthoek (links, boven, rechts, onder) liggen."""
    links, boven, rechts, onder = plek
    return [(x, y) for x, y, gelukt in punten if not gelukt and links <= x <= rechts and boven <= y <= onder]


# ------------------------------------------------------------------ tekenen
def teken_plek(beeld, plek, punten):
    """De GRIJPPLEK (blauw) en de punten (groen = gelukt, rood = mislukt) op het beeld."""
    hoogte, breedte = beeld.shape[:2]
    links, boven, rechts, onder = plek
    cv2.rectangle(beeld, (int(links * breedte), int(boven * hoogte)), (int(rechts * breedte), int(onder * hoogte)),
                  P.GRIJPPLEK_KLEUR, P.KADER_DIKTE)
    for x, y, gelukt in punten:
        cv2.circle(beeld, (int(x * breedte), int(y * hoogte)), 4, P.KLAUWZONE_KLEUR_OK if gelukt else P.KLAUWZONE_KLEUR_FOUT, -1)
    return beeld


def _plek_nu():
    w = robot.grijp_instellingen()
    return w["grijpplek_links"], w["grijpplek_boven"], w["grijpplek_rechts"], w["grijpplek_onder"]


def _live(kleur, punten):
    """Foto -> beeld met kaders, de lijnen kijkzone en ver | dicht, de GRIJPPLEK en de punten, live boven OUTPUT.
    Geeft (beeld, vlekken) zodat de aanroeper dezelfde foto kan gebruiken."""
    inst = robot.zoekinstellingen()
    beeld = robot.foto(bewaar=False)
    vlekken = zoek_blokje.vind_vlekken(beeld, robot.kleurgrenzen() or P.KLEURGRENZEN, inst)
    boven, scheiding = zoek_blokje.zone_lijnen(beeld.shape[0], inst)
    tekening = zoek_blokje.teken_lijnen(zoek_blokje.teken(beeld.copy(), vlekken), boven, scheiding)
    robot.toon_live(teken_plek(tekening, _plek_nu(), punten))
    return beeld, vlekken


# ------------------------------------------------------------------ het script
def meet(kleur):
    """Alle rondes: geeft de lijst punten [(x, y, gelukt)]."""
    punten = []
    robot.naderhouding()
    while True:
        antwoord = robot.vraag(f"Plek {len(punten) + 1}: leg het {kleur} blokje ergens vlak voor de klauw en druk Enter (k = klaar)",
                               tussendoor=lambda: _live(kleur, punten)).strip().lower()
        if antwoord == "k":
            return punten
        beeld, vlekken = _live(kleur, punten)
        midden = blok_midden(vlekken, kleur, *beeld.shape[:2])
        if midden is None:
            print(f"  Geen {kleur} blokje gezien: leg het ergens anders (of stel de kleurgrenzen en de Nader-armhoek bij).", flush=True)
            continue
        gelukt = bool(grijpen.grijpen(kleur))
        punten.append((round(midden[0], 3), round(midden[1], 3), gelukt))
        print(f"  Plek {len(punten)}: blokje op x {midden[0]:.2f}, y {midden[1]:.2f} -> {'GELUKT' if gelukt else 'mislukt'}", flush=True)
        if gelukt:
            robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_open']}", P.GRIJP_PAUZE)   # blokje terug op de mat
        robot.naderhouding()


def afronden(kleur, punten):
    """Voorstel berekenen, tonen en (na j) in de schuifjes zetten."""
    print("\nPlekken (x, y, gelukt):")
    for nummer, (x, y, gelukt) in enumerate(punten, 1):
        print(f"  {nummer:2d}. x {x:.2f}  y {y:.2f}  {'gelukt' if gelukt else 'mislukt'}")
    plek = grijpplek_voorstel(punten, P.GRIJPPLEK_MIN)
    if plek is None:
        print("Geen enkele plek gelukt: er is geen voorstel. Stel de grijpbeweging of de KLAUWZONE bij en probeer opnieuw.")
        return
    links, boven, rechts, onder = plek
    print(f"\nVoorstel GRIJPPLEK: links {links}, boven {boven}, rechts {rechts}, onder {onder}")
    fout = mislukt_binnen(punten, plek)
    if fout:
        print(f"  LET OP: {len(fout)} mislukte plek(ken) liggen binnen dit voorstel: " + ", ".join(f"({x:.2f}, {y:.2f})" for x, y in fout))
    beeld = robot.foto(bewaar=False)
    robot.toon(teken_plek(beeld, plek, punten))
    if grijpen.vraag_ja_nee("Voorstel overnemen in de schuifjes (tabblad Camera > Grijpbeweging)? j/n"):
        robot.grijp_instellen(grijpplek_links=links, grijpplek_boven=boven, grijpplek_rechts=rechts, grijpplek_onder=onder)
        print("Overgenomen. Bekijk de blauwe rechthoek in tabblad Camera, stel bij en klik op Opslaan.")
    goed = sum(1 for p in punten if p[2])
    print(f"\n{goed} van {len(punten)} plekken gelukt (nodig: {P.GRIJPPLEK_TEST_MIN_PLEKKEN}). "
          + ("GESLAAGD." if goed >= P.GRIJPPLEK_TEST_MIN_PLEKKEN and not fout else "NOG NIET KLAAR: probeer meer plekken of stel bij."))


def main():
    robot.controleer(robot=True, camera=True)
    try:
        kleur = grijpen.vraag_kleur()
        afronden(kleur, meet(kleur))
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
