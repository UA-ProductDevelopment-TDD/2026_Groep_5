"""
robot.py  -  de enige verbinding met de robot voor alle scripts
==============================================================
Scripts starten vanuit het control panel (tabblad Python scripts, ▶ Run). Het paneel geeft zijn adres mee in
PANEEL_URL. De Bluetooth-verbinding zit in het tabblad Robot; stuur() zet een commando in de rij van het paneel en dat
tabblad stuurt het door. Scripts maken dus nooit zelf een Bluetooth- of cameraverbinding.

  stuur(cmd, wacht=0)   1 commando (bv. "kup", "kbalance", "i 2 40"), daarna 'wacht' seconden wachten
  controleer(robot, camera)   stopt met een duidelijke uitleg als wat het script nodig heeft niet verbonden is

Dit is een hulpbestand, geen script: het staat niet in de lijst van het paneel.
"""
import json
import os
import time
import urllib.error
import urllib.request

PANEEL = os.environ.get("PANEEL_URL", "http://127.0.0.1:8765")


def _vraag(pad, data=None):
    verzoek = urllib.request.Request(PANEEL + pad, method="POST" if data is not None else "GET",
                                     data=None if data is None else json.dumps(data).encode(),
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(verzoek, timeout=15) as antwoord:
            return json.loads(antwoord.read())
    except urllib.error.HTTPError as fout:
        try:
            uitleg = json.loads(fout.read()).get("detail", "")
        except ValueError:
            uitleg = ""
        raise SystemExit(f"Paneel: {uitleg or fout}")
    except urllib.error.URLError:
        raise SystemExit(f"Het bedieningspaneel antwoordt niet op {PANEEL}. Start het met 'Start control panel.cmd'.")


def controleer(robot=True, camera=False):
    """Stopt met een duidelijke uitleg als de robot of de camera niet verbonden is."""
    status = _vraag("/api/main")
    if robot and not status["robot_connected"]:
        raise SystemExit("Eerst tabblad Robot > Connect Bittle, en dan opnieuw ▶.")
    if camera and not status["camera"]:
        raise SystemExit("Eerst tabblad Camera > Connect, en dan opnieuw ▶.")


def stuur(cmd, wacht=0.0):
    """Stuur 1 OpenCat-commando en wacht daarna 'wacht' seconden."""
    print("  >", cmd, flush=True)
    _vraag("/api/robot/send", {"command": cmd})
    if wacht:
        time.sleep(wacht)
