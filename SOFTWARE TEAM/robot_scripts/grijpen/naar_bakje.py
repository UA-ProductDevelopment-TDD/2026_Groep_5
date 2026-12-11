"""
naar_bakje.py  -  het blokje uit de klauw in het bakje op de rug laten vallen
==============================================================================
Wat het doet: naar_bakje() brengt de arm (met het blokje in de klauw) naar achter, boven het bakje op de rug, laat het blokje vallen en
zwaait terug. Volgorde, met een printregel per fase (in OUTPUT):
  1. zwaai omhoog: de arm gaat naar ARM_ACHTER, de klauw blijft dicht (het blokje blijft vast).
  2. klauw opent: pas als de arm daar is, gaat de klauw open naar KLAUW_LOS.
  3. pauze: PAUZE_BOVEN_BAKJE s met open klauw, zodat het blokje kan vallen.
  4. klauw dicht: naar KLAUW_DICHT.
  5. terug: de arm gaat naar ARM_RUST.

Hoe de beweging gaat, met automatische terugval:
  A. EERST de taakwachtrij van de firmware (q, docs.petoi.com > nested task queue). Elke zwaai (omhoog, terug) is PRECIES ÉÉN q-commando
     "q" + "i1 <hoek>:<ms>>" per stapje; de Bittle doet zelf de timing. De code rekent zelf uit hoeveel stapjes er in Q_MAX_TEKENS tekens
     passen (nooit meer, anders zou het commando in stukken moeten), verdeelt de hoeken met een zachte start en stop (ease-in-out:
     kleine stapjes aan het begin en einde, grote in het midden, zodat de arm niet met een ruk vertrekt of stopt) en geeft elk stapje
     ZWAAI_DUUR / aantal stapjes aan tijd. Past het toch niet in één commando, dan stopt het script met een melding.
  B. CONTROLE: na "zwaai omhoog" wacht het script ZWAAI_MARGE s extra en leest dan de echte armhoek (lees_hoeken("fp")). Staat de arm
     niet binnen Q_TOLERANTIE graden van ARM_ACHTER, dan wacht het nog Q_CONTROLE_HERHAAL s en leest nog eens. Pas dan besluit het dat de
     firmware q niet kent, print dat duidelijk en doet vanaf dan alles met de terugval.
  C. TERUGVAL: tussenstappen vanuit Python (robot.beweeg(): zacht starten en stoppen, arm en klauw samen per tik van ARM_ZWAAI_TIK s),
     met dezelfde volgorde en dezelfde duur per zwaai (snelheid = afstand / ZWAAI_DUUR). Na elke stap wacht robot.wacht_klaar().
Het resultaat van de controle blijft onthouden zolang het script loopt: na een mislukte q-poging probeert het niet opnieuw q.
De robot staat recht tijdens de zwaai (grijpen() eindigt met rechtstaan; naar_bakje() stuurt zelf geen "kup").
De gyro volgt de handeling "naar_bakje" in GYRO_PER_ACTIE (tabblad Robot > Gyro per handeling): aan. robot.gyro() stuurt gB/gb altijd
en print het in OUTPUT ("gyro aan (naar_bakje)").

Per zwaai print OUTPUT het aantal stapjes, het aantal q-commando's (moet 1 zijn), de lengte van het commando en de berekende duur.

Schuifjes (tabblad Camera > Grijpbeweging, Opslaan zet ze in parameters.py):
  ZWAAI_DUUR          seconden die een zwaai (arm omhoog, arm terug) duurt (0,5 - 5)
  ARM_ACHTER          hoek van de arm boven het bakje
  KLAUW_LOS           hoe ver de klauw opengaat boven het bakje
  PAUZE_BOVEN_BAKJE   seconden stilhouden met open klauw
Verder in parameters.py: ARM_RUST, KLAUW_DICHT, KLAUW_WACHT, ZWAAI_MARGE, Q_MAX_TEKENS, Q_TOLERANTIE, Q_CONTROLE_HERHAAL, ARM_ZWAAI_TIK
(terugval), KLAAR_NAZET, KLAAR_TIMEOUT, BAKJE_TEST_POGINGEN.

Hoe testen: tabblad Robot > Connect Bittle, dan ▶ Run. Dit script doet BAKJE_TEST_POGINGEN keer: de klauw gaat open, je legt een blokje
in de klauw en drukt Enter (de klauw sluit), naar_bakje() speelt, en je antwoordt j/n op "In het bakje?". Aan het einde staat het resultaat.
In OUTPUT staat per fase wat er gebeurt en of q of de terugval wordt gebruikt.

Klaar als: het blokje elke keer in het bakje valt, de volgorde klopt (eerst de arm helemaal boven, dan pas de klauw open), de zwaai
vloeiend is, en OUTPUT zegt of q gewerkt heeft of de terugval is gebruikt.
"""

NODIG = ["robot"]

import time

