"""
blokje_volgen.py  -  zien of een blokje dicht genoeg ligt om te grijpen, en er naartoe lopen
==========================================================================================
De arm staat vast op NADER_ARMHOEK (lager dan dit kan hij niet), dus de plek van het blokje in het beeld is de afstand: hoe lager het
blokje in het beeld, hoe dichterbij. Het DOELVAK (blauw/groen/rood, schuifjes DOELVAK_X/Y/B/H) is de plek waar het MIDDELPUNT van het blokje
ligt als het goed voor de klauw ligt. robot.nader_blokje(kleur) laat de robot een stukje vooruit wandelen zolang het middelpunt er nog boven
ligt; robot.grijpklaar() is True als het middelpunt van het blokje in het doelvak ligt (dezelfde functie als grijpen.py gebruikt).
Het live beeld toont de kaders, de lijnen kijkzone en ver | dicht, het doelvak en een kruisje op het middelpunt van het blokje.

Drie modi (▶ Run, typ de kleur, dan a, t of n):
  a  afstellen  Leg het blokje op de plek waar grijpen(kleur) het goed pakt. De robot meet VOLG_STABIEL beelden lang het middelpunt (hij
                loopt niet) en stelt het voor als midden van het doelvak (DOELVAK_X/Y; breedte en hoogte blijven) en zet het (na j) in de
                schuifjes. Jij klikt in tabblad Camera > Zoekhouding en zones op Opslaan. Voor een doelvak uit meerdere pogingen: grijpen.py modus "d".
  t  testen     Schuif het blokje met de hand. Hij loopt niet, maar print de middelpunten, de hint en "grijpklaar ja/nee" (alleen als er iets
                verandert). Typ k om te stoppen.
  n  naderen    Zet het blokje voor de robot. Hij wandelt stapjes vooruit tot het middelpunt in het doelvak ligt (grijpklaar) of tot NADER_MAX_TIJD s om is.

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect. Stel eerst de kleurgrenzen af (kleur/kleur_afstellen.py). Doe
eerst a en sla de doellijn op. Controleer met t dat "grijpklaar ja" verschijnt op dezelfde plek en niet te ver ervoor.

Klaar als: afstellen een doelvak voorstelt waarbij grijpen(kleur) het blokje pakt, testen op die plek "grijpklaar ja" geeft, en naderen
vanaf ongeveer 30 cm afstand stopt waar het middelpunt van het blokje in het doelvak ligt.
"""

NODIG = ["robot", "camera"]

import os
import statistics
import sys
import time

import parameters as P
import robot

for _map in ("kleur", "grijpen"):
    _pad = os.path.join(P.MAP, _map)
    if _pad not in sys.path:
        sys.path.append(_pad)
import cv2
import grijpen
import zoek_blokje


# ------------------------------------------------------------------ tekenen en uitleg (alles uit hetzelfde robot.Zicht)
def teken_volgen(z):
    """Het beeld waarop robot.nader_blokje beslist, met precies dezelfde vlekken (kaders), de lijnen kijkzone en ver | dicht en het DOELVAK
    (groen als het middelpunt van het blokje erin ligt, anders rood) met een kruisje op dat middelpunt. De gekozen vlek heeft een wit kader."""
    hoogte, breedte = z.beeld.shape[:2]
    uit = zoek_blokje.teken(z.beeld.copy(), z.vlekken)
    boven, scheiding = zoek_blokje.zone_lijnen(hoogte, z.w)
    zoek_blokje.teken_lijnen(uit, boven, scheiding)
    if z.vlek is not None:
        _, x, y, b, h, _ = z.vlek
        cv2.rectangle(uit, (x - 3, y - 3), (x + b + 3, y + h + 3), (255, 255, 255), 1)
    links, boven, rechts, onder = robot.doelvak(z.w)
    goed = z.vlek is not None and z.richting == "midden" and robot.plek_t_o_v_doelvak(z.midden[1], z.w) == "op"
    kleur = P.KLAUWZONE_KLEUR_OK if goed else P.KLAUWZONE_KLEUR_FOUT if z.vlek is not None else P.DOELLIJN_KLEUR
    cv2.rectangle(uit, (int(links * breedte), int(boven * hoogte)), (int(rechts * breedte), int(onder * hoogte)), kleur, P.KADER_DIKTE)
    cv2.putText(uit, "doelvak", (int(links * breedte), max(10, int(boven * hoogte) - 4)), cv2.FONT_HERSHEY_SIMPLEX, P.LIJN_LABEL_SCHAAL, kleur, 1, cv2.LINE_AA)
    if z.vlek is not None:
        cv2.drawMarker(uit, (int(z.midden[0] * breedte), int(z.midden[1] * hoogte)), kleur, cv2.MARKER_CROSS, 12, P.KADER_DIKTE)
    return uit


