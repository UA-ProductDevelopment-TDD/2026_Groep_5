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
# De gyro (auto-balance) staat per handeling aan of uit: zie GYRO_PER_ACTIE bij GANG.

# ============================================================ CAMERA
# De XIAO ESP32S3 Sense draait het voorbeeld "CameraWebServer" (Arduino) en zit op hetzelfde wifi.
# Het IP-adres zie je in de Serial Monitor van de Arduino IDE als de XIAO opstart.
CAMERA_BRON = "http://172.20.10.12:81/stream"   # XIAO op de iPhone-hotspot. Android: "http://10.83.213.103:81/stream". 0 = webcam pc
CAMERA_VAST_ZETTEN = False   # witbalans en belichting van de XIAO vastzetten (stabielere kleuren)
CAMERA_RESOLUTIE = 6        # XIAO framesize (zoals in het tabblad Camera): 6 = QVGA 320x240, 8 = CIF 400x296, 10 = VGA 640x480, 11 = SVGA 800x600
CAMERA_INSTELLINGEN = {"brightness": 0, "ae_level": 0, "aec": 1, "aec_value": 490, "contrast": -1, "saturation": 1, "awb": 1, "framesize": 6, "quality": 10}   # tabblad Camera > Opslaan
                            # Namen zoals de firmware: brightness, contrast, saturation (-2..2), ae_level (-2..2),
                            # aec (0/1 auto-belichting), aec_value (0..1200), awb (0/1 auto-witbalans)
TOON_BEELD = True           # venster met het camerabeeld + wat de robot ziet

# ============================================================ GANG (Petoi-commando's)
CMD_VOORUIT = "kwkF"        # (A) wandelen, niet kruipen
                            # Tip: de firmware heeft ook gangen voor een Bittle MET arm (kwkArmF,
                            # ktrArmF, kvtArmF). Loopt hij scheef of schuift hij? Probeer kwkArmF
                            # (en kalibreer daarna opnieuw).
CMD_LINKS = "kvtL"          # (A) draaien op de plaats
CMD_RECHTS = "kvtR"         # (A)
CMD_ACHTERUIT = "kbkF"      # (V) recht achteruit wandelen (de tegenhanger van kwkF; de knop "Back" van tabblad Robot stuurt kbk)
CMD_STIL = "kbalance"       # (A) stilstaan
CMD_RECHT = "kup"           # rechtstaan
CMD_RUST = "d"              # servo's uit (op het einde)
TEKST_MAX = 19              # (A) langste tekstcommando over Bluetooth (1 BLE-pakket van 20 bytes, met regeleinde); langer wordt geweigerd
# Gyro per handeling (True = gyro aan, False = uit). robot.py zet de juiste stand voor elke handeling, alleen als die anders is dan nu.
# Uit bij wandelen, draaien en grijpen (anders wiebelt hij), aan bij stilstaan en bij de zwaai naar het bakje (anders valt hij om).
# Afstellen: tabblad Robot > Gyro per handeling > Opslaan.
GYRO_PER_ACTIE = {"wandelen": False, "draaien": False, "grijpen": False, "stilstaan": True, "rondkijken": True, "naar_bakje": True, "legen": False}   # tabblad Robot > Gyro per handeling > Opslaan
GYRO_AAN_CMD, GYRO_UIT_CMD = "gB", "gb"   # (A) firmware: gB = gyro aan, gb = gyro uit (vaste stand, geen wisselknop)
GYRO_WISSEL_PAUZE = 0.3     # (V) s wachten nadat de gyro is gewisseld
PAUZE_NA_STOP = 0.5       # (V) stabiel staan na elke beweging
WACHT_NA_KUP = 2.0          # (V) s wachten tot hij rechtstaat na "kup" (test_paneel.py)
SKILL_WACHT = 2.0           # (V) s wachten na skill(naam) tot de skill klaar is (skill(naam, wacht=...) kan anders)
ZIT_SKILL = "sit"           # (A) Petoi-skill voor zitten (naam in petoi_skills.json)
ZIT_WACHT = 2.0             # (V) s wachten tot hij zit

# ============================================================ PANEEL (robot.py)
PANEEL_TIMEOUT = 15         # (V) s wachten op een antwoord van het paneel
HOEKEN_WACHT = 6.0          # (V) s wachten op het antwoord van de Bittle na "j" (lees_hoeken); met terugval=True 2 pogingen
HOEKEN_CMD = "j"            # (A) "j" = laatst bevolen hoeken. "f" = echte servohoeken (moet je dan zelf met "j" afsluiten)
KLAUW_JOINT = 2             # (A) joint van de klauw in de hoekenlijst
VRAAG_POLL = 0.3            # (V) s tussen het kijken of het antwoord getypt is
FOTO_BEWAREN = True         # (V) elke foto() ook bewaren in FOTO_MAP
BEELD_MAX_BYTES = 5_000_000 # (V) grootste afbeelding die toon() naar het paneel stuurt
TEST_BEWEEG_TIJD = 1.0      # (V) s dat test_basis.py vooruit wandelt en draait
TEST_SKILL = "balance"      # (V) skill die test_basis.py via skill() speelt
# Vlot camerabeeld in scripts (robot.py). Zet BEELD_STREAM en LIVE_ACHTERGROND op False om terug te gaan naar de oude, tragere manier.
BEELD_STREAM = True         # (V) robot.py leest zelf de stream van het paneel (zoals tabblad Camera): foto() geeft meteen het nieuwste beeld
BEELD_STREAM_START = 3.0    # (V) s wachten op het eerste beeld van de stream, daarna een losse foto van het paneel
BEELD_NIEUW_WACHT = 0.5     # (V) s: foto() zonder na wacht hoogstens zo lang op een beeld dat nieuwer is dan het vorige, anders het nieuwste
BEELD_NA_WACHT = 2.0        # (V) s: foto(na=...) wacht zo lang op een beeld van na dat moment, dan een losse foto van het paneel
BEELD_STREAM_TIMEOUT = 5.0  # (V) s zonder bytes van de stream: opnieuw verbinden
BEELD_STREAM_OPNIEUW = 1.0  # (V) s wachten voor robot.py opnieuw met de stream verbindt
LIVE_ACHTERGROND = True     # (V) toon_live() stuurt het beeld in de achtergrond (de lus wacht er niet op); alleen het nieuwste beeld telt
INSTELLINGEN_VERS = 0.3     # (V) s dat robot.py de schuifwaarden onthoudt (minder verzoeken per beeld); 0 = elke keer opnieuw vragen
PANEEL_HOUD_OPEN = 4.0      # (V) s: een verbinding met het paneel die zo lang niet gebruikt is wordt vernieuwd (het paneel sluit ze na 5 s)

