"""
legen.py  -  het bakje leegmaken in de dropzone
===============================================
De Bittle staat al met zijn rug naar de boven- of onderrand in de dropzone (dat doet navigatie.naar_dropzone).
Hij gaat diep ZITTEN: voorpoten gestrekt, achterpoten helemaal geplooid. Zo kantelt het bakje
naar achter en vallen de blokjes achter hem op de stapel. Daarna staat hij weer recht.

Hoe (vloeiend, zonder "twerken"):
  1. eerst het eigen Petoi-commando "ksit": de Bittle gaat zelf vloeiend zitten en weet dat hij
     schuin mag staan (zijn gyroscoop werkt dan niet tegen)
  2. alleen als jullie houding afwijkt van "sit": rustig bijsturen naar jullie houding
  3. even blijven zitten, terug naar "sit", en met "kbalance" weer rechtstaan

Twee manieren (parameters.py, LEGEN_METHODE):
  "pose"   eigen zithouding (standaard). De hoeken komen uit legen_pose.json (zelf afgesteld met
           MODUS = "afstellen" hieronder), of anders uit LEGEN_POSE in parameters.py.
  "skill"  een bestaand Petoi-commando (LEGEN_SKILL), bv. "ksit" of "khu".

TEST (F5) - kies MODUS:
  "legen"      1 keer het bakje leegmaken (doe er eerst 3 blokjes in)
  "afstellen"  de zithouding zelf instellen met de echte robot. Typ in de Shell:
                 voor 60          beide voorste schouders (joints 8 en 9) op 60 graden
                 voorknie 0       beide voorste knieen (12 en 13) op 0 graden
                 achter 120       beide achterste schouders (10 en 11)
                 achterknie =-60  beide achterste knieen (14 en 15) op -60  (negatief: met = ervoor)
                 voor +10         10 graden BIJ        voor -10   10 graden ERAF
                 dieper / hoger   achterpoten 5 graden verder plooien / minder plooien
                 8 55             1 joint apart (8-15)
                 lees             de echte hoeken van de robot uitlezen
                 toon             de huidige hoeken tonen
                 test             de hele legen-beweging proberen met deze houding
                 opslaan          bewaren in legen_pose.json -> 'legen' gebruikt ze voortaan automatisch
                 stop             afsluiten
Klaar als: het bakje is leeg en de blokjes liggen binnen 10 cm van de plek, zonder dat hij omvalt.
"""

MODUS = "legen"

import json
import os
import time

import parameters as P

STAND = {j: 30 for j in range(8, 16)}          # poten in "balance" (uit petoi_skills.json)
ZIT = {8: 45, 9: 45, 10: 105, 11: 105, 12: 45, 13: 45, 14: -45, 15: -45}   # poten in Petoi "sit"
POSE_BESTAND = os.path.join(P.MAP, "legen_pose.json")
GROEPEN = {"voor": (8, 9), "achter": (10, 11), "voorknie": (12, 13), "achterknie": (14, 15)}
HULP = ("  Voorbeelden: dieper | hoger | voor 60 | voorknie 0 | achter 120 | achterknie =-60 | voor +10 | 8 55"
        " | test | opslaan | stop")


def laad_pose():
    """Zithouding: eerst legen_pose.json (zelf afgesteld), anders LEGEN_POSE uit parameters.py."""
    try:
        with open(POSE_BESTAND) as f:
            return {int(j): int(a) for j, a in json.load(f).items()}
    except (OSError, ValueError):
        return dict(P.LEGEN_POSE)


def beweeg_poten(bittle, van, naar, duur=None):
    """Vloeiend van de ene houding naar de andere (alleen de poten, joints 8-15).
    In kleine stapjes van max LEGEN_STAP graden, verdeeld over 'duur' seconden, met een
    heel zachte start en stop (zo schokt hij niet bij het vertrekken en aankomen)."""
    duur = P.LEGEN_DUUR if duur is None else duur
    grootste = max(abs(naar[j] - van[j]) for j in naar)
    stappen = max(1, int(grootste / max(1, P.LEGEN_STAP)))
    t0 = time.time()
    for i in range(1, stappen + 1):
        if bittle.sim:
            break
        t = i / stappen
        f = t * t * t * (t * (6 * t - 15) + 10)        # extra zacht vertrekken en afremmen
        bittle.zet_hoeken({j: van[j] + (naar[j] - van[j]) * f for j in naar})
        wacht = t0 + duur * t - time.time()             # gelijk verdeeld over de tijd
        if wacht > 0:
            time.sleep(wacht)
    bittle.zet_hoeken(naar)


def legen(bittle, arm=None, wereld=None, duur=None, pose=None):
    if arm is not None:
        arm.rust()
    bittle.stuur(P.CMD_STIL)
    time.sleep(0 if bittle.sim else 0.5)
    if P.LEGEN_METHODE == "skill":
        bittle.stuur(P.LEGEN_SKILL)
        time.sleep(0 if bittle.sim else P.LEGEN_SKILL_DUUR)
        if arm is not None:
            arm.rust()
    else:
        pose = pose or laad_pose()
        ga_zitten(bittle, pose, duur)
        time.sleep(0 if bittle.sim else P.LEGEN_HOUDEN)
        sta_op(bittle, pose, duur)
        if arm is not None:
            arm.rust()                                 # "ksit" beweegt ook de klauw: arm terug in rust
    if wereld is not None:
        wereld.legen()
    bittle.stuur(P.CMD_STIL)
    time.sleep(0 if bittle.sim else 0.8)


