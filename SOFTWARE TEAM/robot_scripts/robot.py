"""
robot.py  -  de enige verbinding met de robot en de camera voor alle scripts
============================================================================
Scripts starten vanuit het control panel (tabblad Python scripts, ▶ Run). Het paneel geeft zijn adres mee in
PANEEL_URL. De Bluetooth-verbinding zit in het tabblad Robot, de camera in het tabblad Camera: scripts maken dus nooit
zelf een Bluetooth- of cameraverbinding, alles loopt via het paneel.

Gyro (auto-balance) per handeling: elke functie hieronder zet eerst zelf de juiste stand (P.GYRO_PER_ACTIE, live uit tabblad Robot >
  Gyro per handeling), stuurt het commando altijd en print "gyro aan (naar_bakje)" in OUTPUT.
  gyro(aan, reden)      de gyro ZEKER aan (gB) of uit (gb) zetten, het commando gaat ALTIJD; wacht P.GYRO_WISSEL_PAUZE
  gyro_voor(actie)      de stand voor een handeling: wandelen, draaien, grijpen, stilstaan, rondkijken, naar_bakje, legen
  gyro_stand()          True/False/None: staat de gyro nu aan, uit, of onbekend
  gyro_instellingen()   {actie: True/False} zoals het paneel ze nu heeft

Bewegen
  rechtstaan()          kup, wacht tot hij staat
  zoekhouding()         rechtstaan + arm naar ZOEK_ARMHOEK (camera kijkt schuin naar de mat)
  naderhouding()        rechtstaan + arm naar NADER_ARMHOEK (lager: de camera ziet een blokje vlak voor de klauw)
  zie_blokje(kleur)     foto + zoek_blokje: Zicht met alles waarop nader_blokje beslist (ook voor het beeld en de uitleg)
  nader_blokje(kleur, zicht=None)   te ver weg (onderrand boven de DOELLIJN) en recht voor hem: een stukje vooruit wandelen (de arm blijft staan);
                        geeft Volg(richting, op_lijn, afstand, onderrand, vooruit).
  grijpklaar(stand)     True als het blokje in het midden ligt en de onderrand op de doellijn (binnen de marge)
  kijkhouding()         alleen de arm naar NADER_ARMHOEK (zonder kup), voor een robot die al recht staat
  doelvak(w)            het DOELVAK (links, boven, rechts, onder, fracties); het MIDDELPUNT van het blokje moet erin liggen (grijpklaar)
  doelvak_hint(stand, kleur, w)   None als het goed ligt, anders "meer naar links/rechts", "dichterbij", "verder weg"
  doelvak_regel(zicht, stand)     regel voor OUTPUT: middelpunt van blokje en vak in pixels, verschil en hint
  stil()                kbalance (stilstaan)
  vooruit(seconden)     wandelen, daarna stil()
  achteruit(seconden)   achteruit wandelen, daarna stil()
  start_lopen(cmd) / stop_lopen()   doorlopend wandelen en bijsturen (naderen.py)
  lichaam_schuiven(graden) / lichaam_terug() / lichaam_vergeet() / LICHAAM_SCHUIF   het lichaam voor of achter schuiven door de schouders (joints 8-11)
                        gelijk te verzetten, de voeten blijven staan; de graden tellen mee in elk grijpframe (blijven staan tijdens het grijpen)
  naderen_instellingen()  schuifjes van zoeken/naderen.py (stapjes, maximale tijd)
  draai_links(seconden) draaien op de plaats, daarna stil()
  draai_rechts(seconden)
  zitten()              de Petoi-skill uit parameters.ZIT_SKILL
  legen_instellingen()  keuzelijst en schuifjes van legen/legen.py (zitten, schudden, houden)
  draai_instellingen()  schuifjes van zoeken/draai_naar_blokje.py (stap, middenzone, pogingen)
  skill(naam, wacht)    een ingebouwde Petoi-skill uit petoi_skills.json, bv. "sit" of "ksit"
  grijp_beweging(manier=None)  de grijpbeweging: originele kpickD ("skill") of de eigen, instelbare versie ("eigen"),
                        volgens P.GRIJP_MANIER. grijp_instellingen() geeft de schuifjes van tabblad Camera > Grijpbeweging;
                        grijp_fase_zakken / _klauw_dicht / _controle / _rechtstaan zijn de 4 fases apart (stapmodus);
                        grijp_origineel() en grijp_frame_sturen(hoeken, wacht) zijn de losse stukken
                        grijpen.py gebruikt ook grijp_fase_naar_voor (schouders GRIJP_NAAR_VOOR graden: lichaam schuift naar voren), grijp_fase_optillen
                        (frame 4), grijp_fase_neer (nieuwe poging) en grijp_fase_terug (weer normaal), met grijp_fase_rechtstaan(opgetild=True)
  stuur_stil(cmd)       idem, maar zonder te printen (veel kleine stapjes na elkaar)
  q_zwaai / q_wacht / q_sturen   taakwachtrij van de firmware (q): 1 zwaai = 1 q-commando met zachte start en stop, de Bittle doet zelf de timing
  beweeg(doelen, van, snelheid)   terugval zonder q: arm en/of klauw vloeiend met tussenstappen vanuit Python
  wacht_klaar()         wacht tot alle commando's die het paneel kreeg echt bij de Bittle zijn aangekomen (wachtrij leeg)
  stuur(cmd, wacht=0)   1 los OpenCat-commando (bv. "i 2 40"), daarna 'wacht' seconden wachten
  BLOKJES_IN_BAKJE, bakje_plus(), bakje_leeg()   teller van de blokjes in het bakje (+1 na een geslaagde keer, 0 na legen)

Lezen
  lees_hoeken()         lijst van 16 servohoeken (index = servonummer), zoals de Bittle ze meldt na "j"
                        lees_hoeken(cmd, terugval=True): wacht eerst tot de wachtrij leeg is, probeert 2 keer en stopt NOOIT (valt terug op de laatst
                        gestuurde hoeken); voor als er een blokje in de klauw zit
  laatste_hoek(joint)   de laatste hoek die stuur() voor die joint stuurde (None = nog niets), zonder "j"
  klauwhoek()           de hoek van de klauw (joint 2), zoals "j" hem meldt = de laatst BEVOLEN hoek
  ruw_antwoord(cmd, wacht)  stuurt cmd en geeft de ruwe tekst terug die de Bittle in 'wacht' s terugstuurde (bv. de f-stroom)
  verbinding()          "ble" of "serial": hoe het tabblad Robot met de Bittle verbonden is (f-rijen komen alleen via serial)
  foto(bewaar=None, na=None)  het nieuwste beeld van de stream van het paneel als OpenCV-beeld (BGR); bewaard in fotos/ (bewaar=False: niet).
                        na=tijdstip: het eerste beeld dat NA dat moment binnenkwam. beeld_info() = leeftijd, fps en bron van het laatste beeld.
                        robot.py leest die stream zelf in de achtergrond (P.BEELD_STREAM): een foto ligt meteen klaar, elke foto() is een nieuw beeld.
  kleurgrenzen()        de HSV-grenzen van de schuifjes in het tabblad Camera, op dit moment
  zoekinstellingen()    alle schuifjes van Zoekhouding en zones (kijkzone, scheiding ver/dicht, min. oppervlak, ruisfilter)
  zoek_instellen(**w)   zet schuifjes van Zoekhouding en zones (bv. doellijn=0.77); Opslaan in het paneel zet ze in parameters.py
  kijkzone()            deel van het beeld (onder->boven) dat doorzocht wordt, zoals het schuifje nu staat
  camera_instellen(**w) camera aanpassen, bv. brightness=1, aec=0, aec_value=300, awb=0
                        (opgeslagen waarden: P.CAMERA_INSTELLINGEN; het paneel zet ze terug bij Connect)

Paneel
  toon(beeld)           een afbeelding tonen in OUTPUT (OpenCV-beeld, JPEG/PNG-bytes of bestandspad)
  toon_live(beeld)      vervangt het live beeld boven OUTPUT (voor lussen); gaat in de achtergrond, de lus wacht er niet op (P.LIVE_ACHTERGROND)
  vraag(tekst)          wacht op een antwoord dat je typt in het invoerveld onder OUTPUT

  controleer(robot, camera)   stopt met een duidelijke uitleg als wat het script nodig heeft niet verbonden is

Dit is een hulpbestand, geen script: het staat niet in de lijst van het paneel.
"""
import atexit
import http.client
import json
import os
import threading
import time
from collections import namedtuple
import urllib.parse

import parameters as P

PANEEL = os.environ.get("PANEEL_URL", "http://127.0.0.1:8765")

BLOKJES_IN_BAKJE = 0   # teller: +1 na elke geslaagde grijpen_naar_bakje, 0 na legen. Leeft zolang het script draait.


def bakje_plus():
    """Een blokje meer in het bakje: teller +1, print hem en geef hem terug."""
    global BLOKJES_IN_BAKJE
    BLOKJES_IN_BAKJE += 1
    print(f"BLOKJES_IN_BAKJE = {BLOKJES_IN_BAKJE}", flush=True)
    return BLOKJES_IN_BAKJE


def bakje_leeg():
    """Het bakje is leeg gemaakt: teller op 0, print hem."""
    global BLOKJES_IN_BAKJE
    BLOKJES_IN_BAKJE = 0
    print(f"BLOKJES_IN_BAKJE = {BLOKJES_IN_BAKJE} (bakje leeg)", flush=True)


