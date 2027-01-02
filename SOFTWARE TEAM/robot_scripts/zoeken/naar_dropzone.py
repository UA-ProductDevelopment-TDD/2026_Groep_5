"""
naar_dropzone.py  -  de AprilTag van de juiste dropzone zoeken, ernaartoe wandelen en lossen
============================================================================================
Wat het doet: naar_tag(nummer) zoekt die tag en wandelt ernaartoe; naar_dropzone(kleur) doet dat voor de tag van een kleur (P.DROPZONE_TAG):
  TAG_ZOEKEN   de tag is niet te zien: een stukje draaien, stilstaan, kijken. Ziet hij andere tags, dan draait hij de kortste kant op
               volgens P.TAG_VOLGORDE (met de klok mee). Na een volledige ronde (TAG_RONDE_S) zonder de juiste tag: veilig stoppen.
  UITLIJNEN    de tag staat links of rechts in beeld: een klein beetje draaien.
  NADEREN      de tag staat in het midden: een stapje vooruit, stilstaan, opnieuw kijken.
  AANGEKOMEN   de tag is TAG_GOED_BEELDEN metingen na elkaar minstens zo breed als het schuifje zegt (TAG_STOP_BREEDTE_PX): True.
  RAND         een randtag (P.RANDTAGS) is minstens RANDTAG_BREEDTE_PX breed en niet het doel: wegdraaien. RANDTAGS_AAN = False zet dit uit.
False = niet gevonden of niet binnen TAG_MAX_S. Hij staat in alle gevallen stil. Hij meet nooit tijdens het wandelen of draaien.
naar_tag_en_lossen(nummer) lost daarna precies 1 keer: omdraaien (het bakje leegt naar achter) en legen() uit legen/legen.py.
Voor een hoofdlus: naar_dropzone_en_lossen(kleur), als alle blokjes van een kleur op zijn of het bakje vol is.
Schuifje (boven deze uitleg): hoe breed de tag moet zijn om te stoppen. Het werkt terwijl het script loopt en wordt bij het loslaten bewaard.
Alle getallen staan in parameters.py bij APRILTAGS. TAGS_AAN = False zet de navigatie uit.

Hoe testen: tabblad Robot > Connect Bittle en tabblad Camera > Connect, dan ▶ Run en kies (volledig testplan: docs/testplan_apriltags.md):
  a: camera stil. Meet hoe vaak hij een tag ziet op een afstand, en rekent TAG_K en TAG_STOP_BREEDTE_PX uit.
  b: droogtest: hij beweegt NIET en toont alleen wat hij zou doen. Beweeg de tag of de robot met de hand.
  c: naar de tag van een kleur wandelen en daar stoppen (zonder lossen).
  g: ga naar een tag en los daar. Je mag ook meteen "ga naar tag 2" typen: hij vertrekt dan direct.
  o: omdraaien, om TAG_KEER_S af te stellen.
  e: volledige cyclus: grijpen, naar de dropzone en lossen. Jij zegt wanneer een kleur op is.
Stoppen: de knop Stop van het paneel (het paneel stuurt dan zelf kbalance). Koppel daarna de camera opnieuw (tabblad Camera > Connect):
het beeld kan nog op 640 x 480 staan, en het grijpen is afgesteld op 320 x 240.
Zonder ▶ kan de droogtest ook in een terminal, met het paneel open: python naar_dropzone.py --dry-run rood
En "ga naar tag 2" (dit beweegt WEL en lost): python naar_dropzone.py --tag 2

Klaar als: a minstens 9 op 10 op 20, 50 en 100 cm; c minstens 8 op 10.
"""

NODIG = ["robot", "camera"]

import math
import os
import re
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
# kant = de kant waarnaar hij zoekt als hij niets ziet; weg = de kant waarnaar hij van een randtag wegdraait, tot hij het doel ziet.
Geheugen = namedtuple("Geheugen", "breed gezien kwijt kant weg", defaults=(0, False, 0, "rechts", None))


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


def randtag_te_dicht(tags, doel):
    """De breedste randtag die te groot in beeld is en niet het doel is, of None."""
    dichtbij = [t for t in tags if P.RANDTAGS_AAN and t.id in P.RANDTAGS and t.id != doel and t.breedte >= P.RANDTAG_BREEDTE_PX]
    return max(dichtbij, key=lambda t: t.breedte, default=None)


