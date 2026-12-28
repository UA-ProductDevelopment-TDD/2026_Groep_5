"""
tags_printen.py  -  een PDF met de AprilTags op ware grootte
============================================================
Wat het doet: maakt robot_scripts/tags/apriltags.pdf, met 1 tag per A4-blad (familie 36h11) voor elk nummer uit TAG_VOLGORDE:
het zwarte vierkant is TAG_GROOTTE_CM, met een witte rand van TAG_RAND_CM, het nummer en de kleur eronder, en een controlelijn van 10 cm.
Print op 100% ("werkelijke grootte"), niet op "aanpassen aan pagina". Knip op de stippellijn: de witte rand moet blijven.

Hoe testen: ▶ Run, print 1 blad en meet de controlelijn met een lat.

Klaar als: de controlelijn is 10,0 cm en het zwarte vierkant is TAG_GROOTTE_CM.
"""

NODIG = []

import os

import cv2

import parameters as P

PUNT = 72 / 2.54             # PDF-punten per cm
A4_B, A4_H = 21.0, 29.7      # cm
LABEL_CM = 2.5               # strook onder de tag met het nummer


def _cm(*waarden):
    return " ".join(f"{waarde * PUNT:.3f}" for waarde in waarden)


def _tekst(x, y, grootte, tekst):
    veilig = tekst.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    return f"BT /F1 {grootte} Tf {_cm(x, y)} Td ({veilig}) Tj ET\n"


def _pagina(nummer, kleur):
    """De tekenopdrachten van 1 blad. De tag is een plaatje van 8 x 8 vakjes, uitgerekt tot TAG_GROOTTE_CM: scherp op elke printer."""
    maat, rand = P.TAG_GROOTTE_CM, P.TAG_RAND_CM
    x, y = (A4_B - maat) / 2, A4_H - 3.0 - rand - maat
    uit = f"q {_cm(maat)} 0 0 {_cm(maat)} {_cm(x, y)} cm /T{nummer} Do Q\n"
    uit += f"0.5 w 0.6 G [4 4] 0 d {_cm(x - rand, y - rand - LABEL_CM, maat + 2 * rand, maat + 2 * rand + LABEL_CM)} re S [] 0 d 0 G\n"
    uit += _tekst(x, y - rand - 1.4, 30, f"{nummer}  {kleur or 'rand'}")
    lijn_x, lijn_y = (A4_B - 10) / 2, 4.0
    uit += f"1 w {_cm(lijn_x, lijn_y)} m {_cm(lijn_x + 10, lijn_y)} l S\n"
    for eind in (lijn_x, lijn_x + 10):
        uit += f"{_cm(eind, lijn_y - 0.3)} m {_cm(eind, lijn_y + 0.3)} l S\n"
    uit += _tekst(lijn_x, lijn_y - 0.9, 11, "Controlelijn: precies 10 cm. Print op 100% (werkelijke grootte).")
    return uit


def maak_pdf(pad):
    """Schrijf de PDF en geef het pad terug."""
    lijst = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
    kleuren = {nummer: kleur for kleur, nummer in P.DROPZONE_TAG.items()}
    delen = [None, None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]   # 1 catalogus, 2 bladen, 3 lettertype
    bladen = []
    for nummer in P.TAG_VOLGORDE:
        pixels = cv2.aruco.generateImageMarker(lijst, nummer, 8).tobytes().hex() + ">"   # 8 pixels breed: 1 pixel per vakje
        delen.append(f"<< /Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceGray /BitsPerComponent 8 "
                     f"/Interpolate false /Filter /ASCIIHexDecode /Length {len(pixels)} >>\nstream\n{pixels}\nendstream")
        inhoud = _pagina(nummer, kleuren.get(nummer))
        delen.append(f"<< /Length {len(inhoud)} >>\nstream\n{inhoud}endstream")
        delen.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_cm(A4_B, A4_H)}] /Contents {len(delen)} 0 R "
                     f"/Resources << /Font << /F1 3 0 R >> /XObject << /T{nummer} {len(delen) - 1} 0 R >> >> >>")
        bladen.append(len(delen))
    delen[0] = "<< /Type /Catalog /Pages 2 0 R /ViewerPreferences << /PrintScaling /None >> >>"
    delen[1] = f"<< /Type /Pages /Kids [{' '.join(f'{b} 0 R' for b in bladen)}] /Count {len(bladen)} >>"
    uit, plekken = b"%PDF-1.4\n", []
    for nummer, deel in enumerate(delen, 1):
        plekken.append(len(uit))
        uit += f"{nummer} 0 obj\n{deel}\nendobj\n".encode("latin-1")
    begin = len(uit)
    uit += f"xref\n0 {len(delen) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{plek:010d} 00000 n \n".encode() for plek in plekken)
    uit += f"trailer\n<< /Size {len(delen) + 1} /Root 1 0 R >>\nstartxref\n{begin}\n%%EOF\n".encode()
    os.makedirs(os.path.dirname(pad), exist_ok=True)
    with open(pad, "wb") as bestand:
        bestand.write(uit)
    return pad


if __name__ == "__main__":
    print(f"Klaar: {maak_pdf(P.TAG_PDF)}")
    print("Print op 100% (werkelijke grootte) en meet de controlelijn: die moet 10 cm zijn.")