# ------------------------------------------------------------------ verbinding met het paneel
_ADRES = urllib.parse.urlsplit(PANEEL)
_HOST, _POORT, _BASIS = _ADRES.hostname or "127.0.0.1", _ADRES.port or 80, _ADRES.path.rstrip("/")
_DRAAD = threading.local()   # per thread 1 blijvende verbinding met het paneel (de waakhond en toon_live praten vanuit een eigen thread)
_NIET_BEREIKT = f"Het bedieningspaneel antwoordt niet op {PANEEL}. Start het met 'Start control panel.cmd'."


def _verbinding():
    """De blijvende verbinding van deze thread met het paneel; een nieuwe als ze er nog niet is of P.PANEEL_HOUD_OPEN s niet gebruikt werd
    (het paneel sluit een stille verbinding zelf na 5 s)."""
    verbinding = getattr(_DRAAD, "verbinding", None)
    if verbinding is not None and time.monotonic() - _DRAAD.gebruikt > P.PANEEL_HOUD_OPEN:
        verbinding.close()
        verbinding = None
    if verbinding is None:
        verbinding = _DRAAD.verbinding = http.client.HTTPConnection(_HOST, _POORT, timeout=P.PANEEL_TIMEOUT)
    return verbinding


def _verzoek(pad, data=None, ruw=None, type="application/json", kop=None):
    """Praat met het paneel. data = JSON-bericht (POST), ruw = bytes (POST). Geeft de bytes van het antwoord.
    kop = een dict: de kopregels van het antwoord komen erin (voor foto()).
    De verbinding blijft open voor het volgende verzoek: geen nieuwe verbinding per verzoek (dat maakte elk beeld trager)."""
    if ruw is not None:
        inhoud = ruw
    elif data is not None:
        inhoud = json.dumps(data).encode()
    else:
        inhoud = None
    for poging in (1, 2):
        verbinding = _verbinding()
        hergebruikt = verbinding.sock is not None
        try:
            verbinding.request("GET" if inhoud is None else "POST", _BASIS + pad, body=inhoud, headers={"Content-Type": type})
            antwoord = verbinding.getresponse()
            body = antwoord.read()
        except (http.client.HTTPException, ConnectionError):
            verbinding.close()
            if hergebruikt and poging == 1:
                continue   # het paneel had de oude verbinding net gesloten: 1 keer opnieuw met een verse
            raise SystemExit(_NIET_BEREIKT)
        except OSError:
            verbinding.close()
            raise SystemExit(_NIET_BEREIKT)
        _DRAAD.gebruikt = time.monotonic()
        if antwoord.will_close:
            verbinding.close()
        if antwoord.status >= 400:
            try:
                uitleg = json.loads(body).get("detail", "")
            except (ValueError, AttributeError):
                uitleg = ""
            raise SystemExit(f"Paneel: {uitleg or f'HTTP Error {antwoord.status}: {antwoord.reason}'}")
        if kop is not None:
            kop.update(antwoord.getheaders())
        return body


# Schuifwaarden die een lus bij elk beeld vraagt: P.INSTELLINGEN_VERS s onthouden. Een POST naar zo'n adres (bv. zoek_instellen) wist ze.
_VERS_PADEN = ("/api/zoek", "/api/kleur/grenzen", "/api/nader", "/api/draai", "/api/grijp", "/api/legen", "/api/gyro")
_VERS = {}   # pad -> (time.monotonic(), bytes van het antwoord)


def _vraag(pad, data=None):
    if data is not None:
        if pad.startswith(_VERS_PADEN):
            _VERS.clear()
        return json.loads(_verzoek(pad, data))
    if pad in _VERS_PADEN and P.INSTELLINGEN_VERS > 0:
        bewaard = _VERS.get(pad)
        if bewaard is None or time.monotonic() - bewaard[0] >= P.INSTELLINGEN_VERS:
            bewaard = _VERS[pad] = (time.monotonic(), _verzoek(pad))
        return json.loads(bewaard[1])   # telkens een nieuwe dict: wie hem aanpast, verandert de bewaarde niet
    return json.loads(_verzoek(pad))


def controleer(robot=True, camera=False):
    """Stopt met een duidelijke uitleg als de robot of de camera niet verbonden is."""
    status = _vraag("/api/main")
    if robot and not status["robot_connected"]:
        raise SystemExit("Eerst tabblad Robot > Connect Bittle, en dan opnieuw ▶.")
    if camera and not status["camera"]:
        raise SystemExit("Eerst tabblad Camera > Connect, en dan opnieuw ▶.")


# ------------------------------------------------------------------ bewegen
LAATSTE_HOEK = {}   # {joint: hoek}: de laatste hoek die stuur() per joint bevolen heeft ("i 1 0 2 2" en "#pose 8 30 ...")


def _onthoud(cmd):
    """Onthoud de hoeken uit een "i"- of "#pose"-commando (paren joint hoek)."""
    delen = cmd.split()
    if delen and delen[0] in ("i", "#pose"):
        for joint, hoek in zip(delen[1::2], delen[2::2]):
            try:
                LAATSTE_HOEK[int(joint)] = int(float(hoek))
            except ValueError:
                pass


def laatste_hoek(joint):
    """De laatste hoek die dit script voor 'joint' stuurde (bv. laatste_hoek(P.ARM)), of None als er nog niets gestuurd is.
    Zo hoeft naar_bakje() de armhoek niet met 'j' te vragen terwijl er nog commando's in de wachtrij staan."""
    return LAATSTE_HOEK.get(joint)


def stuur(cmd, wacht=0.0):
    """Stuur 1 OpenCat-commando en wacht daarna 'wacht' seconden."""
    print("  >", cmd, flush=True)
    _vraag("/api/robot/send", {"command": cmd})
    _onthoud(cmd)
    if wacht:
        time.sleep(wacht)


def gyro_stand():
    """True/False: de gyro (auto-balance) van de Bittle staat nu aan/uit, zoals tabblad Robot hem meldt. None = onbekend."""
    return _vraag("/api/main").get("gyro")


def gyro(aan, reden=""):
    """Zet de gyro ZEKER aan (gB) of uit (gb), geen wisselknop. Stuurt het commando ALTIJD, ook als het paneel denkt dat de stand al
    goed is (die onthouden stand klopt niet altijd met de echte Bittle), wacht P.GYRO_WISSEL_PAUZE s en print altijd
    "gyro aan (reden)" in OUTPUT. Geeft altijd True."""
    stuur(P.GYRO_AAN_CMD if aan else P.GYRO_UIT_CMD, P.GYRO_WISSEL_PAUZE)
    print(f"gyro {'aan' if aan else 'uit'}" + (f" ({reden})" if reden else ""), flush=True)
    return True


def gyro_instellingen():
    """De gyro per handeling zoals het tabblad Robot > Gyro per handeling hem nu heeft: {actie: True/False}.
    Opgeslagen waarde: P.GYRO_PER_ACTIE."""
    return _vraag("/api/gyro")


def gyro_voor(actie):
    """Zet de gyro goed voor een handeling (wandelen, draaien, grijpen, stilstaan, rondkijken, naar_bakje, legen), volgens P.GYRO_PER_ACTIE
    (live uit het paneel). Stuurt het gyro-commando altijd (zie gyro()). Een onbekende handeling stopt met een duidelijke melding."""
    stand = gyro_instellingen()
    if actie not in stand:
        raise SystemExit(f"Onbekende handeling {actie!r} voor de gyro. Kies uit: {', '.join(stand)}.")
    return gyro(stand[actie], actie)


def stuur_stil(cmd):
    """Stuur 1 OpenCat-commando zonder het te printen (bv. een lang commando dat je zelf al toont)."""
    _vraag("/api/robot/send", {"command": cmd})
    _onthoud(cmd)


def wacht_klaar():
    """Wacht tot elk commando dat een script aan het paneel gaf ook echt door het tabblad Robot naar de Bittle is geschreven
    (de wachtrij is leeg), en daarna nog P.KLAAR_NAZET s voor de servo's. Een vaste wachttijd weet dat niet. Stopt met een duidelijke
    melding als het na P.KLAAR_TIMEOUT s niet gelukt is (tabblad Robot dicht of verbinding weg)."""
    doel = _vraag("/api/robot/klaar")["sent"]
    einde = time.time() + P.KLAAR_TIMEOUT
    while _vraag("/api/robot/klaar")["done"] < doel:
        if time.time() > einde:
            raise SystemExit(f"De Bittle kreeg de commando's niet binnen {P.KLAAR_TIMEOUT:g} s. Staat tabblad Robot open en verbonden?")
        time.sleep(0.02)
    time.sleep(P.KLAAR_NAZET)


def wacht_klaar_veilig():
    """Zoals wacht_klaar(), maar stopt NOOIT: komt de bevestiging van de Bittle niet binnen P.KLAAR_TIMEOUT s, dan een waarschuwing in OUTPUT
    en het script gaat door (met een blokje in de klauw is stoppen het ergste wat kan). Geeft True (bevestigd) of False (geen bevestiging)."""
    try:
        wacht_klaar()
        return True
    except SystemExit as fout:
        print(f"  Waarschuwing: {fout} Het script gaat door.", flush=True)
        return False