import parameters as P
import robot

# None = nog niet geprobeerd, True = q werkte, False = niet gebruiken (terugval). P.GEBRUIK_Q = False: meteen de terugval, want q stopte op onze
# Bittle halverwege de zwaai (arm bleef op 78 staan) en de terugval liep soepel.
_q_werkt = None if P.GEBRUIK_Q else False


def _fase(naam, tekst):
    print(f"{naam}: {tekst}", flush=True)


def _ms(seconden):
    return int(round(seconden * 1000))


def _q_zwaai(naam, van, naar, duur):
    """Eén zwaai van de arm als PRECIES ÉÉN q-commando, en wachten tot hij klaar is (duur + ZWAAI_MARGE). Print stapjes, aantal
    q-commando's, lengte en berekende duur."""
    subs = robot.q_zwaai(P.ARM, van, naar, duur)
    stukken = robot.q_commandos(subs)
    if len(stukken) != 1:
        raise SystemExit(f"De zwaai {naam} past niet in 1 q-commando ({len(stukken)} nodig, Q_MAX_TEKENS = {P.Q_MAX_TEKENS}).")
    berekend = sum(ms for _, ms in subs) / 1000
    _fase(naam, f"arm van {van} naar {naar}: {len(subs)} stapjes, {len(stukken)} q-commando, {len(stukken[0][0])} van {P.Q_MAX_TEKENS} tekens, "
          f"{subs[0][1]} ms per stapje, berekende duur {berekend:.2f} s; hoeken {[int(s.split(':')[0].split()[1]) for s, _ in subs]}")
    robot.q_sturen(subs)
    time.sleep(P.ZWAAI_MARGE)


def _duur(van, naar, duur):
    """De duur van een zwaai van 'van' naar 'naar': de ingestelde 'duur', maar minstens afstand / P.ZWAAI_MAX_SNELHEID (zo snel haalt de arm het niet,
    en dan gaat de klauw open voor de arm boven is)."""
    return max(duur, abs(naar - van) / P.ZWAAI_MAX_SNELHEID)


def _q_omhoog(w, arm):
    """Fase 1 met q. Geeft True als de arm daarna (echt gelezen, met ruime wachttijd) bij ARM_ACHTER staat, anders False."""
    _q_zwaai("Zwaai omhoog (q)", arm, w["arm_achter"], _duur(arm, w["arm_achter"], w["zwaai_duur"]))
    # Zonder antwoord van de Bittle (met een blokje in de klauw mag het script niet stoppen) nemen we aan dat de arm bij ARM_ACHTER staat.
    terugval = {P.ARM: w["arm_achter"]}
    echt = robot.lees_hoeken("fp", terugval=terugval)[P.ARM]
    if abs(echt - w["arm_achter"]) > P.Q_TOLERANTIE:
        print(f"  arm staat op {echt}, nog niet bij {w['arm_achter']}: {P.Q_CONTROLE_HERHAAL:g} s wachten en nog eens lezen", flush=True)
        time.sleep(P.Q_CONTROLE_HERHAAL)
        echt = robot.lees_hoeken("fp", terugval=terugval)[P.ARM]
    if abs(echt - w["arm_achter"]) <= P.Q_TOLERANTIE:
        print(f"  arm staat op {echt} (doel {w['arm_achter']}): q werkt op deze firmware", flush=True)
        return True
    print(f"  arm staat op {echt}, niet bij {w['arm_achter']} (marge {P.Q_TOLERANTIE}): de firmware kent q niet. "
          f"q werkt NIET: vanaf nu de terugval met tussenstappen vanuit Python (ARM_ZWAAI_TIK {P.ARM_ZWAAI_TIK:g} s)", flush=True)
    return False


def _beweeg(doelen, van, snelheid):
    """Terugval: 1 vloeiende beweging met tussenstappen vanuit Python, en wachten tot de Bittle alles heeft."""
    meting = robot.beweeg(doelen, van, snelheid)
    print(f"  klaar: {meting['duur']:.2f} s, {meting['commandos']} commando's", flush=True)
    time.sleep(P.ZWAAI_MARGE)


