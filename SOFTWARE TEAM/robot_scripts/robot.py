"""
robot.py  -  de enige verbinding met de robot en de camera voor alle scripts
============================================================================
Scripts starten vanuit het control panel (tabblad Python scripts, ▶ Run). Het paneel geeft zijn adres mee in
PANEEL_URL. De Bluetooth-verbinding zit in het tabblad Robot, de camera in het tabblad Camera: scripts maken dus nooit
zelf een Bluetooth- of cameraverbinding, alles loopt via het paneel.

Bewegen
  rechtstaan()          kup, wacht tot hij staat
  zoekhouding()         rechtstaan + arm naar ZOEK_ARMHOEK (camera kijkt schuin naar de mat)
  stil()                kbalance (stilstaan)
  vooruit(seconden)     wandelen, daarna stil()
  draai_links(seconden) draaien op de plaats, daarna stil()
  draai_rechts(seconden)
  zitten()              de Petoi-skill uit parameters.ZIT_SKILL
  skill(naam, wacht)    een ingebouwde Petoi-skill uit petoi_skills.json, bv. "sit" of "ksit"
  stuur(cmd, wacht=0)   1 los OpenCat-commando (bv. "i 2 40"), daarna 'wacht' seconden wachten

Lezen
  lees_hoeken()         lijst van 16 servohoeken (index = servonummer), zoals de Bittle ze meldt na "j"
  klauwhoek()           de hoek van de klauw (joint 2)
  foto(bewaar=None)     een foto van de camera als OpenCV-beeld (BGR); bewaard in fotos/ (bewaar=False: niet)
  kleurgrenzen()        de HSV-grenzen van de schuifjes in het tabblad Camera, op dit moment
  zoekinstellingen()    alle schuifjes van Zoekhouding en zones (kijkzone, scheiding ver/dicht, min. oppervlak, ruisfilter)
  kijkzone()            deel van het beeld (onder->boven) dat doorzocht wordt, zoals het schuifje nu staat
  camera_instellen(**w) camera aanpassen, bv. brightness=1, aec=0, aec_value=300, awb=0
                        (opgeslagen waarden: P.CAMERA_INSTELLINGEN; het paneel zet ze terug bij Connect)

Paneel
  toon(beeld)           een afbeelding tonen in OUTPUT (OpenCV-beeld, JPEG/PNG-bytes of bestandspad)
  toon_live(beeld)      vervangt het live beeld boven OUTPUT (voor lussen)
  vraag(tekst)          wacht op een antwoord dat je typt in het invoerveld onder OUTPUT

  controleer(robot, camera)   stopt met een duidelijke uitleg als wat het script nodig heeft niet verbonden is

Dit is een hulpbestand, geen script: het staat niet in de lijst van het paneel.
"""
import json
import os
import time
import urllib.error
import urllib.request

import parameters as P

PANEEL = os.environ.get("PANEEL_URL", "http://127.0.0.1:8765")


# ------------------------------------------------------------------ verbinding met het paneel
def _verzoek(pad, data=None, ruw=None, type="application/json"):
    """Praat met het paneel. data = JSON-bericht (POST), ruw = bytes (POST). Geeft de bytes van het antwoord."""
    if ruw is not None:
        inhoud = ruw
    elif data is not None:
        inhoud = json.dumps(data).encode()
    else:
        inhoud = None
    verzoek = urllib.request.Request(PANEEL + pad, method="GET" if inhoud is None else "POST", data=inhoud,
                                     headers={"Content-Type": type})
    try:
        with urllib.request.urlopen(verzoek, timeout=P.PANEEL_TIMEOUT) as antwoord:
            return antwoord.read()
    except urllib.error.HTTPError as fout:
        try:
            uitleg = json.loads(fout.read()).get("detail", "")
        except ValueError:
            uitleg = ""
        raise SystemExit(f"Paneel: {uitleg or fout}")
    except urllib.error.URLError:
        raise SystemExit(f"Het bedieningspaneel antwoordt niet op {PANEEL}. Start het met 'Start control panel.cmd'.")


def _vraag(pad, data=None):
    return json.loads(_verzoek(pad, data))


