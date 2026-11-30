"""
arm.py  -  grijpen, naar achter zwaaien, droppen in het bakje
=============================================================
Wat erin zit:
  * vloeiende armbeweging: zacht starten en stoppen (uit zoek_en_grijp_rood_v3)
  * grijp_en_drop(): klauw open, arm omlaag, klauw dicht, controleren, naar achter, loslaten, rust
  * klauw-check met de echte klauwhoek ('f'-commando, uit bittle_arm_test.py)
  * camera_mag_kijken(): de camera zit op de arm, dus tijdens het bewegen en tot
    CAMERA_BLIND_NA seconden daarna is het beeld niet te vertrouwen

TEST (F5): de arm doet de hele beweging; je krijgt telkens 5 s om een blokje onder de klauw te leggen.
Klaar als: 9 op 10 keer ligt het blokje in het bakje. Hoeken bijstellen in parameters.py.
"""

AANTAL_TESTS = 10
LEG_SECONDEN = 5

import time

import parameters as P


class Arm:
    def __init__(self, bittle):
        self.b = bittle
        self.hoeken = {P.ARM: P.ARM_RUST, P.KLAUW: P.KLAUW_DICHT}
        self.blind_tot = 0.0
        self.bij_grijpen = None            # simulatie: functie die zegt of er een blokje gepakt is

    def camera_mag_kijken(self):
        return time.time() >= self.blind_tot

    def beweeg(self, doelen, snelheid=P.ARM_SNELHEID):
        """In 1 vloeiende beweging naar {joint: hoek}. De nek (joint 0) wordt nooit gestuurd."""
        doelen = {j: a for j, a in doelen.items() if j != P.NEK}
        if P.ARM in doelen:
            doelen[P.ARM] = max(-90, min(180, doelen[P.ARM]))
        self.blind_tot = float("inf")
        start = dict(self.hoeken)
        grootste = max(abs(doelen[j] - start.get(j, 0)) for j in doelen)
        duur = grootste / snelheid
        t0 = time.time()
        while not self.b.sim and duur > 0:
            t = (time.time() - t0) / duur
            if t >= 1.0:
                break
            f = t * t * (3 - 2 * t)                     # zacht starten en zacht stoppen
            self.b.zet_hoeken({j: start.get(j, 0) + (doelen[j] - start.get(j, 0)) * f for j in doelen})
            time.sleep(P.ARM_TIK)
        self.b.zet_hoeken(doelen)
        self.hoeken.update(doelen)
        if self.hoeken[P.ARM] == P.ARM_RUST:
            self.blind_tot = time.time() + (0 if self.b.sim else P.CAMERA_BLIND_NA)

    def rust(self):
        self.beweeg({P.ARM: P.ARM_RUST, P.KLAUW: P.KLAUW_DICHT})

    def klauw_vast(self):
        """True = er zit iets in de klauw, False = niets, None = kon het niet lezen."""
        if self.b.sim:
            return None
        regels = self.b.vraag("f", 0.8)
        self.b.zet_hoeken({P.KLAUW: self.hoeken[P.KLAUW]})   # stopt de 'f'-stroom
        rijen = []
        for r in regels:
            try:
                rijen.append([int(float(x)) for x in r.replace(",", " ").split()])
            except ValueError:
                continue
        kop = next((r for r in rijen if len(r) >= 3 and r[:3] == [0, 1, 2]), None)
        data = [r for r in rijen if r is not kop and (kop is None or len(r) == len(kop))]
        if not data:
            return None
        laatste = data[-1]
        if kop and P.KLAUW in kop:
            echt = laatste[kop.index(P.KLAUW)]
        elif len(laatste) > P.KLAUW:
            echt = laatste[P.KLAUW]
        else:
            return None
        verschil = abs(echt - P.KLAUW_DICHT)
        print(f"  klauw: bevolen {P.KLAUW_DICHT}, echt {echt} -> {'iets vast' if verschil >= P.GRIJP_TOLERANTIE else 'niets vast'}")
        return verschil >= P.GRIJP_TOLERANTIE

    def grijp_en_drop(self, wacht_om_te_leggen=0):
        """De hele greep. Geeft True (gelukt), False (niets vast) of None (weet het niet:
        laat de camera beslissen in naderen_grijpen.py)."""
        self.beweeg({P.KLAUW: P.KLAUW_OPEN})
        self.beweeg({P.ARM: P.ARM_OMLAAG})
        for t in range(wacht_om_te_leggen, 0, -1):
            print(f"  leg het blokje onder de klauw ... {t}")
            time.sleep(1)
        self.beweeg({P.KLAUW: P.KLAUW_DICHT}, P.ARM_SNELHEID * 0.5)
        time.sleep(0 if self.b.sim else 0.3)
        vast = self.bij_grijpen() if self.bij_grijpen else self.klauw_vast()
        if vast is False:
            self.rust()
            return False
        self.beweeg({P.ARM: P.ARM_ACHTER})                # in 1 zwaai naar achter, boven het bakje
        self.beweeg({P.KLAUW: P.KLAUW_OPEN})
        time.sleep(0 if self.b.sim else 0.6)
        self.rust()                                         # in 1 zwaai terug, klauw sluit onderweg
        return vast


# ---------------------------------------------------------------------- TEST
def test():
    from bittle_verbinding import Bittle
    b = Bittle()
    arm = Arm(b)
    gelukt = 0
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        arm.rust()
        for i in range(1, AANTAL_TESTS + 1):
            print(f"\nTest {i}/{AANTAL_TESTS}")
            vast = arm.grijp_en_drop(wacht_om_te_leggen=0 if b.sim else LEG_SECONDEN)
            antw = "j" if b.sim else input("Ligt het blokje in het bakje? (j/n) ").strip().lower()
            gelukt += antw.startswith("j")
            print(f"  klauw-check zei: {vast}")
    except KeyboardInterrupt:
        pass
    finally:
        b.sluit()
    print(f"\n{gelukt} van de {AANTAL_TESTS} in het bakje (doel: 9).")


if __name__ == "__main__":
    test()