def naar_bakje(arm=None):
    """Zwaai de arm met het blokje naar achter, laat het in het bakje vallen en zwaai terug naar ARM_RUST (de 5 fases hierboven):
    eerst met de taakwachtrij q, met automatische terugval. Gebruikt de schuifjes (robot.grijp_instellingen()).
    Verwacht een rechtstaande robot met het blokje in de klauw.
    arm = de armhoek waar de arm nu staat (bv. robot.laatste_hoek(P.ARM): wat grijpen() als laatste stuurde). Dan wordt er geen "j" gestuurd, die
    pas antwoordt als alle commando's in de wachtrij klaar zijn. Zonder arm leest hij de hoek veilig (robot.lees_hoeken(terugval=True)): hij wacht
    tot de wachtrij leeg is, probeert 2 keer en stopt nooit, ook niet als de Bittle niet antwoordt."""
    global _q_werkt
    robot.gyro_voor("naar_bakje")   # gyro aan tijdens de zwaai, anders valt hij om; het commando gaat altijd
    w = robot.grijp_instellingen()
    if arm is None:
        arm = robot.lees_hoeken(terugval=True)[P.ARM]
    else:
        print(f"Armhoek {arm} (laatst gestuurd), geen 'j' nodig.", flush=True)
    dicht, los, achter, duur = w["klauw_dicht"], w["klauw_los"], w["arm_achter"], w["zwaai_duur"]
    klauw_ms, pauze_ms = _ms(P.KLAUW_WACHT), _ms(w["pauze_boven_bakje"])

    if _q_werkt is not False:
        _q_werkt = _q_omhoog(w, arm)
        if _q_werkt:
            _fase("Klauw opent (q)", f"klauw naar {los}, dan {klauw_ms} ms wachten")
            robot.q_sturen([robot.q_wacht(P.KLAUW, los, klauw_ms)])
            _fase("Pauze (q)", f"{pauze_ms} ms met open klauw boven het bakje")
            robot.q_sturen([robot.q_wacht(P.KLAUW, los, pauze_ms)])
            _fase("Klauw dicht (q)", f"klauw naar {dicht}, dan {klauw_ms} ms wachten")
            robot.q_sturen([robot.q_wacht(P.KLAUW, dicht, klauw_ms)])
            _q_zwaai("Terug (q)", achter, P.ARM_RUST, _duur(achter, P.ARM_RUST, duur))
            return
        arm = robot.lees_hoeken("fp", terugval={P.ARM: arm})[P.ARM]   # waar de arm na de mislukte poging echt staat (geen antwoord: de oude hoek)

    omhoog = _duur(arm, achter, duur)   # dezelfde duur per zwaai als bij q, maar niet sneller dan de arm kan
    snelheid = max(1, abs(achter - arm)) / omhoog
    _fase("Zwaai omhoog (terugval)", f"arm van {arm} naar {achter} in {omhoog:g} s, klauw blijft dicht")
    _beweeg({P.ARM: achter, P.KLAUW: dicht}, {P.ARM: arm, P.KLAUW: dicht}, snelheid)
    _fase("Klauw opent (terugval)", f"klauw naar {los}")
    _beweeg({P.KLAUW: los}, {P.KLAUW: dicht}, max(1, los - dicht) / P.KLAUW_WACHT)
    _fase("Pauze (terugval)", f"{w['pauze_boven_bakje']:g} s met open klauw boven het bakje")
    time.sleep(w["pauze_boven_bakje"])
    _fase("Klauw dicht (terugval)", f"klauw naar {dicht}")
    _beweeg({P.KLAUW: dicht}, {P.KLAUW: los}, max(1, los - dicht) / P.KLAUW_WACHT)
    terug = _duur(achter, P.ARM_RUST, duur)
    _fase("Terug (terugval)", f"arm van {achter} naar rust ({P.ARM_RUST}) in {terug:g} s")
    _beweeg({P.ARM: P.ARM_RUST}, {P.ARM: achter}, max(1, abs(achter - P.ARM_RUST)) / terug)


def vraag_ja_nee(tekst):
    while True:
        antwoord = robot.vraag(tekst).strip().lower()
        if antwoord in ("j", "n"):
            return antwoord == "j"
        print("  Typ j of n.")


def testen():
    totaal = P.BAKJE_TEST_POGINGEN
    gelukt = 0
    for nummer in range(1, totaal + 1):
        print(f"\nTest {nummer}/{totaal}", flush=True)
        robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_open']}", P.GRIJP_PAUZE)
        robot.vraag(f"Test {nummer}/{totaal}: leg een blokje in de klauw en druk Enter")
        robot.stuur(f"i {P.KLAUW} {robot.grijp_instellingen()['klauw_dicht']}", P.GRIJP_PAUZE)
        robot.wacht_klaar()
        naar_bakje(arm=robot.laatste_hoek(P.ARM))
        if vraag_ja_nee("In het bakje? j/n"):
            gelukt += 1
    manier = {None: "niet geprobeerd", True: "q (taakwachtrij)", False: "terugval (tussenstappen vanuit Python)"}[_q_werkt]
    print(f"\nResultaat: {gelukt} van {totaal} keer in het bakje. Gebruikte manier: {manier}.", flush=True)


def main():
    robot.controleer(robot=True, camera=False)
    try:
        robot.rechtstaan()
        robot.stuur(f"i {P.ARM} {P.ARM_RUST}", P.ZOEK_ARM_WACHT)
        testen()
    finally:
        robot.stuur(f"i {P.ARM} {P.ARM_RUST}", P.ZOEK_ARM_WACHT)
        robot.rechtstaan()


if __name__ == "__main__":
    main()