def uitleg(z, stand, klaar, nummer):
    """De uitleg per beeld voor OUTPUT: wat zoek_blokje teruggeeft, wat nader_blokje daarmee deed en waarom vlekken van de kleur wel of
    niet meetellen (te klein, ver in plaats van dicht, buiten de kijkzone, ...). Alles komt uit hetzelfde resultaat als het beeld."""
    hoogte, breedte = z.beeld.shape[:2]
    gevonden, afstand, richting, grootte = zoek_blokje.kies_blokje(z.vlekken, z.kleur, hoogte, breedte)
    regels = [f"Beeld {nummer}: kleur {z.kleur!r} (bekend: {', '.join(z.grenzen)})",
              f"  zoek_blokje geeft: gevonden={gevonden}, afstand={afstand!r}, richting={richting!r}, grootte={grootte:.4f}"]
    if z.vlek is None:
        regels.append("  -> geen goedgekeurde vlek van deze kleur: hij blijft staan.")
    else:
        plek = robot.plek_t_o_v_doelvak(z.midden[1], z.w)
        tekst = {"op": "op de hoogte van het doelvak", "te ver": "nog te ver weg", "te dichtbij": "te dichtbij"}[plek]
        if stand.vooruit:
            tekst += f", {stand.vooruit} s vooruit gelopen"
        elif plek == "te ver" and z.richting != "midden":
            tekst += f", maar het blokje ligt {z.richting}: hij loopt alleen als het in het midden ligt"
        regels.append(f"  -> {robot.doelvak_regel(z, stand)}")
        regels.append(f"  -> middelpunt y {z.midden[1]:.2f}, doelvak y {z.w['doelvak_y']:.2f} (hoogte {z.w['doelvak_h']:.2f}): {tekst}")
    regels.append(f"  grijpklaar: {'JA' if klaar else 'nee'}")
    rijen = [v for v in zoek_blokje.beoordeel_vlekken(z.beeld, z.grenzen, z.w, alles=True) if v[0] == z.kleur]
    rijen.sort(key=lambda v: -v[6])
    for kleur, x, y, b, h, zone, fractie, reden in rijen[:6]:
        gekozen = z.vlek is not None and (x, y, b, h, zone) == z.vlek[1:]
        regels.append(f"    {zone:5} x {x} y {y} {b}x{h} ({fractie * 100:.2f}%): " + ("GEKOZEN" if gekozen else "goedgekeurd" if reden is None else "AFGEKEURD, " + reden))
    if not rijen:
        regels.append(f"    geen enkele {z.kleur}e vlek in het beeld (kleurgrenzen? kijkzone? licht?)")
    andere = sorted({f"{v[0]} {v[5]}" for v in z.vlekken if v[0] != z.kleur})
    if andere:
        regels.append("  andere kleuren goedgekeurd: " + ", ".join(andere))
    return "\n".join(regels)


def kijk_een_keer(kleur, lopen):
    """1 foto, die als beeld getoond wordt en waarop robot.nader_blokje beslist (lopen=True: hij wandelt een stukje vooruit als het blokje
    nog te ver ligt). Geeft (zicht, stand, grijpklaar)."""
    z = robot.zie_blokje(kleur)
    robot.toon_live(teken_volgen(z))
    stand = robot.nader_blokje(kleur, z, lopen=lopen)
    return z, stand, robot.grijpklaar(stand)


def toon_nu(kleur):
    """Alleen het live beeld verversen, tijdens het wachten op een antwoord."""
    robot.toon_live(teken_volgen(robot.zie_blokje(kleur)))