# ============================================================ MAT (zie "De mat" in het overzicht)
# Oorsprong (0,0) = binnenkant van de linker onderhoek van de tape. x naar rechts, y naar boven.
MAT_BREEDTE = 1.00          # (V) m
MAT_LENGTE = 1.50           # (V) m
STAPELSTROOK = 0.20         # (V) diepte van de strook onder de bovenrand waar de stapels komen
MARGE = 0.20                # (V) zoekbanen blijven zoveel van de tape (iets verder dan waar hij op de rand reageert)
START_X, START_Y = 0.20, 0.20   # (V) waar het midden van de Bittle start
START_HOEK = 90.0           # kop naar boven (+y)

# ============================================================ KLEUREN (blokjes)
KLEUR_VOLGORDE = ["blauw", "rood", "groen", "geel"]   # (A) vaste volgorde; plek 1 = eerste kleur
# HSV-grenzen (tint 0-179, verzadiging 0-255, helderheid 0-255).
# Rood: uit zoek_en_grijp_rood (afgesteld op jullie foto's in "Kleuren foto's/Rood").
# Blauw: afgesteld op "Kleuren foto's/Blauw" (blokje is daar donker en weinig verzadigd:
#        tint 105-124, verzadiging 40-95, helderheid 45-72). Max helderheid 160 zodat een
#        wit/blauw laptopscherm niet meetelt.
# Geel en groen: uit lego_kleur.py, nog NIET getest op echte foto's (M).
# Let op: die foto's zijn met de laptopwebcam gemaakt. Met de XIAO opnieuw afstellen (M):
#   kleur/kleur_afstellen.py  ->  tabblad Camera > Kleurgrenzen (schuifjes) > Opslaan
# Per kleur een lijst van stukken ((h,s,v min), (h,s,v max)); rood heeft er twee (tint loopt om bij 179 -> 0).
KLEURGRENZEN = {
    "rood": [((0, 90, 45), (12, 255, 255)), ((165, 90, 45), (179, 255, 255))],
    "blauw": [((96, 40, 35), (137, 255, 160))],
    "geel": [((14, 120, 100), (40, 255, 255))],
    "groen": [((40, 80, 50), (85, 255, 255))],
}   # tabblad Camera > Kleurgrenzen > Opslaan
KLEUR_AFSTEL_PAUZE = 0.2    # (V) s tussen 2 foto's in kleur_afstellen.py
TEST_FOTOS = 10             # (V) foto's per ronde in de testmodus van kleur/zoek_blokje.py
TEST_MIN_JUIST = 9          # (V) zoveel foto's moeten juist zijn (9 op 10)
TEST_MAX_VALS_VER = 1       # (V) lege mat: op zoveel foto's mag een "ver?"-hint staan (dicht-vondsten nooit)
LIJN_LABEL_SCHAAL = 0.4     # (V) tekstgrootte van de labels bij de kijkzone- en scheidingslijn op het beeld
TEST_FOTO_PAUZE = 0.2       # (V) s tussen 2 foto's in de testmodus
KLEUR_RUIS_KERNEL = 3      # (V) pixels: kleine vlekjes in het masker wegpoetsen (oneven getal)
KADER_DIKTE = 2             # (V) pixels: dikte van het kader om een gevonden blokje
KADER_KLEUREN = {"rood": (0, 0, 255), "blauw": (255, 0, 0), "geel": (0, 255, 255), "groen": (0, 200, 0)}   # BGR, enkel voor het kader
MIN_DEEL = 0.002            # vlekjes kleiner dan 0,2% van het beeld negeren (ruis)
MIDDEN_MARGE = 0.15   # tabblad Python scripts > Draaien > Opslaan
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
# Om te weten waar een blokje op de mat ligt (bv. om de stapels niet opnieuw op te rapen).
# Meten: blokje recht voor de robot leggen, y aflezen in kleur_blokjes.py ("live"), afstand meten
# van het midden van de Bittle tot het blokje.
ZICHT_DICHT = (0.95, 0.10)  # (M) (y in beeld, afstand in m): blokje onderaan in beeld ligt 10 cm voor hem
ZICHT_VER = (0.35, 0.60)    # (M) blokje op y 0.35 ligt 60 cm voor hem
CAMERA_BEELDHOEK = 60       # (M) graden van links naar rechts in beeld
# Vaste zoekhouding (robot.zoekhouding()): rechtstaan, arm op ZOEK_ARMHOEK, camera kijkt schuin naar de mat vóór hem.
# Afstellen: tabblad Camera > Zoekhouding (schuifjes) > Opslaan.
ZOEK_ARMHOEK = 17   # tabblad Camera > Zoekhouding en zones > Opslaan
# Naderhouding (robot.naderhouding()): rechtstaan, arm lager dan ZOEK_ARMHOEK: de camera kijkt schuin naar beneden en een blokje vlak voor de klauw is nog in beeld.
NADER_ARMHOEK = -21   # tabblad Camera > Zoekhouding en zones > Opslaan
KIJKZONE = 1.0   # tabblad Camera > Zoekhouding en zones > Opslaan
KIJKZONE_LIJN_KLEUR = (0, 212, 255)   # BGR, geel: de lijn van de kijkzone op het beeld
# Twee zones binnen de kijkzone: VER (bovenaan, onzeker = hint) en DICHT (onderaan, zeker).
# Afstellen: tabblad Camera > Zoekhouding en zones (schuifjes) > Opslaan.
ZONE_SCHEIDING = 0.25   # tabblad Camera > Zoekhouding en zones > Opslaan
SCHEIDING_LIJN_KLEUR = (255, 0, 255)  # BGR, paars: de scheidingslijn op het beeld
MIN_OPPERVLAK_VER = 0.0004   # tabblad Camera > Zoekhouding en zones > Opslaan
MIN_OPPERVLAK_DICHT = 0.002   # tabblad Camera > Zoekhouding en zones > Opslaan
VER_SOEPELER = 20   # tabblad Camera > Zoekhouding en zones > Opslaan
RUIS_ERODE = 1   # tabblad Camera > Zoekhouding en zones > Opslaan
RUIS_DILATEER = 1   # tabblad Camera > Zoekhouding en zones > Opslaan
RUIS_VER_ERODE = 0   # tabblad Camera > Zoekhouding en zones > Opslaan
STIPPEL_STUK, STIPPEL_GAT = 6, 4   # pixels: streepje en gat van het stippelkader (VER-vondsten)
MASKER_TOON = True   # tabblad Camera > Zoekhouding en zones > Opslaan
FPS_TOON_ELKE = 5.0         # (V) s tussen 2 regels "beelden per seconde" in OUTPUT
ZOEK_ARM_WACHT = 1.0       # (V) s wachten tot de arm op ZOEK_ARMHOEK staat
SCHEEF_CORRECTIE = True     # richting juistzetten met de hoek van de tape in beeld