def beslis(tags, doel, geheugen=Geheugen(), stop_px=None):
    """Wat nu? tags = wat zoek_tags() zag, doel = nummer van de juiste tag, stop_px = de drempel (None = TAG_STOP_BREEDTE_PX).
    Geeft (Besluit, nieuw Geheugen). Andere tags zijn nooit het doel: ze zeggen alleen welke kant hij op moet draaien."""
    if stop_px is None:
        stop_px = P.TAG_STOP_BREEDTE_PX
    tag = next((t for t in tags if t.id == doel), None)
    rand = randtag_te_dicht(tags, doel)
    if rand is not None and (tag is None or tag.breedte < stop_px):   # is hij er al, dan wandelt hij toch niet meer verder
        # Altijd dezelfde kant op blijven draaien: anders draait hij voor de rand heen en weer.
        kant = geheugen.weg or ("rechts" if rand.x < P.TAG_MIDDEN_X else "links")
        return Besluit("RAND", kant, P.RANDTAG_DRAAI_S, f"randtag {rand.id} is {rand.breedte:.0f} px breed, te dichtbij"), Geheugen(kant=kant, weg=kant)
    if tag is None:
        if geheugen.gezien and geheugen.kwijt + 1 < P.TAG_KWIJT_BEELDEN:   # net nog gezien: eerst opnieuw kijken, niet meteen draaien
            nieuw = geheugen._replace(breed=0, kwijt=geheugen.kwijt + 1)
            return Besluit("TAG_ZOEKEN", "meten", 0.0, f"tag {doel} even niet gezien ({nieuw.kwijt}/{P.TAG_KWIJT_BEELDEN})"), nieuw
        if geheugen.weg:
            kant, reden = geheugen.weg, f"tag {doel} niet gezien, verder weg van de rand"
        elif tags:
            nummers = [t.id for t in tags]
            kant = kortste_kant(nummers, doel, P.TAG_VOLGORDE)
            reden = f"zie {', '.join(map(str, nummers))}, tag {doel} staat meer naar {kant}"
        else:
            kant, reden = geheugen.kant, "geen tags gezien"
        return Besluit("TAG_ZOEKEN", kant, P.TAG_ZOEK_STAP_S, reden), Geheugen(kant=kant, weg=geheugen.weg)
    scheef = tag.x - P.TAG_MIDDEN_X
    kant = "links" if scheef < 0 else "rechts"
    nieuw = Geheugen(breed=0, gezien=True, kwijt=0, kant=kant)
    if abs(scheef) > P.TAG_MIDDEN_MARGE:
        return Besluit("UITLIJNEN", kant, P.TAG_DRAAI_STAP_S, f"tag {doel} staat {kant} (x = {tag.x:.2f})"), nieuw
    if tag.breedte >= stop_px:
        nieuw = nieuw._replace(breed=geheugen.breed + 1)
        reden = f"tag {doel} is {tag.breedte:.0f} px breed ({nieuw.breed}/{P.TAG_GOED_BEELDEN})"
        if nieuw.breed >= P.TAG_GOED_BEELDEN:
            return Besluit("AANGEKOMEN", "aangekomen", 0.0, reden), nieuw
        return Besluit("NADEREN", "meten", 0.0, reden), nieuw
    deel = tag.breedte / stop_px
    stap = P.TAG_VOORUIT_MIN_S if deel >= P.TAG_BIJNA_DEEL else P.TAG_VOORUIT_KLEIN_S if deel >= P.TAG_DICHTBIJ_DEEL else P.TAG_VOORUIT_S
    return Besluit("NADEREN", "vooruit", stap,
                   f"tag {doel} recht voor hem, {tag.breedte:.0f} van {stop_px} px"), nieuw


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
        besluit, geheugen = beslis(tags, doel, geheugen, robot.tag_instellingen()["stop_px"])   # het schuifje, bij elke meting opnieuw
        robot.toon_live(teken(beeld, tags, doel, besluit))
        tag = next((t for t in tags if t.id == doel), None)
        robot.tag_meting(doel, tag.breedte if tag else None)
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
        if besluit.toestand in ("TAG_ZOEKEN", "RAND"):
            if gedraaid >= P.TAG_RONDE_S:
                print(f"Tag {doel} niet gevonden na {gedraaid:.1f} s draaien (een volledige ronde). Hij stopt.", flush=True)
                return False
            gedraaid += besluit.seconden
        else:
            gedraaid = 0.0
        _beweeg(besluit)
    print(f"Na {P.TAG_MAX_S:g} s nog niet bij tag {doel}. Hij stopt.", flush=True)
    return False


