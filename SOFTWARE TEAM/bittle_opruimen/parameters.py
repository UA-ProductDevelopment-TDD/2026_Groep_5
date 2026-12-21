"""
parameters.py  -  ALLE instellingen van de opruimrobot op 1 plek.
==================================================================
Bijsturen na een test? Pas de waarde HIER aan, niet in de andere scripts.
Elke waarde komt uit de tabel "Harde parameters" in het overzicht.
  (A) = afgesproken met het team
  (V) = voorstel, mag nog veranderen
  (M) = te meten met de echte robot (nu een schatting!)

Afstanden in meter, hoeken in graden, tijden in seconden.
"""

# ============================================================ VERBINDING MET DE BITTLE
VERBINDING = "serieel"          # "ble"     = Bluetooth Low Energy, zonder koppelen (zoals bittle_zone)
                            # "serieel" = gekoppelde Bluetooth-COM-poort of USB-kabel (zoals zoek_en_grijp)
                            # "sim"     = geen robot: commando's worden alleen getoond
BITTLE_NAAM = "BittleC9"    # begin van de Bluetooth-naam van jullie Bittle
POORT = None                # bv. "COM7" bij "serieel". None = automatisch zoeken
BAUD = 115200
TOON_COMMANDOS = False      # True = elk commando naar de Bittle printen
STEM_UIT = True             # bij elke verbinding "XAd" sturen: de Bittle reageert niet meer op spraakcommando's
                            # (weer aanzetten kan met "XAc" in de seriele monitor of de Petoi-app)
BALANS_UIT = True           # auto-balance (gyroscoop) UIT tijdens elk script: minder trillen/wiebelen.
                            # Gebeurt bij het verbinden ('G'), en bij het afsluiten gaat hij weer aan.

# ============================================================ CAMERA
# De XIAO ESP32S3 Sense draait het voorbeeld "CameraWebServer" (Arduino) en zit op hetzelfde wifi.
# Het IP-adres zie je in de Serial Monitor van de Arduino IDE als de XIAO opstart.
CAMERA_BRON = "http://172.20.10.12:81/stream"   # XIAO op de iPhone-hotspot. Android: "http://10.83.213.103:81/stream". 0 = webcam pc
CAMERA_VAST_ZETTEN = False   # witbalans en belichting van de XIAO vastzetten (stabielere kleuren)
CAMERA_RESOLUTIE = 6        # XIAO framesize: 5 = QVGA 320x240, 6 = CIF 400x296, 8 = VGA 640x480
TOON_BEELD = True           # venster met het camerabeeld + wat de robot ziet

# ============================================================ GANG (Petoi-commando's)
CMD_VOORUIT = "kwkF"        # (A) wandelen, niet kruipen
                            # Tip: de firmware heeft ook gangen voor een Bittle MET arm (kwkArmF,
                            # ktrArmF, kvtArmF). Loopt hij scheef of schuift hij? Probeer kwkArmF
                            # (en kalibreer daarna opnieuw).
CMD_LINKS = "kvtL"          # (A) draaien op de plaats
CMD_RECHTS = "kvtR"         # (A)
CMD_STIL = "kbalance"       # (A) stilstaan
CMD_RECHT = "kup"           # rechtstaan
CMD_RUST = "d"              # servo's uit (op het einde)
PAUZE_NA_STOP = 0.5         # (V) stabiel staan na elke beweging

# ============================================================ MAT (zie "De mat" in het overzicht)
# Oorsprong (0,0) = binnenkant van de linker onderhoek van de tape. x naar rechts, y naar boven.
MAT_BREEDTE = 1.00          # (V) m
MAT_LENGTE = 1.50           # (V) m
MARGE = 0.20                # (V) zoekbanen blijven zoveel van de linker- en rechtertape (iets verder dan waar hij op de rand reageert)
START_X, START_Y = 0.50, 0.20   # (V) waar het midden van de Bittle start (onderaan in het midden, tussen 2 dropzones)
START_HOEK = 90.0           # kop naar boven (+y)