# ============================================================ ZOEKEN
BAAN_AFSTAND = 0.25         # (V) afstand tussen zoekbanen
KIJK_AFSTAND = 0.40         # (V) om de zoveel meter rondkijken
KIJK_HOEK = 60              # (A) 60 graden links en rechts kijken
KIJK_PAUZE = 0.3            # (A) zo lang stilstaan per kijkrichting
STAP = 0.50                 # max stuk in 1 keer vooruit
KIJK_TIJDENS_WANDELEN = True  # (A) stoppen zodra hij onderweg iets ziet
# zoeken/draai_naar_blokje.py: de middenzone is DOELVAK_X +- MIDDEN_MARGE. Schuifjes: tabblad Python scripts > zoeken/draai_naar_blokje.py.
DRAAI_STAP_S = 0.2   # tabblad Python scripts > Draaien > Opslaan
DRAAI_MAX_POGINGEN = 12   # tabblad Python scripts > Draaien > Opslaan
DRAAI_KWIJT_BEELDEN = 3     # (V) zoveel beelden na elkaar niets gezien = kwijt
# zoeken/zoek_ronde.py:
ZOEK_ARM_STIL = True   # (V) True = tussen twee beelden alleen draaien en stoppen met de poten (geen kbalance/kup/armcommando); False = elke keer opnieuw de zoekhouding
ZOEK_TEST_DRAAIEN = 5   # (V) zoveel keer draaien in testkeuze t van zoek_ronde.py
ZOEK_TEST_PAUZE = 1.5   # (V) s stilstaan tussen twee testdraaien, om de arm te bekijken
ZOEKRONDE_DRAAI_S = 0.4     # (V) s draaien per stukje als hij niets ziet
ZOEKRONDE_MAX_S = 600       # (V) s, daarna stopt de zoekronde
ZOEKRONDE_VOL_S = 16.0      # (M) s draaien zonder een blokje = een volledige ronde (alleen voor opruimen.py). 360 graden / 27 graden per s = 13,3 s, plus marge

