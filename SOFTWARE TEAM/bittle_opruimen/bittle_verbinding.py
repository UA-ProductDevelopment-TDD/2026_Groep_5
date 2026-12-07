"""
bittle_verbinding.py  -  praten met de Bittle (basis, gebruikt door alle scripts)
================================================================================
Drie manieren (kies bovenaan in parameters.py bij VERBINDING):
  "ble"      Bluetooth Low Energy: zoekt de Bittle zelf, koppelen in Windows niet nodig (pip install bleak)
  "serieel"  gekoppelde Bluetooth-COM-poort of USB-kabel (pip install pyserial)
  "sim"      zonder robot: commando's worden alleen getoond

Overgenomen uit bittle_zone_v5 (BLE) en zoek_en_grijp_rood_v3 (seriele poort zoeken).

TEST (F5 in IDLE): verbindt, laat de Bittle rechtstaan, 2 s wandelen, stilstaan en rusten.
Klaar als: 10 keer na elkaar verbonden en elk commando uitgevoerd.
Sluit eerst de Petoi Desktop App, Bittle Studio en de Petoi-app op je gsm.
"""

import os
import sys
import time

import parameters as P


class Bittle:
    def __init__(self, soort=None):
        self.soort = soort or P.VERBINDING
        self.sim = self.soort == "sim"
        self.ser = None
        self.client = None
        self._ble_buffer = ""                          # antwoorden die via BLE binnenkomen
        if self.soort == "ble":
            self._ble_start()
        elif self.soort == "serieel":
            self._serieel_start(P.POORT or kies_poort())
        elif self.sim:
            print("[SIMULATIE] geen robot: commando's worden alleen getoond.")
        else:
            sys.exit(f"Onbekende VERBINDING '{self.soort}' in parameters.py")
        if not self.sim and getattr(P, "STEM_UIT", False):
            self.stuur("XAd")                          # spraakmodule: geen antwoordtoon en NIET reageren op stem
            time.sleep(0.2)
        self._balans_uit = False
        if not self.sim and getattr(P, "BALANS_UIT", False):
            self.stuur(P.GYRO_SCHAKEL)                 # 'G' = auto-balance (gyro) aan/uit; na opstarten staat hij AAN
            self._balans_uit = True
            time.sleep(0.2)

    # ------------------------------------------------------------------ versturen
    def stuur(self, cmd):
        """Stuur 1 commando (bv. 'kwkF' of 'i1 45'). Wacht niet op antwoord."""
        if P.TOON_COMMANDOS or self.sim:
            print("  >", cmd)
        if self.sim:
            return
        data = (cmd + "\n").encode()
        try:
            if self.ser is not None:
                if self.ser.in_waiting > 2000:         # oude antwoorden weggooien
                    self.ser.reset_input_buffer()
                self.ser.write(data)
            elif self.client is not None:
                self._run(self.client.write_gatt_char(self.char, data, response=self.met_antwoord))
        except Exception as e:
            print(f"  !! versturen van '{cmd}' mislukt: {e}")
        time.sleep(0.03)

    def zet_hoeken(self, hoeken):
        """{joint: hoek} in 1 keer sturen, bv. {1: 45, 2: 0}."""
        self.stuur("i" + " ".join(f"{j} {round(a)}" for j, a in hoeken.items()))

    def lees_regels(self, seconden):
        """Alle tekstregels die de Bittle binnen 'seconden' terugstuurt (bv. na 'f' of 'j')."""
        regels, t0 = [], time.time()
        if self.sim:
            return regels
        if self.client is not None:
            time.sleep(seconden)
            tekst, self._ble_buffer = self._ble_buffer, ""
            return [r.strip() for r in tekst.splitlines() if r.strip()]
        while time.time() - t0 < seconden:
            raw = self.ser.readline()
            if raw:
                txt = raw.decode(errors="ignore").strip()
                if txt:
                    regels.append(txt)
        return regels

    def vraag(self, cmd, seconden=0.8):
        """Stuur een commando en geef de antwoordregels terug."""
        self._ble_buffer = ""
        if self.ser is not None:
            self.ser.reset_input_buffer()
        self.stuur(cmd)
        return self.lees_regels(seconden)

    def sluit(self):
        if self.sim:
            return
        try:
            if getattr(self, "_balans_uit", False):    # auto-balance terug aan zoals hij was
                self.stuur(P.GYRO_SCHAKEL)
                self._balans_uit = False
                time.sleep(0.2)
            self.stuur(P.CMD_STIL)
            time.sleep(0.5)
            self.stuur(P.CMD_RUST)
            time.sleep(0.3)
        except Exception:
            pass
        if self.ser is not None:
            self.ser.close()
        if self.client is not None:
            try:
                self._run(self.client.disconnect())
            except Exception:
                pass
            self.loop.call_soon_threadsafe(self.loop.stop)

    # ------------------------------------------------------------------ serieel
    def _serieel_start(self, poort):
        try:
            import serial
        except ImportError:
            sys.exit("pyserial ontbreekt. Typ in cmd:  py -m pip install pyserial")
        print(f"Verbinden met {poort} ...")
        try:
            self.ser = serial.Serial(poort, P.BAUD, timeout=0.05, write_timeout=1)
        except serial.SerialException as e:
            sys.exit(f"Kan {poort} niet openen ({e}).\n"
                     "  - Is de Petoi Desktop App, Bittle Studio of de Petoi-app nog verbonden? Sluit die.\n"
                     "  - Bluetooth: staat de Bittle aan? Koos je de UITGAANDE poort?")
        t0 = laatst = time.time()                      # wachten tot de Bittle opgestart is
        while time.time() - t0 < 8:
            regel = self.ser.readline()
            if regel:
                laatst = time.time()
                if b"Ready" in regel:
                    break
            elif time.time() - laatst > 1.5:
                break
        print("Verbonden.")

    # ------------------------------------------------------------------ BLE
    NUS_RX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"   # BLE-UART: hierheen schrijven
    NUS_TX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"   # BLE-UART: antwoorden

    def _ble_start(self):
        try:
            import bleak  # noqa: F401
        except ImportError:
            sys.exit("bleak ontbreekt. Typ in cmd:  py -m pip install bleak")
        import asyncio
        import threading
        self.asyncio = asyncio
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self._run(self._ble_verbind(P.BITTLE_NAAM), timeout=90)

    def _run(self, coro, timeout=15):
        return self.asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    async def _ble_verbind(self, naam):
        from bleak import BleakScanner, BleakClient
        dev, eigen = None, []
        for poging in range(1, 4):
            print(f"Zoeken naar '{naam}' via Bluetooth ... (poging {poging}/3)")
            gevonden = await BleakScanner.discover(timeout=6.0)
            bittles = [d for d in gevonden if d.name and d.name.lower().startswith("bittle")]
            eigen = [d for d in bittles if d.name.lower().startswith(naam.lower())]
            keuze = eigen or bittles
            if keuze:
                keuze.sort(key=lambda d: ("ble" not in d.name.lower(), d.name))
                dev = keuze[0]
                break
        if dev is None:
            raise SystemExit("Geen Bittle gevonden. Staat hij aan, staat Bluetooth op de pc aan "
                             "en is de Petoi-app gesloten?")
        if not eigen:
            print(f"  '{naam}' niet gevonden, wel {dev.name} -> die gebruik ik.")
        print(f"Verbinden met {dev.name} ({dev.address}) ...")
        for _ in range(3):
            try:
                self.client = BleakClient(dev)
                await self.client.connect(timeout=15.0)
                break
            except Exception as e:
                print(f"  mislukt ({e}), opnieuw ...")
                await self.asyncio.sleep(2)
        else:
            raise SystemExit("Kon niet verbinden. Zet de Bittle uit en aan en probeer opnieuw.")
        self.char, notify = None, None
        for s in self.client.services:
            for c in s.characteristics:
                props = c.properties
                schrijf = "write" in props or "write-without-response" in props
                if c.uuid.lower() == self.NUS_RX or (self.char is None and schrijf):
                    if self.char is None or c.uuid.lower() == self.NUS_RX:
                        self.char = c
                if c.uuid.lower() == self.NUS_TX or (notify is None and "notify" in props):
                    notify = c
        if self.char is None:
            raise SystemExit("Verbonden, maar geen schrijfkanaal gevonden op de Bittle.")
        self.met_antwoord = "write" in self.char.properties
        if notify is not None:
            try:
                def ontvang(_h, data):
                    self._ble_buffer = (self._ble_buffer + data.decode(errors="ignore"))[-4000:]
                await self.client.start_notify(notify, ontvang)
            except Exception:
                pass
        print(f"Verbonden met {dev.name}.\n")