def ga_zitten(bittle, pose, duur=None):
    """Eerst zelf vloeiend zitten met ksit, dan (als het anders is) rustig bijsturen naar 'pose'."""
    bittle.stuur("ksit")
    time.sleep(0 if bittle.sim else P.LEGEN_ZIT_TIJD)
    if pose != ZIT:
        beweeg_poten(bittle, ZIT, pose, duur)


def sta_op(bittle, pose, duur=None):
    """Terug naar 'sit' en dan zelf vloeiend rechtstaan met kbalance."""
    if pose != ZIT:
        beweeg_poten(bittle, pose, ZIT, duur)
    bittle.stuur(P.CMD_STIL)
    time.sleep(0 if bittle.sim else P.LEGEN_ZIT_TIJD)


# ---------------------------------------------------------------------- hoeken uitlezen
def lees_hoeken(bittle):
    """De echte hoeken van joints 8-15 met het 'j'-commando, of {} als dat niet lukt."""
    rijen = []
    for regel in bittle.vraag("j", 1.0):
        try:
            rijen.append([int(float(x)) for x in regel.replace(",", " ").split()])
        except ValueError:
            continue
    for i in range(len(rijen) - 1):
        kop, waarden = rijen[i], rijen[i + 1]
        if kop[:3] == [0, 1, 2] and len(kop) == len(waarden):
            alles = dict(zip(kop, waarden))
            return {j: alles[j] for j in range(8, 16) if j in alles}
    if rijen and len(rijen[-1]) >= 16:
        return {j: rijen[-1][j] for j in range(8, 16)}
    return {}


def nieuwe_waarde(oud, tekst):
    """'60' = op 60, '=-60' = op -60, '+10' = 10 bij, '-10' = 10 eraf. None = geen getal."""
    try:
        if tekst.startswith("="):
            return int(float(tekst[1:]))
        if tekst.startswith(("+", "-")):
            return oud + int(float(tekst))
        return int(float(tekst))
    except ValueError:
        return None


def verwerk(pose, opdracht):
    """Pas de houding aan volgens 1 opdracht (bv. ['voor', '60']). Geeft de aangepaste joints of None."""
    if opdracht in (["dieper"], ["hoger"]):
        teken = 1 if opdracht[0] == "dieper" else -1
        for j in GROEPEN["achter"]:
            pose[j] = max(-125, min(125, pose[j] + 5 * teken))      # achterpoten verder onder hem
        for j in GROEPEN["achterknie"]:
            pose[j] = max(-125, min(125, pose[j] - 5 * teken))  # en verder geplooid
        return GROEPEN["achter"] + GROEPEN["achterknie"]
    if len(opdracht) != 2:
        return None
    doel, waarde = opdracht
    joints = GROEPEN.get(doel) or ((int(doel),) if doel.isdigit() and 8 <= int(doel) <= 15 else None)
    if not joints:
        return None
    for j in joints:
        nieuw = nieuwe_waarde(pose[j], waarde)
        if nieuw is None:
            return None
        pose[j] = max(-125, min(125, nieuw))
    return joints


# ---------------------------------------------------------------------- TESTS
def test_legen():
    from bittle_verbinding import Bittle
    b = Bittle()
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        input("Doe 3 blokjes in het bakje. Enter = legen")
        legen(b)
        print("Klaar. Is het bakje leeg en staat hij nog recht? Noteer het in het testlog.")
    finally:
        b.sluit()


def test_afstellen():
    from bittle_verbinding import Bittle
    b = Bittle()
    pose = laad_pose()
    bron = "legen_pose.json" if os.path.exists(POSE_BESTAND) else "parameters.py"
    print(f"Start-houding uit {bron}: {pose}")
    print(HULP)
    try:
        b.stuur(P.CMD_STIL)
        time.sleep(0 if b.sim else 1.5)
        ga_zitten(b, pose)
        while True:
            opdracht = input("legen-houding> ").strip().lower().split()
            if not opdracht:
                continue
            woord = opdracht[0]
            if woord in ("stop", "q"):
                break
            if woord == "toon":
                print(" ", pose)
            elif woord == "lees":
                echt = lees_hoeken(b)
                print("  echte hoeken:", echt or "(niets ontvangen)")
                pose.update(echt)
            elif woord == "opslaan":
                with open(POSE_BESTAND, "w") as f:
                    json.dump({str(j): a for j, a in sorted(pose.items())}, f, indent=2)
                print(f"  Bewaard in legen_pose.json: {pose}")
                print('  Zorg dat in parameters.py LEGEN_METHODE = "pose" staat.')
            elif woord == "test":
                sta_op(b, pose)
                time.sleep(0 if b.sim else 1.0)
                legen(b, pose=pose)
                ga_zitten(b, pose)
                print("  Zo ziet legen eruit. Hij zit weer in de houding om verder af te stellen.")
            else:
                oud = dict(pose)
                joints = verwerk(pose, opdracht)
                if joints is None:
                    print("  Dat ken ik niet." + HULP[1:])
                    continue
                beweeg_poten(b, oud, pose, 0.6)
                print(" ", {j: pose[j] for j in joints})
        sta_op(b, pose)
    except KeyboardInterrupt:
        pass
    finally:
        b.sluit()


if __name__ == "__main__":
    {"legen": test_legen, "afstellen": test_afstellen}[MODUS]()
