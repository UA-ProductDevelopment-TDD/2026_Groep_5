"""
paneel.py  -  robot en camera via het bedieningspaneel
=====================================================
Voor scripts die je start met ▶ in het tabblad "Python scripts" van het bedieningspaneel.

  * robot:  de Bluetooth-verbinding zit in de browser (tabblad Robot). stuur() zet een commando in de rij van het
            paneel en het tabblad Robot stuurt het door. Eerst verbinden in het tabblad Robot!
  * camera: foto() haalt 1 beeld van de XIAO (adres /capture), van de camera die in het tabblad Camera verbonden is.
            De live stream in het tabblad Camera blijft gewoon lopen.

Het paneel geeft zijn adres mee in PANEEL_URL; los gestart (F5 in IDLE) werkt dit bestand dus niet.
"""
import json
import os
import time
import urllib.error
import urllib.request

PANEEL = os.environ.get("PANEEL_URL", "http://127.0.0.1:8765")


def _vraag(pad, data=None, ruw=False):
    verzoek = urllib.request.Request(PANEEL + pad, method="POST" if data is not None else "GET",
                                     data=None if data is None else json.dumps(data).encode(),
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(verzoek, timeout=15) as antwoord:
            inhoud = antwoord.read()
    except urllib.error.HTTPError as fout:
        try:
            uitleg = json.loads(fout.read()).get("detail", "")
        except ValueError:
            uitleg = ""
        raise SystemExit(f"Paneel: {uitleg or fout}")
    except urllib.error.URLError:
        raise SystemExit(f"Het bedieningspaneel antwoordt niet op {PANEEL}. Start het met 'Start control panel.cmd'.")
    return inhoud if ruw else json.loads(inhoud)


def status():
    """{'robot_connected': True/False, 'camera': {...} of None, ...}"""
    return _vraag("/api/main")


def controleer(robot=True, camera=True):
    """Stopt met een duidelijke uitleg als de robot of de camera niet verbonden is."""
    s = status()
    if robot and not s["robot_connected"]:
        raise SystemExit("De robot is niet verbonden: tabblad Robot > Connect Bittle, en dan opnieuw ▶.")
    if camera and not s["camera"]:
        raise SystemExit("De camera is niet verbonden: tabblad Camera > Connect, en dan opnieuw ▶.")
    return s


def stuur(cmd, wacht=0.0):
    """Stuur 1 OpenCat-commando (bv. 'kwkF', 'kbalance', 'i 2 40') en wacht daarna 'wacht' seconden."""
    print("  >", cmd)
    _vraag("/api/robot/send", {"command": cmd})
    if wacht:
        time.sleep(wacht)


def foto():
    """1 kleurenbeeld van de camera als OpenCV-beeld (BGR)."""
    import cv2
    import numpy as np
    jpeg = _vraag("/api/camera/photo", ruw=True)
    beeld = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    if beeld is None:
        raise SystemExit("De camera gaf geen bruikbaar beeld.")
    return beeld