# ============================================================ DROPZONES (1 per kleur, in de 4 hoeken)
# Zie DROPZONES_STRATEGIE.md. Rechthoek = midden (x, y) + ZONE_BREEDTE x ZONE_DIEPTE, binnenkant van de tape.
# Op de mat: omtrek met WIT/lichtgrijs schilderstape (zwart = rand, kleur = blokje!).
ZONE_BREEDTE = 0.30         # (V) m, langs de boven/onderrand
ZONE_DIEPTE = 0.20          # (V) m, van de boven/onderrand naar binnen
DROPZONES = {               # (V) "rand" = boven/onder, "zij" = links/rechts: in welke hoek de zone ligt
    "blauw": {"midden": (0.15, 1.40), "rand": "boven", "zij": "links"},
    "rood":  {"midden": (0.85, 1.40), "rand": "boven", "zij": "rechts"},
    "groen": {"midden": (0.15, 0.10), "rand": "onder", "zij": "links"},
    "geel":  {"midden": (0.85, 0.10), "rand": "onder", "zij": "rechts"},
}
ZONE_BUFFER = 0.03          # (V) blokjes tot zoveel buiten een zone ook niet oprapen
ZONE_GANG = 0.10            # (V) zoekveld blijft zoveel van de zones (zoekveld y = 0,30 .. 1,20)
DROP_AANLOOP_X = 0.50       # (V) middenkolom waarin hij naar de boven/onderrand rijdt (daar ligt nooit een stapel)
DROP_ZIJ_AFSTAND = 0.18     # (M) midden Bittle zo ver van de zijrand bij het legen
DROP_WEG = 0.15             # (V) na het legen zoveel rechtdoor weg van de rand
DROP_VOLGENDE = 0.05        # (V) bij elk volgend bezoek aan dezelfde zone legt hij zoveel VERDER van de rand
                            #     (nieuwe stapel net voor de vorige). Anders draait hij vlak naast de oude
                            #     stapel en veegt zijn achterkant erover.
DROP_MAX_VERSCHUIF = 0.10   # (M) nooit verder dan dit, anders vallen de blokjes buiten de zone
                            #     (hangt af van waar de blokjes landen: meten!)

# ============================================================ KLEUREN (blokjes)
KLEUR_VOLGORDE = ["blauw", "rood", "groen", "geel"]   # (A) volgorde van opruimen; de zone per kleur staat in DROPZONES
# HSV-grenzen (tint 0-179, verzadiging 0-255, helderheid 0-255).
# Rood: uit zoek_en_grijp_rood (afgesteld op jullie foto's in "Kleuren foto's/Rood").
# Blauw: afgesteld op "Kleuren foto's/Blauw" (blokje is daar donker en weinig verzadigd:
#        tint 105-124, verzadiging 40-95, helderheid 45-72). Max helderheid 160 zodat een
#        wit/blauw laptopscherm niet meetelt.
# Geel en groen: uit lego_kleur.py, nog NIET getest op echte foto's (M).
# Let op: die foto's zijn met de laptopwebcam gemaakt. Met de XIAO opnieuw afstellen (M):
#   kleur_blokjes.py  ->  AFSTELLEN = True
KLEUREN = {
    "rood":  [((0, 90, 45), (12, 255, 255)), ((165, 90, 45), (179, 255, 255))],
    "blauw": [((100, 40, 35), (128, 255, 160))],
    "geel":  [((20, 120, 100), (35, 255, 255))],
    "groen": [((40, 80, 50), (85, 255, 255))],
}
MIN_DEEL = 0.002            # vlekjes kleiner dan 0,2% van het beeld negeren (ruis)
MIDDEN_MARGE = 0.15         # (V) blokje is "midden" binnen +-15% van de beeldbreedte
# Grijppositie (M): waar het blokje in beeld staat als het precies onder de klauw ligt.
# 0 = bovenkant beeld, 1 = onderkant. Meten: blokje met de hand onder de klauw leggen en
# in kleur_blokjes.py aflezen. Tot dan: oppervlak-regel uit zoek_en_grijp (6% van het beeld).
GRIJP_Y = 0.93              # (M) blokje op ~4 cm voor de klauw (gemeten 07/12: y=0.9)
GRIJP_Y_MARGE = 0.04
DICHTBIJ = 0.06             # zolang GRIJP_Y None is: grijpen als het blokje 6% van het beeld vult

