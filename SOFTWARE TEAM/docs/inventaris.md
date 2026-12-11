# Inventaris robot_scripts

Overzicht van alles in `SOFTWARE TEAM/robot_scripts/` vóór de herstart: wat elk script doet, of het werkte
en wat we moeten bewaren. Er is geen code aangepast, verplaatst of verwijderd.

**Hoe "werkte" bepaald is:** uit `LEES MIJ.md` (testnotities van het team) en de commentaren in
`parameters.py`. Staat er niets over een test, dan staat er *niet getest / onbekend*. Git-historiek is niet
gelezen; "het oude `legen.py`" is het huidige `legen.py`.

**Verhuisd:** alle scripts en `LEES MIJ.md` staan nu in `robot_scripts/archive/v1/` (met `git mv`). In
`robot_scripts/` blijven alleen `parameters.py` en `grijp_pose.json`. Paden in deze inventaris verwijzen naar de
bestandsnamen van vóór de verhuizing. Zie §7 voor wat daardoor tijdelijk niet werkt.

**Bestond niet bij het schrijven van deze inventaris:** `robot_scripts/robot.py`, `archive/v1/`, de blokmappen (`kleur/`, `rand/`, `grijpen/`,
`legen/`, `zoeken/`), `legen_pose.json`, `kalibratie.json`.

---

## 1. Per script

### Basis

| Script | Wat het doet | Werkte? | Bewaren |
|---|---|---|---|
| `parameters.py` | Alle instellingen op één plek (A = afgesproken, V = voorstel, M = te meten). | Ja, in gebruik. | Alle waarden (zie §2). |
| `bittle_verbinding.py` | Klasse `Bittle`: BLE (bleak), serieel (COM/USB) of sim. `stuur`, `zet_hoeken`, `vraag`, `sluit`. Zoekt de COM-poort zelf. Stuurt `XAd` (stem uit) en `G` (gyro uit) bij verbinden. | Ja: "lukt perfect". | De werkwijze (poort zoeken op Bluetooth-naam, onthouden in `bittle_poort.txt`, antwoorden lezen met `j`/`f`). In de nieuwe opzet vervangen door `robot.py` via het paneel. |
| `paneel.py` | Stuurt commando's en foto's via het control panel (`/api/robot/send`, `/api/camera/photo`). | Gebruikt door `hoofdalgoritme.py`. | Hele aanpak: dit is de verbinding die de nieuwe scripts moeten gebruiken. |
| `camera_xiao.py` | Klasse `Camera`: stream van de XIAO in een aparte draad (altijd nieuwste beeld), `lees(na=...)`, fps meten, foto's opslaan, witbalans vastzetten. Testmodus met armhoek afstellen (w/x). | Niet expliciet genoteerd; wordt door alles gebruikt. Doel: ≥ 5 beelden/s. | `lees(na=tijdstip)` (geen oud beeld na een beweging), hulplijnen, armhoek afstellen (w/x → `ARM_RUST`). |
| `sim_wereld.py` | Nagemaakte mat met blokjes, tape en dubbele bovenrand. Test de logica zonder robot. | Niet expliciet genoteerd. | Als logica-test, niet als nauwkeurigheidstest. |

### Kleur

| Script | Wat het doet | Werkte? | Bewaren |
|---|---|---|---|
| `kleur_blokjes.py` | HSV-masker per kleur, grootste vlek, `beoordeel()` → LINKS / RECHTS / NADEREN / GRIJPEN. Modi: live, afstellen met schuifjes, foto's nakijken. | Rood en blauw afgesteld op foto's; geel en groen niet getest. Doel 9 op 10 juist. | `maak_masker`, `zoek_blokje` (inclusief `bij=` zodat hij niet tussen 2 blokjes springt), `beoordeel`, alle grenzen. |

### Rand

| Script | Wat het doet | Werkte? | Bewaren |
|---|---|---|---|
| `rand_herkennen.py` | Zwarte tape herkennen in het onderste deel van het beeld: soort (enkel / dubbel / geen), `y`, scheefstand, hoek. 24 kolommen, lijn door de punten, uitschieters weggooien. Modus `zelf` met nagemaakte beelden. | Niet expliciet genoteerd (doel: 19 op 20). | `analyseer()`, `maak_testbeeld()`, `test_zelf()`, drempels (§2). |

