# Bittle Link · arm

Handbediening voor de **Bittle X+Arm** in de browser. Dit is een kopie van Bittle Link
(`app/web/bittle-link/` in [Bittle_Studio](https://github.com/UA-ProductDevelopment-TDD/Bittle_Studio), commit `1612d58`,
GPL-3.0, zie `LICENSE`) met de arm erbij.

## Starten

```
py -m http.server 8771 --bind 127.0.0.1
```

in deze map, en dan <http://127.0.0.1:8771/> openen in Chrome of Edge (Web Bluetooth en Web Serial).
Kies *Bluetooth BLE* of *USB serial*, of *Test mode* om zonder robot te proberen.

## Wat er anders is dan Bittle Link

| Onderdeel | Toegevoegd | Bron |
|---|---|---|
| Schuifjes | arm (servo 1, −10…180°) en klauw (servo 2, −120…120°), onder het hoofd | grenzen van de firmware voor `ROBOT_ARM`: `angleLimit` in `OpenCat.h` (OpenCatEsp32) |
| Postures → Claw | klauw open (`i 2 40`) en dicht (`i 2 0`) | `KLAUW_OPEN` / `KLAUW_DICHT` in `bittle_opruimen/parameters.py`, gemeten door het team |
| Skills → Arm | pick, put, toss (gewoon, D en F) en launch | `InstinctBittleESP_arm.h` (OpenCatEsp32) |
| Gait | walk, trot, crawl en step met arm (`kwkArmF` …) | `InstinctBittleESP_arm.h` |

De arm-skills en arm-gangen bestaan alleen in de arm-firmware. *Import pack* en *Save pack* werken hier niet
(geen `saved-motions`-server); *Save pack* downloadt het pakket dan als bestand.

Begin met kleine bewegingen en houd de robot opgetild; zet de gyro uit zodat de balans niet tegen de schuifjes werkt.
