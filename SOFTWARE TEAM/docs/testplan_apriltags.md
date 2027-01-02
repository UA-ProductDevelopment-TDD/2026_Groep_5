# Testplan AprilTags

Script: `robot_scripts/zoeken/naar_dropzone.py`. Alle getallen staan in `robot_scripts/parameters.py` bij **APRILTAGS**.
Doe de stappen in deze volgorde. Ga pas verder als een stap lukt.

**Nog niets hiervan is op de echte robot getest.** Alleen de losse tests en de simulatie zijn uitgevoerd.

## Vooraf

1. Run `zoeken/tags_printen.py` in het paneel (tabblad Python scripts) en print `robot_scripts/tags/apriltags.pdf` op **100%**.
   Meet de controlelijn: 10,0 cm. Laat de witte rand rond de tag zitten.
2. Zet de tags rechtop rond de mat, met de klok mee van bovenaf gezien: 1 blauw, 2 rood, 3 groen, 4 geel, 5, 6 en 7 aan de andere randen.
3. Hang het midden van de tag ongeveer 6 cm **hoger** dan de camera (`TAG_BOVEN_CAMERA_CM`). Op gelijke hoogte zit de klauw voor de tag
   als hij er vlakbij staat.
4. Start `Start control panel.cmd`, tabblad Robot > Connect Bittle, tabblad Camera > Connect.
5. Tabblad Python scripts > `naar_dropzone.py` > Run, en typ de letter van de stap.

Stoppen kan altijd met **Stop**. Koppel daarna de camera opnieuw: het beeld kan nog op 640 x 480 staan.

## Stappen

| Stap | Typ | Wat je doet | Geslaagd als | Parameter die je dan aanpast |
|---|---|---|---|---|
| a. Camera stil | `a` | Tag recht voor de camera op 30, 50 en 100 cm. Typ telkens nummer en afstand. | minstens 9 op 10 gezien per afstand, en op 30 cm is de hele tag te zien boven de klauw | `TAG_ARMHOEK` (tag te hoog of te laag in beeld), hoogte van de tag. Vul `TAG_K` en `TAG_STOP_BREEDTE_PX` in die het script print |
| b. Droogtest | `b` | Hij beweegt niet. Draai en verschuif de robot met de hand. | hij zegt links, rechts, vooruit of aangekomen zoals jij zou doen | `TAG_VOLGORDE`, `DROPZONE_TAG`, `TAG_MIDDEN_MARGE` |
| c. Naar 1 tag | `c` | Eén tag op 1 m, robot ernaartoe gericht. 10 keer. | minstens 8 op 10 goed | draait te ver: `TAG_DRAAI_STAP_S` lager. Botst: `TAG_STOP_BREEDTE_PX` of `TAG_VOORUIT_KLEIN_S` lager |
| d. Alle tags | `c` | Alle 7 tags, robot in het midden, telkens andere richting en kleur. | minstens 8 op 10 bij de juiste tag | slaat tags over: `TAG_ZOEK_STAP_S` lager. Stopt voor hij rond is: `TAG_RONDE_S` hoger |
| r. Rand | `c` | Zet hem dicht bij randtag 5, neus ernaartoe, en kies kleur rood. | hij zet geen stap vooruit en draait weg van de rand | reageert te laat of te vroeg: `RANDTAG_BREEDTE_PX`. Uitzetten: `RANDTAGS_AAN = False` |
| o. Omdraaien | `o` | Zet hem op een lijn en meet hoeveel graden hij draait. | ongeveer 180° | `TAG_KEER_S` (het script rekent de waarde uit) |
| g. Ga naar tag en los | `ga naar tag 2` | Blokjes in het bakje, robot op 1 m. Hij vertrekt meteen. | hij stopt voor tag 2, draait om, lost 1 keer en blijft staan; de blokjes liggen in de dropzone | te ver of te dicht: het schuifje. Scheef omgedraaid: `TAG_KEER_S` (stap o) |
| e. Volledige cyclus | `e` | Blokjes leggen, laten grijpen, wegbrengen en lossen. Jij zegt wanneer een kleur op is. | blokjes liggen in de juiste dropzone | zie hierboven; lossen zelf: tabblad Camera > legen |
| Alles samen | Run `opruimen.py`, typ de kleur | Bakje leeg, eerst 4 blokjes van 1 kleur tussen 20 en 50 cm van hem. | 2 ritten (3 + 1), alles in de juiste dropzone, hij raapt daar niets terug op en stopt vanzelf | raapt geloste blokjes op: `OPRUIM_DROPZONE_CM` of `OPRUIM_SCHAT_MARGE` hoger. Laat goede blokjes liggen: lager. Valt om bij het opzij kijken: 60 en -60 uit `OPRUIM_KIJK_HOEKEN` |

Meet voor `opruimen.py` eerst `ZICHT_DICHT` en `ZICHT_VER` na met de huidige armstand: daaruit schat hij hoe ver een blokje ligt.

**Het schuifje** staat in tabblad Python scripts boven de uitleg als je `naar_dropzone.py` of `opruimen.py` kiest. Lager = hij stopt verder van de tag, hoger =
dichterbij. Ernaast staat hoe breed de tag nu is. Je mag schuiven terwijl hij rijdt; bij het loslaten wordt de waarde bewaard. Het gaat
niet hoger dan 200: dichterbij valt de bovenkant van de tag uit beeld (in de simulatie).

Droogtest in een terminal, met het paneel open en de camera verbonden, vanuit `robot_scripts/zoeken`:

```powershell
$env:PYTHONPATH=".."; python naar_dropzone.py --dry-run rood
```

## Zonder robot

Losse tests, vanuit `SOFTWARE TEAM/control_panel/app`:

```powershell
..\.venv\Scripts\python.exe -m unittest tests.test_naar_dropzone -v
```

Alle situaties 20 keer, zonder scherm (ongeveer 1 minuut), vanuit `SOFTWARE TEAM/control_panel`:

```powershell
.venv\Scripts\python.exe dev-tools\sim_tags.py
```

Zoeken, wegbrengen en lossen met 10 blokjes, 20 keer (het zien en grijpen van blokjes is daarin nagebootst):

```powershell
.venv\Scripts\python.exe dev-tools\sim_opruimen.py
```

Simulatie in het paneel: start het control panel, open het tabblad Simulation, en voer dit uit vanuit `SOFTWARE TEAM/control_panel`.
Ververs de pagina als de tags er hangen. Druk intussen niet op Connect in de tabbladen Robot of Camera.

```powershell
.venv\Scripts\python.exe dev-tools\sim_dropzone.py --unload rood
```

Zonder `--unload` stopt hij voor de tag en lost hij niet.

De simulatie test de beslissingen, de commando's en het paneel. Ze test **niet** hoe snel de echte robot wandelt en hoe goed de echte camera
ziet: de snelheid (16,8 cm/s en 27°/s), de beeldhoek (60°) en de plaats van de camera zijn aannames.
