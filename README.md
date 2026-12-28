# 2026_Groep_5 · Bittle X+Arm opruimrobot

Een Petoi Bittle X+Arm die gekleurde blokjes opruimt.

## Starten

Dubbelklik **`Start control panel.cmd`**. De browser opent het bedieningspaneel met vier tabbladen:

| Tabblad | Wat |
|---|---|
| Robot | verbinden via Bluetooth of USB, wandelen, houdingen, skills, elke servo apart (arm = servo 1, klauw = servo 2) |
| Camera | live beeld en instellingen van de XIAO ESP32S3-camera |
| Simulation | 3D-simulatie (PyBullet) van de robot met arm |
| Python scripts | komt later: de scripts uit `robot_scripts` starten |

De eerste keer installeert het alles zelf (enkele minuten, internet nodig). Venster open laten; sluiten = stoppen.
Gebruik Chrome of Edge (Bluetooth vanuit de browser werkt alleen daar).

## Naar de dropzone met AprilTags

Achter elke dropzone staat een AprilTag (een soort eenvoudige QR-code). De robot zoekt het nummer dat bij de kleur van de blokjes hoort,
wandelt ernaartoe en stopt ervoor. Hij let daarbij niet op kleuren, dus blokjes kunnen hem niet in de war brengen.

* `zoeken/tags_printen.py` maakt de tags als PDF, `zoeken/naar_dropzone.py` rijdt ernaartoe (beide in `robot_scripts`).
* Alle instellingen staan in `parameters.py` bij APRILTAGS. `TAGS_AAN = False` zet het uit.
* Apart testen: Run `naar_dropzone.py` in het paneel en typ `ga naar tag 2`. Hij wandelt ernaartoe, stopt, draait om en lost 1 keer (`legen()`).
* Met het schuifje boven de uitleg kies je hoe breed (pixels) de tag moet zijn om te stoppen. Dichtbij een randtag (5, 6, 7) draait hij weg.
* `zoeken/opruimen.py` doet alles na elkaar voor 1 kleur: blokjes grijpen, bij een vol bakje (3) naar de dropzone, lossen en verder zoeken.
* Testen, met en zonder robot: [testplan](SOFTWARE%20TEAM/docs/testplan_apriltags.md). Op de echte robot is dit nog niet getest.

## Wat staat waar

| Map | Wat | Wie |
|---|---|---|
| `SOFTWARE TEAM/control_panel/` | het bedieningspaneel (kopie van Bittle Studio, aangepast voor de arm); zie de README daar | software |
| `SOFTWARE TEAM/robot_scripts/` | de Python-scripts van het opruimen (`opruimen.py`, `arm.py`, …), instellingen in `parameters.py`; zie `LEES MIJ.md` | software |
| `SOFTWARE TEAM/camera_firmware/` | Arduino-code voor de XIAO-camera (CameraWebServer) | software |
| `SOFTWARE TEAM/archive/` | oudere versies, niet meer in gebruik | |
| `HARDWARE TEAM/` | hardware | hardware |
| `UI TEAM/` | ontwerp van de gebruikersinterface | UI |
| `LOGBOEK/` | logboek van het project | iedereen |

## Afspraken

* Instellingen staan op één plek: `SOFTWARE TEAM/robot_scripts/parameters.py`. Het bedieningspaneel leest het camera-adres daaruit.
* Werk op een eigen branch en vraag een merge naar `main`; zo breekt niemand elkaars werk.
* `__pycache__`, `.venv` en `.tools` worden per computer gemaakt en horen niet in git (`.gitignore`).