def q_zwaai(joint, van, naar, duur):
    """De zwaai van 'joint' van 'van' naar 'naar' in 'duur' s als sub-commando's voor EEN q-commando: [("i1 -22:182>", 182), ...] (tekst, ms).
    De code rekent zelf uit hoeveel stapjes er in het q-commando passen (P.Q_MAX_TEKENS tekens, met het langste stapje; nooit meer),
    verdeelt de hoeken met zachte start en stop (t*t*(3-2t): klein aan het begin en einde, groot in het midden; het laatste is exact
    'naar') en geeft elk stapje evenveel tijd: duur / aantal. Format volgens docs.petoi.com (nested task queue): "i<joint> <hoek>:<ms>>"."""
    afstand = abs(naar - van)
    for aantal in range(max(1, min(afstand, 60)), 0, -1):
        ms = max(1, int(round(duur * 1000 / aantal)))
        hoeken = [round(van + (naar - van) * _zacht(k / aantal)) for k in range(1, aantal + 1)]
        hoeken[-1] = naar
        subs = [(f"i{joint} {hoek}:{ms}>", ms) for hoek in hoeken]
        if 1 + sum(len(s) for s, _ in subs) <= P.Q_MAX_TEKENS:
            return subs
    raise SystemExit(f"Zelfs 1 stapje past niet in {P.Q_MAX_TEKENS} tekens.")

def q_wacht(joint, hoek, ms):
    """1 sub-commando dat de joint naar 'hoek' zet en daarna 'ms' ms wacht (klauw open/dicht, of de pauze boven het bakje)."""
    return (f"i{joint} {hoek}:{int(ms)}>", int(ms))


def q_commandos(subs, max_tekens=None):
    """Knip een lijst sub-commando's in q-commando's van hoogstens max_tekens (standaard P.Q_MAX_TEKENS): [(tekst, duur_s), ...]."""
    max_tekens = max_tekens or P.Q_MAX_TEKENS
    stukken, tekst, ms = [], "q", 0
    for sub, wacht in subs:
        if len(sub) + 1 > max_tekens:
            raise SystemExit(f"Het sub-commando {sub!r} past niet in {max_tekens} tekens.")
        if len(tekst) + len(sub) > max_tekens:
            stukken.append((tekst, ms / 1000))
            tekst, ms = "q", 0
        tekst, ms = tekst + sub, ms + wacht
    if ms or tekst != "q":
        stukken.append((tekst, ms / 1000))
    return stukken


def q_sturen(subs):
    """Stuur de sub-commando's als q-commando('s') en wacht tot de Bittle ze heeft uitgevoerd: per stuk wacht_klaar() en dan de rest van
    de som van de ':ms'-wachttijden (de Bittle doet de timing zelf). Geeft het aantal q-commando's."""
    stukken = q_commandos(subs)
    for tekst, duur in stukken:
        begin = time.time()
        stuur(tekst)
        wacht_klaar_veilig()   # geen bevestiging: waarschuwen en toch de rest van de duur afwachten, nooit stoppen
        rest = begin + duur - time.time()
        if rest > 0:
            time.sleep(rest)
    return len(stukken)


def _zacht(t):
    """Zacht starten en stoppen (smoothstep): 0 -> 1 voor t van 0 tot 1."""
    return t * t * (3 - 2 * t)


def beweeg(doelen, van, snelheid):
    """Terugval zonder q, zoals archive/v1/arm.py beweeg(): in 1 vloeiende beweging naar {joint: hoek} vanaf {joint: hoek} 'van', met
    'snelheid' graden per seconde voor het joint dat het verst moet (de rest komt gelijktijdig aan), zacht starten en stoppen
    (t*t*(3-2t)). Per tik (P.ARM_ZWAAI_TIK s) gaat 1 commando met alle joints ("i 1 180 2 40"); de arm blijft binnen -90..180 en de nek
    (joint 0) wordt nooit gestuurd. Het laatste commando is exact de doelhoek; daarna wacht_klaar(). Geeft {"duur", "commandos"}."""
    doelen = {j: a for j, a in doelen.items() if j != P.NEK}
    if P.ARM in doelen:
        doelen[P.ARM] = max(-90, min(180, doelen[P.ARM]))
    joints = sorted(doelen)
    if not joints:
        return {"duur": 0.0, "commandos": 0}
    duur = max(abs(doelen[j] - van.get(j, 0)) for j in joints) / max(snelheid, 1)
    stuur_hoeken = lambda hoeken: stuur_stil("i " + " ".join(f"{j} {hoeken[j]}" for j in joints))
    start, laatste, aantal = time.perf_counter(), None, 0
    while duur > 0:
        t = (time.perf_counter() - start) / duur
        if t >= 1.0:
            break
        f = _zacht(t)
        hoeken = {j: round(van.get(j, 0) + (doelen[j] - van.get(j, 0)) * f) for j in joints}
        if hoeken != laatste:
            stuur_hoeken(hoeken)
            laatste, aantal = hoeken, aantal + 1
        time.sleep(P.ARM_ZWAAI_TIK)
    stuur_hoeken({j: round(doelen[j]) for j in joints})
    gemeten = time.perf_counter() - start
    wacht_klaar_veilig()   # nooit stoppen met een blokje in de klauw
    return {"duur": gemeten, "commandos": aantal + 1}

def rechtstaan():
    """Laat de Bittle rechtstaan (kup) en wacht tot hij staat. Gyro volgens "stilstaan"."""
    gyro_voor("stilstaan")
    stuur(P.CMD_RECHT, P.WACHT_NA_KUP)
    lichaam_vergeet()   # kup zet de schouders weer normaal: een verschuiving van naderen.py is weg


def zoekhouding():
    """Rechtstaan met de arm op P.ZOEK_ARMHOEK: de camera kijkt schuin naar de mat vóór de robot.
    Gebruikt de schuifwaarde van het paneel als die er is (tabblad Camera > Zoekhouding), anders P.ZOEK_ARMHOEK."""
    rechtstaan()
    gyro_voor("rondkijken")
    hoek = _vraag('/api/zoek')['arm']
    stuur(f"i {P.ARM} {hoek}", P.ZOEK_ARM_WACHT)


def kijkhouding(klauw_open=False, klauw_dicht=False):
    """Alleen de arm naar NADER_ARMHOEK (zoals naderhouding(), maar zonder kup): voor een robot die al recht staat. De camera kijkt dan
    zoals vlak voor het grijpen. klauw_open=True: de klauw gaat eerst open (KLAUW_OPEN van de schuifjes), zodat je ziet waar het blokje
    tussen de klauw moet liggen. klauw_dicht=True: de klauw gaat dicht en de gyro staat zoals bij het grijpen, zodat de houding
    dezelfde is als waarmee het DOELVAK is afgesteld (naderen.py en de testmodus van grijpen.py)."""
    gyro_voor("grijpen" if klauw_open or klauw_dicht else "rondkijken")   # open klauw: gyro uit, anders trekt de balans de klauw dicht
    if klauw_open:
        stuur(f"i {P.KLAUW} {grijp_instellingen()['klauw_open']}", P.KLAUW_OPEN_WACHT)
    elif klauw_dicht:
        stuur(f"i {P.KLAUW} {grijp_instellingen()['klauw_dicht']}", P.GRIJP_PAUZE)
    hoek = _vraag('/api/zoek')['nader_arm']
    stuur(f"i {P.ARM} {hoek}", P.ZOEK_ARM_WACHT)


def naderhouding():
    """Rechtstaan met de arm op NADER_ARMHOEK (lager dan ZOEK_ARMHOEK): de camera kijkt schuin naar beneden en een blokje
    vlak voor de klauw is nog in beeld. Gebruikt de schuifwaarde van het paneel (tabblad Camera > Zoekhouding en zones)."""
    rechtstaan()
    gyro_voor("rondkijken")
    hoek = _vraag('/api/zoek')['nader_arm']
    stuur(f"i {P.ARM} {hoek}", P.ZOEK_ARM_WACHT)


Volg = namedtuple("Volg", "richting op_lijn afstand onderrand vooruit midden", defaults=(0.0, None))   # op_lijn: het middelpunt ligt op de hoogte van het DOELVAK; midden = (x, y) van het middelpunt (fracties)
Zicht = namedtuple("Zicht", "kleur beeld w grenzen vlekken vlek richting afstand onderrand midden", defaults=(None,))


def plek_t_o_v_doelvak(y, w):
    """"op" / "te ver" / "te dichtbij": waar de hoogte y (0 = boven, 1 = onder) van het MIDDELPUNT van een blokje ligt ten opzichte van het
    DOELVAK (w = zoekinstellingen(): doelvak_y +- doelvak_h / 2 telt als op). De camera staat vast (arm op NADER_ARMHOEK), dus de plek in het
    beeld is de afstand: een blokje hoger in het beeld ligt verder weg."""
    fout = y - w["doelvak_y"]
    return "op" if abs(fout) <= w["doelvak_h"] / 2 else "te ver" if fout < 0 else "te dichtbij"


def richting_t_o_v_doelvak(x, w):
    """"links" / "midden" / "rechts": waar de x (0 = links, 1 = rechts) van het middelpunt van een blokje ligt ten opzichte van het DOELVAK."""
    fout = x - w["doelvak_x"]
    return "midden" if abs(fout) <= w["doelvak_b"] / 2 else "links" if fout < 0 else "rechts"


def plek_t_o_v_lijn(onderrand, w):   # OUD: de doellijn is vervangen door het DOELVAK (plek_t_o_v_doelvak)
    """"op" / "te ver" / "te dichtbij": waar de onderrand (0 = boven, 1 = onder) van een blokje ligt ten opzichte van de DOELLIJN
    (w = zoekinstellingen(), binnen w['doellijn_marge'] telt als op de lijn). De camera staat vast (arm op NADER_ARMHOEK), dus de plek in het
    beeld is de afstand: een blokje hoger in het beeld ligt verder weg."""
    fout = onderrand - w["doellijn"]
    return "op" if abs(fout) <= w["doellijn_marge"] else "te ver" if fout < 0 else "te dichtbij"