def controleer(robot=True, camera=False):
    """Stopt met een duidelijke uitleg als de robot of de camera niet verbonden is."""
    status = _vraag("/api/main")
    if robot and not status["robot_connected"]:
        raise SystemExit("Eerst tabblad Robot > Connect Bittle, en dan opnieuw ▶.")
    if camera and not status["camera"]:
        raise SystemExit("Eerst tabblad Camera > Connect, en dan opnieuw ▶.")


# ------------------------------------------------------------------ bewegen
def stuur(cmd, wacht=0.0):
    """Stuur 1 OpenCat-commando en wacht daarna 'wacht' seconden."""
    print("  >", cmd, flush=True)
    _vraag("/api/robot/send", {"command": cmd})
    if wacht:
        time.sleep(wacht)


def rechtstaan():
    """Laat de Bittle rechtstaan (kup) en wacht tot hij staat."""
    stuur(P.CMD_RECHT, P.WACHT_NA_KUP)


def zoekhouding():
    """Rechtstaan met de arm op P.ZOEK_ARMHOEK: de camera kijkt schuin naar de mat vóór de robot.
    Gebruikt de schuifwaarde van het paneel als die er is (tabblad Camera > Zoekhouding), anders P.ZOEK_ARMHOEK."""
    rechtstaan()
    stuur(f"i {P.ARM} {_vraag('/api/zoek')['arm']}", P.ZOEK_ARM_WACHT)


def stil():
    """Laat de Bittle stilstaan (kbalance)."""
    stuur(P.CMD_STIL, P.PAUZE_NA_STOP)


def _gang(cmd, seconden):
    stuur(cmd, max(0.0, float(seconden)))
    stil()


def vooruit(seconden):
    """Wandel 'seconden' seconden vooruit en blijf dan stilstaan."""
    _gang(P.CMD_VOORUIT, seconden)


def draai_links(seconden):
    """Draai 'seconden' seconden naar links op de plaats en blijf dan stilstaan."""
    _gang(P.CMD_LINKS, seconden)


def draai_rechts(seconden):
    """Draai 'seconden' seconden naar rechts op de plaats en blijf dan stilstaan."""
    _gang(P.CMD_RECHTS, seconden)


def _skills():
    try:
        with open(P.SKILLS_BESTAND, encoding="utf-8") as bestand:
            return json.load(bestand)["skills"]
    except (OSError, ValueError, KeyError):
        raise SystemExit(f"Kan de Petoi-skills niet lezen uit {P.SKILLS_BESTAND}.")


def skill(naam, wacht=None):
    """Speel een ingebouwde Petoi-skill (naam uit petoi_skills.json, met of zonder voorloop-k: "sit" of "ksit")."""
    lijst = _skills()
    kort = naam if naam in lijst else naam[1:] if naam.startswith("k") and naam[1:] in lijst else None
    if kort is None:
        raise SystemExit(f"Onbekende skill '{naam}'. Kies uit: {', '.join(sorted(lijst))}.")
    stuur("k" + kort, P.SKILL_WACHT if wacht is None else wacht)


def zitten():
    """Laat de Bittle zitten."""
    skill(P.ZIT_SKILL, P.ZIT_WACHT)


# ------------------------------------------------------------------ lezen
def lees_hoeken():
    """De 16 servohoeken (lijst, index = servonummer), zoals de Bittle ze meldt na P.HOEKEN_CMD."""
    voor = _vraag("/api/robot/joints")["n"]
    stuur(P.HOEKEN_CMD)
    einde = time.time() + P.HOEKEN_WACHT
    while time.time() < einde:
        nu = _vraag("/api/robot/joints")
        if nu["n"] > voor:
            return nu["angles"]
        time.sleep(0.1)
    raise SystemExit(f"De Bittle antwoordde niet op '{P.HOEKEN_CMD}' binnen {P.HOEKEN_WACHT:g} s.")


def klauwhoek():
    """De hoek van de klauw in graden."""
    return lees_hoeken()[P.KLAUW_JOINT]


