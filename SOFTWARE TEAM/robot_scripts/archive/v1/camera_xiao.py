"""
camera_xiao.py  -  beeld van de XIAO ESP32S3 Sense binnenhalen (basis)
=====================================================================
De XIAO draait het Arduino-voorbeeld "CameraWebServer" (ESP32 > Camera > CameraWebServer,
board "XIAO_ESP32S3", model CAMERA_MODEL_XIAO_ESP32S3, jullie wifi-naam en wachtwoord invullen).
Bij het opstarten toont de Serial Monitor het IP-adres, bv. 192.168.1.50.
Zet in parameters.py:  CAMERA_BRON = "http://192.168.1.50:81/stream"
Nog geen XIAO? Zet CAMERA_BRON = 0 voor de webcam van de pc.

Wat erin zit:
  * beelden binnenhalen in een aparte draad: je krijgt altijd het NIEUWSTE beeld (geen vertraging)
  * beelden per seconde meten
  * witbalans en belichting van de XIAO vastzetten (stabielere kleuren)
  * foto's opslaan om kleuren en randen af te stellen
  * "sim": nagemaakt beeld voor tests zonder robot (zie sim_wereld.py)

TEST (F5): 1 minuut live beeld.  s = foto opslaan in de map fotos,  q = stoppen.
Klaar als: minstens 5 beelden/s zonder haperen, ook als je de lampen aan- en uitdoet.
"""

import os
import threading
import time
import urllib.request

import parameters as P

try:
    import cv2
    import numpy as np
except ImportError:
    raise SystemExit("OpenCV ontbreekt. Typ in cmd:  py -m pip install opencv-python numpy")