def kies_vlek(vlekken, kleur):
    """De beste vlek van 'kleur' uit zoek_blokje.vind_vlekken: dicht wint boven ver, daarbinnen de grootste. None als er geen is."""
    eigen = [v for v in vlekken if v[0] == kleur]
    return max(eigen, key=lambda v: (v[5] == "dicht", v[3] * v[4])) if eigen else None


def zie_blokje(kleur, beeld=None, na=None):
    """Neem een foto (of gebruik 'beeld') en zoek het blokje van 'kleur' met zoek_blokje.vind_vlekken en de schuifjes van het paneel.
    Geeft Zicht(kleur, beeld, w, grenzen, vlekken, vlek, richting, afstand, onderrand): alles waarop nader_blokje beslist. Teken en print
    uit deze Zicht, dan toont het beeld precies wat de beslissing gebruikt. vlek = de gekozen vlek (dicht wint, dan de grootste)
    of None; richting "links"/"midden"/"rechts"; afstand "dicht"/"ver"; onderrand = onderkant van het kader (0 = boven, 1 = onder).
    De kleur wordt getrimd en in kleine letters gezet; een onbekende kleur stopt met een duidelijke melding (niet stilletjes 'niets gezien')."""
    import sys
    kleurmap = os.path.join(P.MAP, "kleur")
    if kleurmap not in sys.path:
        sys.path.append(kleurmap)
    import zoek_blokje   # pas hier: zoek_blokje importeert zelf robot
    grenzen = kleurgrenzen() or P.KLEURGRENZEN
    naam = str(kleur).strip().lower()
    if naam not in grenzen:
        raise SystemExit(f"Onbekende kleur {kleur!r}. Kies uit: {', '.join(grenzen)}.")
    w = zoekinstellingen()
    if beeld is None:
        beeld = foto(bewaar=False, na=na)   # na = tijdstip: het eerste beeld dat daarna binnenkwam
    hoogte, breedte = beeld.shape[:2]
    vlekken = zoek_blokje.vind_vlekken(beeld, grenzen, w)
    vlek = kies_vlek(vlekken, naam)
    if vlek is None:
        return Zicht(naam, beeld, w, grenzen, vlekken, None, None, None, None)
    _, x, y, b, h, afstand = vlek
    midden = (x + b / 2) / breedte
    mx, my = (x + b / 2) / breedte, (y + h / 2) / hoogte
    return Zicht(naam, beeld, w, grenzen, vlekken, vlek, richting_t_o_v_doelvak(mx, w), afstand, (y + h) / hoogte, (mx, my))


def nader_blokje(kleur, zicht=None, lopen=True):
    """Zoek het blokje van 'kleur' (zie_blokje; geef een Zicht mee als je die al hebt, dan wordt niet nog een foto genomen en beslist hij op
    PRECIES dat resultaat). Ligt het nog te ver (het middelpunt boven het DOELVAK) en recht voor de robot, dan wandelt hij P.NADER_VOORUIT s
    vooruit (de arm blijft op NADER_ARMHOEK). Daarna kun je een nieuwe foto nemen. Roep eerst naderhouding() aan.
    Geeft Volg(richting, op_lijn, afstand, onderrand, vooruit): "links"/"midden"/"rechts" (None = niets gezien), of de onderrand binnen de
    marge van de doellijn ligt, "dicht"/"ver"/None, de onderrand van het kader en hoeveel seconden hij net vooruit liep.
    lopen=False: alleen kijken en beoordelen, hij loopt niet (bv. om te testen terwijl je het blokje met de hand schuift).
    Gebruik grijpklaar() om te weten of hij kan grijpen."""
    z = zicht if zicht is not None else zie_blokje(kleur)
    if z.vlek is None:
        return Volg(None, False, None, None)
    plek = plek_t_o_v_doelvak(z.midden[1], z.w)
    if lopen and plek == "te ver" and z.richting == "midden":
        vooruit(P.NADER_VOORUIT)
        time.sleep(P.NADER_WACHT)
        return Volg(z.richting, False, z.afstand, z.onderrand, P.NADER_VOORUIT, z.midden)
    return Volg(z.richting, plek == "op", z.afstand, z.onderrand, 0.0, z.midden)


def grijpklaar(stand):
    """True als hij kan grijpen: het MIDDELPUNT van het blokje ligt in het DOELVAK (stand = uitvoer van nader_blokje; de schuifjes
    DOELVAK_X/Y/B/H in tabblad Camera > Zoekhouding en zones). Test en naderen gebruiken dezelfde functie."""
    return bool(stand.op_lijn and stand.richting == "midden")


def doelvak(w):
    """Het DOELVAK als fracties van het beeld (links, boven, rechts, onder), uit de schuifjes DOELVAK_X/Y/B/H (w = zoekinstellingen()).
    Het blokje ligt goed als zijn MIDDELPUNT erin ligt (grijpklaar)."""
    return (w["doelvak_x"] - w["doelvak_b"] / 2, w["doelvak_y"] - w["doelvak_h"] / 2,
            w["doelvak_x"] + w["doelvak_b"] / 2, w["doelvak_y"] + w["doelvak_h"] / 2)


def doelvak_hint(stand, kleur, w):
    """None als het blokje goed ligt (precies dan is grijpklaar(stand) True), anders de hint voor de hand die het blokje legt:
    "meer naar links", "meer naar rechts", "dichterbij", "verder weg" (of allebei), of "geen <kleur> blokje gezien".
    'stand' = uitvoer van nader_blokje (lopen=False), w = zoekinstellingen()."""
    if grijpklaar(stand):
        return None
    if stand.richting is None or stand.midden is None:
        return f"geen {kleur} blokje gezien"
    hints = []
    if stand.richting == "links":
        hints.append("meer naar rechts")    # het blokje ligt links in het beeld
    elif stand.richting == "rechts":
        hints.append("meer naar links")
    plek = plek_t_o_v_doelvak(stand.midden[1], w)
    if plek != "op":
        hints.append("dichterbij" if plek == "te ver" else "verder weg")
    return " en ".join(hints)


def doelvak_regel(zicht, stand):
    """De regel voor OUTPUT bij elk beeld: het middelpunt van het blokje en van het DOELVAK in pixels, het verschil, of het blokje deels
    in het vak ligt, en de hint ("ligt goed" als grijpklaar)."""
    hoogte, breedte = zicht.beeld.shape[:2]
    links, boven, rechts, onder = doelvak(zicht.w)
    vak = (round((links + rechts) / 2 * breedte), round((boven + onder) / 2 * hoogte))
    hint = doelvak_hint(stand, zicht.kleur, zicht.w)
    if stand.midden is None:
        return f"vak ({vak[0]},{vak[1]}) px | {hint}"
    blok = (round(stand.midden[0] * breedte), round(stand.midden[1] * hoogte))
    _, x, y, b, h, _ = zicht.vlek
    deels = hint is not None and x < rechts * breedte and x + b > links * breedte and y < onder * hoogte and y + h > boven * hoogte
    return (f"blokje ({blok[0]},{blok[1]}) px | vak ({vak[0]},{vak[1]}) px | verschil ({blok[0] - vak[0]:+d},{blok[1] - vak[1]:+d}) px | "
            + (hint or "ligt goed") + (" (het blokje ligt deels in het vak, maar het middelpunt nog niet)" if deels else ""))

def stil():
    """Laat de Bittle stilstaan (kbalance). Gyro volgens "stilstaan"."""
    gyro_voor("stilstaan")
    stuur(P.CMD_STIL, P.PAUZE_NA_STOP)


def _gang(actie, cmd, seconden):
    gyro_voor(actie)
    stuur(cmd, max(0.0, float(seconden)))
    stil()


def vooruit(seconden):
    """Wandel 'seconden' seconden vooruit en blijf dan stilstaan. Gyro volgens "wandelen", daarna "stilstaan"."""
    _gang("wandelen", P.CMD_VOORUIT, seconden)


def achteruit(seconden):
    """Wandel 'seconden' seconden achteruit en blijf dan stilstaan. Gyro volgens "wandelen", daarna "stilstaan"."""
    _gang("wandelen", P.CMD_ACHTERUIT, seconden)


def start_lopen(cmd):
    """Begin een gang (of ga over op een andere) en kom meteen terug: hij blijft wandelen tot stop_lopen() of een ander commando.
    Zet eerst zelf de gyro (gyro_voor("wandelen")), eenmalig: hier niet, want dat kost tijd bij elke bocht."""
    stuur(cmd)


def gang_start(skill=None):
    """Eigen wandelgang: de poten (joints 8-15) in het eerste frame van de gang P.GANG_SKILL (wkF), en dan stuurt het paneel de frames van die gang
    als pakketten ALLEEN naar de poten (P.GANG_HZ pakketten per s, P.GANG_FRAMES_PER_TIK frames verder per pakket), tot gang_stop(). De arm
    en de klauw worden niet aangeraakt en de firmware speelt geen gang van zichzelf (dus geen overgang die de arm laat bewegen).
    Zet zelf de gyro (gyro_voor("wandelen")). Geeft de naam van de gebruikte gang terug."""
    naam = skill or P.GANG_SKILL
    lijst = _skills()
    if naam not in lijst or lijst[naam].get("type") != "gait":
        raise SystemExit(f"{naam!r} is geen gang in petoi_skills.json.")
    eerste = dict(zip(lijst[naam]["servos"], lijst[naam]["frames"][0]))
    stuur("#pose " + " ".join(f"{j} {int(eerste[j])}" for j in sorted(eerste)), P.GANG_START_WACHT)
    stuur(f"#gang {naam} {P.GANG_HZ:g} {int(P.GANG_FRAMES_PER_TIK)}")
    return naam