ZIEN_BEELDEN = 3            # (V) zo vaak na elkaar zien = bevestigd
ZIEN_MAX_AFSTAND = 0.55     # (V) bij het zoeken blokjes verder dan 55 cm negeren (te klein om te volgen)
KWIJT_BEELDEN = 15          # (V) zo vaak na elkaar niets = kwijt
GRIJP_BEELDEN = 5           # zo vaak na elkaar op de grijppositie voor hij grijpt

# ============================================================ RAND (zwarte tape)
DONKER_DREMPEL = 70         # (M) grijswaarde 0-255: donkerder = tape
DONKER_MAX_VERZADIGING = 60 # (M) tape is zwart/grijs: meer kleur dan dit = geen tape (bv. donkerblauw blokje)
RAND_ZONE = 0.55            # alleen het onderste deel van het beeld bekijken (55%)
RAND_REAGEER = 0.85         # (M) lijn lager dan 85% van het beeld -> reageren (met ZICHT hieronder: ~18 cm)
RAND_AFSTAND = 0.18         # (M) reserve: afstand tot de tape als hij die niet uit het beeld kan halen
LIJN_MIN_DIKTE = 0.02       # een donkere strook moet minstens 2% van de beeldhoogte dik zijn
DUBBEL_MAX_GAT = 0.15       # licht tussen 2 lijnen mag max 15% van de beeldhoogte zijn
RAND_WEGDRAAI = (120, 150)  # (A) willekeurige draai weg van een gewone rand
HOEK_WEGDRAAI = 135         # (V) draai in een hoek

# ============================================================ WAT ZIET DE CAMERA WAAR? (M)
# Om te weten waar een blokje op de mat ligt (bv. om blokjes in de dropzones niet opnieuw op te rapen).
# Meten: blokje recht voor de robot leggen, y aflezen in kleur_blokjes.py ("live"), afstand meten
# van het midden van de Bittle tot het blokje.
ZICHT_DICHT = (0.95, 0.10)  # (M) (y in beeld, afstand in m): blokje onderaan in beeld ligt 10 cm voor hem
ZICHT_VER = (0.35, 0.60)    # (M) blokje op y 0.35 ligt 60 cm voor hem
CAMERA_BEELDHOEK = 60       # (M) graden van links naar rechts in beeld
SCHEEF_CORRECTIE = True     # richting juistzetten met de hoek van de tape in beeld

# ============================================================ ZOEKEN
BAAN_AFSTAND = 0.25         # (V) afstand tussen zoekbanen
KIJK_AFSTAND = 0.40         # (V) om de zoveel meter rondkijken
KIJK_HOEK = 60              # (A) 60 graden links en rechts kijken
KIJK_PAUZE = 0.3            # (A) zo lang stilstaan per kijkrichting
STAP = 0.50                 # max stuk in 1 keer vooruit
KIJK_TIJDENS_WANDELEN = True  # (A) stoppen zodra hij onderweg iets ziet

# ============================================================ NADEREN
NADER_DRAAI = 10            # (V) graden per draaistapje
NADER_STAP = 0.05           # (V) m per stapje vooruit
NADER_MAX_TIJD = 60         # (V) s, daarna opgeven
GRIJP_POGINGEN = 2          # (A) max 2 keer opnieuw proberen na een mislukte greep

