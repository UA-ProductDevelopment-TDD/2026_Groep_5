# Bittle opruimrobot – scripts

Elk onderdeel uit het testplan heeft een eigen script dat je **los kan testen** (openen in IDLE, F5).
Werkt het, dan wordt het een bouwsteen van het hoofdprogramma `opruimen.py`.

## Eenmalig installeren (cmd)

```
py -m pip install opencv-python numpy bleak pyserial
```

## Alles instellen op 1 plek: `parameters.py`

Elke waarde uit de tabel *Harde parameters* staat daar, met een code:
(A) afgesproken · (V) voorstel · (M) te meten met de echte robot.
Bijsturen na een test = **alleen dat bestand aanpassen**.

Belangrijkste om eerst in te vullen:

| Instelling | Wat |
|---|---|
| `VERBINDING` | `"ble"` (Bluetooth, niet koppelen), `"serieel"` (COM-poort/USB) of `"sim"` (zonder robot) |
| `CAMERA_BRON` | stream van de XIAO, bv. `"http://192.168.1.50:81/stream"`, of `0` = webcam van de pc |

## De mat en de dropzones

Elke kleur heeft een eigen **dropzone** in een hoek van de mat (30 × 20 cm, instelbaar met
`DROPZONES`, `ZONE_BREEDTE` en `ZONE_DIEPTE` in `parameters.py`). Waarom zo: zie `DROPZONES_STRATEGIE.md`.

```
 y=1,50  ================ dubbele zwarte tape (bovenrand) ================
        | BLAUW  zone |                              |  ROOD  zone  |
        | x 0,00-0,30 |                              | x 0,70-1,00  |
 y=1,30 +-------------+                              +--------------+
        |                    (gang 10 cm)                           |
 y=1,20 |        +----------------------------------------+         |
        |        |                                        |         |
        |        |   ZOEKVELD  x 0,20-0,80  y 0,30-1,20   |         |
        |        |                                        |         |
 y=0,30 |        +----------------------------------------+         |
 y=0,20 +-------------+          START (0,50; 0,20)  +--------------+
        | GROEN  zone |              kop naar boven  |  GEEL  zone  |
        | x 0,00-0,30 |                              | x 0,70-1,00  |
 y=0,00  ================ enkele zwarte tape (onderrand) ================
        x=0                                                     x=1,00
```

* Hij legt het bakje leeg met zijn **rug naar de boven- of onderrand**, ongeveer 18 cm van de
  boven/onderrand en 18 cm van de zijrand. Komt hij een tweede keer, dan legt hij
  `DROP_VOLGENDE` (5 cm) verder van de rand, zodat hij nooit vlak naast de oude stapel draait.
* Blokjes in een zone (of tot `ZONE_BUFFER` erbuiten) raapt hij nooit opnieuw op.

**Zones markeren op de mat:**
* omtrek in **wit of lichtgrijs** schilderstape (of potlood);
* **niet zwart** (dat ziet hij als rand) en **geen gekleurd papier** in of naast de zone (dat ziet hij als blokje);
* de kleur van de zone: een kaartje minstens 10 cm buiten de zwarte tape, of een kleine letter (B/R/G/Y) in dunne stift;
* controleren: `kleur_blokjes.py` en `rand_herkennen.py` live op een lege zone: hij mag niets zien.

## Testvolgorde (zoals in het testplan)

| Fase | Script | Wat je test |
|---|---|---|
| 1 | `bittle_verbinding.py` | verbinden, rechtstaan, wandelen, stoppen | lukt perfect
| 1 | `kalibratie.py` | snelheid, draaisnelheid en afwijking op de echte mat → `kalibratie.json` |
| 1 | `camera_xiao.py` | live beeld van de XIAO, beelden/s, foto's maken (toets s) |
| 1 | `kleur_blokjes.py` | 4 kleuren herkennen; `MODUS = "afstellen"` voor de schuifjes, grijppositie aflezen |
| 1 | `rand_herkennen.py` | enkele/dubbele lijn en hoek; `MODUS = "zelf"` werkt zonder camera |
| 1 | `arm.py` | grijpen en droppen in het bakje (10 keer) | arm  is ook perfect en dropt altijd in het bakje
| 1 | `legen.py` | bakje leegmaken op de achterpoten | is nu perfect hebben we wat aan moeten vernaderne maar wel echt goed nu helemaal optimaal met magneetje toevoegen nog zien of het terug open gaat.
| 2 | `naderen_grijpen.py` | blokje 20–50 cm voor hem: ernaartoe en pakken (10 keer) |
| 2 | `navigatie.py` | zoekronde, rand-reactie, naar de 4 dropzones (`MODUS = "dropzone"`, met `TEST_LEGEN = True` ook legen) | 
| 3 | `opruimen.py` | alles samen |

Ga pas naar de volgende stap als de vorige zijn "klaar als" haalt (staat bovenaan elk script),
en schrijf elke test in het testlog van het overzicht.

## Testen zonder robot

Zet in `parameters.py`: `VERBINDING = "sim"`. Dan draaien `navigatie.py`, `naderen_grijpen.py` en
`opruimen.py` in een nagemaakte wereld (`sim_wereld.py`) met blokjes, tape en dubbele bovenrand.
Na `opruimen.py` zie je of alle blokjes in de juiste dropzone liggen, en of hij een stapel
geraakt of een gelegd blokje opnieuw opgeraapt heeft (dat telt als fout).
De simulatie test de **logica**; hoe nauwkeurig de echte robot wandelt, merk je pas op de mat.

## Wat al uit jullie eerdere werk komt

* Bluetooth en COM-poort zoeken: `bittle_zone_v5.py` en `zoek_en_grijp_rood_v3.py`
* Kleur rood: afgesteld op `Kleuren foto's/Rood`; blauw nu afgesteld op `Kleuren foto's/Blauw`
* Geel en groen: uit `lego_kleur.py` (nog niet getest op foto's)
* Armhoeken en vloeiende armbeweging: `bittle_arm_test.py` / `zoek_en_grijp_rood_v3.py`
* Klauw-check met het `f`-commando: `bittle_arm_test.py`
* Kalibratie als startwaarde: `Arm hoek test/kalibratie.json` (16,8 cm/s, 27°/s)
* Houding om te legen: Petoi-houding `dropped` uit `petoi_skills.json`

## Stoppen

`q` in het camerabeeld, of Ctrl+C. De Bittle gaat dan stilstaan en rusten.