def gang_stop():
    """Stop de eigen gang en zet de poten terug op de gewone stand (P.GRIJP_STAND plus de lichaamsverschuiving), ZONDER kbalance: zo blijft de arm staan."""
    stuur("#gang stop")
    time.sleep(P.PAUZE_NA_STOP)
    lichaam_schuiven(LICHAAM_SCHUIF)


def stop_lopen():
    """Stop het doorlopend wandelen: EERST kbalance (zonder op de gyro te wachten), dan de gyro zoals bij "stilstaan"."""
    stuur(P.CMD_STIL)
    gyro_voor("stilstaan")
    time.sleep(P.PAUZE_NA_STOP)


def draai_links(seconden):
    """Draai 'seconden' seconden naar links op de plaats en blijf dan stilstaan. Gyro volgens "draaien", daarna "stilstaan"."""
    _gang("draaien", P.CMD_LINKS, seconden)


def draai_rechts(seconden):
    """Draai 'seconden' seconden naar rechts op de plaats en blijf dan stilstaan. Gyro volgens "draaien", daarna "stilstaan"."""
    _gang("draaien", P.CMD_RECHTS, seconden)


def draai_arm_stil(kant, seconden):
    """Draai 'seconden' s naar 'kant' ("links"/"rechts") met kvtL/kvtR, en stop met ALLEEN de poten op GRIJP_STAND (1 #pose): geen kbalance,
    kup of armcommando, dus de arm krijgt niets. Bij een fout stopt hij ook (finally). Stop in het paneel stuurt zelf kbalance."""
    commando = {"links": P.CMD_LINKS, "rechts": P.CMD_RECHTS}[kant]
    gyro_voor("draaien")
    try:
        stuur(commando)
        time.sleep(max(0.0, float(seconden)))
    finally:
        lichaam_schuiven(0, P.PAUZE_NA_STOP)
    gyro_voor("rondkijken")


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


GRIJP_JOINTS = [P.ARM, P.KLAUW] + list(range(8, 16))   # de nek (joint 0) en de overige joints worden nooit gestuurd
_VOOR, _ACHTER = (8, 9, 12, 13), (10, 11, 14, 15)   # schouders en knieën van de voor- en achterpoten


def grijp_instellingen():
    """De schuifjes van tabblad Camera > Grijpbeweging, zoals ze nu staan:
    {zak_voor, zak_achter, klauw_open, klauw_dicht, klauw_snelheid, pauze_onder, zak_snelheid}.
    Opgeslagen waarden: P.ZAK_EXTRA_VOOR, ZAK_EXTRA_ACHTER, KLAUW_OPEN, KLAUW_DICHT, KLAUW_SNELHEID, PAUZE_ONDER, ZAK_SNELHEID."""
    return _vraag("/api/grijp")


def _zak_frames(frames, w):
    """Fase 1: de eerste P.ZAK_FRAMES frames van de basisskill, de klauw in elk frame op w['klauw_open']. In het laatste (diepste)
    frame gaat elke poot-joint extra graden (w['zak_voor'] voor, w['zak_achter'] achter) VERDER van P.GRIJP_STAND weg, naar
    de kant waar hij in dat frame al heen gaat (schouders omhoog, knieën dieper). Links en rechts krijgen dezelfde waarde."""
    uit = []
    for nummer in range(P.ZAK_FRAMES):
        hoeken = {j: frames[nummer][j] for j in GRIJP_JOINTS}
        hoeken[P.KLAUW] = w["klauw_open"]
        if nummer == P.ZAK_FRAMES - 1:
            for j in range(8, 16):
                extra = w["zak_voor"] if j in _VOOR else w["zak_achter"]
                if frames[nummer][j] != P.GRIJP_STAND[j]:
                    hoeken[j] += extra if frames[nummer][j] > P.GRIJP_STAND[j] else -extra
        uit.append(hoeken)
    return uit


def _op_frames(frames, w):
    """Fase 4: de rest van de frames van de basisskill, de klauw in elk frame op w['klauw_dicht']."""
    return [{**{j: f[j] for j in GRIJP_JOINTS}, P.KLAUW: w["klauw_dicht"]} for f in frames[P.ZAK_FRAMES:]]


GRIJP_NAMEN = {1: "arm", 2: "klauw",
               8: "linkervoor heup", 9: "rechtervoor heup", 10: "rechterachter heup", 11: "linkerachter heup",
               12: "linkervoor knie", 13: "rechtervoor knie", 14: "rechterachter knie", 15: "linkerachter knie"}   # servo_order in petoi_skills.json


def grijp_origineel():
    """De frames van P.GRIJP_BASIS_SKILL zoals ze in petoi_skills.json staan: lijst van frames, elk 16 hoeken."""
    lijst = _skills()
    if P.GRIJP_BASIS_SKILL not in lijst:
        raise SystemExit(f"Onbekende skill '{P.GRIJP_BASIS_SKILL}' in GRIJP_BASIS_SKILL.")
    return lijst[P.GRIJP_BASIS_SKILL]["frames"]


def grijp_frame_sturen(hoeken, wacht=0.0):
    """Stuur 1 frame {joint: hoek} naar de Bittle en wacht daarna 'wacht' seconden.
    Arm en klauw gaan als kort "i"-commando (over Bluetooth mag een tekstcommando maar P.TEKST_MAX tekens zijn). De 8 poten
    gaan als 1 "#pose"-commando: het paneel stuurt ze als 1 binair pakket, zodat alle poten tegelijk bewegen (zoals het
    tabblad Robot de skills afspeelt). Opeenvolgende "i"-commando's zouden de poten na elkaar bewegen en hem laten kantelen."""
    arm = " ".join(f"{j} {hoeken[j]}" for j in (P.ARM, P.KLAUW))
    stuur(f"i {arm}")
    poten = " ".join(f"{j} {hoeken[j] + (LICHAAM_SCHUIF if j in SCHOUDERS else 0)}" for j in range(8, 16))   # de verschuiving van naderen.py blijft staan
    stuur(f"#pose {poten}", wacht)


# ------------------------------------------------------------------ het lichaam verschuiven (naderen.py, fijne zone)
SCHOUDERS = (8, 9, 10, 11)   # de schouders van voor- en achterpoten: ze samen verzetten schuift het lichaam voor of achter, de voeten blijven staan
LICHAAM_SCHUIF = 0           # graden die de schouders nu extra staan; grijp_frame_sturen en _schuif tellen ze erbij, dus ze blijven tijdens het grijpen staan


def lichaam_schuiven(graden, wacht=0.0):
    """Zet de schouders (joints 8-11) op GRIJP_STAND + 'graden' en de knieen op GRIJP_STAND, als 1 #pose (alle poten tegelijk). Het lichaam
    schuift dan zonder dat hij een stap zet. De graden worden onthouden in LICHAAM_SCHUIF en tellen mee in elk volgend grijpframe."""
    global LICHAAM_SCHUIF
    LICHAAM_SCHUIF = int(round(graden))
    poten = " ".join(f"{j} {P.GRIJP_STAND[j] + (LICHAAM_SCHUIF if j in SCHOUDERS else 0)}" for j in range(8, 16))
    stuur(f"#pose {poten}", wacht)
    return LICHAAM_SCHUIF


def lichaam_vergeet():
    """LICHAAM_SCHUIF op 0 zetten zonder iets te sturen (na kup of kbalance staan de schouders toch weer normaal)."""
    global LICHAAM_SCHUIF
    LICHAAM_SCHUIF = 0


def lichaam_terug():
    """De schouders terug op GRIJP_STAND (alleen als er een verschuiving staat). Geeft True als er iets gestuurd is."""
    if not LICHAAM_SCHUIF:
        return False
    lichaam_schuiven(0)
    return True


def grijp_beweging(manier=None):
    """De grijpbeweging. manier = P.GRIJP_MANIER ("skill" of "eigen"), tenzij je er een meegeeft.
    "skill": de originele Petoi-skill P.GRIJP_BASIS_SKILL (kpickD), P.GRIJP_SKILL_DUUR s.
    "eigen": 4 fases met de frames van die skill uit petoi_skills.json en de instellingen van het tabblad Camera > Grijpbeweging
    (grijp_instellingen()): 1 zakken (klauw open), 2 klauw dicht (in stapjes), 3 controle (echte klauwhoek), 4 rechtstaan
    (alleen als het blokje vastzit). Geeft True (blokje vast) of False. Bij "skill" geeft ze None (daar valt niets te controleren)."""
    manier = manier or P.GRIJP_MANIER
    if manier == "skill":
        gyro_voor("grijpen")
        skill(P.GRIJP_BASIS_SKILL, P.GRIJP_SKILL_DUUR)
        return None
    if manier != "eigen":
        raise SystemExit(f"GRIJP_MANIER moet 'skill' of 'eigen' zijn, niet {manier!r}.")
    w = grijp_instellingen()
    grijp_fase_zakken(w)
    grijp_fase_klauw_dicht(w)
    return grijp_fase_rechtstaan(w, grijp_fase_controle(w))