### Grijpen

| Script | Wat het doet | Werkte? | Bewaren |
|---|---|---|---|
| `arm.py` | Klasse `Arm`: vloeiende armbeweging, kameel-houding (voorpoten buigen), klauw-check met `f`, `grijp_en_drop()`, `grijp_met_skill()`. | Ja: "arm is ook perfect en dropt altijd in het bakje". | Alles. Vooral de volgorde in `grijp_en_drop` (§3 onder "Grijpen"). |
| `grijp_pose.json` | Afgestelde kameel-houding en grondhoek van de arm. | Ja, wordt gebruikt. | Letterlijk (§2). |
| `grijp_afstellen.py` | Shell om de kameel-houding, grondhoek en "stap naar voor" af te stellen en op te slaan in `grijp_pose.json`. Hergebruikt `verwerk` en `nieuwe_waarde` uit `legen.py`. | Gebruikt om `grijp_pose.json` te maken. | Als afstelhulp. De commandotaal (`voor 60`, `achter -5`, `arm +5`, `opslaan`). |
| `grijp_test.py` | Stilstaan, kijken en grijpen als het blokje 5 beelden op de grijpplek ligt. | Gebruikt om `GRIJP_Y` te meten (gemeten 07/12: 0.9 → 0.93). | De test zelf en de regel "te vroeg → GRIJP_Y hoger, te laat → lager". |
| `skill_test.py` | Petoi-grijpskills proberen (`kpickF`, `kpickD`, `khunt`) en naar het bakje zwaaien. | Gevolg: `GRIJP_METHODE = "arm"` (eigen beweging gekozen boven skill). | Niet nodig; eventueel `kpickF/kpickD/khunt` als alternatief. |
| `houding_lezen.py` | Leest de echte poot- en armhoeken (`j`, `f`) en bewaart ze in `grijp_pose.json`. | Eenmalig afstelscript. | Het uitlezen van `j`/`f` (parser voor kopregel `0 1 2 …`). |
| `houding_zoeken.py` | Probeert 8 knielhoudingen tot de voorpoten op de grond staan en de klauw net de grond raakt. | Eenmalig afstelscript. | Inzicht: de arm mag niet duwen, anders komen de voorpoten los. |
| `achter_strekken.py` | Achterpoten strekken, voorpoten dieper knielen, arm lager/hoger; bewaren. | Eenmalig afstelscript. | Niets, tenzij de houding opnieuw moet. |
| `stap_proberen.py` | Probeert 7 manieren om met open klauw naar voor te gaan. | Eenmalig; uitkomst: wandelen (`GRIJP_WANDEL_*`) in plaats van schuiven. | Niets; de uitkomst staat in `parameters.py`. |
| `arm_180_test.py` | Arm naar 180° en terug, om te kijken of de XIAO-kabel genoeg ruimte heeft. | Hulptest. | Alleen de test (kabelruimte). |

### Legen

| Script | Wat het doet | Werkte? | Bewaren |
|---|---|---|---|
| `legen.py` | Bakje leegmaken door te gaan zitten: `ksit`, eventueel bijsturen naar eigen houding, blijven zitten, `kbalance`. Modus `afstellen` voor de zithouding. | **Ja: "is nu perfect", "echt goed nu, helemaal optimaal"**. Open punt: magneetje op het bakje en testen of het terug opengaat. | Alles; zie §3. |

### Zoeken en navigeren