class Camera:
    def __init__(self, bron=None):
        self.bron = P.CAMERA_BRON if bron is None else bron
        self.sim = self.bron == "sim"
        self.wereld = None                 # bij "sim": een SimWereld die het beeld tekent
        self.beeld, self.tijd, self.n = None, 0.0, 0
        self._fps_t, self._fps_n, self.fps = time.time(), 0, 0.0
        self._stop = False
        if self.sim:
            return
        if isinstance(self.bron, str) and self.bron.startswith("http") and P.CAMERA_VAST_ZETTEN:
            self.vast_zetten()
        self.cap = cv2.VideoCapture(self.bron)
        if not self.cap.isOpened():
            raise SystemExit(f"Camera '{self.bron}' niet gevonden.\n"
                             "  XIAO: klopt het IP-adres? Zit de pc op hetzelfde wifi? Open de link eens in je browser.\n"
                             "  Webcam: probeer CAMERA_BRON = 1 in parameters.py.")
        threading.Thread(target=self._lees_lus, daemon=True).start()
        t0 = time.time()
        while self.beeld is None and time.time() - t0 < 5:
            time.sleep(0.05)
        if self.beeld is None:
            raise SystemExit("De camera geeft geen beeld.")

    # ---------------------------------------------------------------- XIAO-instellingen
    def _xiao_basis(self):
        """http://IP:81/stream -> http://IP  (de instellingen zitten op poort 80)."""
        url = self.bron.split("://", 1)[1].split("/", 1)[0].split(":")[0]
        return "http://" + url

    def vast_zetten(self):
        basis = self._xiao_basis()
        for var, val in (("framesize", P.CAMERA_RESOLUTIE), ("awb", 0), ("aec", 0), ("agc", 0)):
            try:
                urllib.request.urlopen(f"{basis}/control?var={var}&val={val}", timeout=2).read()
            except Exception as e:
                print(f"  (kon {var} niet instellen op de XIAO: {e})")
        print("XIAO: witbalans en belichting vastgezet.")

    # ---------------------------------------------------------------- beelden
    def _lees_lus(self):
        while not self._stop:
            ok, beeld = self.cap.read()
            if not ok:
                time.sleep(0.05)
                continue
            self.beeld, self.tijd = beeld, time.time()
            self.n += 1
            self._fps_n += 1
            if time.time() - self._fps_t >= 1.0:
                self.fps = self._fps_n / (time.time() - self._fps_t)
                self._fps_t, self._fps_n = time.time(), 0

    def lees(self, na=None, max_wacht=1.0):
        """Het nieuwste beeld (kopie). na = tijdstip: wacht op een beeld dat NA dat moment gemaakt is
        (gebruik dit na een beweging, zodat je geen oud beeld bekijkt)."""
        if self.sim:
            if self.wereld is None:
                return np.full((296, 400, 3), 200, np.uint8)
            return self.wereld.teken()
        t0 = time.time()
        while na is not None and self.tijd <= na and time.time() - t0 < max_wacht:
            time.sleep(0.01)
        return None if self.beeld is None else self.beeld.copy()

    def toon(self, beeld, tekst="", venster="Bittle opruimen"):
        """Toon het beeld met een regel tekst onderaan. q = stoppen (KeyboardInterrupt)."""
        if not P.TOON_BEELD or beeld is None:
            return -1
        h, b = beeld.shape[:2]
        cv2.rectangle(beeld, (0, h - 26), (b, h), (0, 0, 0), -1)
        cv2.putText(beeld, tekst, (6, h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        try:
            cv2.imshow(venster, beeld)
            toets = cv2.waitKey(1) & 0xFF
        except cv2.error:                  # geen schermondersteuning (bv. op een server)
            return -1
        if toets == ord("q"):
            raise KeyboardInterrupt
        return toets

    def foto(self, beeld, naam="foto"):
        os.makedirs(P.FOTO_MAP, exist_ok=True)
        pad = os.path.join(P.FOTO_MAP, f"{naam}_{time.strftime('%H%M%S')}_{self.n}.jpg")
        cv2.imwrite(pad, beeld)
        return pad

    def sluit(self):
        self._stop = True
        if not self.sim:
            self.cap.release()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


# ---------------------------------------------------------------------- TEST
# RECHT_STAAN = True: de Bittle gaat eerst rechtop staan en de arm gaat in zoekstand
# (ARM_RUST), zodat je de camerahoek kan instellen zoals hij echt kijkt tijdens het zoeken.
# Toetsen in het beeldvenster:
#   w / x = arm 5 graden hoger / lager (camera kijkt verder / dichterbij)
#   r     = arm terug naar ARM_RUST uit parameters.py
#   s     = foto opslaan       q = stoppen (Bittle gaat weer liggen)
# De nieuwe armhoek wordt op het einde getoond: zet die in parameters.py als ARM_RUST.
RECHT_STAAN = True
SECONDEN = 600          # 10 minuten tijd om de camera af te stellen


def _hulplijnen(beeld):
    """Kruis in het midden en lijnen op 1/3 en 2/3: handig om de camera recht te zetten."""
    h, b = beeld.shape[:2]
    kleur = (0, 255, 255)
    cv2.line(beeld, (b // 2, 0), (b // 2, h - 27), kleur, 1)
    cv2.line(beeld, (0, h // 2), (b, h // 2), kleur, 1)
    for y in (h // 3, 2 * h // 3):
        cv2.line(beeld, (0, y), (b, y), (120, 120, 120), 1)
    if getattr(P, "GRIJP_Y", None):
        y = int(P.GRIJP_Y * h) if P.GRIJP_Y <= 1 else int(P.GRIJP_Y)
        cv2.line(beeld, (0, y), (b, y), (0, 0, 255), 1)
        cv2.putText(beeld, "GRIJP_Y", (4, max(12, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)


def test(seconden=SECONDEN):
    bittle, arm = None, None
    armhoek = P.ARM_RUST
    if RECHT_STAAN:
        from bittle_verbinding import Bittle
        from arm import Arm
        print("Verbinden met de Bittle ...")
        bittle = Bittle()
        bittle.stuur(P.CMD_RECHT)
        time.sleep(0 if bittle.sim else 2)
        arm = Arm(bittle)
        arm.rust()
        print(f"Bittle staat recht, arm in zoekstand ({armhoek} graden).")

    cam = Camera()
    print(f"Camera: {cam.bron}.  w/x = arm hoger/lager,  r = reset,  s = foto,  q = stoppen")
    traag, t0 = 0, time.time()
    try:
        while time.time() - t0 < seconden:
            beeld = cam.lees(na=cam.tijd)
            if beeld is None:
                continue
            if 0 < cam.fps < 5 and time.time() - t0 > 3:
                traag += 1
            _hulplijnen(beeld)
            h, b = beeld.shape[:2]
            tekst = f"{b}x{h} {cam.fps:.1f}/s"
            if arm:
                tekst += f"  arm {armhoek}  w/x=arm r=reset"
            toets = cam.toon(beeld, tekst + "  s=foto q=stop")
            if toets == ord("s"):
                print("Opgeslagen:", cam.foto(beeld))
            elif arm and toets in (ord("w"), ord("x"), ord("r")):
                if toets == ord("w"):
                    armhoek += 5
                elif toets == ord("x"):
                    armhoek -= 5
                else:
                    armhoek = P.ARM_RUST
                armhoek = max(-90, min(180, armhoek))
                arm.beweeg({P.ARM: armhoek})
                print(f"  arm: {armhoek} graden")
    except KeyboardInterrupt:
        pass
    finally:
        cam.sluit()
        if bittle:
            if arm:
                arm.beweeg({P.ARM: P.ARM_RUST})
            bittle.sluit()
    print(f"Gemiddeld ongeveer {cam.fps:.1f} beelden/s. "
          + ("OK" if traag == 0 else "Soms onder 5 beelden/s: kies een kleinere CAMERA_RESOLUTIE."))
    if arm and armhoek != P.ARM_RUST:
        print(f"\nJe hebt de arm op {armhoek} graden gezet (nu ARM_RUST = {P.ARM_RUST}).")
        print(f"Bevalt dat beeld beter? Zet dan in parameters.py:  ARM_RUST = {armhoek}")


if __name__ == "__main__":
    test()