# ============================================================ NADEREN
# zoeken/naderen.py. Schuifjes: tabblad Python scripts > zoeken/naderen.py.
VOORUIT_STAP_S = 0.3   # tabblad Python scripts > Naderen > Opslaan
VOORUIT_STAP_KLEIN_S = 0.25   # tabblad Python scripts > Naderen > Opslaan
NADEREN_MAX_SECONDEN = 150   # tabblad Python scripts > Naderen > Opslaan
ACHTERUIT_STAP_S = 0.2   # tabblad Python scripts > Naderen > Opslaan
NA_BEWEGING_WACHT = 0.15   # tabblad Python scripts > Naderen > Opslaan
VOORUIT_STAP_MIN_S = 0.15   # tabblad Python scripts > Naderen > Opslaan
DRAAI_STAP_MIN_S = 0.05   # tabblad Python scripts > Naderen > Opslaan
NADER_POGINGEN = 2   # tabblad Python scripts > Naderen > Opslaan
NADEREN_MIDDEN_MARGE_MIN = 0.08   # (V) toegelaten zijafwijking vlak voor het DOELVAK (fractie van de breedte); ver weg MIDDEN_MARGE
NADEREN_ZELFDE_PIXELS = 8   # (V) 2 beelden komen overeen als het middelpunt van het blokje hooguit zoveel pixels verschilt
NADEREN_BEELDEN_MAX = 6   # (V) zoveel beelden proberen om er 2 gelijke na elkaar te krijgen, dan opnieuw (nog niet bewegen)
# Doorlopend wandelen (NADEREN_MANIER = "doorlopend"): wandelen en bijsturen zonder te stoppen tot het blokje voorbij STOP_LIJN komt.
NADEREN_MANIER = 'doorlopend'   # tabblad Python scripts > Naderen > Opslaan
STOP_LIJN = 0.7   # tabblad Python scripts > Naderen > Opslaan
STOP_VOORUITKIJK = 2.0   # tabblad Python scripts > Naderen > Opslaan
STOP_LIJN_BEELDEN = 2   # (V) zoveel beelden na elkaar moet het (straks) voorbij STOP_LIJN zijn: niet stoppen op 1 uitschieter
DRAAI_PIXELS_PER_S = 850   # (M) zoveel pixels schuift het blokje in beeld per seconde draaien (gemeten 2026-12-26, dichte zone)
NADEREN_DICHTBIJ_Y = 0.45   # (M) laatst gezien op deze hoogte of lager in de zoekhouding en dan weg = te dichtbij, niet kwijt
NADEREN_DICHTBIJ_KWIJT_BEELDEN = 5   # (V) "te dichtbij" pas na zoveel gemiste beelden na elkaar ...
NADEREN_DICHTBIJ_KWIJT_S = 0.2   # (V) ... EN zoveel s zonder blokje
NADEREN_KIJK_MARGE = 0.10   # (V) zover boven de STOP_LIJN: bij kleine stapjes meteen naar de kijkhouding, en na "te dichtbij" daarboven weer doorlopen
NADEREN_KIJK_POGINGEN = 2   # (V) zo vaak niets zien in de kijkhouding, dan geeft naderen() op
NADEREN_ACHTERUIT_MAX = 4   # (V) zo vaak een stapje achteruit om een te dichtbij blokje weer te zien
STOP_LIJN_KLEUR = (0, 140, 255)   # BGR, oranje: de stoplijn op het beeld
CMD_BOCHT_LINKS = "kwkL"   # (V) wandelen met een bocht naar links (voor een Bittle met arm bestaat ook kwkArmL)
CMD_BOCHT_RECHTS = "kwkR"  # (V) wandelen met een bocht naar rechts
NADEREN_BOCHT_MIN_S = 0.5   # (V) s minstens in dezelfde gang blijven voor hij weer van gang wisselt
NADEREN_WANDEL_KWIJT_S = 1.5   # (V) s zonder blokje tijdens het doorlopen voor het "kwijt" is (en minstens DRAAI_KWIJT_BEELDEN beelden)
NADEREN_WAAKHOND_S = 1.5   # (V) s zonder nieuw beeld tijdens het doorlopen: stilstaan (hij wandelt nooit blind door)
NADEREN_STOP_OPZIJ = 0.25   # (V) tijdens het doorlopen: zover naast het midden (DOELVAK_X, fractie van de breedte) = stoppen en centreren
NADEREN_STOP_OPZIJ_BEELDEN = 3   # (V) zoveel beelden na elkaar, dan pas
NADEREN_ZOEKDRAAIEN = 3   # (V) zo vaak bijdraaien naar de laatste kant als hij het blokje na het doorlopen niet terugvindt
# Arm draaien (naderen.py, modi "arm draaien"): in de dichte zone draait joint 0 (de nek) de arm met camera en klauw links/rechts in plaats van het lichaam.
ARM_GRADEN_PER_PIXEL = 0.2   # tabblad Python scripts > Naderen > Opslaan
ARM_DRAAI_MAX = 20   # tabblad Python scripts > Naderen > Opslaan
ARM_DRAAI_RICHTING = -1   # tabblad Python scripts > Naderen > Opslaan
ARM_DRAAI_RICHTING_MARGE = 0.02   # (V) fractie van de beeldbreedte: wordt het blokje na een armstap zoveel VERDER van het doelvak, dan draait de richting om
ARM_SCAN_HOEK = 15   # (V) graden: ziet hij het blokje dichtbij niet, dan kijkt hij met de arm op -HOEK, +HOEK en 0 voor het lichaam draait
# Het laatste stuk van naderen.py (dichte zone), afwijkingen in pixels van het beeld (320 x 240):
FIJN_ZONE_Y = 0.15   # tabblad Python scripts > Naderen > Opslaan
FIJN_GRADEN_PER_PIXEL = 0.1   # tabblad Python scripts > Naderen > Opslaan
FIJN_MAX = 10   # tabblad Python scripts > Naderen > Opslaan
FIJN_RICHTING = 1   # tabblad Python scripts > Naderen > Opslaan
FIJN_RICHTING_MARGE_PX = 4   # (V) wordt het blokje na een lichaamsverschuiving zoveel pixels VERDER van het doelvak (in y), dan draait FIJN_RICHTING om
DOELVAK_TOL_X = 10   # tabblad Python scripts > Naderen > Opslaan
DOELVAK_TOL_Y = 10   # tabblad Python scripts > Naderen > Opslaan
NADEREN_GOED_BEELDEN = 2   # (V) zoveel metingen na elkaar binnen DOELVAK_TOL_X en DOELVAK_TOL_Y = "ligt goed"
NADEREN_MEDIAAN_BEELDEN = 3   # (V) een meting in de dichte zone = de mediaan van zoveel beelden (zwaartepunt van de gekleurde pixels)
# grijpen/blokje_volgen.py:
NADER_DRAAI = 10            # (V) graden per draaistapje
NADER_STAP = 0.05           # (V) m per stapje vooruit
NADER_MAX_TIJD = 60         # (V) s, daarna opgeven
GRIJP_POGINGEN = 2   # tabblad Camera > Grijpbeweging > Opslaan

# ============================================================ ARM (uit zoek_en_grijp_rood_v3: neem jullie afgestelde waarden over!)
NEK, ARM, KLAUW = 0, 1, 2   # joints: joint 0 (draait de arm links/rechts) wordt alleen gestuurd door zoeken/naderen.py (testmodus "arm_draaien" en de modi "arm draaien")
ARM_DRAAI_TEST_HOEK = 20    # (V) graden: arm_draaien stuurt joint 0 naar -HOEK, 0, +HOEK en weer 0
ARM_DRAAI_TEST_STAP = 2     # (V) graden per tik
ARM_DRAAI_TEST_TIK = 0.05   # (V) s tussen twee tikken
ARM_DRAAI_TEST_PAUZE = 1.5  # (V) s stilstaan op elke eindhoek, om te kijken
# Eigen wandelgang (robot.gang_start): de pootframes van een Petoi-gang uit petoi_skills.json, vanuit het paneel naar ALLEEN de poten (joints 8-15)
# gestuurd. De arm wordt niet aangeraakt en de firmware speelt geen eigen gang (geen start/stop-overgang die de arm laat bewegen).
GANG_SKILL = "wkArmF"       # (A) de gang waarvan de frames gebruikt worden: met arm speelt de firmware bij kwkF de gang wkArmF (skill.h)
GANG_HZ = 25                # (V) pakketten per seconde naar de poten (de Bluetooth-verbinding haalt zo'n 25 tot 50)
GANG_FRAMES_PER_TIK = 2     # (V) hoeveel frames van de gang elk pakket verder gaat: wkArmF heeft 43 frames, 25 x 2 = 50 frames/s = 0,9 s per cyclus
                            #     Lager = langzamer, hoger = sneller. Afstellen op de snelheid van kwkF (16,8 cm/s, zie KALIBRATIE hieronder)
