"""
opruimen.py  -  alle blokjes van 1 kleur zoeken, naar hun dropzone brengen en lossen
====================================================================================
Wat het doet: opruimen(kleur)
  1. zoek_ronde(kleur) uit zoek_ronde.py: blokjes zoeken en grijpen tot er BAKJE_LEEG_NA in het bakje zitten.
  2. bakje vol: naar_dropzone_en_lossen(kleur) uit naar_dropzone.py: naar de juiste AprilTag, omdraaien en 1 keer legen().
  3. OPRUIM_WEG_S vooruit, weg van de geloste blokjes, en weer vanaf 1.
  4. een volledige ronde (ZOEKRONDE_VOL_S) niets meer gevonden: de laatste blokjes wegbrengen en stoppen.
  Vindt en grijpt hij er 10 en is BAKJE_LEEG_NA 3, dan rijdt hij dus 4 keer: 3 + 3 + 3 + 1.
  Blokjes die al in de dropzone liggen, slaat hij over: ziet hij een blokje, dan zoekt hij eerst de tag van die kleur, en
  rekent uit of het binnen OPRUIM_DROPZONE_CM daarvan kan liggen. Bij twijfel laat hij het liggen.
  Hij stopt ook als hij de dropzone niet vindt (dan lost hij niet) of na OPRUIM_KLEUR_MAX_S s. Die tijd wordt tussen twee ritten gecontroleerd.
  Hij wandelt niet rond om te zoeken: hij vindt alleen blokjes die hij kan zien vanaf waar hij staat.
  Geeft (aantal weggebrachte blokjes, reden van stoppen).

Hoe testen: eerst moeten zoek_ronde.py en naar_dropzone.py apart lukken. Dan tabblad Robot > Connect Bittle en tabblad Camera > Connect,
maak het bakje leeg, ▶ Run en typ de kleur. Begin met 4 blokjes: dan moet hij 2 keer rijden. Stop in het paneel breekt het meteen af.

Klaar als: alle blokjes die hij kon zien in de juiste dropzone liggen en hij vanzelf stopt.
"""

NODIG = ["robot", "camera"]

import time

import parameters as P
import robot
import naar_dropzone   # zet ook de mappen grijpen, zoeken en legen op het zoekpad
import zoek_ronde
import grijpen


def opruimen(kleur):
    """Ruim alle blokjes van 'kleur' op die hij vindt. Geeft (aantal weggebracht, reden)."""
    einde, totaal = time.time() + P.OPRUIM_KLEUR_MAX_S, 0
    while True:
        _, reden = zoek_ronde.zoek_ronde(kleur, overslaan=naar_dropzone.ligt_bij_dropzone, stop_na_ronde=True)
        klaar = reden == zoek_ronde.RONDE_LEEG or time.time() >= einde
        aantal = robot.BLOKJES_IN_BAKJE   # legen() zet de teller op 0
        if aantal and (klaar or reden == zoek_ronde.BAKJE_VOL):
            print(f"{aantal} {kleur} blokje(s) in het bakje: naar de dropzone.", flush=True)
            if not naar_dropzone.naar_dropzone_en_lossen(kleur):
                reden = f"dropzone niet bereikt, nog {aantal} blokje(s) in het bakje"
                break
            totaal += aantal
            if not klaar:
                naar_dropzone.wandel_weg(P.OPRUIM_WEG_S)
        if klaar:
            break
    print(f"Opruimen gestopt ({reden}): {totaal} {kleur} blokje(s) weggebracht.", flush=True)
    return totaal, reden


def main():
    robot.controleer(robot=True, camera=True)
    kleur = grijpen.vraag_kleur()
    try:
        opruimen(kleur)
    finally:
        robot.rechtstaan()


if __name__ == "__main__":
    main()