def naar_tag(doel, droog=False):
    """Zoek tag 'doel' en wandel ernaartoe. True = hij staat ervoor, stil. False = niet gelukt (of TAGS_AAN is False); hij staat dan
    ook stil. droog=True: stuurt niets naar de robot, toont alleen wat hij zou doen."""
    if not P.TAGS_AAN and not droog:
        print("TAGS_AAN staat uit in parameters.py: hij gaat niet naar de dropzone.", flush=True)
        return False
    if doel not in P.TAG_VOLGORDE:
        raise SystemExit(f"Tag {doel} ken ik niet. Kies uit: {', '.join(map(str, P.TAG_VOLGORDE))}.")
    print(f"Ga naar tag {doel} ({_naam(doel)})." + (" DROOGTEST: hij beweegt niet." if droog else ""), flush=True)
    try:
        if not droog:
            _taghouding()
        with _Tagbeeld():
            return _rijden(doel, droog)
    finally:   # ook bij Ctrl+C, een fout of een verloren camerabeeld
        if not droog:
            _veilig_stil()


def _naam(nummer):
    """Wat er bij een tag hoort: de kleur van de dropzone, of "rand"."""
    return next((f"dropzone {kleur}" for kleur, n in P.DROPZONE_TAG.items() if n == nummer), "rand")


def _tag_van(kleur):
    if kleur not in P.DROPZONE_TAG:
        raise SystemExit(f"Geen tag voor kleur {kleur!r}. Kies uit: {', '.join(P.DROPZONE_TAG)}.")
    return P.DROPZONE_TAG[kleur]


def naar_dropzone(kleur, droog=False):
    """naar_tag() voor de tag van 'kleur'."""
    return naar_tag(_tag_van(kleur), droog)


def omdraaien():
    """Een halve draai op de plaats, op tijd (TAG_KEER_S), zodat het bakje naar de dropzone wijst."""
    _gang("draaien", P.CMD_RECHTS, P.TAG_KEER_S)


def lossen():
    """Omdraaien (TAG_LOSSEN_OMDRAAIEN) en het bakje leegmaken. Alleen oproepen als naar_tag() True gaf."""
    from legen import legen
    print("LOSSEN: " + ("omdraaien en " if P.TAG_LOSSEN_OMDRAAIEN else "") + "het bakje leegmaken.", flush=True)
    try:
        if P.TAG_LOSSEN_OMDRAAIEN:
            omdraaien()
        legen()
    finally:
        _veilig_stil()


def naar_tag_en_lossen(nummer):
    """Ga naar tag 'nummer' en los daar precies 1 keer. True = gelost. Niet aangekomen, of een tag zonder dropzone: niet lossen, False.
    Gaat het lossen halverwege mis, dan probeert hij het niet opnieuw: de fout stopt het script."""
    if not naar_tag(nummer):
        print("Niet aangekomen: hij lost niet.", flush=True)
        return False
    if nummer not in P.DROPZONE_TAG.values():
        print(f"Tag {nummer} heeft geen dropzone: hij stopt hier en lost niet.", flush=True)
        return False
    lossen()
    print("GELOST: hij staat stil.", flush=True)
    return True


def naar_dropzone_en_lossen(kleur):
    """Voor de hoofdlus, bv. als alle blokjes van 'kleur' gevonden zijn: naar die dropzone en daar lossen. True = gelost."""
    return naar_tag_en_lossen(_tag_van(kleur))


def _graden(x):
    """Hoeveel graden rechts van het midden iets staat dat op x (0 = links, 1 = rechts) in beeld is."""
    return math.degrees(math.atan((2 * x - 1) * math.tan(math.radians(P.CAMERA_BEELDHOEK / 2))))


def blokje_cm(y):
    """Van hoe dicht tot hoe ver (cm van de camera) een blokje kan liggen dat op hoogte y in beeld staat (0 = boven, 1 = onder)."""
    (y1, d1), (y2, d2) = P.ZICHT_DICHT, P.ZICHT_VER
    midden = max(0.0, d1 + (y - y1) * (d2 - d1) / (y2 - y1)) * 100   # vanaf het midden van de Bittle
    return tuple(max(0.0, midden * (1 + fout) - P.OPRUIM_CAMERA_VOOR_CM) for fout in (-P.OPRUIM_SCHAT_MARGE, P.OPRUIM_SCHAT_MARGE))


