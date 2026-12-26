"""
grijpen.py  -  een blokje grijpen als één vloeiende beweging, met controle of het echt vastzit
=============================================================================================
Wat het doet: grijpen(kleur=None) gebruikt de opgeslagen grijp-instellingen (robot.grijp_instellingen(), tabblad Camera >
Grijpbeweging; opgeslagen in parameters.py) en speelt zonder stapmodus:
  1. klauw open, rustig zakken tot de grijphouding (met de extra diepte, frame 1 t/m 3)
  1b. NAAR VOREN SCHUIVEN: de schouders van alle vier de poten (joints 8-11) gaan GRIJP_NAAR_VOOR graden in dezelfde richting (links en
     rechts gelijk) in GRIJP_NAAR_VOOR_DUUR s, zodat het lichaam 0,5-1 cm naar voren schuift en de klauw rond het blokje komt (0 = uit;
     schuift hij achteruit, zet het schuifje dan negatief)
  2. kort stilstaan onderaan (PAUZE_ONDER), de klauw langzaam dichtknijpen
  3. METING 1 onderaan (alleen om te printen), dan OPTILLEN (frame 4: de arm een stukje omhoog) en METING 2. Alleen meting 2 beslist: een
     blokje dat nog op de grond ligt, schuift in beeld (de camera zit op de grijper) en telt niet als vast. Beide staan in OUTPUT.
     De controle gaat op de manier van P.KLAUW_CONTROLE:
     "camera"  (standaard) de camera zit op de grijper en ziet het blokje in de klauw. Na P.KLAUW_CONTROLE_WACHT s een foto; in de
               KLAUWZONE (rechthoek, parameters KLAUWZONE_LINKS/BOVEN/RECHTS/ONDER, fracties van het beeld) worden de pixels geteld
               die in de kleurgrenzen van 'kleur' vallen (zonder kleur: elke kleur uit KLEUR_VOLGORDE). Minstens KLAUW_MIN_OPPERVLAK
               pixels = het blokje zit vast. De foto met de zone (groen = vast, rood = niet vast) en de aantallen komen in OUTPUT.
     "servo"   de klauwhoek lezen met "f" (rijen servohoeken van de Bittle, zoals archive/v1/arm.py). Werkt niet op onze Bittle, staat
               dus uit; kiesbaar met KLAUW_CONTROLE = "servo".
  4. vast: de schouders gaan terug naar de normale houding, dan rustig rechtstaan met de klauw dicht, geeft True.
     niet vast: de arm weer omlaag (frame 3), klauw open en opnieuw dichtknijpen, in totaal maximaal GRIJP_POGINGEN keer. Lukt het niet:
     terug naar de normale houding, klauw open, rechtstaan, geeft False (hij staat dus nooit recht met een lege, dichte klauw).

Vijf modi (▶ Run, daarna typ je t, a, d, v of k):
  k  klauw open houden testen: probeert na elkaar vier manieren om de klauw open te houden (eenmalig, herhalen, wiebel, pose), zonder
     camera. Jij typt d zodra de klauw dichtgaat, of o als hij open blijft. Op het einde staat welke manier in KLAUW_HOUD moet.
  v  doelvak met de hand: alleen de arm naar de kijkhouding, de klauw blijft met rust. Live beeld met het doelvak en het blokje; zet het vak
     met de vier DOELVAK-schuifjes (tabblad Camera > Zoekhouding en zones), of typ m om het midden van het vak op het blokje te zetten.
     Klaar = iets anders typen; klik daarna op Opslaan. Dit werkt ook zonder script: de blauwe rechthoek staat op het live beeld van tabblad Camera.
  d  doelvak leren: arm in de kijkhouding met OPEN klauw, hij beweegt niet tot jij het zegt; jij legt het blokje (het doelvak kun je ondertussen
     met de DOELVAK-schuifjes verschuiven) en drukt Enter, hij onthoudt de plek (middelpunt en grootte in het beeld). Dan kies je: grijpen om te
     testen ("Gelukt? j/n") of niet bewegen ("Is dit een goede plek? j/n"). Na DOELVAK_LEER_POGINGEN pogingen (of k) zet hij het DOELVAK (DOELVAK_X/Y/B/H) rond de gelukte plekken en
     stelt dat voor als schuifjes; klik daarna in het paneel op Opslaan. Het blokje ligt "goed" als het MIDDELPUNT in het doelvak ligt.
  t  testen: kleur kiezen, GRIJP_TEST_POGINGEN keer leg_blokje_in_doelvak(kleur) (arm naar de kijkhouding met DICHTE klauw, die pas
     opengaat als het zakken begint; live beeld met het DOELVAK:
     rood + hint zolang het middelpunt van het blokje niet in het vak ligt, groen als het goed ligt, dan "Goed, druk Enter"; OUTPUT toont
     bij elk beeld de middelpunten in pixels en de hint), dan grijpen(kleur); het telt hoe vaak
     het blokje vastzat. Daarna één poging zonder blokje: grijpen() moet False geven en de klauw moet open staan.
  a  klauwzone afstellen: de robot zakt, schuift naar voren, knijpt dicht, tilt op (frame 4) en blijft daar, want de controle kijkt na het optillen. In OUTPUT staat live het beeld met de KLAUWZONE en de pixels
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


def _camera_vast(w, kleur, wanneer=""):
    """Foto na P.KLAUW_CONTROLE_WACHT s: staat de kleur met minstens w['klauw_min_oppervlak'] pixels in de KLAUWZONE? 'wanneer' staat in OUTPUT."""
    robot.time.sleep(P.KLAUW_CONTROLE_WACHT)
    beeld = robot.foto(bewaar=False)
    aantallen, maskers = tel_in_zone(beeld, w, _kleuren(kleur))
    beste = max(aantallen, key=aantallen.get)
    vast = aantallen[beste] >= w["klauw_min_oppervlak"]
    robot.toon(teken_zone(beeld, w, aantallen, maskers, vast))
    zone = klauwzone_pixels(beeld, w)
    print(f"  Meting {wanneer}: KLAUWZONE {zone}: " +", ".join(f"{k} {n} px" for k, n in aantallen.items()) + f" (minimaal {w['klauw_min_oppervlak']}) -> "
          f"{'blokje zit vast' if vast else 'niet vast'}", flush=True)
    return vast


# ------------------------------------------------------------------ grijpen
def grijpen(kleur=None, al_open=False):
    """Grijp een blokje voor de klauw. kleur = de kleur van het blokje (naam in KLEURGRENZEN); zonder kleur telt elke kleur.
    al_open=True: de klauw staat al open, het openen voor het zakken valt weg.
    Geeft True (blokje vast, klauw dicht, robot staat recht) of False (niets vast, klauw open, robot staat recht)."""
    w = robot.grijp_instellingen()
    pogingen = max(1, int(w["grijp_pogingen"]))
    manier = P.KLAUW_CONTROLE
    if manier not in ("servo", "camera"):
        raise SystemExit(f"KLAUW_CONTROLE moet 'servo' of 'camera' zijn, niet {manier!r}.")
    if manier == "camera":
        robot.controleer(robot=True, camera=True)
    def meet(wanneer):
        return _camera_vast(w, kleur, wanneer) if manier == "camera" else _servo_vast(w)

    def tekst(vast):
        return "vast" if vast else "niet vast"

    for poging in range(1, pogingen + 1):
        print(f"Poging {poging}/{pogingen} ({manier}-controle{', ' + kleur if kleur else ''})", flush=True)
        if poging == 1:   # na een mislukte poging gaat de arm alleen weer omlaag: niet opnieuw zakken en naar voren schuiven
            robot.grijp_fase_zakken(w, al_open=al_open)
            robot.grijp_fase_naar_voor(w)
        robot.grijp_fase_klauw_dicht(w)
        onderaan = meet("1 onderaan")
        robot.grijp_fase_optillen(w)
        opgetild = meet("2 na optillen")
        print(f"  Metingen: onderaan {tekst(onderaan)}, na optillen {tekst(opgetild)} -> meting 2 beslist: {tekst(opgetild)}", flush=True)
        if opgetild:
            robot.grijp_fase_terug(w)
            return robot.grijp_fase_rechtstaan(w, True, opgetild=True)
        if poging < pogingen:
            print("  arm weer omlaag, klauw open en opnieuw proberen.", flush=True)
            robot.grijp_fase_neer(w)
            robot.time.sleep(P.GRIJP_PAUZE)
    robot.grijp_fase_terug(w)
    return robot.grijp_fase_rechtstaan(w, False)   # klauw open, rechtstaan, False


# ------------------------------------------------------------------ hulp: waar moet het blokje liggen?
def teken_doelvak(z, goed):
    """Het beeld van blokje_volgen.teken_volgen (met het DOELVAK en een kruisje op het middelpunt van het blokje, groen of rood) en een dik kader
    om het gekozen blokje in dezelfde kleur."""
    import blokje_volgen   # pas hier: blokje_volgen importeert zelf grijpen
    uit = blokje_volgen.teken_volgen(z)
    if z.vlek is not None:
        _, x, y, b, h, _ = z.vlek
        kleur = P.KLAUWZONE_KLEUR_OK if goed else P.KLAUWZONE_KLEUR_FOUT
        cv2.rectangle(uit, (x, y), (x + b, y + h), kleur, P.KADER_DIKTE + 1)
    return uit


def kijk_doelvak(kleur, z=None):
    """1 foto (of het Zicht z dat je al hebt): (zicht, stand, hint). hint is None als het MIDDELPUNT van het blokje in het DOELVAK ligt
    (= robot.grijpklaar), anders de tekst. Het live beeld wordt ververst en OUTPUT krijgt bij ELK beeld een regel (robot.doelvak_regel)."""
    z = z if z is not None else robot.zie_blokje(kleur)
    stand = robot.nader_blokje(kleur, z, lopen=False)
    hint = robot.doelvak_hint(stand, kleur, z.w)
    robot.toon_live(teken_doelvak(z, hint is None))
    print("  " + robot.doelvak_regel(z, stand), flush=True)
    return z, stand, hint


def _houd_commando(methode, hoek, nummer):
    """Het commando dat de klauw open houdt volgens 'methode' (P.KLAUW_HOUD_METHODEN), of None als er niets te sturen is. 'nummer' = de hoeveelste keer."""
    if methode == "eenmalig":
        return None   # niets herhalen: alleen het open-commando van kijkhouding
    if methode == "herhalen":
        return f"i {P.KLAUW} {hoek}"   # steeds dezelfde hoek opnieuw
    if methode == "wiebel":
        return f"i {P.KLAUW} {hoek - P.KLAUW_WIEBEL if nummer % 2 else hoek}"   # om en om hoek en hoek - KLAUW_WIEBEL: de servo moet echt bewegen
    if methode == "pose":
        return f"#pose {P.KLAUW} {hoek}"   # als binair pose-pakket (andere weg in de firmware dan het tekstcommando "i")
    raise SystemExit(f"KLAUW_HOUD moet een van {', '.join(P.KLAUW_HOUD_METHODEN)} zijn, niet {methode!r}.")


def klauw_open_houden(methode=None):
    """Geeft een functie houd() die je tijdens het wachten (live beeld, een vraag) steeds aanroept: elke P.KLAUW_VERNIEUW s stuurt ze stil
    opnieuw "klauw open", op de manier van P.KLAUW_HOUD (of 'methode'): eenmalig / herhalen / wiebel / pose (zie _houd_commando). De klauw
    zakte anders na een paar seconden vanzelf dicht (firmware of een servo die loslaat). Print de eerste keer één regel; houd.aantal()
    geeft hoe vaak het nodig was."""
    methode = methode or P.KLAUW_HOUD
    _houd_commando(methode, 0, 0)   # een onbekende methode meteen melden
    staat = {"laatste": robot.time.time(), "aantal": 0}

    def houd():
        nu = robot.time.time()
        if nu - staat["laatste"] >= P.KLAUW_VERNIEUW:
            commando = _houd_commando(methode, robot.grijp_instellingen()['klauw_open'], staat["aantal"])
            staat["laatste"] = nu
            if commando is None:
                return
            robot.stuur_stil(commando)
            staat["aantal"] += 1
            if staat["aantal"] == 1:
                print(f"  klauw open vernieuwd ('{methode}', elke {P.KLAUW_VERNIEUW:g} s zolang je wacht)", flush=True)
    houd.aantal = lambda: staat["aantal"]
    return houd


def klauw_houden_testen():
    """Zoek uit welke manier de klauw open houdt (modus k). De arm gaat naar de kijkhouding, de gyro uit, geen camerabeelden. Per manier uit
    KLAUW_HOUD_METHODEN gaat de klauw eerst dicht en dan open (KLAUW_OPEN van de schuifjes), en jij kijkt: typ d zodra hij dichtgaat of o als hij
    na ongeveer KLAUW_TEST_TIJD s nog open staat. Op het einde staat per manier hoe lang hij hield. Zet de beste in KLAUW_HOUD (parameters.py).
    Staat hij bij ALLE manieren dicht, probeer dan een kleinere KLAUW_OPEN (schuifje in tabblad Camera > Grijpbeweging): de servo kan tegen zijn
    aanslag duwen en zichzelf uitschakelen."""
    robot.kijkhouding(klauw_open=True)   # gyro uit, klauw open, arm in de kijkhouding
    uitslag = {}
    for methode in P.KLAUW_HOUD_METHODEN:
        w = robot.grijp_instellingen()
        robot.stuur(f"i {P.KLAUW} {w['klauw_dicht']}", P.KLAUW_OPEN_WACHT)   # eerst dicht, zodat elke manier hetzelfde begint
        robot.stuur(f"i {P.KLAUW} {w['klauw_open']}", P.KLAUW_OPEN_WACHT)
        houd = klauw_open_houden(methode)
        begin = robot.time.time()
        antwoord = robot.vraag(f"Manier '{methode}' (klauw open op {w['klauw_open']}): kijk naar de klauw. Typ d zodra hij dichtgaat, "
                               f"of o als hij na {P.KLAUW_TEST_TIJD} s nog open staat", tussendoor=houd).strip().lower()
        duur = robot.time.time() - begin
        uitslag[methode] = (antwoord.startswith("d"), duur)
        print(f"  {methode}: " + (f"dicht na {duur:.0f} s" if antwoord.startswith("d") else f"nog open na {duur:.0f} s")
              + f" ({houd.aantal()} keer opnieuw gestuurd)", flush=True)
    robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_open']}", P.GRIJP_PAUZE)
    print("\nUitslag (klauw open op " + str(robot.grijp_instellingen()["klauw_open"]) + "):", flush=True)
    for methode, (dicht, duur) in uitslag.items():
        print(f"  {methode:9s} " + (f"dicht na {duur:.0f} s" if dicht else f"bleef open ({duur:.0f} s)"), flush=True)
    goede = [m for m, (dicht, _) in uitslag.items() if not dicht]
    print("Zet in parameters.py: KLAUW_HOUD = " + (f'"{goede[0]}"' if goede else "...  (geen enkele manier hield: probeer een kleinere KLAUW_OPEN)"), flush=True)


def leg_blokje_in_doelvak(kleur):
    """Hulp voor het testen: de arm naar de kijkhouding (NADER_ARMHOEK, de camera kijkt zoals vlak voor het grijpen), live beeld met het
    DOELVAK (dezelfde voorwaarde als robot.grijpklaar, dus ook dezelfde plek als bij het naderen). Goed = het MIDDELPUNT van het blokje ligt
    in het vak. Bij elk beeld staat in OUTPUT het middelpunt van het blokje en van het vak in pixels met een hint; het kader is rood tot het
    DOELVAK_STABIEL beelden na elkaar goed ligt, dan vraagt hij "Goed, druk Enter". De klauw blijft hier DICHT: hij gaat pas open als
    grijpen() begint te zakken."""
    robot.controleer(robot=True, camera=True)
    robot.kijkhouding(klauw_dicht=True)
    print(f"Leg een {kleur} blokje zo dat het middelpunt in het doelvak ligt (het kader wordt groen).", flush=True)
    stabiel, einde, hint = 0, robot.time.time() + P.DOELVAK_MAX_TIJD, None
    while stabiel < P.DOELVAK_STABIEL and robot.time.time() < einde:
        _, _, hint = kijk_doelvak(kleur)
        stabiel = stabiel + 1 if hint is None else 0
        robot.time.sleep(P.VRAAG_POLL)
    if stabiel >= P.DOELVAK_STABIEL:
        robot.vraag("Goed, druk Enter")
    else:
        robot.vraag(f"Nog niet goed na {P.DOELVAK_MAX_TIJD} s ({hint}). Druk Enter om toch te grijpen")


def doelvak_leren():
    """Leermodus: de arm in de kijkhouding MET OPEN KLAUW (hij beweegt dan niet meer), live beeld met het doelvak en een regel in OUTPUT bij
    elke verandering. Jij legt het blokje (en verschuift het doelvak desnoods met de DOELVAK-schuifjes) en drukt Enter: hij onthoudt de plek
    (middelpunt en grootte van het blokje in het beeld, mediaan over DOELVAK_STABIEL beelden). Dan vraagt hij "Grijpen om te testen? j/n":
    j = grijpen(kleur) en "Gelukt? j/n" (de cameracontrole staat erbij), n = niet bewegen en "Is dit een goede plek? j/n". Na DOELVAK_LEER_POGINGEN
    pogingen (of k) zet hij het DOELVAK rond de gelukte plekken (midden = gemiddelde, breedte/hoogte = spreiding + 2 x DOELVAK_LEER_MARGE,
    minimaal DOELVAK_LEER_MIN) en stelt dat voor als schuifjes (daarna klik je in het paneel op Opslaan)."""
    kleur = vraag_kleur()
    gelukt, geteld = [], 0
    while geteld < P.DOELVAK_LEER_POGINGEN:
        robot.kijkhouding(klauw_open=True)   # klauw OPEN en de camera kijkt zoals bij het naderen; hij beweegt niet meer tot jij het zegt
        laatste = [None]
        houd = klauw_open_houden()   # de klauw blijft open tot hij gaat grijpen (ook tijdens de vragen hieronder)

        def live():
            houd()
            z = robot.zie_blokje(kleur)   # de schuifjes van het paneel, elke keer opnieuw: je kunt het doelvak ondertussen met de hand verschuiven
            stand = robot.nader_blokje(kleur, z, lopen=False)
            robot.toon_live(teken_doelvak(z, robot.doelvak_hint(stand, kleur, z.w) is None))
            regel = robot.doelvak_regel(z, stand)
            if regel != laatste[0]:   # alleen printen als er iets verandert
                laatste[0] = regel
                print("  " + regel, flush=True)

        antwoord = robot.vraag(f"Leer {geteld + 1}/{P.DOELVAK_LEER_POGINGEN}: leg het blokje tussen de open klauw (stel het vak desnoods bij met de "
                               f"DOELVAK-schuifjes) en druk Enter om de plek vast te leggen (k = klaar)", tussendoor=live)
        if antwoord.strip().lower() == "k":
            break
        metingen = []
        for _ in range(P.DOELVAK_STABIEL):
            z = robot.zie_blokje(kleur)
            if z.vlek is not None:
                hoogte, breedte = z.beeld.shape[:2]
                metingen.append((z.midden[0], z.midden[1], z.vlek[3] / breedte, z.vlek[4] / hoogte))
            robot.time.sleep(P.VRAAG_POLL)
        if not metingen:
            print(f"  geen {kleur} blokje gezien: leg het opnieuw (telt niet mee).", flush=True)
            continue
        geteld += 1
        mx, my, bb, hh = (sorted(m[k] for m in metingen)[len(metingen) // 2] for k in range(4))
        print(f"  Poging {geteld}: middelpunt ({mx:.3f}, {my:.3f}) van het beeld, blokje {bb:.3f} x {hh:.3f} van het beeld", flush=True)
        if houd.aantal():
            print(f"  (de klauw is {houd.aantal()} keer opnieuw open gezet terwijl je wachtte)", flush=True)
        if vraag_ja_nee("Grijpen om te testen? j = grijpen, n = niet bewegen en zelf oordelen", tussendoor=houd):
            vast = grijpen(kleur)
            goed = vraag_ja_nee(f"Gelukt? (de cameracontrole zegt: {'vast' if vast else 'niet vast'}) j/n")
            if vast:
                robot.vraag("Haal het blokje uit de klauw en druk Enter")
                robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_open']}", P.GRIJP_PAUZE)
        else:
            goed = vraag_ja_nee("Is dit een goede plek voor de klauw? j/n", tussendoor=houd)
        if goed:
            gelukt.append((mx, my))
    print(f"\n{len(gelukt)} van {geteld} pogingen gelukt.", flush=True)
    if len(gelukt) < 2:
        print("Minder dan 2 gelukte pogingen: geen voorstel voor het doelvak.")
        return
    xs, ys = [g[0] for g in gelukt], [g[1] for g in gelukt]
    x, y = sum(xs) / len(xs), sum(ys) / len(ys)
    b = max(max(xs) - min(xs) + 2 * P.DOELVAK_LEER_MARGE, P.DOELVAK_LEER_MIN)
    h = max(max(ys) - min(ys) + 2 * P.DOELVAK_LEER_MARGE, P.DOELVAK_LEER_MIN)
    voorstel = {"doelvak_x": round(x, 2), "doelvak_y": round(y, 2), "doelvak_b": round(min(b, 1.0), 2), "doelvak_h": round(min(h, 1.0), 2)}
    print(f"Voorstel DOELVAK: midden ({voorstel['doelvak_x']}, {voorstel['doelvak_y']}), breedte {voorstel['doelvak_b']}, hoogte {voorstel['doelvak_h']} "
          f"(nu {', '.join(str(robot.zoekinstellingen()[k]) for k in voorstel)}).", flush=True)
    if vraag_ja_nee("Voorstel overnemen in de schuifjes? j/n"):
        robot.zoek_instellen(**voorstel)
        print("Overgenomen. Klik in tabblad Camera > Zoekhouding en zones op Opslaan om DOELVAK_X/Y/B/H in parameters.py te zetten.")

def doelvak_handmatig():
    """Het doelvak met de hand instellen, zonder leren en zonder iets met de klauw te doen: alleen de arm gaat naar de kijkhouding. Live beeld met
    het doelvak en het blokje, in OUTPUT bij elke verandering de middelpunten en de hint. Jij zet het vak met de vier DOELVAK-schuifjes
    (tabblad Camera > Zoekhouding en zones) of typt m: dan komt het midden van het vak op het blokje dat nu in beeld ligt (breedte en hoogte
    blijven). Iets anders typen = klaar; klik daarna in het paneel op Opslaan."""
    kleur = vraag_kleur()
    robot.kijkhouding()
    laatste = [None]

    def live():
        z = robot.zie_blokje(kleur)   # de schuifjes van het paneel, elke keer opnieuw
        stand = robot.nader_blokje(kleur, z, lopen=False)
        robot.toon_live(teken_doelvak(z, robot.doelvak_hint(stand, kleur, z.w) is None))
        regel = robot.doelvak_regel(z, stand)
        if regel != laatste[0]:
            laatste[0] = regel
            print("  " + regel, flush=True)

    while True:
        antwoord = robot.vraag("Leg het blokje waar de klauw het moet pakken. Zet het doelvak rond het kruisje met de DOELVAK-schuifjes, of typ m "
                               "om het vak op het blokje te centreren. Typ iets anders als je klaar bent", tussendoor=live).strip().lower()
        if antwoord != "m":
            break
        z = robot.zie_blokje(kleur)
        if z.vlek is None:
            print(f"  geen {kleur} blokje gezien: niets veranderd.", flush=True)
            continue
        nieuw = {"doelvak_x": round(z.midden[0], 2), "doelvak_y": round(z.midden[1], 2)}
        robot.zoek_instellen(**nieuw)
        print(f"  Doelvak gecentreerd op het blokje: midden ({nieuw['doelvak_x']}, {nieuw['doelvak_y']}).", flush=True)
    w = robot.zoekinstellingen()
    print(f"Doelvak nu: midden ({w['doelvak_x']}, {w['doelvak_y']}), breedte {w['doelvak_b']}, hoogte {w['doelvak_h']}. "
          f"Klik in tabblad Camera > Zoekhouding en zones op Opslaan om DOELVAK_X/Y/B/H in parameters.py te zetten.", flush=True)


# ------------------------------------------------------------------ modi
def vraag_kleur():
    """Vraagt de kleur van het blokje tot het een bekende kleur is."""
    bekend = list(robot.kleurgrenzen() or P.KLEURGRENZEN)
    while True:
        antwoord = robot.vraag(f"Welke kleur is het blokje? ({', '.join(bekend)})").strip().lower()
        if antwoord in bekend:
            return antwoord
        print(f"  Onbekende kleur '{antwoord}'.")


def vraag_ja_nee(tekst, tussendoor=None):
    while True:
        antwoord = robot.vraag(tekst, tussendoor=tussendoor).strip().lower()
        if antwoord in ("j", "n"):
            return antwoord == "j"
        print("  Typ j of n.")


def testen():
    kleur = vraag_kleur()
    totaal = P.GRIJP_TEST_POGINGEN
    vast = 0
    print(f"Controle: {P.KLAUW_CONTROLE}, kleur: {kleur}", flush=True)
    for nummer in range(1, totaal + 1):
        print(f"Test {nummer}/{totaal}", flush=True)
        leg_blokje_in_doelvak(kleur)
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
        robot.grijp_fase_naar_voor(w)
        robot.grijp_fase_klauw_dicht(w)
        robot.grijp_fase_optillen(w)   # de controle kijkt na het optillen: stel de zone daar af

        def live():
            nu = robot.grijp_instellingen()   # de schuifjes van het paneel, elke keer opnieuw
            beeld = robot.foto(bewaar=False)
            aantallen, maskers = tel_in_zone(beeld, nu, [kleur])
            robot.toon_live(teken_zone(beeld, nu, aantallen, maskers, aantallen[kleur] >= nu["klauw_min_oppervlak"]))

        robot.vraag("Zet de KLAUWZONE rond het blokje (schuifjes in tabblad Camera > Grijpbeweging), typ iets als je klaar bent", tussendoor=live)
        robot.grijp_fase_terug(w)
        robot.grijp_fase_rechtstaan(w, False)   # klauw open en rechtstaan
        print("Klik in tabblad Camera > Grijpbeweging op Opslaan om de KLAUWZONE in parameters.py te zetten.")
        if not vraag_ja_nee("Nog een keer? j/n"):
            return


def main():
    robot.controleer(robot=True, camera=True)
    try:
        robot.rechtstaan()
        while True:
            keuze = robot.vraag("t = testen, a = klauwzone afstellen, d = doelvak leren, v = doelvak met de hand, k = klauw open houden testen: t/a/d/v/k").strip().lower()
            if keuze in ("t", "a", "d", "v", "k"):
                break
            print("  Typ t, a, d, v of k.")
        {"t": testen, "a": klauwzone_afstellen, "d": doelvak_leren, "v": doelvak_handmatig, "k": klauw_houden_testen}[keuze]()
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