# ============================================================ ARM (uit zoek_en_grijp_rood_v3: neem jullie afgestelde waarden over!)
NEK, ARM, KLAUW = 0, 1, 2   # joints: nek wordt nooit gestuurd
KLAUW_OPEN = 40             # (M) joint 2
KLAUW_DICHT = 0             # (M)
ARM_OMLAAG = -40            # (M) joint 1: grijpen
ARM_BOVEN_BLOK = ARM_OMLAAG + 10   # (M) joint 1: eerst tot net BOVEN het blokje zakken, daar de klauw openen
ARM_ZAK_SNELHEID = 60       # (V) graden/s: het laatste stuk traag naar het blokje toe
# Hoe grijpt hij?  "skill" = standaard Petoi-grijpskill (Bittle X+Arm-firmware), "arm" = eigen armbeweging
GRIJP_METHODE = "arm"      
GRIJP_SKILL = "kpickF"      # (M) "kpickF" = voor de arm, "kpickD" = onder de arm, "khunt" = snel grijpen
GRIJP_SKILL_DUUR = 5.0      # (M) s wachten tot de skill helemaal klaar is
# Door de voorpoten gaan bij het grijpen (de arm komt niet laag genoeg als hij rechtstaat)
GRIJP_BUIG_FACTOR = 0.6     # (M) 0 = niet buigen, 1 = volledig "buttUp" (voor laag, achter hoog). Te hoog? -> 0.6, 0.7 ...
GRIJP_BUIG_POSE = {8: 90, 9: 90, 10: 45, 11: 45, 12: -60, 13: -60, 14: 5, 15: 5}   # Petoi "buttUp" (joints 8-15)
GRIJP_STAND = {j: 30 for j in range(8, 16)}   # poten als hij gewoon staat ("balance")
GRIJP_BUIG_DUUR = 1.5       # (V) s om te buigen en weer recht te komen
GRIJP_ALLEEN_ALS_VAST = False  # (A) alleen naar achter zwaaien als de klauw-check zegt dat er iets vast zit
ARM_BOVEN_MARGE = 15        # (V) klauw gaat open zoveel graden boven de grondhoek
GRIJP_PAUZE = 0.4           # (V) s pauze tussen klauw open / arm naar voor / klauw dicht (niet tegelijk)
# Beweging NAAR VOOR met open klauw op de grond (na het zakken, voor de klauw dicht gaat).
# Verschil t.o.v. de kameel-houding: "poten" = {joint: graden erbij}, "arm" = graden erbij.
# Achterste schouders (10, 11) kleiner = achterpoten duwen naar achter = lijf schuift naar voor.
# Afstellen met grijp_afstellen.py:  stap  /  stap achter -5  /  stap arm -5  -> opslaan
GRIJP_STAP = {"poten": {}, "arm": 0}   # (M) eerst alleen de arm; poten erbij via grijp_afstellen.py
GRIJP_STAP_DUUR = 0.8       # (V) s voor de beweging naar voor
# Naar voor door te WANDELEN (met open klauw), daarna weer knielen. 0 = niet wandelen, dan GRIJP_STAP.
GRIJP_WANDEL_CMD = "kwkF"   # (A) gewone wandelgang
GRIJP_WANDEL_TIJD = 0.6     # (M) s wandelen: verder = groter, minder = kleiner
GRIJP_GYRO_UIT = False      # (M) gyroscoop uit tijdens het buigen (anders wiebelt hij heen en weer)
GYRO_SCHAKEL = "G"          # Petoi-commando dat de gyroscoop aan/uit schakelt (wisselt telkens)
# Kameel-houding + grondhoek van de arm, afgesteld met grijp_afstellen.py (wint van de waarden hierboven)
# (bestand: GRIJP_POSE_BESTAND, onderaan)
ARM_RUST = -25              # (M)zoekstand = camerahoek
ARM_ACHTER = 180            # (M) boven het bakje
ARM_SNELHEID = 200          # (V) graden per seconde, zacht starten en stoppen
ARM_TIK = 0.02              # elke 0,02 s een nieuwe hoek sturen
CAMERA_BLIND_NA = 0.5       # (A) camera pas 0,5 s na "arm in rust" weer vertrouwen