def foto(bewaar=None):
    """Neem een foto met de camera uit het tabblad Camera. Geeft een OpenCV-beeld (BGR).
    Bewaard in fotos/ als P.FOTO_BEWAREN, tenzij bewaar=False (voor scripts die veel foto's na elkaar nemen)."""
    import cv2
    import numpy
    jpeg = _verzoek("/api/camera/photo")
    if P.FOTO_BEWAREN if bewaar is None else bewaar:
        os.makedirs(P.FOTO_MAP, exist_ok=True)
        pad = os.path.join(P.FOTO_MAP, time.strftime("foto_%Y%m%d_%H%M%S.jpg"))
        with open(pad, "wb") as bestand:
            bestand.write(jpeg)
    beeld = cv2.imdecode(numpy.frombuffer(jpeg, numpy.uint8), cv2.IMREAD_COLOR)
    if beeld is None:
        raise SystemExit("De camera stuurde geen bruikbare foto.")
    return beeld


def camera_instellen(**waarden):
    """Stel de camera in, bv. camera_instellen(brightness=1, aec=0, aec_value=300).
    Namen: brightness, contrast, saturation, ae_level (-2..2), aec, awb (0/1), aec_value (0..1200)."""
    controleer(robot=False, camera=True)
    _vraag("/api/camera/control", {"settings": waarden})


# ------------------------------------------------------------------ paneel
def toon(beeld):
    """Toon een afbeelding in OUTPUT: OpenCV-beeld, JPEG/PNG-bytes of het pad naar een afbeelding."""
    if isinstance(beeld, (str, os.PathLike)):
        with open(beeld, "rb") as bestand:
            data = bestand.read()
    elif isinstance(beeld, (bytes, bytearray)):
        data = bytes(beeld)
    else:
        import cv2
        gelukt, gecodeerd = cv2.imencode(".jpg", beeld)
        if not gelukt:
            raise SystemExit("toon(): dit beeld kan niet getoond worden.")
        data = gecodeerd.tobytes()
    if len(data) > P.BEELD_MAX_BYTES:
        raise SystemExit(f"toon(): de afbeelding is groter dan {P.BEELD_MAX_BYTES} bytes.")
    _verzoek("/api/main/image", ruw=data, type="application/octet-stream")


def toon_live(beeld):
    """Vervang het live beeld boven OUTPUT (voor een lus: elke aanroep vervangt de vorige, er komt geen regel bij)."""
    import cv2
    gelukt, gecodeerd = cv2.imencode(".jpg", beeld)
    if not gelukt:
        raise SystemExit("toon_live(): dit beeld kan niet getoond worden.")
    _verzoek("/api/main/live", ruw=gecodeerd.tobytes(), type="application/octet-stream")


def kleurgrenzen():
    """De HSV-grenzen zoals de schuifjes ze nu hebben: {kleur: [((h,s,v min), (h,s,v max)), ...]}.
    Opgeslagen waarden: P.KLEURGRENZEN."""
    return {kleur: [(tuple(laag), tuple(hoog)) for laag, hoog in stukken]
            for kleur, stukken in _vraag("/api/kleur/grenzen")["limits"].items()}


def zoekinstellingen():
    """Alle schuifjes van het blok Zoekhouding en zones, zoals ze nu staan:
    {arm, zone, scheiding, min_ver, min_dicht, soepeler, erode, dilateer, ver_erode, masker}.
    Opgeslagen waarden: P.ZOEK_ARMHOEK, KIJKZONE, ZONE_SCHEIDING, MIN_OPPERVLAK_VER, MIN_OPPERVLAK_DICHT, VER_SOEPELER,
    RUIS_ERODE, RUIS_DILATEER, RUIS_VER_ERODE, MASKER_TOON."""
    return _vraag("/api/zoek")


def kijkzone():
    """Het deel van het beeld dat doorzocht wordt (0-1, van onder naar boven), zoals het schuifje nu staat.
    Opgeslagen waarde: P.KIJKZONE."""
    return float(zoekinstellingen()["zone"])


def vraag(tekst, tussendoor=None):
    """Stel een vraag in OUTPUT en wacht op het antwoord dat je typt in het invoerveld eronder. Geeft de tekst terug.
    tussendoor: functie die tijdens het wachten telkens wordt aangeroepen (bv. om een live beeld te verversen)."""
    nummer = _vraag("/api/main/ask", {"text": tekst})["id"]
    while True:
        antwoord = _vraag(f"/api/main/answer?id={nummer}")
        if antwoord["answered"]:
            return antwoord["answer"]
        if tussendoor is not None:
            tussendoor()
        time.sleep(P.VRAAG_POLL)