| Script | Wat het doet | Werkte? | Bewaren |
|---|---|---|---|
| `kalibratie.py` | Meet snelheid, afwijking en draaisnelheid op de echte mat, schrijft `kalibratie.json`, daarna controle (1 m, 90°). | Uitgevoerd; standaardwaarden komen uit die meting (`Arm hoek test/kalibratie.json`). | Meetprocedure en de formule voor de afwijking (hoek ≈ 2·opzij/afstand). |
| `navigatie.py` | Klasse `Navigator`: positie bijhouden (x, y, hoek), kijken tijdens wandelen, rand-reactie en positie corrigeren, zoekbanen, rondkijken, `naar_stapelplek`. | Niet expliciet genoteerd in LEES MIJ (het testvakje is leeg). | De hele logica: `zoekpunten`, `corrigeer_op_rand`, `wegdraaien`, `naar_stapelplek`. |
| `naderen_grijpen.py` | Draaien in stapjes van 10°, vooruit in stapjes van 5 cm, grijpen na 5 beelden op de grijpplek, opnieuw proberen (max 2×), opgeven na 60 s. | Niet getest (doel 8 op 10). | Logica en getallen (`NADER_*`, `GRIJP_POGINGEN`, `KWIJT_BEELDEN`). |
| `opruimen.py` | Hoofdprogramma: per kleur zoeken, naderen, grijpen, bij vol bakje naar de stapelplek en legen. Schrijft `logboek.txt`. | Niet getest op de echte robot. | De structuur (`zoek_ronde` → `naderen_en_grijpen` → `naar_stapelplek` → `legen`) en `OPRUIM_MAX_TIJD`. |
| `hoofdalgoritme.py` | Eenvoudig voorbeeld via het paneel: foto, kleuren zoeken, draaien of wandelen. | Voorbeeld om mee te beginnen. | Het patroon `paneel.controleer` → `paneel.foto` → `paneel.stuur`. |
| `LEES MIJ.md` | Testvolgorde en notities per fase. | n.v.t. | De notities over `arm.py` en `legen.py`; ze zitten verwerkt in deze inventaris. |

---

## 2. Waarden om te bewaren

### Kleurgrenzen (HSV: tint 0-179, verzadiging 0-255, helderheid 0-255)

| Kleur | Grenzen | Status |
|---|---|---|
| rood | `(0,90,45)–(12,255,255)` en `(165,90,45)–(179,255,255)` | Afgesteld op foto's `Kleuren foto's/Rood` |
| blauw | `(100,40,35)–(128,255,160)` | Afgesteld op `Kleuren foto's/Blauw`. Blokje is donker en weinig verzadigd (tint 105-124, verzadiging 40-95, helderheid 45-72). Helderheid max 160 zodat een wit/blauw laptopscherm niet meetelt. |
| geel | `(20,120,100)–(35,255,255)` | **Niet getest** op echte foto's (uit `lego_kleur.py`) |
| groen | `(40,80,50)–(85,255,255)` | **Niet getest** op echte foto's (uit `lego_kleur.py`) |

- Alle grenzen zijn afgesteld met de laptopwebcam. Met de XIAO opnieuw afstellen (`kleur_blokjes.py`, modus `afstellen`).
- Volgorde: `KLEUR_VOLGORDE = blauw, rood, groen, geel` (afgesproken).
- `MIN_DEEL 0.002`, `MIDDEN_MARGE 0.15`, `ZIEN_BEELDEN 3`, `KWIJT_BEELDEN 15`, `GRIJP_BEELDEN 5`.
- Grijppositie: `GRIJP_Y 0.93`, `GRIJP_Y_MARGE 0.04` (gemeten 07/12; blokje op ~4 cm voor de klauw). `DICHTBIJ 0.06` als `GRIJP_Y` leeg is.

### Grijpen: `grijp_pose.json` (letterlijk)

```json
{
  "poten": {"8": 30, "9": 30, "10": 0, "11": 0, "12": -30, "13": -30, "14": 0, "15": 0},
  "arm_omlaag": -25
}
```

- Geen `stap` in het bestand: `arm.lees_stap` valt terug op `GRIJP_STAP = {"poten": {}, "arm": 0}`.
- Bijhorend: `GRIJP_METHODE "arm"`, `KLAUW_OPEN 40`, `KLAUW_DICHT 0`, `ARM_RUST -25`, `ARM_ACHTER 180`,
  `ARM_OMLAAG -40` (reserve, wordt overschreven door `grijp_pose.json`), `ARM_BOVEN_MARGE 15`,
  `ARM_ZAK_SNELHEID 60`, `ARM_SNELHEID 200`, `ARM_TIK 0.02`, `GRIJP_PAUZE 0.4`, `GRIJP_BUIG_DUUR 1.5`,
  `GRIJP_WANDEL_CMD "kwkF"`, `GRIJP_WANDEL_TIJD 0.6`, `GRIJP_STAND` = 30 op joints 8-15,
  `GRIJP_TOLERANTIE 8` (klauw-check: echte hoek minstens 8° van "dicht" = iets vast), `GRIJP_ALLEEN_ALS_VAST False`,
  `CAMERA_BLIND_NA 0.5`, `GRIJP_POGINGEN 2`.
