"""
opruimen.py  -  HOOFDPROGRAMMA: de Bittle ruimt alle blokjes op, kleur per kleur
===============================================================================
Na het commando "opruimen" (= dit script starten):
  voor elke kleur in de vaste volgorde (blauw, rood, groen, geel):
    1. zoekbanen aflopen en rondkijken, alleen naar die kleur
    2. blokje gezien -> naderen en grijpen (naderen_grijpen.py)
    3. bakje vol (BAKJE_MAX) -> naar de dropzone van die kleur (een hoek van de mat, DROPZONES in
       parameters.py), legen, weg van de zone wandelen, daarna verder zoeken
    4. een hele ronde niets meer van die kleur -> rest legen in de dropzone, volgende kleur
  Blokjes in een dropzone raapt hij nooit opnieuw op.
  Klaar als alle kleuren gedaan zijn (of na OPRUIM_MAX_TIJD als veiligheid).
Alles wat hij doet komt ook in logboek.txt.

Pas starten als alle losse tests uit het testplan geslaagd zijn!
Test zonder robot: zet VERBINDING = "sim" in parameters.py en druk F5.
Stoppen: q in het camerabeeld of Ctrl+C.
"""

SIM_BLOKJES_PER_KLEUR = 2      # alleen voor de simulatie
MAX_MISLUKT = 4                # zoveel keer na elkaar een blokje niet kunnen pakken -> volgende kleur

import time

import parameters as P
from legen import legen
from naderen_grijpen import naderen_en_grijpen
from navigatie import maak_alles


class Logboek:
    def __init__(self):
        self.f = open(P.LOGBOEK, "a", encoding="utf-8")
        self("=" * 60)
        self(f"OPRUIMEN gestart {time.strftime('%Y-%m-%d %H:%M:%S')}")

    def __call__(self, tekst):
        print(tekst)
        self.f.write(f"{time.strftime('%H:%M:%S')} {tekst}\n")
        self.f.flush()


def breng_naar_zone(nav, b, arm, wereld, kleur, log):
    """Naar de dropzone van deze kleur, het bakje legen en weer weg van de zone wandelen."""
    nav.naar_dropzone(kleur)
    legen(b, arm, wereld)
    nav.weg_van_dropzone()
    log(f"  bakje geleegd in de dropzone van {kleur}")


def opruimen():
    log = Logboek()
    b, cam, arm, nav, wereld = maak_alles(blokjes=SIM_BLOKJES_PER_KLEUR)
    nav.log_uit = log
    t_start, totaal = time.time(), 0
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        arm.rust()
        for i, kleur in enumerate(P.KLEUR_VOLGORDE):
            in_bakje = 0
            zone = P.DROPZONES[kleur]
            log(f"\n##### KLEUR {i+1}/{len(P.KLEUR_VOLGORDE)}: {kleur.upper()} -> dropzone "
                f"{zone['zij']}{zone['rand']} #####")
            nav.zoekkleur = kleur
            mislukt = 0
            while nav.zoek_ronde():
                if not naderen_en_grijpen(nav, kleur, log):
                    mislukt += 1
                    nav.volgende_punt()
                    if mislukt >= MAX_MISLUKT:
                        log(f"  {mislukt} keer na elkaar mislukt: ik ga verder met de volgende kleur")
                        break
                    continue
                mislukt = 0
                in_bakje += 1
                totaal += 1
                log(f"  {in_bakje} {kleur} in het bakje")
                if in_bakje >= P.BAKJE_MAX:
                    log("  bakje vol -> tussendoor legen")
                    breng_naar_zone(nav, b, arm, wereld, kleur, log)
                    in_bakje = 0
                if time.time() > nav.einde:
                    break
            log(f"  geen {kleur} meer gevonden in een hele ronde")
            if in_bakje:
                breng_naar_zone(nav, b, arm, wereld, kleur, log)
            if time.time() > nav.einde:
                log("Maximale tijd voorbij: ik stop.")
                break
        nav.zoekkleur = None
        minuten = (time.time() - t_start) / 60
        log(f"\nKLAAR: {totaal} blokjes opgeruimd in {minuten:.1f} min, "
            f"{nav.afstand_totaal:.1f} m gewandeld, {nav.draaien_totaal:.0f} graden gedraaid.")
    except KeyboardInterrupt:
        log("Gestopt door de gebruiker.")
    finally:
        b.sluit()
        cam.sluit()
    if wereld:
        return wereld.resultaat()
    return 0


if __name__ == "__main__":
    opruimen()