# ------------------------------------------------------------------ modi
def testen(kleur):
    """Kijken tot je k typt (de robot loopt niet); print de uitleg alleen als de plek of grijpklaar verandert."""
    laatste, nummer = [None], [0]

    def stap():
        z, stand, klaar = kijk_een_keer(kleur, lopen=False)
        nummer[0] += 1
        nu = (stand.richting, stand.op_lijn, stand.afstand, klaar, None if z.onderrand is None else round(z.onderrand, 2))
        if nu != laatste[0]:
            print(uitleg(z, stand, klaar, nummer[0]), flush=True)
            laatste[0] = nu

    while robot.vraag("Schuif het blokje met de hand. Typ k om te stoppen.", tussendoor=stap).strip().lower() != "k":
        pass
    print("Klaar met testen.")


def meet_midden(kleur):
    """VOLG_STABIEL beelden lang het middelpunt (x, y) meten (de robot loopt niet), met de uitleg per beeld. Geeft het gemiddelde
    of None als het niet lukt binnen VOLG_MAX_TIJD s (de reden staat in OUTPUT)."""
    einde, waarden, nummer = time.time() + P.VOLG_MAX_TIJD, [], 0
    while time.time() < einde and len(waarden) < P.VOLG_STABIEL:
        z, stand, klaar = kijk_een_keer(kleur, lopen=False)
        nummer += 1
        print(uitleg(z, stand, klaar, nummer), flush=True)
        if z.vlek is None:
            waarden.clear()
        else:
            waarden.append(z.midden)
    if len(waarden) < P.VOLG_STABIEL:
        return None
    return statistics.mean(m[0] for m in waarden), statistics.mean(m[1] for m in waarden)


def afstellen(kleur):
    while True:
        robot.naderhouding()
        robot.vraag(f"Leg het {kleur} blokje op de plek waar grijpen() het goed pakt en druk Enter", tussendoor=lambda: toon_nu(kleur))
        midden = meet_midden(kleur)
        if midden is None:
            print(f"\n  Het blokje werd niet {P.VOLG_STABIEL} beelden na elkaar gezien. Kijk naar de uitleg per beeld hierboven.")
        else:
            x, y = round(midden[0], 2), round(midden[1], 2)
            nu = robot.zoekinstellingen()
            print(f"\nVoorstel DOELVAK midden = ({x}, {y}) (nu ({nu['doelvak_x']}, {nu['doelvak_y']}); breedte {nu['doelvak_b']} en hoogte {nu['doelvak_h']} blijven).")
            if grijpen.vraag_ja_nee("In de schuifjes zetten (tabblad Camera > Zoekhouding en zones)? j/n"):
                robot.zoek_instellen(doelvak_x=x, doelvak_y=y)
                print("Overgenomen. Klik in tabblad Camera > Zoekhouding en zones op Opslaan om DOELVAK_X/Y in parameters.py te zetten.")
            if grijpen.vraag_ja_nee("grijpen() testen met dit blokje? j/n"):
                if grijpen.grijpen(kleur):
                    print("  Gelukt: het blokje zit vast.")
                    robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_open']}", P.GRIJP_PAUZE)   # blokje terug op de mat
                else:
                    print("  Niet gelukt: niets vast.")
        if not grijpen.vraag_ja_nee("Nog een keer? j/n"):
            return


def naderen(kleur):
    """Stapjes vooruit tot het middelpunt van het blokje in het doelvak ligt (grijpklaar) of tot NADER_MAX_TIJD s om is."""
    einde, nummer = time.time() + P.NADER_MAX_TIJD, 0
    while time.time() < einde:
        z, stand, klaar = kijk_een_keer(kleur, lopen=True)
        nummer += 1
        print(uitleg(z, stand, klaar, nummer), flush=True)
        if klaar:
            print("\n  Grijpklaar: het middelpunt van het blokje ligt in het doelvak.")
            return True
    print(f"\n  Na {P.NADER_MAX_TIJD} s nog niet grijpklaar. Kijk naar de uitleg per beeld hierboven.")
    return False


def main():
    robot.controleer(robot=True, camera=True)
    try:
        kleur = grijpen.vraag_kleur()
        print(f"Kleur: {kleur!r} (bekend: {', '.join(robot.kleurgrenzen() or P.KLEURGRENZEN)})")
        while True:
            keuze = robot.vraag("a = afstellen, t = testen, n = naderen: a/t/n").strip().lower()
            if keuze in ("a", "t", "n"):
                break
            print("  Typ a, t of n.")
        robot.naderhouding()
        {"a": afstellen, "t": testen, "n": naderen}[keuze](kleur)
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