- Fallback-houding als het bestand ontbreekt: `GRIJP_BUIG_POSE` ("buttUp") × `GRIJP_BUIG_FACTOR 0.6`.

### Legen

- Zithouding: `LEGEN_POSE = ZIT = {8:45, 9:45, 10:105, 11:105, 12:45, 13:45, 14:-45, 15:-45}` (Petoi "sit").
  `legen_pose.json` bestaat niet, dus de pose is gelijk aan `ZIT` en er wordt niet bijgestuurd.
- `LEGEN_METHODE "pose"`, `LEGEN_HOUDEN 2.0`, `LEGEN_DUUR 2.0`, `LEGEN_ZIT_TIJD 1.0`, `LEGEN_STAPPEN 1`,
  **let op:** `legen.py` leest `P.LEGEN_STAP` (graden per stapje) maar die staat niet in `parameters.py`
  (daar staat alleen `LEGEN_STAPPEN`). Dat geeft een fout zodra de pose afwijkt van `ZIT` (na `opslaan`); bij de
  standaardpose wordt `beweeg_poten` niet aangeroepen. Bij overnemen toevoegen,
  `LEGEN_AFSTAND 0.18`, `BAKJE_MAX 4`.
- Alternatief (minder goed): `LEGEN_METHODE "skill"`, `LEGEN_SKILL "khu"`, `LEGEN_SKILL_DUUR 6.0`.

### Kalibratie

- `STANDAARD_KALIBRATIE` (gang `kwkF`, uit `Arm hoek test/kalibratie.json`): snelheid 0.168 m/s, draaien 27°/s links en rechts, afwijking 0.0.
- `kalibratie.json` ontbreekt nu. Andere gang in `parameters.py` = opnieuw kalibreren (het script waarschuwt).
- Klaar als: 1 m binnen ±5 cm, 90° binnen ±10°.

### Rand (zwarte tape)

`DONKER_DREMPEL 70`, `DONKER_MAX_VERZADIGING 60`, `RAND_ZONE 0.55`, `RAND_REAGEER 0.85`, `RAND_AFSTAND 0.18`,
`LIJN_MIN_DIKTE 0.02`, `DUBBEL_MAX_GAT 0.15`, `RAND_WEGDRAAI (120, 150)`, `HOEK_WEGDRAAI 135`,
in `rand_herkennen.py`: `KOLOMMEN 24`, `MIN_DEKKING 0.40`. `SCHEEF_CORRECTIE True`.

### Camera

`CAMERA_RESOLUTIE 6` (CIF 400×296), `CAMERA_VAST_ZETTEN False`, `ZICHT_DICHT (0.95, 0.10)`, `ZICHT_VER (0.35, 0.60)`,
`CAMERA_BEELDHOEK 60`. Het IP-adres in `CAMERA_BRON` hangt van de hotspot af en moet telkens gecontroleerd worden.

### Mat, zoeken en navigeren

`MAT_BREEDTE 1.00`, `MAT_LENGTE 1.50`, `STAPELSTROOK 0.20`, `MARGE 0.20`, `START 0.20/0.20`, `START_HOEK 90`,
`STAPEL_EERSTE 0.20`, `STAPEL_AFSTAND 0.20`, `RIJ_ONDER_STROOK 0.10`, `BAAN_AFSTAND 0.25`, `KIJK_AFSTAND 0.40`,
`KIJK_HOEK 60`, `KIJK_PAUZE 0.3`, `STAP 0.50`, `ZIEN_MAX_AFSTAND 0.55`, `NADER_DRAAI 10`, `NADER_STAP 0.05`,
`NADER_MAX_TIJD 60`, `PAUZE_NA_STOP 0.5`, `OPRUIM_MAX_TIJD 900`.
Gangen: `CMD_VOORUIT kwkF`, `CMD_LINKS kvtL`, `CMD_RECHTS kvtR`, `CMD_STIL kbalance`, `CMD_RECHT kup`, `CMD_RUST d`.
Als hij scheef loopt: `kwkArmF` proberen en opnieuw kalibreren.

### Verbinding

