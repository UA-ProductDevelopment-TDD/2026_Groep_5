"""
naar_dropzone.py  -  de AprilTag van de juiste dropzone zoeken, ernaartoe wandelen en lossen
============================================================================================
Wat het doet: naar_dropzone(kleur) zoekt de tag die bij de kleur hoort (P.DROPZONE_TAG) en wandelt ernaartoe:
  TAG_ZOEKEN   de tag is niet te zien: een stukje draaien, stilstaan, kijken. Ziet hij andere tags, dan draait hij de kortste kant op
               volgens P.TAG_VOLGORDE (met de klok mee). Na een volledige ronde (TAG_RONDE_S) zonder de juiste tag: veilig stoppen.
  UITLIJNEN    de tag staat links of rechts in beeld: een klein beetje draaien.
  NADEREN      de tag staat in het midden: een stapje vooruit, stilstaan, opnieuw kijken.
  AANGEKOMEN   de tag is TAG_GOED_BEELDEN metingen na elkaar minstens TAG_STOP_BREEDTE_PX breed: True.
False = niet gevonden of niet binnen TAG_MAX_S. Hij staat in alle gevallen stil. Hij meet nooit tijdens het wandelen of draaien.
lossen() draait hem om (het bakje leegt naar achter) en roept legen() uit legen/legen.py op.
Voor een hoofdlus: naar_dropzone_en_lossen(kleur), als alle blokjes van een kleur op zijn of het bakje vol is.
Alle getallen staan in parameters.py bij APRILTAGS. TAGS_AAN = False zet de navigatie uit.

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect, dan ▶ Run en kies (volledig testplan: docs/testplan_apriltags.md):
  a: camera stil. Meet hoe vaak hij een tag ziet op een afstand, en rekent TAG_K en TAG_STOP_BREEDTE_PX uit.
  b: droogtest: hij beweegt NIET en toont alleen wat hij zou doen. Beweeg de tag of de robot met de hand.
  c: naar de tag van een kleur wandelen en daar stoppen.
  o: omdraaien, om TAG_KEER_S af te stellen.
  e: volledige cyclus: grijpen, naar de dropzone en lossen. Jij zegt wanneer een kleur op is.
Stoppen: de knop Stop van het paneel (het paneel stuurt dan zelf kbalance). Koppel daarna de camera opnieuw (tabblad Camera > Connect):
het beeld kan nog op 640 x 480 staan, en het grijpen is afgesteld op 320 x 240.
Zonder ▶ kan de droogtest ook in een terminal, met het paneel open: python naar_dropzone.py --dry-run rood

Klaar als: a minstens 9 op 10 op 20, 50 en 100 cm; c minstens 8 op 10.
"""

NODIG = ["robot", "camera"]

import os
import sys
import time
from collections import namedtuple

import parameters as P
import robot

for _map in ("grijpen", "zoeken", "legen"):
    _pad = os.path.join(P.MAP, _map)
    if _pad not in sys.path:
        sys.path.append(_pad)
import cv2
import numpy

# x = midden van de tag (0 = links, 1 = rechts in beeld); breedte = langste zijde in pixels van een beeld van TAG_BEELD_BREEDTE breed.
Tag = namedtuple("Tag", "id x breedte hoeken", defaults=(None,))
Besluit = namedtuple("Besluit", "toestand actie seconden reden")   # actie: links, rechts, vooruit, meten, aangekomen
# breed = metingen na elkaar breed genoeg; gezien = de juiste tag was net nog in beeld; kwijt = beelden na elkaar zonder die tag;
# kant = de kant waarnaar hij zoekt als hij niets ziet.
Geheugen = namedtuple("Geheugen", "breed gezien kwijt kant", defaults=(0, False, 0, "rechts"))


# ------------------------------------------------------------------ zien
_detector = None


def zoek_tags(beeld):
    """De tags in een beeld (BGR of grijs), als lijst van Tag. Alleen nummers uit P.TAG_VOLGORDE tellen; van elk nummer de grootste."""
    global _detector
    if _detector is None:
        instellingen = cv2.aruco.DetectorParameters()
        instellingen.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        _detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), instellingen)
    grijs = beeld if beeld.ndim == 2 else cv2.cvtColor(beeld, cv2.COLOR_BGR2GRAY)
    breedte_beeld = grijs.shape[1]
    hoeken, nummers, _ = _detector.detectMarkers(grijs)
    beste = {}
    for vier, nummer in zip(hoeken, [] if nummers is None else nummers.flatten()):
        nummer, vier = int(nummer), vier.reshape(4, 2)
        if nummer not in P.TAG_VOLGORDE:
            continue
        # De langste zijde: schuin bekeken wordt een tag smaller maar niet lager, dus de breedte alleen zou hem te ver weg doen lijken.
        zijde = max(float(numpy.linalg.norm(vier[i] - vier[(i + 1) % 4])) for i in range(4))
        tag = Tag(nummer, float(vier[:, 0].mean()) / breedte_beeld, zijde * P.TAG_BEELD_BREEDTE / breedte_beeld, vier)
        if nummer not in beste or tag.breedte > beste[nummer].breedte:
            beste[nummer] = tag
    return [beste[nummer] for nummer in sorted(beste)]