def kan_in_dropzone_liggen(blokje, dicht, ver, tag, afstand):
    """Kan een blokje in richting 'blokje', tussen 'dicht' en 'ver' cm, binnen OPRUIM_DROPZONE_CM van de tag liggen? blokje en tag = graden
    rechts van recht vooruit; afstand = cm tot de tag. 1 mogelijke plek is genoeg."""
    verschil = math.radians(blokje - tag)
    plek = min(max(afstand * math.cos(verschil), dicht), ver)
    return math.hypot(afstand * math.cos(verschil) - plek, afstand * math.sin(verschil)) <= P.OPRUIM_DROPZONE_CM


def ligt_bij_dropzone(kleur, midden):
    """Voor opruimen.py: hij ziet een blokje van 'kleur' op midden = (x, y) in beeld. Ligt het al in de dropzone? Hij zoekt daarvoor de tag van
    die kleur, ook met de arm naar links en rechts. Tag niet te zien = False."""
    doel, kant = _tag_van(kleur), robot.naderen_instellingen()["arm_richting"]   # + graden van joint 0 = kant x rechts
    _taghouding()
    try:
        for hoek in P.OPRUIM_KIJK_HOEKEN:
            robot.stuur(f"i {P.NEK} {hoek}", P.ZOEK_ARM_WACHT)
            beeld = robot.foto(bewaar=False, na=time.time(), meld=False)
            tags = zoek_tags(beeld)
            robot.toon_live(teken(beeld, tags, doel))
            tag = next((t for t in tags if t.id == doel), None)
            if tag is not None:
                afstand = P.TAG_GROOTTE_CM * P.TAG_BEELD_BREEDTE / 2 / math.tan(math.radians(P.CAMERA_BEELDHOEK / 2)) / tag.breedte
                al_goed = kan_in_dropzone_liggen(_graden(midden[0]), *blokje_cm(midden[1]), hoek * kant + _graden(tag.x), afstand)
                print(f"Tag {doel} staat op ongeveer {afstand:.0f} cm: het blokje ligt {'waarschijnlijk al in' if al_goed else 'niet in'} de dropzone.", flush=True)
                return al_goed
        return False
    finally:
        robot.stuur(f"i {P.NEK} 0", P.ZOEK_ARM_WACHT)


def wandel_weg(seconden):
    """Voor opruimen.py: na het lossen rechtdoor, weg van de dropzone (die ligt dan achter hem)."""
    robot.rechtstaan()
    _gang("wandelen", P.CMD_VOORUIT, seconden)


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


def test_ga_naar_tag(nummer=None):
    """g: ga naar een tag en los daar. nummer None = vragen."""
    while True:
        while nummer not in P.TAG_VOLGORDE:
            if nummer is not None:
                print(f"  Die tag ken ik niet. Kies uit: {', '.join(map(str, P.TAG_VOLGORDE))}.", flush=True)
            nummer = _getal(f"Naar welke tag? ({', '.join(f'{n} = {_naam(n)}' for n in P.TAG_VOLGORDE)}). Hij vertrekt meteen")
        nummer = int(nummer)
        print(f"Resultaat: {'gelost' if naar_tag_en_lossen(nummer) else 'NIET gelost'}.", flush=True)
        if not _ja("Nog een keer?"):
            return
        nummer = None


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
    if len(sys.argv) == 3 and sys.argv[1] == "--tag":
        if not sys.argv[2].isdigit():
            raise SystemExit("Gebruik: python naar_dropzone.py --tag 2")
        naar_tag_en_lossen(int(sys.argv[2]))
        return
    testen = {"a": test_camera, "b": lambda: test_rijden(True), "c": lambda: test_rijden(False), "g": test_ga_naar_tag, "o": test_omdraaien, "e": test_cyclus}
    while True:
        keuze = robot.vraag("a = camera stil meten, b = droogtest (beweegt niet), c = naar een tag wandelen, g = ga naar een tag en los, "
                            "o = omdraaien afstellen, e = volledige cyclus: a/b/c/g/o/e, of typ meteen: ga naar tag 2").strip().lower()
        if keuze in testen:
            return testen[keuze]()
        opdracht = re.fullmatch(r"(?:ga naar )?tag (\d+)", keuze)
        if opdracht:
            return test_ga_naar_tag(int(opdracht.group(1)))
        print("  Typ a, b, c, g, o of e, of bv. ga naar tag 2.", flush=True)


if __name__ == "__main__":
    main()