# Testmodus w van naderen.py: de eigen gang lopen en kijken of de arm echt stil blijft.
WANDEL_ARM_TEST_S = 3       # (V) s wandelen, en daarna s draaien, tijdens de test
GANG_DRAAI_SKILL = "vtL"    # (A) de gang waarvan de frames gebruikt worden om links te draaien (kvtL = vtL)
GANG_START_WACHT = 0.6      # (V) s wachten nadat de poten in het eerste frame van de gang staan, voor hij gaat lopen
KLAUW_OPEN = 40   # tabblad Camera > Grijpbeweging > Opslaan
KLAUW_DICHT = 0   # tabblad Camera > Grijpbeweging > Opslaan
ARM_OMLAAG = -40            # (M) joint 1: grijpen
ARM_BOVEN_BLOK = ARM_OMLAAG + 10   # (M) joint 1: eerst tot net BOVEN het blokje zakken, daar de klauw openen
ARM_ZAK_SNELHEID = 60       # (V) graden/s: het laatste stuk traag naar het blokje toe
# Hoe grijpt hij?  "skill" = standaard Petoi-grijpskill (Bittle X+Arm-firmware), "arm" = eigen armbeweging
GRIJP_METHODE = "arm"      
GRIJP_SKILL = "kpickF"      # (M) "kpickF" = voor de arm, "kpickD" = onder de arm, "khunt" = snel grijpen
GRIJP_SKILL_DUUR = 5.0      # (M) s wachten tot de skill helemaal klaar is
# Eigen, instelbare grijpbeweging (robot.grijp_beweging): de frames van GRIJP_BASIS_SKILL in 4 fases (poten als 1 "#pose").
# Afstellen met grijpen/grijp_afstellen.py: tabblad Camera > Grijpbeweging (schuifjes) > Opslaan.
GRIJP_MANIER = "skill"      # (A) "skill" = de originele Petoi-skill GRIJP_BASIS_SKILL (kpickD), "eigen" = de aangepaste versie hieronder
GRIJP_BASIS_SKILL = "pickD" # (A) skill uit petoi_skills.json waar de eigen beweging van afgeleid is (en die bij "skill" gespeeld wordt)
# De eigen beweging heeft 4 fases: zakken (frame 1 t/m ZAK_FRAMES van de basisskill, klauw open), klauw dicht (in stapjes), controle
# (echte klauwhoek), rechtstaan (de rest van de frames, klauw dicht). KLAUW_OPEN en KLAUW_DICHT staan bij de arm hierboven.
# Schuifjes (tabblad Camera > Grijpbeweging > Opslaan) zetten deze waarden en KLAUW_OPEN, KLAUW_DICHT:
ZAK_EXTRA_VOOR = 10   # tabblad Camera > Grijpbeweging > Opslaan
ZAK_EXTRA_ACHTER = 0   # tabblad Camera > Grijpbeweging > Opslaan
KLAUW_SNELHEID = 20   # tabblad Camera > Grijpbeweging > Opslaan
PAUZE_ONDER = 0.5   # tabblad Camera > Grijpbeweging > Opslaan
GRIJP_NAAR_VOOR = 5   # tabblad Camera > Grijpbeweging > Opslaan
GRIJP_NAAR_VOOR_DUUR = 0.5   # tabblad Camera > Grijpbeweging > Opslaan
ZAK_SNELHEID = 0.6   # tabblad Camera > Grijpbeweging > Opslaan
KLAUW_VAST_MARGE = 8   # tabblad Camera > Grijpbeweging > Opslaan
# grijpen/grijpen.py: blijft de klauw na het dichtknijpen MEER dan KLAUW_VAST_MARGE graden boven KLAUW_DICHT open staan, dan zit er een
# blokje tussen. GRIJP_POGINGEN = hoeveel keer hij in totaal probeert te sluiten voor hij opgeeft (2 = 1 poging + 1 herkansing).
KLAUW_CONTROLE = "camera"   # (A) hoe grijpen/grijpen.py controleert of het blokje vastzit: "camera" = foto onderaan na het dichtknijpen: staat de
                            #     kleur van het blokje in de KLAUWZONE (minstens KLAUW_MIN_OPPERVLAK pixels), dan zit het vast.
                            #     "servo" = de echte klauwhoek lezen met f (werkt niet op onze Bittle, staat dus uit)
# KLAUWZONE: de rechthoek in het beeld waar een vastgeklemd blokje te zien is (fracties van het beeld: 0 = links/boven, 1 = rechts/onder).
# Afstellen: grijpen/grijpen.py > "a" (klauwzone afstellen) en tabblad Camera > Grijpbeweging (schuifjes) > Opslaan.
KLAUWZONE_LINKS = 0.3   # tabblad Camera > Grijpbeweging > Opslaan
KLAUWZONE_BOVEN = 0.5   # tabblad Camera > Grijpbeweging > Opslaan
KLAUWZONE_RECHTS = 0.7   # tabblad Camera > Grijpbeweging > Opslaan
KLAUWZONE_ONDER = 0.95   # tabblad Camera > Grijpbeweging > Opslaan
KLAUW_MIN_OPPERVLAK = 300   # tabblad Camera > Grijpbeweging > Opslaan
# Blokje benaderen (grijpen/blokje_volgen.py, robot.nader_blokje). De arm blijft op NADER_ARMHOEK (lager kan hij niet): de plek van het blokje in het beeld is de afstand.
# DOELLIJN: de hoogte in het beeld (0 = boven, 1 = onder) waarop de onderrand van het blokje ligt als het goed voor de klauw ligt. Alles met "Opslaan" staat als schuifje in tabblad Camera > Zoekhouding en zones.
DOELLIJN = 0.76   # tabblad Camera > Zoekhouding en zones > Opslaan
DOELLIJN_MARGE = 0.03   # tabblad Camera > Zoekhouding en zones > Opslaan
# DOELLIJN en DOELLIJN_MARGE zijn OUD en worden niet meer gebruikt: het DOELVAK vervangt ze. Het blokje ligt goed (robot.grijpklaar,
# robot.nader_blokje, grijpen.py) als het MIDDELPUNT van het blokje in het DOELVAK ligt. X/Y = midden van het vak, B/H = breedte en hoogte
# (fracties van het beeld; 0 = links/boven, 1 = rechts/onder). Instellen met de schuifjes of leren met grijpen.py modus "d".
DOELVAK_X = 0.52   # tabblad Camera > Zoekhouding en zones > Opslaan
DOELVAK_Y = 0.67   # tabblad Camera > Zoekhouding en zones > Opslaan
DOELVAK_B = 0.08   # tabblad Camera > Zoekhouding en zones > Opslaan
DOELVAK_H = 0.15   # tabblad Camera > Zoekhouding en zones > Opslaan
DOELVAK_LEER_POGINGEN = 8    # (V) pogingen in de leermodus van grijpen.py (typ k om eerder te stoppen)
DOELVAK_LEER_MARGE = 0.03    # (V) bij het leren komt dit (fractie van het beeld) rondom de gelukte posities erbij
DOELVAK_LEER_MIN = 0.06      # (V) het geleerde vak is nooit kleiner dan dit (breedte en hoogte, fractie van het beeld)
NADER_VOORUIT = 0.5       # (V) s vooruit wandelen als het blokje nog te ver ligt, dan een nieuwe foto
NADER_WACHT = 0.5         # (V) s wachten na het stilstaan voor de foto (de camera wiebelt nog)
VOLG_STABIEL = 4           # (V) zoveel beelden na elkaar op de doellijn = het blokje ligt goed (afstellen)
VOLG_MAX_TIJD = 30         # (V) s, daarna geeft het afstellen op
DOELLIJN_KLEUR = (255, 128, 0)   # BGR, blauw: de doellijn op het beeld
KLAUWZONE_KLEUR_OK, KLAUWZONE_KLEUR_FOUT = (0, 200, 0), (0, 0, 255)   # BGR: kader van de KLAUWZONE als er wel / niet een blokje in zit
KLAUW_CONTROLE_WACHT = 0.5  # (V) s wachten na het dichtknijpen, voor "f" gestuurd wordt
KLAUW_F_STROOM = 1.0        # (V) s alle regels verzamelen na "f" (kopregel "0 1 2 ..." en rijen servohoeken, zoals archive/v1/arm.py: 0,8 s)
KLAUW_RUW_TONEN = True     # (V) bij "servo": het ruwe antwoord van de Bittle op f tonen in OUTPUT (kopregel en rijen)
GRIJP_TEST_POGINGEN = 10   # (V) pogingen met een blokje in de testmodus van grijpen/grijpen.py
GRIJP_TEST_MIN_VAST = 9     # (V) zoveel van die pogingen moeten het blokje vasthouden
OPTIL_FRAMES = 1           # (A) frames van de basisskill na het zakken die alleen de arm optillen (pickD: frame 4); daarna komt de controle, dan het rechtstaan
NAAR_VOOR_TIK = 0.05        # (V) s tussen twee stapjes van het naar voren schuiven (zacht starten en stoppen)
ZAK_FRAMES = 3            # (A) zoveel frames van de basisskill zijn het zakken (pickD: frame 1 t/m 3); de rest is het rechtstaan
KLAUW_STAP = 2              # (V) graden per stapje als de klauw dichtgaat (tijd per stapje = KLAUW_STAP / KLAUW_SNELHEID)
GRIJP_SKILLS_TEST = ["pick", "pickF", "pickD", "put", "putF", "putD"]   # (V) skills die grijpen/grijp_skills.py één voor één toont
                            # (meer testen? zet er bv. "hunt", "toss", "tossF", "tossD" bij)