`BITTLE_NAAM "BittleC9"`, `VERBINDING "serieel"`, `BAUD 115200`, `STEM_UIT True` (`XAd`), `BALANS_UIT True`
(`G` wisselt de gyro; bij afsluiten gaat hij weer aan).
*Nieuwe opzet:* `BALANS_UIT`, `GRIJP_GYRO_UIT` en `GYRO_SCHAKEL` zijn vervangen door `GYRO_PER_ACTIE` (gyro aan/uit per handeling, `gB`/`gb` in plaats van het wisselcommando `G`; `robot.gyro_voor()`, afstellen in tabblad Robot > Gyro per handeling).

---

## 3. Hoe het werkte

### Legen (het goede `legen.py`)

**Voorwaarde:** de Bittle staat met zijn rug naar de bovenrand, midden `LEGEN_AFSTAND` (0.18 m) onder de rand
(`navigatie.naar_stapelplek`: links zoeken → x van de plek → omhoog tot de dubbele lijn → omdraaien → bijsturen).

**Volgorde in `legen()` met de standaardinstellingen (`LEGEN_METHODE = "pose"`, geen `legen_pose.json`):**

1. `arm.rust()`: arm naar `ARM_RUST` (-25), klauw dicht.
2. `kbalance`, daarna 0.5 s wachten.
3. `ga_zitten`: stuur `ksit` en wacht `LEGEN_ZIT_TIJD` (1.0 s). De Bittle zit dan zelf vloeiend: voorpoten gestrekt,
   achterpoten geplooid, het bakje kantelt naar achter.
4. Alleen als `pose != ZIT` (dus alleen na afstellen): `beweeg_poten` van `ZIT` naar `pose`, verdeeld over `LEGEN_DUUR`
   (2.0 s), in stapjes van max `LEGEN_STAP` graden (ontbreekt in `parameters.py`, zie §2), met `f = t³(t(6t − 15) + 10)` voor een zachte start en stop.
5. `LEGEN_HOUDEN` (2.0 s) blijven zitten: dan vallen de blokjes op de stapel.
6. `sta_op`: eerst terug naar `ZIT` (als `pose != ZIT`), dan `kbalance` en `LEGEN_ZIT_TIJD` (1.0 s) wachten. De Bittle staat zelf weer recht.
7. `arm.rust()` nog eens, omdat `ksit` ook de klauw beweegt.
8. `wereld.legen()` (alleen simulatie), `kbalance`, 0.8 s wachten.

**Waarom het goed werkt (uit de code en de commentaar):**
- Het eigen Petoi-commando `ksit` en niet zelf alle servo's sturen: de Bittle gaat vloeiend zitten en weet dat hij
  schuin mag staan (zijn gyro werkt dan niet tegen). Zelf sturen gaf "twerken".
- `kbalance` na het zitten laat hem zelf recht komen.
- Alleen `ksit` kantelt ongeveer 30°; `khu` (op de achterpoten staan, 6 s) was het alternatief maar minder goed.
- Bijsturen kan met `MODUS = "afstellen"`: `dieper`/`hoger` (achterpoten 5° verder/minder plooien), `voor`, `voorknie`,
  `achter`, `achterknie` (bv. `voor 60`, `achterknie =-60`, `voor +10`), `8 55`, `lees` (echte hoeken met `j`),
  `toon`, `test`, `opslaan` (naar `legen_pose.json`), `stop`. Bereik per joint: -125 tot 125.
- `BALANS_UIT True` (gyro uit) staat al sinds het verbinden aan en helpt tegen wiebelen.

**Nog open (uit LEES MIJ):** een magneetje op het bakje toevoegen en zien of het bakje daarna terug opengaat.
Dit staat niet in de code.

### Grijpen (`arm.grijp_en_drop`, werkt "perfect")

1. `buig(True)`: echte poothoeken lezen met `j`, daarna vloeiend (20 stapjes, `GRIJP_BUIG_DUUR` 1.5 s) naar de
   kameel-houding uit `grijp_pose.json`.
2. Arm met dichte klauw naar `arm_omlaag` (-25) met `ARM_ZAK_SNELHEID` (60°/s).
3. Klauw open (40), `GRIJP_PAUZE` (0.4 s) tussen elke stap, niet tegelijk.
4. Met open klauw `GRIJP_WANDEL_TIJD` (0.6 s) `kwkF` wandelen, `GRIJP_STAND` zetten, weer knielen (klauw schuift over het blokje).
5. Klauw dicht (halve snelheid), 0.3 s wachten.
6. Klauw-check: `f` lezen, echte klauwhoek minstens `GRIJP_TOLERANTIE` (8°) van "dicht" = iets vast.
   Niets vast: loslaten en terug rechtstaan, **niet** naar achter zwaaien.
