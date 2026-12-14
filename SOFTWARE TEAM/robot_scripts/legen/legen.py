"""
legen.py  -  het bakje leegmaken: gaan zitten en schudden
==========================================================
Wat het doet: legen() doet
  1. de arm in rust (ARM_RUST)
  2. de gyro zoals GYRO_PER_ACTIE["legen"]
  3. ksit en LEGEN_ZIT_WACHT s wachten (daarna de arm opnieuw in rust, want ksit zet hem op 0)
  4. LEGEN_SCHUD_AANTAL keer kort heen en weer schudden, zodat de blokjes uit het bakje glijden. LEGEN_SCHUD_MANIER:
     "voorpoten" (voorschouders 8/9 en voorknieen 12/13) of "achterpoten" (achterknieen 14/15), LEGEN_SCHUD_HOEK graden rond
     de sit-hoeken, links en rechts gelijk, LEGEN_SCHUD_TEMPO s per keer
  5. LEGEN_HOUDEN s blijven zitten
  6. rechtstaan met kbalance; de teller robot.BLOKJES_IN_BAKJE wordt 0

Hoe testen: tabblad Robot > Connect Bittle, doe 3 blokjes in het bakje, kies hier legen/legen.py en druk ▶ Run. Antwoord op
"Bakje leeg? j/n". Daarna kun je de schuifjes boven de uitleg aanpassen en met Enter opnieuw proberen, of "stop" typen.
"Opslaan" zet de waarden in parameters.py.

Klaar als: het bakje is leeg (j), de blokjes liggen achter hem en hij staat weer recht zonder om te vallen.
"""

NODIG = ["robot"]

import json
import time

import parameters as P
import robot

SCHUD_JOINTS = {"voorpoten": (8, 9, 12, 13), "achterpoten": (14, 15)}


def legen():
    """Maak het bakje leeg, met de instellingen die nu in het paneel staan."""
    w = robot.legen_instellingen()
    manier = w["schud_manier"]
    if manier not in SCHUD_JOINTS:
        raise SystemExit(f"LEGEN_SCHUD_MANIER moet een van {', '.join(SCHUD_JOINTS)} zijn, niet {manier!r}.")
    print(f"Legen: {w['aantal']} keer schudden met de {manier} ({w['hoek']} graden, {w['tempo']:g} s), "
          f"daarna {w['houden']:g} s blijven zitten.", flush=True)
    # Geen robot.stil() of robot.rechtstaan() hierbinnen: die zetten de gyro op "stilstaan".
    _arm_rust()
    robot.gyro_voor("legen")
    robot.skill("ksit", w["zit_wacht"])
    _arm_rust()                                  # ksit zet de arm op 0
    _schud(w)
    time.sleep(w["houden"])
    robot.stuur(P.CMD_STIL, P.LEGEN_ZIT_TIJD)    # rechtstaan
    _arm_rust()
    robot.bakje_leeg()


def _arm_rust():
    robot.stuur(f"i {P.ARM} {P.ARM_RUST} {P.KLAUW} {P.KLAUW_DICHT}", P.LEGEN_ARM_WACHT)


def sit_poten():
    """{joint: hoek} van de 8 poten in de Petoi-houding "sit" (petoi_skills.json)."""
    with open(P.SKILLS_BESTAND, encoding="utf-8") as bestand:
        frame = json.load(bestand)["skills"]["sit"]["frames"][0]
    return {j: frame[j] for j in range(8, 16)}


def _pose(hoeken):
    """1 "#pose"-commando: alle poten tegelijk."""
    return "#pose " + " ".join(f"{j} {hoek}" for j, hoek in hoeken.items())


def _schud(w):
    if not w["aantal"]:
        return
    sit = sit_poten()
    joints = SCHUD_JOINTS[w["schud_manier"]]
    heen, weer = ({j: hoek + (teken * w["hoek"] if j in joints else 0) for j, hoek in sit.items()} for teken in (1, -1))
    for nummer in range(1, w["aantal"] + 1):
        print(f"  schud {nummer}/{w['aantal']}", flush=True)
        robot.stuur(_pose(heen), w["tempo"] / 2)
        robot.stuur(_pose(weer), w["tempo"] / 2)
    robot.stuur(_pose(sit), w["tempo"] / 2)      # terug naar de sit-hoeken


def testen():
    while True:
        legen()
        while True:
            antwoord = robot.vraag("Bakje leeg? j/n").strip().lower()
            if antwoord in ("j", "n"):
                break
        print(f"Resultaat: bakje {'leeg' if antwoord == 'j' else 'NIET leeg'}.", flush=True)
        verder = robot.vraag("Pas de schuifjes aan, doe blokjes in het bakje en druk Enter om opnieuw te proberen, of typ stop")
        if verder.strip().lower() == "stop":
            break


def main():
    robot.controleer(robot=True)
    robot.rechtstaan()
    testen()


if __name__ == "__main__":
    main()