GRIJP_SKILLS_WACHT = 6.0    # (M) s wachten tot een skill uit GRIJP_SKILLS_TEST klaar is
# Door de voorpoten gaan bij het grijpen (de arm komt niet laag genoeg als hij rechtstaat)
GRIJP_BUIG_FACTOR = 0.6     # (M) 0 = niet buigen, 1 = volledig "buttUp" (voor laag, achter hoog). Te hoog? -> 0.6, 0.7 ...
GRIJP_BUIG_POSE = {8: 90, 9: 90, 10: 45, 11: 45, 12: -60, 13: -60, 14: 5, 15: 5}   # Petoi "buttUp" (joints 8-15)
GRIJP_STAND = {j: 30 for j in range(8, 16)}   # poten als hij gewoon staat ("balance")
GRIJP_BUIG_DUUR = 1.5       # (V) s om te buigen en weer recht te komen
GRIJP_ALLEEN_ALS_VAST = False  # (A) alleen naar achter zwaaien als de klauw-check zegt dat er iets vast zit
ARM_BOVEN_MARGE = 15        # (V) klauw gaat open zoveel graden boven de grondhoek
KLAUW_OPEN_WACHT = 1.0        # (V) s wachten nadat de klauw open is gegaan, vóór het zakken begint (de klauw moet er helemaal open zijn)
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
# Kameel-houding + grondhoek van de arm, afgesteld met grijp_afstellen.py (wint van de waarden hierboven)
# (bestand: GRIJP_POSE_BESTAND, onderaan)
ARM_RUST = -25              # (M)zoekstand = camerahoek
ARM_ACHTER = 180   # tabblad Camera > Grijpbeweging > Opslaan
# grijpen/naar_bakje.py: elke zwaai (arm omhoog, arm terug) is 1 q-commando van de firmware met zachte start en stop; ZWAAI_DUUR s per zwaai, de rest rekent de code zelf uit.
ZWAAI_DUUR = 0.7   # tabblad Camera > Grijpbeweging > Opslaan
KLAUW_LOS = 40   # tabblad Camera > Grijpbeweging > Opslaan
PAUZE_BOVEN_BAKJE = 1.0   # tabblad Camera > Grijpbeweging > Opslaan
KLAAR_NAZET = 0.15          # (V) s na de bevestiging dat de Bittle het laatste commando heeft, voor de servo's (robot.wacht_klaar)
KLAAR_TIMEOUT = 5.0         # (V) s wachten op die bevestiging voor het script stopt met een melding
# grijpen/naar_bakje.py probeert eerst de taakwachtrij van de firmware (q): de Bittle doet zelf de timing. Werkt dat niet, dan tussenstappen vanuit Python.
Q_MAX_TEKENS = 120         # (A) langste q-commando in tekens (het paneel neemt 120 per commando); langere reeksen worden in stukken gestuurd
Q_TOLERANTIE = 6           # (V) graden: zo dicht bij ARM_ACHTER na de q-reeks telt als 'q werkt'
GEBRUIK_Q = False           # (A) naar_bakje: True = eerst de taakwachtrij q proberen. False = altijd de terugval (q liet de arm op 78 graden stoppen)
ZWAAI_MAX_SNELHEID = 100      # (V) graden per seconde: sneller dan dit kan de arm met het blokje niet; een zwaai duurt minstens afstand / dit (180 graden = 1,8 s). Anders gaat de klauw open voor de arm boven is
ZWAAI_MARGE = 0.5            # (V) s extra wachten na een zwaai voor de volgende fase begint (en voor de controle van de armhoek)
KLAUW_WACHT = 1.0           # (V) s wachten na klauw open en klauw dicht (in het q-commando)
Q_CONTROLE_HERHAAL = 1.0    # (V) s extra wachten en de armhoek nog eens lezen voor het script besluit dat q niet werkt
ARM_ZWAAI_TIK = 0.08       # (V) terugval zonder q: seconden tussen twee hoeken
BAKJE_TEST_POGINGEN = 5     # (V) keer dat de testmodus van naar_bakje.py een blokje in het bakje laat vallen
ARM_SNELHEID = 200          # (V) graden per seconde, zacht starten en stoppen
ARM_TIK = 0.02              # elke 0,02 s een nieuwe hoek sturen
CAMERA_BLIND_NA = 0.5       # (A) camera pas 0,5 s na "arm in rust" weer vertrouwen

