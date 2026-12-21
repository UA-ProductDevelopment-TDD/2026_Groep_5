# Dropzones: 1 per kleur, in de 4 hoeken van de mat

## De opdracht
Mat 1,00 m (x) × 1,50 m (y), binnenkant zwarte tape. De oorsprong is linksonder en de bovenrand is een dubbele lijn.
We definiëren 4 dropzones, één per kleur (blauw, rood, groen, geel), als rechthoek (midden + maat) in `parameters.py`.

Eisen:
- (a) de zones overlappen niet en laten genoeg ruimte voor een Bittle van ±20×13 cm (draaistraal ±12–15 cm met de arm);
- (b) start en zoekveld liggen buiten alle zones;
- (c) blokjes in een zone (en net erbuiten) worden nooit opnieuw opgeraapt;
- (d) `naar_dropzone(kleur)` brengt de Bittle tot op ±5 cm van de legplek, met de rug naar de rand;
- (e) `legen()` legt het bakje leeg en daarna wandelt hij weg zonder een stapel te raken, ook bij een tweede bezoek;
- (f) de markering van de zones wordt niet als rand of als blokje herkend;
- (g) de simulatie (`VERBINDING="sim"`) controleert per kleur of alles in de juiste zone ligt, en of er stapels geraakt of opnieuw opgeraapt zijn.

## Waarom niet meer 4 plekken naast elkaar langs de bovenrand?
- **Te krap.** De plekken liggen maar 20 cm uit elkaar en de Bittle is 13 cm breed: er blijft 3,5 cm per kant over. Bij de draai van 180° zwaait hij ±12–15 cm uit, meer dan de halve plekbreedte. Een stapel ernaast wordt dan geraakt.
- **Tweede bezoek botst.** Hij rijdt recht naar boven, precies op de stapel van vorige keer, en duwt die weg zodra er meer blokjes van één kleur zijn dan `BAKJE_MAX`.
- **Plek 4 is onnauwkeurig.** In x rijdt hij 0,62 m blind.
- **Fout in de code.** `zoek_blokje` kiest eerst de grootste vlek, en pas daarna gooit `in_stapelstrook` die weg. Een stapel (grote vlek) verbergt zo een echt blokje in hetzelfde beeld.

## Waarom de 4 hoeken?
- **Meer ruimte:** 40 cm tussen de zones in x en 1,10 m in y.
- **Betere positie:** in een hoek liggen 2 randen, dus x én y worden op de tape juistgezet.

| Kleur | Hoek | Zone x | Zone y | Legplek (midden Bittle) | Kop |
|---|---|---|---|---|---|
| blauw | linksboven | 0,00–0,30 | 1,30–1,50 | (0,18; 1,32) | −90° (rug naar boven) |
| rood | rechtsboven | 0,70–1,00 | 1,30–1,50 | (0,82; 1,32) | −90° |
| groen | linksonder | 0,00–0,30 | 0,00–0,20 | (0,18; 0,18) | +90° (rug naar onder) |
| geel | rechtsonder | 0,70–1,00 | 0,00–0,20 | (0,82; 0,18) | +90° |

- **Zoekveld:** x 0,20–0,80, y 0,30–1,20.
- **Start:** (0,50; 0,20), kop +90°. Dat ligt buiten alle zones.

## Hoe hij naar een zone gaat (`navigatie.naar_dropzone(kleur)`)
1. Hij gaat naar de middenkolom x = 0,50, bovenaan of onderaan het zoekveld. Daar ligt nooit een stapel.
2. Hij draait naar de boven- of onderrand en wandelt tot hij de tape ziet, dus y is juist. Boven moet hij een dubbele lijn zien, onder een enkele.
3. Hij draait naar de zijrand (links of rechts) en wandelt tot de tape, dus x is juist. Hij gaat evenwijdig met de rand; de stapel ligt achter zijn lijn.
4. Stopt hij te vroeg (bv. bij de vlag "hoek"), dan schuift hij bij tot `DROP_ZIJ_AFSTAND` van de zijrand. Het vangnet blijft aan.
5. Hij draait met zijn rug naar de rand, stelt bij op `LEGEN_AFSTAND`, en `legen()` legt het bakje leeg.
   Tweede bezoek aan dezelfde zone: de legplek ligt dan `DROP_VOLGENDE` (5 cm) verder van de rand, max `DROP_MAX_VERSCHUIF` (10 cm). Zo draait hij niet in de stapel van vorige keer. Die afstand zet hij al juist in de middenkolom (stap 2b in de code).
6. `weg_van_dropzone()`: hij wandelt `DROP_WEG` rechtdoor weg. Zijn kop wijst dan van de stapel weg.

## Markeren op de mat
- **Omtrek** in **wit of lichtgrijs** schilderstape, of potlood.
- **Niet zwart**: dat ziet hij als rand.
- **Geen gekleurd papier** in of naast de zone: dat ziet hij als blokje.
- **De kleur van de zone aanduiden:** een kaartje minstens 10 cm buiten de zwarte tape, of een kleine letter (B/R/G/Y) in dunne stift.
- **Controleren:** draai `kleur_blokjes.py` en `rand_herkennen.py` live op een lege zone. Hij mag niets zien.

## Wat het team moet meten (M)
1. **Afmetingen en draaistraal** van de Bittle met de arm in ruststand.
2. **Waar en hoe breed de blokjes landen** bij het legen (10×). Is 30×20 cm genoeg?
3. **Echte stopafstand aan de randen:** boven (dubbele lijn), onder, en zijrand in een hoek. Daaruit volgen `DROP_ZIJ_AFSTAND` en `LEGEN_AFSTAND`.
4. **Fout in x** bij aankomst in de middenkolom na een lange zoekronde. Tot 9 cm is veilig.
5. **Nauwkeurigheid van `blok_op_mat`** vergeleken met `ZONE_BUFFER`.
6. **Kalibratie opnieuw** op de echte mat.
7. **UI-kleuren:** `UI TEAM/index_3.html` gebruikt rood/wit/groen/blauw, de code blauw/rood/groen/geel. Afspreken.