7. Vast: arm naar `ARM_RUST`, `buig(False)`, arm naar `ARM_ACHTER` (180), klauw open, 0.6 s, `rust()`.

---

## 4. Opgeloste problemen (uit de code en de commentaar)

| Probleem | Oplossing |
|---|---|
| Bluetooth-verbinding vinden | BLE zonder koppelen (naam begint met `BITTLE_NAAM`, 3 pogingen) of COM-poort kiezen op Bluetooth-naam uit het Windows-register; keuze onthouden in `bittle_poort.txt`. |
| Spraakmodule reageerde op geluid | `XAd` sturen bij elke verbinding. |
| Wiebelen en trillen | `G` zet de auto-balance uit tijdens scripts en weer aan bij afsluiten (`BALANS_UIT`). |
| Oud camerabeeld na een beweging | `cam.lees(na=cam.tijd)` wacht op een beeld na dat moment; altijd het nieuwste beeld dankzij een aparte draad. |
| Camera zit op de arm, beeld onbetrouwbaar tijdens bewegen | `blind_tot` en `CAMERA_BLIND_NA 0.5 s`; `camera_mag_kijken()`. |
| Donkerblauw blokje werd als tape gezien | Tape moet donker **en** weinig verzadigd zijn (`DONKER_MAX_VERZADIGING 60`), en moet over ≥ 40% van de breedte lopen. |
| Wit/blauw laptopscherm telde als blauw | Blauw heeft helderheid max 160. |
| Hij sprong tussen 2 blokjes | `zoek_blokje(..., bij=(x, y))` volgt het dichtstbijzijnde. |
| Schok bij het vertrek van een beweging | Smoothstep / smootherstep; vertrekken vanaf de echte hoeken (`j` lezen). |
| Arm kwam niet laag genoeg bij rechtstaan | Kameel-houding door de voorpoten + afgestelde `arm_omlaag`. |
| Voorpoten kwamen los van de grond | Arm mag niet duwen: `k` bij de eerste aanraking (`houding_zoeken.py`). |
| Naar voor schuiven werkte niet goed | Kort `kwkF` wandelen en weer knielen (`GRIJP_WANDEL_*`) in plaats van `GRIJP_STAP`. |
| Greep mislukt zonder dat hij het weet | Klauw-check met `f`; anders met de camera: ligt het blokje er nog? Max 2 keer opnieuw. |
| `ksit` kantelt maar ~30° | Pose afstellen en bijsturen; `khu` als alternatief. |
| Positie loopt weg tijdens het wandelen | Rand corrigeert x of y en de richting (scheefstand van de tape); `kalibratie.json` met afwijking. |
| Blokjes in de stapelstrook opnieuw opgeraapt | `in_stapelstrook()` negeert ze (positie schatten uit `ZICHT_DICHT` en `ZICHT_VER`). |

---

## 5. Afwijkingen t.o.v. CLAUDE.md (alleen vastgesteld)

- Scripts maken zelf `Bittle()` en `Camera()` aan (eigen verbinding) in plaats van via `robot.py`. Alleen `hoofdalgoritme.py` gebruikt `paneel.py`.
- Geen `NODIG = [...]` in de scripts; ze staan niet in blokmappen en starten met `MODUS` of F5 in IDLE.
- Een script bevat vaak meerdere testmodi.
- `parameters.py` bevat bijna alle getallen, maar sommige staan nog in de scripts (`KOLOMMEN`, `MIN_DEKKING`, `TEST_TIJD`, `ZIT`/`STAND` in `legen.py`).
- Petoi-skills uit `petoi_skills.json`: `legen.py` gebruikt `ksit` en `kbalance` rechtstreeks, de rest niet.

---

## 6. Overnemen

