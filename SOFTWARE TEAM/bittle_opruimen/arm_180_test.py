"""
arm_180_test.py  -  arm even naar 180 graden (naar achter) en terug
==================================================================
Open dit bestand in IDLE en druk F5. Het moet in de map bittle_opruimen staan.
Handig om te kijken of de kabel van de XIAO genoeg ruimte heeft aan het scharnier.
"""

VERBINDING_TEST = "serieel"   # "serieel" = USB-kabel of COM-poort, "ble" = Bluetooth

import time

from bittle_verbinding import Bittle
from arm import Arm

b = Bittle(VERBINDING_TEST)
a = Arm(b)
try:
    b.stuur("kup")                      # rechtstaan
    time.sleep(2)
    a.rust()
    input("Enter = arm naar 180 graden (naar achter)")
    a.beweeg({1: 180})
    input("Kijk of de kabel goed zit. Enter = arm terug")
    a.rust()
    print("Klaar.")
finally:
    b.sluit()