def afstand_cm(breedte):
    """Afstand camera - tag in cm: TAG_K / breedte. None zolang TAG_K niet gemeten is (test a)."""
    return P.TAG_K / breedte if P.TAG_K and breedte else None


def teken(beeld, tags, doel, besluit=None):
    """Het beeld met een kader om elke tag (groen = de juiste), de middenzone en wat hij beslist."""
    uit = beeld.copy()
    hoogte, breedte = uit.shape[:2]
    for x in (P.TAG_MIDDEN_X - P.TAG_MIDDEN_MARGE, P.TAG_MIDDEN_X + P.TAG_MIDDEN_MARGE):
        cv2.line(uit, (int(x * breedte), 0), (int(x * breedte), hoogte), (255, 255, 255), 1)
    for tag in tags:
        kleur = (0, 200, 0) if tag.id == doel else (0, 140, 255)
        cv2.polylines(uit, [tag.hoeken.astype(int).reshape(-1, 1, 2)], True, kleur, P.KADER_DIKTE)
        plek = tag.hoeken.min(axis=0)
        cv2.putText(uit, f"{tag.id}: {tag.breedte:.0f}px", (int(plek[0]), max(12, int(plek[1]) - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, kleur, 1, cv2.LINE_AA)
    if besluit is not None:
        cv2.putText(uit, f"{besluit.toestand}: {besluit.actie}", (6, hoogte - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return uit


# ------------------------------------------------------------------ beslissen (zonder robot of camera, dus los te testen)
def kortste_kant(zichtbaar, doel, volgorde):
    """"links" of "rechts": de kortste weg naar 'doel' volgens de tagvolgorde, vanaf de zichtbare tag die er het dichtst bij staat.
    De tags staan met de klok mee rond de mat en hij staat ertussen: een hoger nummer staat dus rechts. Even ver = rechts."""
    aantal = len(volgorde)
    beste = None
    for nummer in zichtbaar:
        rechtsom = (volgorde.index(doel) - volgorde.index(nummer)) % aantal
        linksom = (aantal - rechtsom) % aantal
        stap = (min(rechtsom, linksom), "rechts" if rechtsom <= linksom else "links")
        if beste is None or stap[0] < beste[0]:
            beste = stap
    return beste[1]


def beslis(tags, doel, geheugen=Geheugen()):
    """Wat nu? tags = wat zoek_tags() zag, doel = nummer van de juiste tag. Geeft (Besluit, nieuw Geheugen).
    Andere tags zijn nooit het doel: ze zeggen alleen welke kant hij op moet draaien."""
    tag = next((t for t in tags if t.id == doel), None)
    if tag is None:
        if geheugen.gezien and geheugen.kwijt + 1 < P.TAG_KWIJT_BEELDEN:   # net nog gezien: eerst opnieuw kijken, niet meteen draaien
            nieuw = geheugen._replace(breed=0, kwijt=geheugen.kwijt + 1)
            return Besluit("TAG_ZOEKEN", "meten", 0.0, f"tag {doel} even niet gezien ({nieuw.kwijt}/{P.TAG_KWIJT_BEELDEN})"), nieuw
        if tags:
            nummers = [t.id for t in tags]
            kant = kortste_kant(nummers, doel, P.TAG_VOLGORDE)
            reden = f"zie {', '.join(map(str, nummers))}, tag {doel} staat meer naar {kant}"
        else:
            kant, reden = geheugen.kant, "geen tags gezien"
        return Besluit("TAG_ZOEKEN", kant, P.TAG_ZOEK_STAP_S, reden), Geheugen(kant=kant)
    scheef = tag.x - P.TAG_MIDDEN_X
    kant = "links" if scheef < 0 else "rechts"
    nieuw = Geheugen(breed=0, gezien=True, kwijt=0, kant=kant)
    if abs(scheef) > P.TAG_MIDDEN_MARGE:
        return Besluit("UITLIJNEN", kant, P.TAG_DRAAI_STAP_S, f"tag {doel} staat {kant} (x = {tag.x:.2f})"), nieuw
    if tag.breedte >= P.TAG_STOP_BREEDTE_PX:
        nieuw = nieuw._replace(breed=geheugen.breed + 1)
        reden = f"tag {doel} is {tag.breedte:.0f} px breed ({nieuw.breed}/{P.TAG_GOED_BEELDEN})"
        if nieuw.breed >= P.TAG_GOED_BEELDEN:
            return Besluit("AANGEKOMEN", "aangekomen", 0.0, reden), nieuw
        return Besluit("NADEREN", "meten", 0.0, reden), nieuw
    dichtbij = tag.breedte >= P.TAG_DICHTBIJ_DEEL * P.TAG_STOP_BREEDTE_PX
    return Besluit("NADEREN", "vooruit", P.TAG_VOORUIT_KLEIN_S if dichtbij else P.TAG_VOORUIT_S,
                   f"tag {doel} recht voor hem, {tag.breedte:.0f} van {P.TAG_STOP_BREEDTE_PX} px"), nieuw


# ------------------------------------------------------------------ doen
def _arm():
    """De arm op TAG_ARMHOEK (camera kijkt vooruit), en wachten tot het beeld stil is."""
    robot.stuur(f"i {P.ARM} {P.TAG_ARMHOEK}", P.TAG_WACHT_S)


def _taghouding():
    robot.rechtstaan()
    robot.stuur(f"i {P.KLAUW} {P.KLAUW_DICHT}")
    robot.stuur(f"i {P.ARM} {P.TAG_ARMHOEK}", P.ZOEK_ARM_WACHT)


def _veilig_stil():
    """kbalance, ook als er al iets misging: een fout hier mag de eerste fout niet verbergen."""
    try:
        robot.stuur(P.CMD_STIL)
    except (SystemExit, Exception) as fout:
        print(f"  Waarschuwing: het stopcommando kwam niet aan ({fout}). Neem de robot vast of druk Stop.", flush=True)


def _beeldgrootte(framesize, breedte):
    """Zet de camera op een andere resolutie en wacht tot het beeld echt zo breed is. True = gelukt."""
    robot.camera_instellen(framesize=framesize)
    einde = time.time() + P.TAG_CAMERA_WACHT_S
    while time.time() < einde:
        if robot.foto(bewaar=False, na=time.time(), meld=False).shape[1] == breedte:
            return True
    print(f"  Waarschuwing: het beeld is niet {breedte} pixels breed geworden. Verre tags ziet hij dan slechter.", flush=True)
    return False


class _Tagbeeld:
    """with _Tagbeeld(): de camera op TAG_FRAMESIZE, en daarna altijd terug op de gewone resolutie (het grijpen rekent in die pixels)."""

    def __enter__(self):
        try:
            _beeldgrootte(P.TAG_FRAMESIZE, P.TAG_BEELD_BREEDTE)
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_):
        try:
            _beeldgrootte(P.CAMERA_INSTELLINGEN["framesize"], P.TAG_BEELD_BREEDTE_GEWOON)
        except (SystemExit, Exception) as fout:
            print(f"  Waarschuwing: de camera staat misschien nog op de tagresolutie ({fout}). Koppel hem opnieuw in tabblad Camera.", flush=True)


def _gang(handeling, cmd, seconden):
    """Precies 'seconden' s wandelen of draaien. Niet met robot.vooruit() of draai_links(): die wisselen eerst de gyro en sturen dan pas
    kbalance, waardoor elke stap GYRO_WISSEL_PAUZE langer duurt en hij bij kleine stapjes over de tag heen draait."""
    robot.gyro_voor(handeling)
    robot.start_lopen(cmd)
    time.sleep(seconden)
    robot.stop_lopen()


def _beweeg(besluit):
    """Voer links, rechts of vooruit uit, sta stil, en zet de arm weer goed."""
    handeling, cmd = {"links": ("draaien", P.CMD_LINKS), "rechts": ("draaien", P.CMD_RECHTS), "vooruit": ("wandelen", P.CMD_VOORUIT)}[besluit.actie]
    _gang(handeling, cmd, besluit.seconden)
    _arm()


def _rijden(doel, droog):
    """Kijken, beslissen, bewegen, tot hij er is. True = aangekomen."""
    einde, geheugen, gedraaid, vorige = time.time() + P.TAG_MAX_S, Geheugen(), 0.0, None
    while time.time() < einde:
        beeld = robot.foto(bewaar=False, na=time.time(), meld=False)   # een beeld van NA het stilstaan
        tags = zoek_tags(beeld)
        besluit, geheugen = beslis(tags, doel, geheugen)
        robot.toon_live(teken(beeld, tags, doel, besluit))
        tag = next((t for t in tags if t.id == doel), None)
        afstand = afstand_cm(tag.breedte) if tag else None
        tekst = f"{besluit.toestand}: {besluit.reden}" + (f", ongeveer {afstand:.0f} cm" if afstand else "")
        tekst += f" -> {besluit.actie}" + (f" {besluit.seconden:g} s" if besluit.seconden else "")
        if not droog or tekst != vorige:   # de droogtest kijkt snel na elkaar: alleen printen als er iets verandert
            print(("[droog] " if droog else "") + tekst, flush=True)
        vorige = tekst
        if besluit.actie == "aangekomen":
            return True
        if besluit.actie == "meten":
            continue
        if droog:
            time.sleep(P.TAG_DROOG_PAUZE)
            continue
        if besluit.toestand == "TAG_ZOEKEN":
            if gedraaid >= P.TAG_RONDE_S:
                print(f"Tag {doel} niet gevonden na {gedraaid:.1f} s draaien (een volledige ronde). Hij stopt.", flush=True)
                return False
            gedraaid += besluit.seconden
        else:
            gedraaid = 0.0
        _beweeg(besluit)
    print(f"Na {P.TAG_MAX_S:g} s nog niet bij tag {doel}. Hij stopt.", flush=True)
    return False


def naar_dropzone(kleur, droog=False):
    """Zoek de tag van 'kleur' en wandel ernaartoe. True = hij staat ervoor, stil, en mag lossen. False = niet gelukt (of TAGS_AAN is
    False); hij staat dan ook stil. droog=True: stuurt niets naar de robot, toont alleen wat hij zou doen."""
    if not P.TAGS_AAN and not droog:
        print("TAGS_AAN staat uit in parameters.py: hij gaat niet naar de dropzone.", flush=True)
        return False
    if kleur not in P.DROPZONE_TAG:
        raise SystemExit(f"Geen tag voor kleur {kleur!r}. Kies uit: {', '.join(P.DROPZONE_TAG)}.")
    doel = P.DROPZONE_TAG[kleur]
    print(f"Naar de dropzone van {kleur}: tag {doel}." + (" DROOGTEST: hij beweegt niet." if droog else ""), flush=True)
    try:
        if not droog:
            _taghouding()
        with _Tagbeeld():
            return _rijden(doel, droog)
    finally:   # ook bij Ctrl+C, een fout of een verloren camerabeeld
        if not droog:
            _veilig_stil()


def omdraaien():
    """Een halve draai op de plaats, op tijd (TAG_KEER_S), zodat het bakje naar de dropzone wijst."""
    _gang("draaien", P.CMD_RECHTS, P.TAG_KEER_S)


def lossen():
    """Omdraaien en het bakje leegmaken. Alleen oproepen als naar_dropzone() True gaf."""
    from legen import legen
    print("LOSSEN: omdraaien en het bakje leegmaken.", flush=True)
    try:
        omdraaien()
        legen()
    finally:
        _veilig_stil()


def naar_dropzone_en_lossen(kleur):
    """Voor de hoofdlus: naar de dropzone van 'kleur' en daar lossen. True = gelost."""
    if not naar_dropzone(kleur):
        return False
    lossen()
    return True


# ------------------------------------------------------------------ testen
def _ja(tekst):
    while True:
        antwoord = robot.vraag(tekst + " j/n").strip().lower()
        if antwoord in ("j", "n"):
            return antwoord == "j"


def _getal(tekst):
    while True:
        try:
            waarde = float(robot.vraag(tekst).strip().replace(",", "."))
            if waarde > 0:
                return waarde
        except ValueError:
            pass
        print("  Typ een getal groter dan 0.", flush=True)


def _kleur():
    while True:
        kleur = robot.vraag(f"Welke kleur? ({', '.join(f'{k} = tag {n}' for k, n in P.DROPZONE_TAG.items())})").strip().lower()
        if kleur in P.DROPZONE_TAG:
            return kleur
        print("  Die kleur ken ik niet.", flush=True)


def test_camera():
    """a: hoe vaak ziet hij de tag op een gemeten afstand, en hoe breed is ze dan?"""
    metingen = []
    try:
        _taghouding()
        with _Tagbeeld():
            while True:
                nummer = int(_getal("Welk tagnummer zet je voor de camera?"))
                cm = _getal("Hoeveel cm van de camera tot de tag? Zet ze recht voor hem en typ de afstand")
                breedtes = []
                for _ in range(P.TAG_TEST_BEELDEN):
                    beeld = robot.foto(bewaar=False, na=time.time(), meld=False)
                    tags = zoek_tags(beeld)
                    robot.toon_live(teken(beeld, tags, nummer))
                    breedtes += [t.breedte for t in tags if t.id == nummer]
                print(f"Tag {nummer} op {cm:g} cm: {len(breedtes)} op {P.TAG_TEST_BEELDEN} gezien.", flush=True)
                if breedtes:
                    breedte = float(numpy.median(breedtes))
                    metingen.append(breedte * cm)
                    k = float(numpy.median(metingen))
                    print(f"  Breedte {breedte:.0f} px. Zet in parameters.py: TAG_K = {k:.0f}  en  TAG_STOP_BREEDTE_PX = {k / P.TAG_STOP_CM:.0f} "
                          f"(stoppen op {P.TAG_STOP_CM:g} cm).", flush=True)
                if not _ja("Nog een meting?"):
                    return
    finally:
        _veilig_stil()


def test_rijden(droog):
    """b (droog) en c: naar de tag van een kleur."""
    goed = totaal = 0
    while True:
        kleur = _kleur()
        robot.vraag("Zet hem klaar en druk Enter")
        gelukt = naar_dropzone(kleur, droog)
        print(f"Resultaat: {'True (aangekomen)' if gelukt else 'False'}.", flush=True)
        if not droog:
            totaal += 1
            goed += _ja("Staat hij goed voor de juiste tag?")
            print(f"Stand: {goed} van {totaal} keer goed.", flush=True)
        if not _ja("Nog een keer?"):
            return


def test_omdraaien():
    """o: TAG_KEER_S afstellen."""
    try:
        robot.rechtstaan()
        while True:
            robot.vraag("Zet hem recht voor een lijn, met vrije ruimte, en druk Enter")
            omdraaien()
            graden = _getal("Hoeveel graden is hij gedraaid?")
            print(f"  Voor 180 graden: TAG_KEER_S = {P.TAG_KEER_S * 180 / graden:.1f} in parameters.py.", flush=True)
            if not _ja("Nog een keer?"):
                return
    finally:
        _veilig_stil()


def _wegbrengen(kleur):
    if P.TAGS_AAN:
        return naar_dropzone_en_lossen(kleur)
    robot.vraag("TAGS_AAN staat uit: maak het bakje met de hand leeg en druk Enter")
    robot.bakje_leeg()
    return True


def test_cyclus():
    """e: BLOKJES_ZOEKEN -> TAG_ZOEKEN ... LOSSEN -> volgende kleur -> KLAAR. Jij zegt wanneer een kleur op is: dat kan de robot nog niet."""
    from naderen import naderen_en_grijpen
    try:
        for kleur in P.KLEUR_VOLGORDE:
            while _ja(f"BLOKJES_ZOEKEN: ligt er nog een {kleur} blokje 20 tot 50 cm voor hem?"):
                naderen_en_grijpen(kleur, arm=True)
                if robot.BLOKJES_IN_BAKJE >= P.BAKJE_LEEG_NA and not _wegbrengen(kleur):
                    print("Niet aan de dropzone geraakt: de cyclus stopt.", flush=True)
                    return
            if robot.BLOKJES_IN_BAKJE and not _wegbrengen(kleur):
                print("Niet aan de dropzone geraakt: de cyclus stopt.", flush=True)
                return
        print("KLAAR: alle kleuren gedaan.", flush=True)
    finally:
        _veilig_stil()


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--dry-run":
        robot.controleer(robot=False, camera=True)
        print("Aangekomen." if naar_dropzone(sys.argv[2].lower(), droog=True) else "Niet aangekomen.")
        return
    robot.controleer(robot=True, camera=True)
    testen = {"a": test_camera, "b": lambda: test_rijden(True), "c": lambda: test_rijden(False), "o": test_omdraaien, "e": test_cyclus}
    while True:
        keuze = robot.vraag("a = camera stil meten, b = droogtest (beweegt niet), c = naar een tag wandelen, o = omdraaien afstellen, "
                            "e = volledige cyclus: a/b/c/o/e").strip().lower()
        if keuze in testen:
            return testen[keuze]()
        print("  Typ a, b, c, o of e.", flush=True)


if __name__ == "__main__":
    main()
