"""
naderen_grijpen.py  -  naar een blokje toe en het in het bakje leggen
=====================================================================
Combineert de camera (kleur_blokjes), het wandelen (navigatie) en de arm.

Wat erin zit:
  * draaien in stapjes van 10 graden tot het blokje in het midden staat
  * stapjes van 5 cm vooruit tot het op de grijppositie ligt
  * pas grijpen als het 5 beelden na elkaar op de grijppositie ligt
  * de camera zit op de arm: tijdens het grijpen kijkt hij niet (arm.camera_mag_kijken)
  * gelukt? klauw-check, en anders met de camera: ligt het blokje er nog? -> max 2 keer opnieuw
  * opgeven na 60 s of als het blokje 15 beelden na elkaar weg is
  * nooit over de tape: stuit hij op de rand, dan grijpt hij daar (alleen als het blokje al bijna
    op de grijpplek ligt; anders geeft hij het op)
  * blokjes in een dropzone (nav.niet_oprapen) laat hij altijd liggen

TEST (F5): leg een blokje (kleur TEST_KLEUR) 20-50 cm voor de robot, recht of schuin.
Klaar als: 8 op 10 keer ligt het in het bakje.
"""

TEST_KLEUR = "blauw"

import time

import parameters as P
from kleur_blokjes import zoek_blokje, beoordeel, op_grijpplek


def ligt_er_nog(nav, kleur, beelden=6):
    """Kijk na het grijpen of het blokje nog op de grijpplek ligt (camera)."""
    t0 = time.time()
    while not nav.arm.camera_mag_kijken() and time.time() - t0 < 3:
        time.sleep(0.02)
    gezien = 0
    for _ in range(beelden):
        beeld = nav.cam.lees(na=nav.cam.tijd)
        if beeld is not None and op_grijpplek(zoek_blokje(beeld, kleur, negeer=nav.niet_oprapen)):
            gezien += 1
    return gezien > beelden // 2


def naderen_en_grijpen(nav, kleur, log=print):
    """True = blokje in het bakje, False = opgegeven."""
    arm = nav.arm
    nav.zoekend, nav.zoekkleur = False, kleur
    nav.status = f"naderen {kleur}"
    log(f"--- {kleur} blokje gezien: naderen ---")
    t0, kwijt, op_plek, pogingen = time.time(), 0, 0, 0
    vorige = None                      # (x_afw, y) van het blokje dat we volgen
    while True:
        if time.time() - t0 > P.NADER_MAX_TIJD and not nav.b.sim:
            log("  duurt te lang, ik geef dit blokje op")
            return False
        if nav.b.sim and time.time() - t0 > 20:
            return False
        if not arm.camera_mag_kijken():
            time.sleep(0.02)
            continue
        beeld = nav.cam.lees(na=nav.cam.tijd)            # wacht op een NIEUW beeld
        # blokjes in een dropzone vallen weg VOOR hij kiest (een stapel verbergt zo geen echt blokje)
        blok = zoek_blokje(beeld, kleur, bij=vorige, negeer=nav.niet_oprapen) if beeld is not None else None
        if blok is None:
            kwijt += 1
            if kwijt >= P.KWIJT_BEELDEN:
                log("  blokje kwijt")
                return False
            continue
        kwijt = 0
        vorige = (blok["x_afw"], blok["y"])
        oordeel = beoordeel(blok)
        if oordeel == "GRIJPEN":
            op_plek += 1
            if op_plek < P.GRIJP_BEELDEN:
                continue
            op_plek = 0
            log("  grijpen")
            vast = arm.grijp_en_drop()
            if vast is None:
                vast = not ligt_er_nog(nav, kleur)
            if vast:
                log("  in het bakje")
                return True
            pogingen += 1
            if pogingen > P.GRIJP_POGINGEN:
                log(f"  {pogingen} keer mislukt, ik geef op")
                return False
            log(f"  mislukt, opnieuw ({pogingen}/{P.GRIJP_POGINGEN})")
            continue
        op_plek = 0
        if oordeel in ("LINKS", "RECHTS"):
            g = nav.draai(P.NADER_DRAAI if oordeel == "LINKS" else -P.NADER_DRAAI)
            vorige = (vorige[0] + g / P.CAMERA_BEELDHOEK, vorige[1])   # blokje schuift mee in beeld
        else:                                        # NADEREN
            if nav.vooruit(P.NADER_STAP) in ("rand", "grens"):
                if P.GRIJP_Y is not None and blok["y"] < P.GRIJP_Y - 2 * P.GRIJP_Y_MARGE:
                    # het blokje ligt nog ver voor hem (voorbij de rand?): blind grijpen pakt niets
                    # of een ander blokje
                    log("  rand bereikt, maar het blokje ligt nog te ver: ik geef het op")
                    return False
                log("  rand bereikt: ik grijp hier")
                vast = arm.grijp_en_drop()
                return bool(vast) if vast is not None else not ligt_er_nog(nav, kleur)


def test():
    from navigatie import maak_alles
    b, cam, arm, nav, wereld = maak_alles()
    gelukt = 0
    try:
        b.stuur(P.CMD_RECHT)
        time.sleep(0 if b.sim else 2)
        arm.rust()
        for i in range(1, 11):
            if wereld:                                  # sim: telkens vanaf de start, blokje 35 cm verder
                nav.x, nav.y, nav.hoek = P.START_X + 0.2, P.START_Y + 0.2, P.START_HOEK
                wereld.blokjes = [(nav.x + 0.06 * (i % 3 - 1), nav.y + 0.20 + 0.03 * i, TEST_KLEUR)]
            else:
                input(f"\nTest {i}/10: leg een {TEST_KLEUR} blokje 20-50 cm voor hem. Enter = start")
            ok = naderen_en_grijpen(nav, TEST_KLEUR)
            gelukt += ok
            print("  ->", "gelukt" if ok else "niet gelukt")
    except KeyboardInterrupt:
        pass
    finally:
        b.sluit()
        cam.sluit()
    print(f"\n{gelukt} van de 10 in het bakje (doel: 8).")


if __name__ == "__main__":
    test()
