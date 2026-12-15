# Firmware uploaden naar de Bittle X + arm

Firmware: `OpenCatEsp32-Quadruped-Robot-main/OpenCatEsp32.ino` (Petoi OpenCat voor de BiBoard V1_0).

## Wat is aangepast ten opzichte van de standaardfirmware
| Onderdeel | Instelling | Waar |
|---|---|---|
| Spraakcommando's | uit (`VOICE`) | `OpenCatEsp32.ino` |
| Gyroscoop + auto-balans | uit (`GYRO_PIN`) | `src/OpenCat.h` |
| Willekeurige bewegingen | uit (`randomMind()` wordt niet meer aangeroepen, het commando `z` doet niets) | `src/moduleManager.h` |
| Model | Bittle X + arm (`ROBOT_ARM` aan) | `OpenCatEsp32.ino` |
| Mu Vision camera | uit (`CAMERA`), want de MuVisionSensor-bibliotheek is niet geïnstalleerd | `OpenCatEsp32.ino` |

Zonder gyroscoop balanceert de robot niet meer zelf. Zet hem rustig neer en test eerst op lage hoogte.

## Eenmalig instellen (Arduino IDE 2.x)
1. **ESP32-core 2.0.17**: Tools > Board > Boards Manager > zoek "esp32" (Espressif Systems) > kies versie **2.0.17** > Install.
   Gebruik **geen** 3.x of 4.x: de firmware gebruikt de oudere BLE-API en compileert daar niet mee.
2. **Bibliotheken** (Tools > Manage Libraries):
   - `WebSockets` (Markus Sattler), versie 2.7.2
   - `ArduinoJson` (Benoit Blanchon), versie **7.x** (niet 6)
3. **Map hernoemen**: de IDE eist dat de mapnaam gelijk is aan het `.ino`-bestand.
   Maak een kopie van `OpenCatEsp32-Quadruped-Robot-main` en noem die kopie `OpenCatEsp32`, bijvoorbeeld in `Documenten\Arduino\`. Werk op de kopie, zodat git niet in de war raakt.

## Compileren en uploaden
1. Open `OpenCatEsp32\OpenCatEsp32.ino` in de IDE.
2. Stel in onder Tools:

   | Instelling | Waarde |
   |---|---|
   | Board | ESP32 Dev Module |
   | Upload Speed | 921600 |
   | CPU Frequency | 240 MHz (WiFi/BT) |
   | Flash Frequency | 80 MHz |
   | Flash Mode | QIO |
   | Flash Size | 4 MB (32 Mb) |
   | **Partition Scheme** | **Huge APP (3MB No OTA/1MB SPIFFS)** |
   | Core Debug Level | None |
   | PSRAM | Disabled |

   De firmware is ongeveer 1,75 MB. Met de standaardpartitie (1,2 MB) past hij niet en krijg je "Sketch too big".
3. Sluit de BiBoard met een USB-kabel aan en zet hem aan.
4. Kies de juiste poort onder Tools > Port. Dat is een poort met "(USB)" erbij, niet een Bluetooth-poort.
   Weet je niet welke? Trek de USB-kabel eruit en kijk welke poort verdwijnt.
5. Klik op Upload (pijl naar rechts). Klaar als er "Hash of data verified" en "Hard resetting via RTS pin" staat.

Faalt de upload? Zet Upload Speed op 460800 of 115200 en probeer opnieuw.

## Alternatief met arduino-cli
```powershell
arduino-cli core install esp32:esp32@2.0.17
arduino-cli lib install "WebSockets" "ArduinoJson@7.4.2"
arduino-cli compile --fqbn "esp32:esp32:esp32:UploadSpeed=921600,CPUFreq=240,FlashFreq=80,FlashMode=qio,FlashSize=4M,PartitionScheme=huge_app,DebugLevel=none,PSRAM=disabled" --output-dir out OpenCatEsp32
arduino-cli upload -p COMxx --fqbn "esp32:esp32:esp32:UploadSpeed=921600,CPUFreq=240,FlashFreq=80,FlashMode=qio,FlashSize=4M,PartitionScheme=huge_app,DebugLevel=none,PSRAM=disabled" --input-dir out OpenCatEsp32
```
Vervang `COMxx` door de USB-poort van de BiBoard.

## Let op
- `PetoiWebCodingBlocks/node_modules` hoort niet in git. Heb je die nodig, draai dan `npm install` in `PetoiWebCodingBlocks`.
- Een upload overschrijft de firmware op het apparaat dat op die poort hangt. Controleer dus de poort.