# ============================================================ BAKJE EN STAPELS
BAKJE_MAX = 4               # (M) zoveel blokjes passen in het bakje
BAKJE_LEEG_NA = 3           # (V) tijdelijk, tot de balans is opgelost: na zoveel blokjes in het bakje maak je het met de hand leeg
KLAUW_HOUD = "wiebel"         # (A) gemeten met modus k: eenmalig/herhalen/pose gingen na 9-11 s dicht, wiebel hield 32 s. Zo hoe een open klauw open blijft tijdens het wachten: eenmalig / herhalen / wiebel / pose (zoek de beste met grijpen.py modus k)
KLAUW_HOUD_METHODEN = ("eenmalig", "herhalen", "wiebel", "pose")   # (V) de manieren die modus k probeert
KLAUW_WIEBEL = 4             # (V) graden: bij "wiebel" gaat de klauw om en om naar KLAUW_OPEN en KLAUW_OPEN min dit
KLAUW_TEST_TIJD = 30          # (V) s: zo lang kijk je in modus k per manier of de klauw open blijft
KLAUW_VERNIEUW = 0.5         # (V) s: zolang grijpen.py wacht met een open klauw (doelvak leren/testen) stuurt het elke zoveel seconden opnieuw 'klauw open'
DOELVAK_STABIEL = 3         # (V) zoveel beelden na elkaar moet het blokje in het DOELVAK liggen voor "Goed, druk Enter"
DOELVAK_MAX_TIJD = 60       # (V) s zoeken naar een goede plek; daarna mag je toch grijpen
GRIJP_BAKJE_TEST_POGINGEN = 10  # OUD, niet meer gebruikt: grijpen_naar_bakje.py gebruikt nu GRIJP_TEST_POGINGEN, net als grijpen.py modus t
STAPEL_EERSTE = 0.20        # (V) plek 1 = 20 cm van de linkerhoek (plek 4 dan 20 cm van rechts)
STAPEL_AFSTAND = 0.20       # (V) elke volgende plek 20 cm verder naar rechts
LEGEN_AFSTAND = 0.18        # (M) midden van de Bittle zoveel onder de bovenrand bij het legen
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
LEGEN_HOUDEN = 2.0   # tabblad Python scripts > Legen > Opslaan
# legen/legen.py: LEGEN_HOUDEN, LEGEN_ZIT_WACHT en de LEGEN_SCHUD_* stel je ook in bij tabblad Python scripts > legen/legen.py > Opslaan.
LEGEN_ZIT_WACHT = 2.0   # tabblad Python scripts > Legen > Opslaan
LEGEN_SCHUD_MANIER = 'achterpoten'   # tabblad Python scripts > Legen > Opslaan
LEGEN_SCHUD_AANTAL = 1   # tabblad Python scripts > Legen > Opslaan
LEGEN_SCHUD_HOEK = 10   # tabblad Python scripts > Legen > Opslaan
LEGEN_SCHUD_TEMPO = 0.4   # tabblad Python scripts > Legen > Opslaan
LEGEN_ARM_WACHT = 0.5       # (V) s wachten tot de arm op ARM_RUST staat
LEGEN_DUUR = 2.0            # (V) s wachten tot hij helemaal zit (en tot hij weer recht staat)
LEGEN_ZIT_TIJD = 1.0        # (V) s wachten na "kbalance" op het einde
LEGEN_STAPPEN = 1           # (M) in hoeveel commando's hij gaat zitten. 1 = alle poten in 1 keer (de Bittle
                            #     beweegt ze dan zelf tegelijk). Schiet hij te bruusk? Probeer 2 of 3.

RIJ_ONDER_STROOK = 0.10     # (V) zo ver onder de stapelstrook wandelt hij zijwaarts naar zijn plek
OPRUIM_MAX_TIJD = 15 * 60   # (V) s, veiligheid: daarna stopt opruimen.py hoe dan ook