# ---------------------------------------------------------------------- COM-poort zoeken (serieel)
ONTHOUD = os.path.join(P.MAP, "bittle_poort.txt")


def is_bluetooth(p):
    tekst = f"{p.description} {p.hwid}".lower()
    return "bluetooth" in tekst or "bthenum" in tekst


def bt_adres(p):
    """Bluetooth-adres uit de hwid; '' bij de inkomende poort (die werkt niet)."""
    laatste = (p.hwid or "").upper().replace("\\", "&").split("&")[-1]
    adres = laatste.split("_")[0]
    return adres.lower() if len(adres) == 12 and set(adres) != {"0"} else ""


def bt_naam(adres):
    """Naam van een gekoppeld Bluetooth-apparaat uit het Windows-register, of ''."""
    if not adres or os.name != "nt":
        return ""
    try:
        import winreg
        sleutel = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                 r"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices" + "\\" + adres)
        waarde, _ = winreg.QueryValueEx(sleutel, "Name")
        return bytes(waarde).split(b"\x00")[0].decode(errors="ignore")
    except OSError:
        return ""


def kies_poort():
    try:
        from serial.tools import list_ports
    except ImportError:
        sys.exit("pyserial ontbreekt. Typ in cmd:  py -m pip install pyserial")
    poorten = list(list_ports.comports())
    namen = [p.device for p in poorten]
    uitgaand = [p for p in poorten if is_bluetooth(p) and bt_adres(p)]

    op_naam = [p for p in uitgaand if P.BITTLE_NAAM.lower() in bt_naam(bt_adres(p)).lower()]
    if len(op_naam) == 1:
        print(f"Bittle gevonden: {bt_naam(bt_adres(op_naam[0]))} op {op_naam[0].device}")
        return op_naam[0].device
    if os.path.exists(ONTHOUD):
        vorige = open(ONTHOUD, encoding="utf-8").read().strip()
        if vorige in namen:
            print(f"Bittle-poort van vorige keer: {vorige}  (andere kiezen? verwijder bittle_poort.txt)")
            return vorige
    if len(uitgaand) == 1:
        return uitgaand[0].device
    usb = [p for p in poorten if not is_bluetooth(p)]
    if not uitgaand and len(usb) == 1:
        return usb[0].device
    if not poorten:
        sys.exit("Geen COM-poorten gevonden. Is de Bittle gekoppeld (Bluetooth) of aangesloten (USB)?")
    print("Beschikbare poorten:")
    for i, p in enumerate(poorten, 1):
        if is_bluetooth(p):
            naam = bt_naam(bt_adres(p))
            soort = f"Bluetooth: {naam}" if naam else ("Bluetooth (inkomend, niet kiezen)" if not bt_adres(p)
                                                      else "Bluetooth")
        else:
            soort = "USB/ander"
        print(f"  {i}. {p.device:8s} [{soort}]")
    while True:
        k = input("Kies het nummer van de Bittle-poort: ").strip()
        if k.isdigit() and 1 <= int(k) <= len(poorten):
            keuze = poorten[int(k) - 1].device
            try:
                with open(ONTHOUD, "w", encoding="utf-8") as f:
                    f.write(keuze)
            except OSError:
                pass
            return keuze


# ---------------------------------------------------------------------- TEST
def test():
    b = Bittle()
    try:
        for cmd, wacht, uitleg in ((P.CMD_RECHT, 2, "rechtstaan"), (P.CMD_STIL, 1.5, "stilstaan"),
                                   (P.CMD_VOORUIT, 2, "2 s wandelen"), (P.CMD_STIL, 1.5, "stilstaan")):
            print(f"{uitleg} ({cmd})")
            b.stuur(cmd)
            time.sleep(0 if b.sim else wacht)
        print("Test klaar. Deed de Bittle alles? Noteer het in het testlog.")
    finally:
        b.sluit()


if __name__ == "__main__":
    test()