1. **Legen:** de volledige `ksit`-routine (§3) met `LEGEN_ZIT_TIJD`, `LEGEN_HOUDEN`, `kbalance` na het opstaan, `arm.rust()` ervoor en erna; de pose-bijsturing met smootherstep; de afstelmodus en `LEGEN_POSE`/`ZIT`. Daarbij de magneet-test.
2. **Grijpen:** `grijp_pose.json` letterlijk, de volledige volgorde van `grijp_en_drop`, klauw-check met `f` en `GRIJP_TOLERANTIE 8`, `ARM_RUST`, `ARM_ACHTER`, `KLAUW_*`, `GRIJP_WANDEL_*`.
3. **Kleur:** `maak_masker` en `zoek_blokje` (inclusief `bij=`), `beoordeel`, rood en blauw letterlijk. Geel en groen opnieuw afstellen met de XIAO.
4. **Grijppositie:** `GRIJP_Y 0.93` en `GRIJP_Y_MARGE 0.04`, opnieuw meten als de camerahoek verandert.
5. **Rand:** `analyseer()` en alle drempels, `maak_testbeeld` en `test_zelf` (werkt zonder camera).
6. **Kalibratie:** meetprocedure, afwijkingsformule en de standaardwaarden (0.168 m/s, 27°/s), opnieuw meten op de echte mat.
7. **Navigatie:** `zoekpunten`, `corrigeer_op_rand`, `wegdraaien`, `naar_stapelplek`, `afstand_uit_y`, `in_stapelstrook`.
8. **Naderen:** draaien 10°, stapjes 5 cm, 5 beelden bevestiging, 2 pogingen, 60 s limiet.
9. **Verbinding en camera:** `paneel.py` (stuur, foto, controleer) als enige verbinding; uit `bittle_verbinding.py` en `camera_xiao.py` de ideeën (`XAd`, `G`, `lees(na=)`, `j`/`f` parser).
10. **Parameters:** alle waarden uit §2, met de A/V/M-code in het commentaar.
11. **Simulatie:** `sim_wereld.py` als test van de logica.
12. **Testnotities:** de testvolgorde en de "klaar als"-regels uit de docstrings.

**Niet overnemen** (eenmalige afstelscripts; de uitkomst staat al in `grijp_pose.json` en `parameters.py`):
`houding_zoeken.py`, `stap_proberen.py`, `achter_strekken.py`, `houding_lezen.py`, `skill_test.py`.
Naar `archive/v1/` zodra die map er is.

---

## 7. Verhuizing naar archive/v1/ en het tabblad Python scripts

**Opgelost (stap "tabblad Python scripts"):** ▶ Run, de tests en de bronweergave wezen naar het verhuisde
`hoofdalgoritme.py`. Het tabblad werkt nu met een dropdown:

- Toont alle `.py` in `robot_scripts/` en submappen, gegroepeerd per map (groep "robot_scripts" voor de scripts direct
  in die map). Niet getoond: `parameters.py`, `robot.py`, `archive/`.
- De docstring staat als uitleg in het tabblad (geen broncode meer).
- ▶ Run is grijs zolang wat in `NODIG` staat niet verbonden is ("Eerst tabblad Robot > Connect Bittle" of
  "Eerst tabblad Camera > Connect"). De server weigert het ook zelf.
- Een script zonder (geldige) `NODIG` vraagt robot én camera en krijgt een waarschuwing in de uitleg.
- Valt een nodige verbinding weg tijdens het runnen, dan stopt het script en gaat `kbalance` in de rij van het paneel.
  Let op: `kbalance` bereikt de robot alleen als het tabblad Robot nog verbonden is; valt Bluetooth zelf weg, dan blijft
  het commando in de rij tot het tabblad weer verbindt.
- Nieuw: `robot_scripts/robot.py` (enige verbinding, via het paneel) en `robot_scripts/test_paneel.py` (`kup`, dan
  `kbalance`). `WACHT_NA_KUP = 2.0` staat in `parameters.py`.
- Tests: `AlgorithmTest` (testte het verdwenen `hoofdalgoritme`) is vervallen; nieuw zijn de lijst-, `NODIG`-,
  weiger- en wegvaltests in `tests/test_main_script.py`.

**Nog niet gecontroleerd:** de endpoint-test (`EndpointTest`, heeft fastapi nodig; de `.venv` van het paneel is niet
geïnstalleerd) en een run met de echte robot.

**Blijft zo, bekend en aanvaard:** de scripts in `archive/v1/` kunnen niet draaien (`import parameters as P` zoekt
`parameters.py` in dezelfde map, die staat een map hoger). Het archief is alleen om afgestelde waarden uit over te nemen.