def _toon_frame(titel, hoeken, bron, uitgebreid):
    """Print een frame dat gestuurd wordt. uitgebreid: per joint (nummer, naam, hoek; met de hoek uit petoi_skills.json erbij
    als die anders is) en daaronder het hele frame zoals het in petoi_skills.json staat."""
    if not uitgebreid:
        print(f"{titel}: {hoeken}", flush=True)
        return
    print(titel, flush=True)
    for joint, hoek in hoeken.items():
        verschil = "" if hoek == bron[joint] else f"   <-- petoi_skills.json: {bron[joint]}"
        print(f"  {joint} {GRIJP_NAMEN[joint]}: {hoek}{verschil}", flush=True)
    print(f"  petoi_skills.json (16 hoeken): {bron}", flush=True)


def grijp_fase_zakken(w, uitgebreid=False, al_open=False):
    """Fase 1, zakken: klauw open (w['klauw_open']), dan frame 1 t/m P.ZAK_FRAMES van de basisskill met de klauw open en in het
    laatste frame de extra diepte (w['zak_voor'], w['zak_achter']). w['zak_snelheid'] s tussen de frames.
    al_open=True: de klauw staat al open (naderen.py): het openen vooraf en de wachttijd vallen weg."""
    gyro_voor("grijpen")
    bron = grijp_origineel()
    print(f"Fase 1: zakken, klauw open op {w['klauw_open']}, frame 1 t/m {P.ZAK_FRAMES}.", flush=True)
    if not al_open:
        stuur(f"i {P.KLAUW} {w['klauw_open']}", P.KLAUW_OPEN_WACHT)   # eerst echt helemaal open, dán pas zakken
    for nummer, hoeken in enumerate(_zak_frames(bron, w), 1):
        _toon_frame(f"Frame {nummer}/{len(bron)}", hoeken, bron[nummer - 1], uitgebreid)
        grijp_frame_sturen(hoeken, w["zak_snelheid"])


def grijp_fase_klauw_dicht(w):
    """Fase 2, klauw dicht: w['pauze_onder'] s stilstaan, dan de klauw in stapjes van P.KLAUW_STAP graden van w['klauw_open']
    naar w['klauw_dicht'], met w['klauw_snelheid'] graden per seconde."""
    print(f"Fase 2: {w['pauze_onder']:g} s stilstaan, dan klauw dicht van {w['klauw_open']} naar {w['klauw_dicht']} "
          f"met {w['klauw_snelheid']} graden per seconde.", flush=True)
    time.sleep(w["pauze_onder"])
    hoek, eind = w["klauw_open"], w["klauw_dicht"]
    tijd = P.KLAUW_STAP / max(w["klauw_snelheid"], 1)
    while hoek != eind:
        hoek = min(hoek + P.KLAUW_STAP, eind) if eind > hoek else max(hoek - P.KLAUW_STAP, eind)
        stuur(f"i {P.KLAUW} {hoek}", tijd)


def grijp_fase_controle(w):
    """Fase 3, controle: de ECHTE klauwhoek lezen (met "fp"; "j" geeft de bevolen hoek en dus altijd 'dicht'). Staat de klauw
    minstens P.GRIJP_TOLERANTIE graden van w['klauw_dicht'], dan zit er iets tussen. Geeft True (vast) of False."""
    echt = lees_hoeken("fp")[P.KLAUW_JOINT]
    vast = abs(echt - w["klauw_dicht"]) >= P.GRIJP_TOLERANTIE
    print(f"Fase 3: klauw bevolen {w['klauw_dicht']}, echt {echt} -> {'blokje zit vast' if vast else 'niets vast (klauw staat dicht)'}.",
          flush=True)
    stuur(f"i {P.KLAUW} {w['klauw_dicht']}")   # lezen maakt de servo's los: dit zet ze weer aan, de klauw blijft dicht
    return vast


def grijp_fase_rechtstaan(w, vast, uitgebreid=False, opgetild=False):
    """Fase 4, rechtstaan: zit het blokje vast, dan de rest van de frames van de basisskill met de klauw op w['klauw_dicht']
    (w['zak_snelheid'] s tussen de frames) en True. Zit het niet vast: klauw open, rechtstaan (kup) en False.
    opgetild=True: frame ZAK_FRAMES + 1 t/m + OPTIL_FRAMES is al gestuurd (grijp_fase_optillen), dan alleen de laatste frames."""
    if not vast:
        print("Fase 4: niets vast: klauw open en rechtstaan.", flush=True)
        stuur(f"i {P.KLAUW} {w['klauw_open']}", P.GRIJP_PAUZE)
        rechtstaan()
        return False
    bron = grijp_origineel()
    eerste = P.ZAK_FRAMES + 1 + (P.OPTIL_FRAMES if opgetild else 0)
    print(f"Fase 4: blokje vast, frame {eerste} t/m {len(bron)} met de klauw dicht op {w['klauw_dicht']}.", flush=True)
    for nummer, hoeken in enumerate(_op_frames(bron, w)[eerste - P.ZAK_FRAMES - 1:], eerste):
        _toon_frame(f"Frame {nummer}/{len(bron)}", hoeken, bron[nummer - 1], uitgebreid)
        grijp_frame_sturen(hoeken, w["zak_snelheid"])
    return True


# ------------------------------------------------------------------ naar voren schuiven en optillen (grijpen.py)
def _met_voor(hoeken, graden):
    """Kopie van het frame met de schouders van ALLE vier de poten (joints 8-11) 'graden' verzet, links en rechts gelijk."""
    return {j: hoek + (graden if j in (8, 9, 10, 11) else 0) for j, hoek in hoeken.items()}


def _schuif(basis, van, naar, duur, tekst, klauw=None):
    """Glijd in stapjes van P.NAAR_VOOR_TIK s (zacht starten en stoppen) de schouders van 'basis' (frame {joint: hoek}) van 'van' naar 'naar'
    graden extra. Alleen de poten gaan, als 1 #pose per stapje (alle poten tegelijk); de arm blijft staan.
    klauw = een hoek: die gaat in elk stapje mee in hetzelfde #pose-pakket (8 poten + klauw = 9 joints, het maximum over Bluetooth), zodat een
    open klauw tijdens het schuiven open blijft. None = de klauw wordt niet gestuurd."""
    stappen = max(1, round(duur / P.NAAR_VOOR_TIK))
    print(f"{tekst}: schouders {van:+d} -> {naar:+d} graden in {duur:g} s ({stappen} stapjes)"
          + ("" if klauw is None else f", klauw blijft op {klauw}"), flush=True)
    for nummer in range(1, stappen + 1):
        graden = van + (naar - van) * _zacht(nummer / stappen)
        poten = _met_voor({j: basis[j] for j in range(8, 16)}, round(graden) + LICHAAM_SCHUIF)   # naast de verschuiving van naderen.py
        paren = " ".join(f"{j} {poten[j]}" for j in range(8, 16)) + ("" if klauw is None else f" {P.KLAUW} {klauw}")
        stuur("#pose " + paren, duur / stappen)


def grijp_fase_naar_voor(w):
    """Na het zakken (frame 3, klauw open) en vóór de klauw dichtgaat: het lichaam schuift 0,5-1 cm naar voren doordat de schouders van voor-
    en achterpoten (joints 8-11) w['naar_voor'] graden in dezelfde richting gaan, links en rechts gelijk (een lichte voorwaartse leun, geen
    wandelen). Duur w['naar_voor_duur'] s. 0 graden = niets doen. Geeft het aantal graden."""
    graden = int(w["naar_voor"])
    if graden:
        gyro_voor("grijpen")
        basis = _zak_frames(grijp_origineel(), w)[-1]
        _schuif(basis, 0, graden, w["naar_voor_duur"], "Fase 1b: naar voren schuiven", klauw=w["klauw_open"])   # klauw blijft helemaal open
    return graden


def grijp_fase_optillen(w, uitgebreid=False):
    """Na het dichtknijpen: de frames ZAK_FRAMES + 1 t/m + P.OPTIL_FRAMES van de basisskill (pickD frame 4: de arm een stukje omhoog), de klauw
    dicht, de schouders nog steeds w['naar_voor'] graden naar voren. Hierna volgt de camera-controle."""
    bron = grijp_origineel()
    print(f"Fase 3a: optillen, frame {P.ZAK_FRAMES + 1} t/m {P.ZAK_FRAMES + P.OPTIL_FRAMES}.", flush=True)
    for nummer, hoeken in enumerate(_op_frames(bron, w)[:P.OPTIL_FRAMES], P.ZAK_FRAMES + 1):
        hoeken = _met_voor(hoeken, int(w["naar_voor"]))
        _toon_frame(f"Frame {nummer}/{len(bron)}", hoeken, bron[nummer - 1], uitgebreid)
        grijp_frame_sturen(hoeken, w["zak_snelheid"])


def grijp_fase_neer(w):
    """Een poging mislukt en er is nog een over: de arm terug naar het laagste frame (ZAK_FRAMES), klauw open, de schouders blijven naar voren."""
    hoeken = _met_voor(_zak_frames(grijp_origineel(), w)[-1], int(w["naar_voor"]))
    print(f"Terug naar de grijphouding (frame {P.ZAK_FRAMES}), klauw open op {w['klauw_open']}.", flush=True)
    grijp_frame_sturen(hoeken, w["zak_snelheid"])