# ============================================================ BAKJE EN LEGEN (de dropzones staan bij MAT)
BAKJE_MAX = 4               # (M) zoveel blokjes passen in het bakje
LEGEN_AFSTAND = 0.18        # (M) midden van de Bittle zoveel van de boven- OF onderrand bij het legen
LEGEN_METHODE = "pose"      # "pose" = eigen zithouding (legen_pose.json of LEGEN_POSE), "skill" = bestaand commando
LEGEN_SKILL = "khu"         # (M) Petoi-skill "hu" (hands up): gaat op zijn ACHTERPOTEN staan, heft de
                            #     voorpoten en zakt daarna terug. Alternatief: "kbx" (boksen, ook op de
                            #     achterpoten, maar langer). "ksit" = alleen zitten (kantelt maar 30 graden).
LEGEN_SKILL_DUUR = 6.0      # (M) s wachten tot de skill helemaal klaar is
# (M) Zithouding om te legen: voorpoten gestrekt, achterpoten helemaal geplooid.
# Joints: 8-11 schouders (links-voor, rechts-voor, rechts-achter, links-achter), 12-15 knieen (zelfde volgorde).
# Startwaarde = de Petoi-houding "sit" uit petoi_skills.json. Stel de echte houding af met
# legen.py -> MODUS = "afstellen" en typ "opslaan": dan komt ze in legen_pose.json en wint die van deze regel.
LEGEN_POSE = {8: 45, 9: 45, 10: 105, 11: 105, 12: 45, 13: 45, 14: -45, 15: -45}
LEGEN_HOUDEN = 2.0          # (V) zo lang blijven zitten
LEGEN_DUUR = 2.0            # (V) s wachten tot hij helemaal zit (en tot hij weer recht staat)
LEGEN_ZIT_TIJD = 1.0        # (V) s wachten na "kbalance" op het einde
LEGEN_STAPPEN = 1           # (M) in hoeveel commando's hij gaat zitten. 1 = alle poten in 1 keer (de Bittle
                            #     beweegt ze dan zelf tegelijk). Schiet hij te bruusk? Probeer 2 of 3.
LEGEN_STAP = 3              # (V) max graden per stapje naar de zithouding (legen.py, beweeg_poten). Kleiner = vloeiender

OPRUIM_MAX_TIJD = 15 * 60   # (V) s, veiligheid: daarna stopt opruimen.py hoe dan ook

# ============================================================ BESTANDEN
import os as _os
MAP = _os.path.dirname(_os.path.abspath(__file__))
KALIBRATIE_BESTAND = _os.path.join(MAP, "kalibratie.json")
LOGBOEK = _os.path.join(MAP, "logboek.txt")
GRIJP_POSE_BESTAND = _os.path.join(MAP, "grijp_pose.json")   # kameel-houding uit grijp_afstellen.py
FOTO_MAP = _os.path.join(MAP, "fotos")
# Laatste meting van jullie (Arm hoek test/kalibratie.json, kwkF): 16,8 cm/s, 27 graden/s.
# kalibratie.py overschrijft dit met een nieuwe meting op de echte mat.
STANDAARD_KALIBRATIE = {"snelheid": 0.168, "draai_links": 27.0, "draai_rechts": 27.0, "afwijking": 0.0}
# Klauw-check (uit bittle_arm_test.py): na "klauw dicht" de echte klauwhoek lezen met 'f'.
# Staat hij minstens zoveel graden van "dicht", dan zit er iets tussen.
GRIJP_TOLERANTIE = 8
