# Afspraken

Doel van het project: zie `SOFTWARE TEAM/docs/doel.md`.

## Scripts
- Per opdracht maak of wijzig je ÉÉN script, niet meer.
- Elk script start vanuit het control panel (tabblad Python scripts, ▶ Run), nooit los.
- Geen eigen Bluetooth- of cameraverbinding in scripts: alles via `robot_scripts/robot.py`.
- Elk script heeft bovenaan een docstring (wat het doet, hoe testen, klaar als) en `NODIG = ["robot"]`, `["camera"]` of beide.
- Alle getallen staan in `robot_scripts/parameters.py`.
- Gebruik de ingebouwde Petoi-skills uit `control_panel/app/petoi_skills.json` waar het kan.
- Scripts per blok in een map: `robot_scripts/kleur/`, `rand/`, `grijpen/`, `legen/`, `zoeken/`.
- Bewegen gebeurt altijd zoals keuze e in zoeken/naderen.py: wandelen kwkF/kwkL/kwkR, draaien kvtL/kvtR, poten apart met #pose. Nooit gang_start() of #gang: daarmee wandelt de robot niet. Grijpen altijd via naderen_en_grijpen(kleur, arm=True).
- We schrijven alle code opnieuw. Uit `robot_scripts/archive/v1/` nemen we alleen afgestelde waarden en meetresultaten over (kleurgrenzen, poses, hoeken), geen code.

## Bestanden
- Nooit bestanden verwijderen; oude scripts gaan naar `archive/v1/`.

## Git
- Werk op de huidige branch; nieuwe branches maken we vanaf `main`, nooit rechtstreeks op `main` werken.
- Niet pushen, dat doen we zelf.

## Werkwijze
- Eerst een plan tonen en wachten op akkoord.