def grijp_fase_terug(w):
    """Na het optillen en de controle: de schouders weer terug naar de normale houding (zelfde duur als het naar voren schuiven), zodat het
    rechtstaan niet met een sprong begint. 0 graden = niets doen."""
    graden = int(w["naar_voor"])
    if graden:
        basis = _op_frames(grijp_origineel(), w)[P.OPTIL_FRAMES - 1]
        _schuif(basis, graden, 0, w["naar_voor_duur"], "Terug naar de normale houding")
    return graden


def legen_instellingen():
    """De keuzelijst en schuifjes van legen/legen.py zoals ze nu in het paneel staan:
    {schud_manier, zit_wacht, aantal, hoek, tempo, houden}."""
    return _vraag("/api/legen")


def draai_instellingen():
    """De schuifjes van zoeken/draai_naar_blokje.py zoals ze nu in het paneel staan: {stap, marge, pogingen}.
    Opgeslagen waarden: P.DRAAI_STAP_S, MIDDEN_MARGE, DRAAI_MAX_POGINGEN."""
    return _vraag("/api/draai")


def tag_instellingen():
    """Het schuifje van zoeken/naar_dropzone.py zoals het nu in het paneel staat: {stop_px}. Opgeslagen waarde: P.TAG_STOP_BREEDTE_PX."""
    return _vraag("/api/tag")


def tag_meting(doel, breedte):
    """Toon in het paneel hoe breed (pixels) tag 'doel' nu in beeld is; breedte None = niet te zien."""
    _vraag("/api/tag/meting", {"doel": doel, "breedte": breedte})


def naderen_instellingen():
    """De schuifjes van zoeken/naderen.py zoals ze nu in het paneel staan: {manier, stop_lijn, vooruitkijk, achteruit, stap, klein, max, wacht, stap_min, draai_min, pogingen}.
    Opgeslagen waarden: P.NADEREN_MANIER, STOP_LIJN, STOP_VOORUITKIJK, ACHTERUIT_STAP_S, VOORUIT_STAP_S, VOORUIT_STAP_KLEIN_S, NADEREN_MAX_SECONDEN, NA_BEWEGING_WACHT,
    VOORUIT_STAP_MIN_S, DRAAI_STAP_MIN_S. Voor het arm draaien: arm_gpp, arm_max, arm_richting (ARM_GRADEN_PER_PIXEL, ARM_DRAAI_MAX, ARM_DRAAI_RICHTING).
    Voor de fijne zone en het doelvak: fijn_zone, fijn_gpp, fijn_max, fijn_richting (FIJN_ZONE_Y, FIJN_GRADEN_PER_PIXEL, FIJN_MAX, FIJN_RICHTING),
    tol_x, tol_y (DOELVAK_TOL_X, DOELVAK_TOL_Y)."""
    return _vraag("/api/nader")


def arm_richting_opslaan(richting):
    """Onthoud welke kant joint 0 de arm opdraait (+1 of -1): zet ARM_DRAAI_RICHTING live en schrijft alleen die regel in parameters.py."""
    return _vraag("/api/nader/richting", {"what": "arm", "richting": richting})


def fijn_richting_opslaan(richting):
    """Onthoud welke kant de schouders het lichaam naar VOREN schuiven (+1: positieve graden = vooruit, -1: andersom): zet FIJN_RICHTING live en
    schrijft alleen die regel in parameters.py."""
    return _vraag("/api/nader/richting", {"what": "fijn", "richting": richting})


def zitten():
    """Laat de Bittle zitten. Gyro volgens "legen"."""
    gyro_voor("legen")
    skill(P.ZIT_SKILL, P.ZIT_WACHT)


# ------------------------------------------------------------------ lezen
def _lees_een_keer(cmd):
    """Stuur 'cmd' en wacht P.HOEKEN_WACHT s op de hoeken; de lijst van 16, of None als er geen antwoord kwam."""
    voor = _vraag("/api/robot/joints")["n"]
    stuur(cmd)
    einde = time.time() + P.HOEKEN_WACHT
    while time.time() < einde:
        nu = _vraag("/api/robot/joints")
        if nu["n"] > voor:
            return nu["angles"]
        time.sleep(0.1)
    return None


def lees_hoeken(cmd=None, terugval=None):
    """De 16 servohoeken (lijst, index = servonummer), zoals de Bittle ze meldt na P.HOEKEN_CMD ("j": de laatst bevolen
    hoeken). cmd="fp" geeft de ECHTE hoeken (de Robot-tab leest ze met "f" en vraagt ze dan met "j").
    Zonder 'terugval' stopt het script als de Bittle niet antwoordt (binnen P.HOEKEN_WACHT s).
    Met 'terugval' (True, of een dict {joint: hoek} die erbovenop komt) stopt het NOOIT: eerst wachten tot de wachtrij van het paneel leeg is
    (op 'j' antwoordt de Bittle pas na alle commando's die er nog voor staan), dan lezen, bij geen antwoord 1 keer opnieuw, en daarna
    een waarschuwing en de laatst gestuurde hoeken (laatste_hoek, 0 voor wat nog niet gestuurd is) met de hoeken uit de dict erover."""
    cmd = cmd or P.HOEKEN_CMD
    if terugval is None:
        hoeken = _lees_een_keer(cmd)
        if hoeken is None:
            raise SystemExit(f"De Bittle antwoordde niet op '{cmd}' binnen {P.HOEKEN_WACHT:g} s.")
        return hoeken
    try:
        wacht_klaar()
    except SystemExit as fout:
        print(f"  Waarschuwing: de wachtrij is nog niet leeg ({fout}); toch '{cmd}' proberen.", flush=True)
    for poging in (1, 2):
        hoeken = _lees_een_keer(cmd)
        if hoeken is not None:
            return hoeken
        print(f"  Geen antwoord van de Bittle op '{cmd}' binnen {P.HOEKEN_WACHT:g} s (poging {poging}/2)"
              + ("; nog een keer." if poging == 1 else "."), flush=True)
    lijst = [LAATSTE_HOEK.get(joint, 0) for joint in range(16)]
    for joint, hoek in (terugval.items() if isinstance(terugval, dict) else []):
        lijst[joint] = hoek
    print(f"  Waarschuwing: geen antwoord op '{cmd}'. Het script gaat door met de laatst gestuurde hoeken (arm {lijst[P.ARM]}).", flush=True)
    return lijst


def ruw_antwoord(cmd, wacht=None):
    """Stuur 'cmd', wacht 'wacht' s (standaard P.KLAUW_F_STROOM) en geef de RUWE tekst terug die de Bittle in die tijd
    terugstuurde (alles wat het tabblad Robot ontving, ongewijzigd, in de volgorde van ontvangst). Bv. na "f" de kopregel
    "0 1 2 ..." en de rijen servohoeken, of na "j" de lijst. Let op: "f" start een stroom die pas stopt bij het volgende
    commando (stuur daarna bv. "i 2 <hoek>", zoals archive/v1/arm.py deed)."""
    voor = _vraag("/api/robot/rx")["last"]
    stuur(cmd)
    time.sleep(P.KLAUW_F_STROOM if wacht is None else wacht)
    return "".join(stuk["text"] for stuk in _vraag(f"/api/robot/rx?after={voor}")["pieces"])


def verbinding():
    """Hoe het tabblad Robot met de Bittle verbonden is: "ble", "serial" (of "test"/None)."""
    return _vraag("/api/main").get("transport")


def klauwhoek():
    """De hoek van de klauw in graden."""
    return lees_hoeken()[P.KLAUW_JOINT]


LAATSTE_BEELD = {"tijd": 0.0, "leeftijd_ms": None, "fps": None, "bron": None}   # het beeld dat foto() het laatst gaf (zie beeld_info())


def beeld_info():
    """Over het beeld dat foto() het laatst gaf: {tijd (time.time() waarop de server het binnenkreeg), leeftijd_ms (hoe oud het was toen de server
    het uitgaf), fps (beelden per seconde die de stream haalt), bron ("stream" of "capture" als reserve)}."""
    return dict(LAATSTE_BEELD)


_SOI, _EOI = b"\xff\xd8", b"\xff\xd9"   # begin en einde van een JPEG: de MJPEG-stream is JPEG's na elkaar