# ============================================================ APRILTAGS (zoeken/naar_dropzone.py, zoeken/tags_printen.py)
TAGS_AAN = True             # (V) False = niet naar de dropzone wandelen
DROPZONE_TAG = {"blauw": 1, "rood": 2, "groen": 3, "geel": 4}   # (V) kleur -> nummer van de tag achter die dropzone
TAG_VOLGORDE = [1, 2, 3, 4, 5, 6, 7]   # (V) alle tags rond de mat, met de klok mee van bovenaf gezien (1-4 dropzones, 5-7 randen). Alleen deze nummers tellen
TAG_GROOTTE_CM = 10.0       # (V) zijde van het zwarte vierkant
TAG_RAND_CM = 2.0           # (V) witte rand rondom (zonder witte rand ziet hij de tag niet)
TAG_BOVEN_CAMERA_CM = 6.0   # (M) zoveel hoger dan de camera hangt het midden van de tag. Op gelijke hoogte bedekt de klauw (onderste 36% van het beeld) de tag als hij er vlakbij en recht voor staat. Alleen de simulatie (dev-tools/sim_dropzone.py) rekent ermee: op de mat hang je ze zo op
# Kijken
TAG_ARMHOEK = 35            # (M) arm (joint 1) om naar de tags te kijken: hoger dan ZOEK_ARMHOEK, want de tags staan rechtop. SCHATTING, meten met test a
TAG_FRAMESIZE = 10          # (V) camera tijdens het tagzoeken: 10 = VGA 640x480. Daarna gaat hij terug naar CAMERA_INSTELLINGEN["framesize"]
TAG_BEELD_BREEDTE = 640     # (A) breedte in pixels van dat beeld; TAG_K en TAG_STOP_BREEDTE_PX rekenen hiermee
TAG_BEELD_BREEDTE_GEWOON = 320   # (A) breedte van het gewone beeld (framesize 6)
TAG_CAMERA_WACHT_S = 5.0    # (V) s wachten tot de camera van resolutie veranderd is
TAG_WACHT_S = 0.5           # (V) s stilstaan na een beweging voor hij kijkt
# Beslissen
TAG_MIDDEN_X = 0.5          # (V) waar de tag in beeld staat als ze recht voor hem is (0 = links, 1 = rechts)
TAG_MIDDEN_MARGE = 0.10     # (V) zoveel mag ze ernaast staan
TAG_K = None                # (M) breedte in px x afstand in cm (test a). None = afstand niet tonen
TAG_STOP_CM = 30            # (V) niet dichter: dan valt de bovenkant van de tag uit beeld. Gewenste afstand camera - tag bij het stoppen; test a rekent hiermee TAG_STOP_BREEDTE_PX uit
# (M) zo breed (pixels) is de tag als hij moet stoppen. SCHATTING, meten met test a. Het schuifje van naar_dropzone.py bewaart de volgende regel zelf:
TAG_STOP_BREEDTE_PX = 160   # tabblad Python scripts > naar_dropzone.py > schuifje
TAG_GOED_BEELDEN = 3        # (A) zoveel metingen na elkaar breed genoeg = aangekomen
TAG_KWIJT_BEELDEN = 3       # (V) zoveel beelden zonder de juiste tag voor hij weer gaat zoeken
# Randtags: komt zo'n tag te groot in beeld terwijl hij niet het doel is, dan draait hij weg
RANDTAGS_AAN = True         # (V) False = randtags wijzen alleen de richting aan
RANDTAGS = [5, 6, 7]        # (V) de tags aan de randen zonder dropzone
RANDTAG_BREEDTE_PX = 160    # (M) vanaf deze breedte is de rand te dichtbij. SCHATTING, meten met test a
RANDTAG_DRAAI_S = 0.8       # (M) s wegdraaien per keer
# Bewegen
TAG_ZOEK_STAP_S = 0.4       # (M) s draaien per zoekstapje
TAG_DRAAI_STAP_S = 0.2      # (M) s draaien om de tag in het midden te krijgen
TAG_VOORUIT_S = 0.8         # (M) s vooruit per stap
TAG_VOORUIT_KLEIN_S = 0.3   # (M) s vooruit per stap als hij er bijna is
TAG_VOORUIT_MIN_S = 0.1     # (M) s vooruit voor de laatste stapjes: een grotere stap brengt hem zo dichtbij dat de tag uit beeld valt
TAG_DICHTBIJ_DEEL = 0.6     # (V) vanaf dit deel van TAG_STOP_BREEDTE_PX neemt hij kleine stappen
TAG_BIJNA_DEEL = 0.9        # (V) vanaf dit deel de laatste stapjes
TAG_RONDE_S = 16.0          # (M) s draaien zonder de juiste tag = een volledige ronde: stoppen (360 graden / 27 graden per s = 13,3 s, plus marge)
TAG_MAX_S = 180             # (V) s, daarna stopt hij hoe dan ook
TAG_LOSSEN_OMDRAAIEN = True # (V) voor het lossen een halve draai maken: legen() laat de blokjes ACHTER hem vallen. False = alleen legen()
TAG_KEER_S = 6.7            # (M) s draaien voor een halve draai voor het lossen (180 / 27). Meten met test o
# zoeken/opruimen.py: blokjes van 1 kleur zoeken en wegbrengen
OPRUIM_DROPZONE_CM = 45     # (V) een blokje dat zo dicht bij de tag van zijn kleur KAN liggen, laat hij liggen (het ligt al in de dropzone)
OPRUIM_SCHAT_MARGE = 0.35   # (M) zoveel (deel) kan de geschatte afstand tot een blokje ernaast zitten (ZICHT_DICHT en ZICHT_VER). Nameten
OPRUIM_CAMERA_VOOR_CM = 10  # (M) zoveel staat de camera voor het midden van de Bittle. SCHATTING
OPRUIM_KIJK_HOEKEN = (0, 30, -30, 60, -60)   # (M) graden van joint 0 (de arm links/rechts) om die tag te zoeken; hij stopt zodra hij ze ziet. Nakijken of hij op 60 niet omvalt
OPRUIM_KLEUR_MAX_S = 30 * 60   # (V) s per kleur, daarna stopt opruimen.py. In de simulatie duren 10 blokjes 15 tot 30 minuten
OPRUIM_WEG_S = 1.0          # (M) s vooruit na het lossen, zodat hij bij het draaien de geloste blokjes niet raakt
# Testen
TAG_DROOG_PAUZE = 0.5       # (V) s tussen twee beslissingen in de droogtest
TAG_TEST_BEELDEN = 10       # (V) beelden per meting in test a

# ============================================================ BESTANDEN
import os as _os
MAP = _os.path.dirname(_os.path.abspath(__file__))
TAG_PDF = _os.path.join(MAP, "tags", "apriltags.pdf")   # zoeken/tags_printen.py
KALIBRATIE_BESTAND = _os.path.join(MAP, "kalibratie.json")
LOGBOEK = _os.path.join(MAP, "logboek.txt")
GRIJP_POSE_BESTAND = _os.path.join(MAP, "grijp_pose.json")   # kameel-houding uit grijp_afstellen.py
FOTO_MAP = _os.path.join(MAP, "fotos")
GRIJPLOG = _os.path.normpath(_os.path.join(MAP, "..", "docs", "grijplog.csv"))   # naderen.py: een regel per grijppoging (zie naderen.py)
SKILLS_BESTAND = _os.path.normpath(_os.path.join(MAP, "..", "control_panel", "app", "petoi_skills.json"))
# Laatste meting van jullie (Arm hoek test/kalibratie.json, kwkF): 16,8 cm/s, 27 graden/s.
# kalibratie.py overschrijft dit met een nieuwe meting op de echte mat.
STANDAARD_KALIBRATIE = {"snelheid": 0.168, "draai_links": 27.0, "draai_rechts": 27.0, "afwijking": 0.0}
# Klauw-check (uit bittle_arm_test.py): na "klauw dicht" de echte klauwhoek lezen met 'f'.
# Staat hij minstens zoveel graden van "dicht", dan zit er iets tussen.
GRIJP_TOLERANTIE = 8
