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

AANTAL_TESTS = 3
LEG_SECONDEN = 5

import json
import time

import parameters as P


def lees_stap(d):
    """'stap' (beweging naar voor) uit grijp_pose.json, of GRIJP_STAP uit parameters.py."""
    d = d or P.GRIJP_STAP
    return {"poten": {int(j): int(a) for j, a in d.get("poten", {}).items()}, "arm": int(d.get("arm", 0))}


class Arm:
    def __init__(self, bittle):
        self.b = bittle
        self.hoeken = {P.ARM: P.ARM_RUST, P.KLAUW: P.KLAUW_DICHT}
        self.blind_tot = 0.0
        self.bij_grijpen = None
        self.stand = None                  # echte poothoeken als hij rechtstaat (gelezen bij het buigen)
        self.pose_override = None          # grijp_afstellen.py: houding om te testen            # simulatie: functie die zegt of er een blokje gepakt is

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

    # ------------------------------------------------------------ kameel-houding (door de voorpoten)
    def grijp_pose(self):
        """{'poten': {8..15: hoek}, 'arm_omlaag': hoek} uit grijp_pose.json (afgesteld met
        grijp_afstellen.py), anders uit parameters.py. poten = {} -> niet buigen."""
        if getattr(self, "pose_override", None):
            return self.pose_override
        try:
            with open(P.GRIJP_POSE_BESTAND) as f:
                d = json.load(f)
            return {"poten": {int(j): int(a) for j, a in d["poten"].items()},
                    "arm_omlaag": int(d.get("arm_omlaag", P.ARM_OMLAAG)),
                    "stap": lees_stap(d.get("stap"))}
        except (OSError, ValueError, KeyError):
            pass
        f = getattr(P, "GRIJP_BUIG_FACTOR", 0)
        stand = P.GRIJP_STAND
        poten = {} if f <= 0 else {j: round(stand[j] + f * (P.GRIJP_BUIG_POSE[j] - stand[j]))
                                   for j in P.GRIJP_BUIG_POSE}
        return {"poten": poten, "arm_omlaag": P.ARM_OMLAAG, "stap": lees_stap(None)}

    def lees_poten(self):
        """Echte hoeken van de poten (joints 8-15), of {}."""
        if self.b.sim:
            return {}
        try:
            from legen import lees_hoeken
            return lees_hoeken(self.b)
        except Exception:
            return {}

    def beweeg_poten(self, van, naar, duur=None):
        duur = P.GRIJP_BUIG_DUUR if duur is None else duur
        if self.b.sim or not naar:
            return
        stappen = 20
        for i in range(1, stappen + 1):
            t = i / stappen
            k = t * t * (3 - 2 * t)                         # zacht starten en stoppen
            self.b.zet_hoeken({j: van.get(j, naar[j]) + (naar[j] - van.get(j, naar[j])) * k for j in naar})
            time.sleep(duur / stappen)
        time.sleep(0.2)

    def buig(self, omlaag=True):
        """Als een kameel door de voorpoten gaan (omlaag=True) of terug rechtstaan.
        Alleen joints 8-15: de arm blijft waar hij is."""
        poten = self.grijp_pose()["poten"]
        if not poten or self.b.sim:
            return
        gyro = getattr(P, "GRIJP_GYRO_UIT", False)
        if omlaag:
            echt = self.lees_poten()
            self.stand = {j: echt.get(j, P.GRIJP_STAND[j]) for j in poten}
            if gyro:                                    # gyroscoop uit: anders werkt hij het kantelen tegen
                self.b.stuur(P.GYRO_SCHAKEL)            # (dat geeft het heen-en-weer wiebelen)
                time.sleep(0.3)
            self.beweeg_poten(self.stand, poten)
            self.poten_nu = dict(poten)
        else:
            van = getattr(self, "poten_nu", None) or poten
            self.beweeg_poten(van, getattr(self, "stand", None) or P.GRIJP_STAND)
            self.poten_nu = None
            if gyro:                                    # gyroscoop weer aan
                time.sleep(0.3)
                self.b.stuur(P.GYRO_SCHAKEL)

    def naar_voor(self, heen=True):
        """Met open klauw op de grond nog een stukje NAAR VOOR schuiven (heen=True) of terug.
        Poten en arm bewegen samen, vloeiend. Hoeveel: 'stap' in grijp_pose.json / GRIJP_STAP."""
        pose = self.grijp_pose()
        stap = pose.get("stap") or lees_stap(None)
        basis = pose["poten"]
        voor = {j: basis.get(j, P.GRIJP_STAND[j]) + d for j, d in stap["poten"].items()}
        van_p = getattr(self, "poten_nu", None) or basis
        naar_p = dict(van_p)
        naar_p.update(voor if heen else {j: basis.get(j, P.GRIJP_STAND[j]) for j in stap["poten"]})
        van_a = self.hoeken.get(P.ARM, pose["arm_omlaag"])
        naar_a = pose["arm_omlaag"] + (stap["arm"] if heen else 0)
        if not self.b.sim:
            stappen = 20
            for i in range(1, stappen + 1):
                t = i / stappen
                k = t * t * (3 - 2 * t)
                hoeken = {j: van_p.get(j, naar_p[j]) + (naar_p[j] - van_p.get(j, naar_p[j])) * k
                          for j in stap["poten"]}
                if naar_a != van_a:
                    hoeken[P.ARM] = van_a + (naar_a - van_a) * k
                if hoeken:
                    self.b.zet_hoeken(hoeken)
                time.sleep(P.GRIJP_STAP_DUUR / stappen)
        self.poten_nu = naar_p
        self.hoeken[P.ARM] = naar_a

    def wandel_naar_voor(self):
        """Kort vooruit wandelen (de arm blijft op zijn hoek: een gang stuurt alleen de poten),
        dan meteen terug knielen. Zo schuift de open klauw over het blokje."""
        poten = self.grijp_pose()["poten"]
        if self.b.sim:
            self.b.stuur(P.GRIJP_WANDEL_CMD)
            return
        self.b.stuur(P.GRIJP_WANDEL_CMD)
        time.sleep(P.GRIJP_WANDEL_TIJD)
        self.b.zet_hoeken(P.GRIJP_STAND)                # wandelen stoppen in stand (arm niet aanraken)
        time.sleep(0.3)
        self.beweeg_poten(P.GRIJP_STAND, poten, 0.8)    # weer knielen
        self.poten_nu = dict(poten)
        self.b.zet_hoeken({P.ARM: self.hoeken.get(P.ARM, 0), P.KLAUW: self.hoeken.get(P.KLAUW, P.KLAUW_OPEN)})

    def lees_arm(self):
        """Echte hoeken van arm en klauw met 'j' (na een Petoi-skill weten we die niet), of None."""
        if self.b.sim:
            return None
        rijen = []
        for regel in self.b.vraag("j", 1.0):
            try:
                rijen.append([int(float(x)) for x in regel.replace(",", " ").replace("\t", " ").split()])
            except ValueError:
                continue
        for i in range(len(rijen) - 1):
            kop, w = rijen[i], rijen[i + 1]
            if kop[:3] == [0, 1, 2] and len(kop) == len(w):
                d = dict(zip(kop, w))
                return {P.ARM: d.get(P.ARM), P.KLAUW: d.get(P.KLAUW)}
        if rijen and len(rijen[-1]) >= 3:
            return {P.ARM: rijen[-1][P.ARM], P.KLAUW: rijen[-1][P.KLAUW]}
        return None

    def grijp_met_skill(self):
        """Standaard Petoi-grijpskill (bv. kpickF), daarna zelf naar het bakje en droppen."""
        self.blind_tot = float("inf")
        print(f"  grijpen met {P.GRIJP_SKILL}")
        self.b.stuur(P.GRIJP_SKILL)
        time.sleep(0 if self.b.sim else P.GRIJP_SKILL_DUUR)
        nu = self.lees_arm()
        if nu and None not in nu.values():
            self.hoeken.update(nu)                      # vertrek vanaf de echte stand: geen schok
        else:
            self.hoeken.update({P.ARM: P.ARM_OMLAAG, P.KLAUW: P.KLAUW_DICHT})
        vast = self.bij_grijpen() if self.bij_grijpen else None
        self.beweeg({P.ARM: P.ARM_ACHTER}, P.ARM_SNELHEID * 0.6)   # naar achter, boven het bakje
        self.beweeg({P.KLAUW: P.KLAUW_OPEN})
        time.sleep(0 if self.b.sim else 0.6)
        self.beweeg({P.ARM: P.ARM_RUST, P.KLAUW: P.KLAUW_DICHT})
        self.b.stuur(P.CMD_RECHT)                       # weer gewoon rechtstaan (de skill kan hem laten zakken)
        time.sleep(0 if self.b.sim else 1.5)
        nu = self.lees_arm()                            # kup kan de arm verzetten: echte stand lezen
        if nu and None not in nu.values():
            self.hoeken.update(nu)
        self.rust()
        return vast                                     # None = de camera beslist of het gelukt is

    def grijp_en_drop(self, wacht_om_te_leggen=0):
        """De hele greep. Geeft True (gelukt), False (niets vast) of None (weet het niet:
        laat de camera beslissen in naderen_grijpen.py)."""
        if getattr(P, "GRIJP_METHODE", "arm") == "skill":
            for t in range(wacht_om_te_leggen, 0, -1):
                print(f"  leg het blokje op de grijpplek ... {t}")
                time.sleep(1)
            return self.grijp_met_skill()
        omlaag = self.grijp_pose()["arm_omlaag"]
        pauze = 0 if self.b.sim else P.GRIJP_PAUZE
        # 1. door de voorste knieen gaan (knielen)
        self.buig(True)
        # 2. arm (met dichte klauw) op de grond
        self.beweeg({P.ARM: omlaag}, P.ARM_ZAK_SNELHEID)
        time.sleep(pauze)
        # 3. klauw open
        self.beweeg({P.KLAUW: P.KLAUW_OPEN})
        time.sleep(pauze)
        for t in range(wacht_om_te_leggen, 0, -1):
            print(f"  leg het blokje voor de open klauw ... {t}")
            time.sleep(1)
        # 4. naar voor: een paar stapjes wandelen, daarna weer knielen (klauw zakt rond het blokje)
        if getattr(P, "GRIJP_WANDEL_TIJD", 0) > 0:
            self.wandel_naar_voor()
        else:
            self.naar_voor(True)
        time.sleep(pauze)
        # 5. pas dan de klauw dicht
        self.beweeg({P.KLAUW: P.KLAUW_DICHT}, P.ARM_SNELHEID * 0.5)
        time.sleep(0 if self.b.sim else 0.3)
        # 5. zit het blokje vast?
        vast = self.bij_grijpen() if self.bij_grijpen else self.klauw_vast()
        if vast is None and not self.b.sim:
            print("  !! kon de klauw niet uitlezen ('f')")
            if P.GRIJP_ALLEEN_ALS_VAST:
                vast = False
        if vast is False:                                   # niets vast: NIET naar achter
            print("  geen blokje vast -> loslaten en terug rechtstaan")
            self.beweeg({P.KLAUW: P.KLAUW_OPEN})
            self.beweeg({P.ARM: P.ARM_RUST})
            self.buig(False)
            self.rust()
            return False
        # 6. vast: optillen, rechtstaan, naar achter en droppen in het bakje
        self.beweeg({P.ARM: P.ARM_RUST}, P.ARM_SNELHEID * 0.5)
        self.buig(False)
        self.beweeg({P.ARM: P.ARM_ACHTER})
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