class _Beeldstroom:
    """Leest in een achtergrondthread de stream /api/camera/stream van het paneel (dezelfde die het tabblad Camera toont) en houdt het
    nieuwste beeld bij met het moment waarop het binnenkwam. Zo kost een foto() geen verzoek meer: het beeld ligt al klaar.
    Geen eigen verbinding met de camera: het paneel leest de XIAO en geeft de beelden door."""

    def __init__(self):
        self.voorwaarde = threading.Condition()
        self.jpeg, self.tijd, self.fps = None, None, 0.0
        self.fout = False   # True: de stream werkt nu niet (niet verbonden of weggevallen); foto() vraagt dan een losse foto
        self.draad = None

    def _start(self):
        if self.draad is None:
            self.draad = threading.Thread(target=self._lees, name="beeldstroom", daemon=True)
            self.draad.start()

    def _lees(self):
        while True:
            verbinding = http.client.HTTPConnection(_HOST, _POORT, timeout=P.BEELD_STREAM_TIMEOUT)
            try:
                verbinding.request("GET", _BASIS + "/api/camera/stream")
                antwoord = verbinding.getresponse()
                if antwoord.status != 200:
                    raise OSError(f"stream: {antwoord.status}")
                buffer = bytearray()
                while True:
                    stuk = antwoord.read1(65536)
                    if not stuk:
                        break   # het paneel sloot de stream (camera los of andere camera)
                    buffer += stuk
                    while True:
                        begin = buffer.find(_SOI)
                        einde = buffer.find(_EOI, begin + 2) if begin >= 0 else -1
                        if begin < 0 or einde < 0:
                            del buffer[:begin if begin >= 0 else max(0, len(buffer) - 1)]   # een half beeld (of een losse 0xff) houden
                            break
                        self._bewaar(bytes(buffer[begin:einde + 2]))
                        del buffer[:einde + 2]
            except (OSError, http.client.HTTPException):
                pass
            finally:
                verbinding.close()
            with self.voorwaarde:
                self.fout = True
                self.voorwaarde.notify_all()
            time.sleep(P.BEELD_STREAM_OPNIEUW)

    def _bewaar(self, jpeg):
        nu = time.time()
        with self.voorwaarde:
            if self.tijd is not None and nu > self.tijd and not self.fout:
                tempo = 1.0 / (nu - self.tijd)
                self.fps = tempo if self.fps == 0 else self.fps + 0.2 * (tempo - self.fps)
            self.jpeg, self.tijd, self.fout = jpeg, nu, False
            self.voorwaarde.notify_all()

    def neem(self, nieuwer_dan=None, wacht=0.0):
        """(jpeg, tijd, fps) van het nieuwste beeld dat NA 'nieuwer_dan' binnenkwam (None = het nieuwste), en wacht daar hoogstens 'wacht' s
        op (bij het allereerste beeld minstens P.BEELD_STREAM_START s). None als de stream niet werkt of er niets kwam."""
        with self.voorwaarde:
            self._start()
            einde = time.monotonic() + (max(wacht, P.BEELD_STREAM_START) if self.tijd is None else wacht)
            while True:
                if self.fout:
                    return None
                if self.tijd is not None and (nieuwer_dan is None or self.tijd > nieuwer_dan):
                    return self.jpeg, self.tijd, self.fps
                over = einde - time.monotonic()
                if over <= 0:
                    return None
                self.voorwaarde.wait(over)


_STROOM = _Beeldstroom()


def _uit_stroom(na):
    """Een beeld uit de stream voor foto(): met na het eerste beeld daarna; zonder na een beeld dat nieuwer is dan wat foto() het
    vorige keer gaf (een lus krijgt zo nooit 2 keer hetzelfde beeld), en komt dat niet binnen P.BEELD_NIEUW_WACHT s, het nieuwste."""
    if na is not None:
        return _STROOM.neem(na, P.BEELD_NA_WACHT)
    vorige = LAATSTE_BEELD["tijd"] if LAATSTE_BEELD["bron"] == "stream" else None
    return _STROOM.neem(vorige, P.BEELD_NIEUW_WACHT) or _STROOM.neem()


def foto(bewaar=None, na=None, meld=None):
    """Neem een foto met de camera uit het tabblad Camera. Geeft een OpenCV-beeld (BGR).
    robot.py leest de stream van het paneel zelf in de achtergrond (P.BEELD_STREAM), net als het tabblad Camera: foto() geeft meteen een
    beeld dat nieuwer is dan het vorige (een lus wacht dus nooit langer dan 1 beeld en krijgt nooit 2 keer hetzelfde).
    na = een tijdstip (time.time()): wacht op het eerste beeld dat NA dat moment binnenkwam (bv. na het stoppen), zonder vaste wachttijd.
    Werkt de stream niet, dan vraagt foto() het beeld aan het paneel, en dat neemt als het moet een losse foto via /capture
    (beeld_info()["bron"] = "capture").
    meld=True print in OUTPUT hoe oud het beeld is en hoeveel beelden per seconde de stream haalt (standaard alleen als na is gegeven).
    Bewaard in fotos/ als P.FOTO_BEWAREN, tenzij bewaar=False (voor scripts die veel foto's na elkaar nemen)."""
    import cv2
    import numpy
    uit_stroom = _uit_stroom(na) if P.BEELD_STREAM else None
    if uit_stroom is not None:
        jpeg, tijd, fps = uit_stroom
        LAATSTE_BEELD.update(tijd=tijd, leeftijd_ms=(time.time() - tijd) * 1000.0, fps=fps, bron="stream")
    else:
        kop = {}
        jpeg = _verzoek("/api/camera/photo" + ("" if na is None else f"?na={na:.6f}"), kop=kop)
        kop = {naam.lower(): waarde for naam, waarde in kop.items()}
        try:
            LAATSTE_BEELD.update(tijd=float(kop["x-beeld-tijd"]), leeftijd_ms=float(kop["x-beeld-leeftijd-ms"]),
                                 fps=float(kop["x-beeld-fps"]), bron=kop.get("x-beeld-bron"))
        except (KeyError, ValueError):
            LAATSTE_BEELD.update(tijd=time.time(), leeftijd_ms=None, fps=None, bron=None)
    if (na is not None) if meld is None else meld:
        info = LAATSTE_BEELD
        if info["bron"] == "stream":
            print(f"  Beeld {info['leeftijd_ms']:.0f} ms oud, de stream haalt {info['fps']:.1f} beelden per seconde.", flush=True)
        else:
            print("  Beeld van /capture (de stream gaf niets): trager.", flush=True)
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


def _toon_live_nu(beeld):
    import cv2
    gelukt, gecodeerd = cv2.imencode(".jpg", beeld)
    if not gelukt:
        raise SystemExit("toon_live(): dit beeld kan niet getoond worden.")
    _verzoek("/api/main/live", ruw=gecodeerd.tobytes(), type="application/octet-stream")


class _LiveBeeld:
    """Stuurt het live beeld in een achtergrondthread naar het paneel, zodat de lus van het script er niet op wacht. Komt er een nieuw beeld
    voor het vorige weg is, dan wint het nieuwe (het oude zou toch meteen vervangen worden)."""

    def __init__(self):
        self.voorwaarde = threading.Condition()
        self.beeld, self.bezig, self.draad, self.gemeld = None, False, None, False

    def zet(self, beeld):
        with self.voorwaarde:
            self.beeld = beeld.copy()   # het script mag zijn beeld daarna gewoon verder aanpassen
            if self.draad is None:
                self.draad = threading.Thread(target=self._werk, name="live_beeld", daemon=True)
                self.draad.start()
            self.voorwaarde.notify_all()

    def _werk(self):
        while True:
            with self.voorwaarde:
                while self.beeld is None:
                    self.voorwaarde.wait()
                beeld, self.beeld, self.bezig = self.beeld, None, True
            try:
                _toon_live_nu(beeld)
            except SystemExit as fout:
                if not self.gemeld:   # 1 keer melden, niet bij elk beeld
                    print(f"  Waarschuwing: live beeld niet getoond ({fout}).", flush=True)
                    self.gemeld = True
            finally:
                with self.voorwaarde:
                    self.bezig = False
                    self.voorwaarde.notify_all()

    def leeg(self, wacht=2.0):
        """Wacht (hoogstens 'wacht' s) tot het laatste beeld bij het paneel is: aan het einde van het script."""
        einde = time.monotonic() + wacht
        with self.voorwaarde:
            while (self.beeld is not None or self.bezig) and time.monotonic() < einde:
                self.voorwaarde.wait(max(0.0, einde - time.monotonic()))


_LIVE = _LiveBeeld()
atexit.register(_LIVE.leeg)


def toon_live(beeld):
    """Vervang het live beeld boven OUTPUT (voor een lus: elke aanroep vervangt de vorige, er komt geen regel bij).
    Met P.LIVE_ACHTERGROND gaat het in de achtergrond: de lus gaat meteen verder met het volgende beeld."""
    if P.LIVE_ACHTERGROND:
        _LIVE.zet(beeld)
    else:
        _toon_live_nu(beeld)


def kleurgrenzen():
    """De HSV-grenzen zoals de schuifjes ze nu hebben: {kleur: [((h,s,v min), (h,s,v max)), ...]}.
    Opgeslagen waarden: P.KLEURGRENZEN."""
    return {kleur: [(tuple(laag), tuple(hoog)) for laag, hoog in stukken]
            for kleur, stukken in _vraag("/api/kleur/grenzen")["limits"].items()}


def zoekinstellingen():
    """Alle schuifjes van het blok Zoekhouding en zones, zoals ze nu staan:
    {arm, nader_arm, zone, scheiding, min_ver, min_dicht, soepeler, erode, dilateer, ver_erode, masker, doellijn, doellijn_marge, doelvak_x, doelvak_y, doelvak_b, doelvak_h}.
    Opgeslagen waarden: P.ZOEK_ARMHOEK, NADER_ARMHOEK, KIJKZONE, ZONE_SCHEIDING, MIN_OPPERVLAK_VER, MIN_OPPERVLAK_DICHT, VER_SOEPELER,
    RUIS_ERODE, RUIS_DILATEER, RUIS_VER_ERODE, MASKER_TOON, DOELLIJN, DOELLIJN_MARGE."""
    return _vraag("/api/zoek")


def zoek_instellen(**waarden):
    """Zet 1 of meer schuifjes van tabblad Camera > Zoekhouding en zones, bv. zoek_instellen(doellijn=0.77). De rest blijft zoals het is.
    Het tabblad ververst zichzelf; Opslaan zet ze in parameters.py. Geeft alle waarden."""
    nu = zoekinstellingen()
    onbekend = [naam for naam in waarden if naam not in nu]
    if onbekend:
        raise SystemExit(f"Onbekend schuifje: {', '.join(onbekend)}. Kies uit: {', '.join(nu)}.")
    return _vraag("/api/zoek", {"values": {**nu, **waarden}})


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
