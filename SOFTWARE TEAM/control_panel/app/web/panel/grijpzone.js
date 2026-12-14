// Camera tab, "Grijpbeweging": the sliders of the own grab movement (robot.grijp_beweging(), grijpen/grijp_afstellen.py):
// dip speed, extra depth at the bottom (front and back apart), claw open/closed angle and closing speed, pause at the bottom.
// Every change is handed over at once; the script uses it the next time it plays the movement. Opslaan writes the
// matching lines in parameters.py (see grijpzone.py for the names).
const $ = id => document.getElementById(id);
const SLIDERS = [
  {key: 'zak_snelheid', label: 'Zakken en opstaan: tijd tussen de frames (ms)', min: 50, max: 1000, step: 10, scale: 1000, show: v => `${v}`},
  {key: 'zak_voor', label: 'Extra diepte voor: schouders en knieën (°)', min: -20, max: 40, show: v => `${v}`},
  {key: 'zak_achter', label: 'Extra diepte achter: schouders en knieën (°)', min: -20, max: 40, show: v => `${v}`},
  {key: 'klauw_open', label: 'Klauw open op (°)', min: 0, max: 90, show: v => `${v}`},
  {key: 'klauw_dicht', label: 'Klauw dicht op (°)', min: -10, max: 30, show: v => `${v}`},
  {key: 'klauw_snelheid', label: 'Klauw dicht: snelheid (°/s, laag = traag)', min: 5, max: 200, show: v => `${v}`},
  {key: 'pauze_onder', label: 'Pauze onderaan voor de klauw dichtgaat (s)', min: 0, max: 30, scale: 10, show: v => (v / 10).toFixed(1)},
  {key: 'klauw_vast_marge', label: 'Blokje vast als de klauw meer dan dit open blijft (°)', min: 1, max: 30, show: v => `${v}`},
  {key: 'grijp_pogingen', label: 'Grijppogingen in totaal (grijpen.py)', min: 1, max: 5, show: v => `${v}`},
  {key: 'klauwzone_links', label: 'Klauwzone links (% van het beeld)', min: 0, max: 99, scale: 100, show: v => `${v}%`},
  {key: 'klauwzone_boven', label: 'Klauwzone boven (% van het beeld)', min: 0, max: 99, scale: 100, show: v => `${v}%`},
  {key: 'klauwzone_rechts', label: 'Klauwzone rechts (% van het beeld)', min: 1, max: 100, scale: 100, show: v => `${v}%`},
  {key: 'klauwzone_onder', label: 'Klauwzone onder (% van het beeld)', min: 1, max: 100, scale: 100, show: v => `${v}%`},
  {key: 'klauw_min_oppervlak', label: 'Blokje vast: minstens zoveel pixels van de kleur in de klauwzone', min: 10, max: 5000, step: 10, show: v => `${v}`},
  {key: 'arm_achter', label: 'Naar bakje: armhoek boven het bakje (°)', min: 90, max: 180, show: v => `${v}`},
  {key: 'zwaai_duur', label: 'Naar bakje: duur van een zwaai (s)', min: 5, max: 50, scale: 10, show: v => (v / 10).toFixed(1)},
  {key: 'klauw_los', label: 'Naar bakje: klauw open op (°)', min: 0, max: 90, show: v => `${v}`},
  {key: 'pauze_boven_bakje', label: 'Naar bakje: pauze boven het bakje met open klauw (s)', min: 0, max: 30, scale: 10, show: v => (v / 10).toFixed(1)},
  {key: 'naar_voor', label: 'Grijpen: naar voren schuiven (° op de schouders, 0 = uit, negatief = andere kant)', min: -20, max: 20, show: v => `${v}`},
  {key: 'naar_voor_duur', label: 'Grijpen: duur van het naar voren schuiven (s)', min: 1, max: 30, scale: 10, show: v => (v / 10).toFixed(1)},
];
let values = {zak_voor: 0, zak_achter: 0, klauw_open: 40, klauw_dicht: 0, klauw_snelheid: 20, pauze_onder: 0.5, zak_snelheid: 0.6,
  klauw_vast_marge: 8, grijp_pogingen: 2, klauwzone_links: 0.3, klauwzone_boven: 0.5, klauwzone_rechts: 0.7, klauwzone_onder: 0.95,
  klauw_min_oppervlak: 300, arm_achter: 180, zwaai_duur: 2.0, klauw_los: 40, pauze_boven_bakje: 0.6, naar_voor: 5, naar_voor_duur: 0.5};
let timer = null;

function status(text, error = false) {
  $('grijpStatus').textContent = text;
  $('grijpStatus').classList.toggle('error', error);
}

async function json(url, body) {
  const response = await fetch(url, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : undefined);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `${response.status} ${response.statusText}`);
  return data;
}

// The green rectangle of the claw zone on the live picture (the same fractions the script uses).
function drawZone() {
  const image = $('cameraImage'), box = $('klauwZone');
  box.hidden = image.hidden || !image.offsetWidth;
  if (box.hidden) return;
  const {klauwzone_links: l, klauwzone_boven: t, klauwzone_rechts: r, klauwzone_onder: b} = values;
  Object.assign(box.style, {left: `${image.offsetLeft + image.offsetWidth * l}px`, top: `${image.offsetTop + image.offsetHeight * t}px`,
    width: `${image.offsetWidth * (r - l)}px`, height: `${image.offsetHeight * (b - t)}px`});
}

function push() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try {
      await json('/api/grijp', {values});
      status('Doorgegeven: het script gebruikt dit bij de volgende poging.');
    } catch (error) { status(`Niet doorgegeven: ${error.message}`, true); }
  }, 120);
}

function build() {
  $('grijpSliders').replaceChildren(...SLIDERS.map(item => {
    const label = document.createElement('label');
    label.className = 'setting range';
    const input = Object.assign(document.createElement('input'),
      {type: 'range', min: item.min, max: item.max, step: item.step || 1, value: Math.round(values[item.key] * (item.scale || 1))});
    const output = document.createElement('output');
    output.textContent = item.show(input.value);
    input.addEventListener('input', () => {
      values[item.key] = Number(input.value) / (item.scale || 1);
      output.textContent = item.show(input.value);
      drawZone();
      push();
    });
    label.append(Object.assign(document.createElement('span'), {textContent: item.label}), input, output);
    return label;
  }));
}

async function save() {
  try {
    await json('/api/grijp/opslaan', {values});
    status('Opgeslagen in parameters.py.');
  } catch (error) { status(`Opslaan mislukt: ${error.message}`, true); }
}

export async function startGrijpzone() {
  $('grijpSave').addEventListener('click', save);
  const image = $('cameraImage');
  image.addEventListener('load', drawZone);
  addEventListener('resize', drawZone);
  new MutationObserver(drawZone).observe(image, {attributes: true, attributeFilter: ['hidden', 'src']});
  new ResizeObserver(drawZone).observe(image);
  $('tab-camera').addEventListener('click', () => requestAnimationFrame(drawZone));
  addEventListener('hashchange', () => requestAnimationFrame(drawZone));
  try {
    values = await json('/api/grijp');
    status('Begonnen met de waarden uit parameters.py.');
  } catch (error) { status(`Grijpbeweging kon niet laden: ${error.message}`, true); }
  build();
  drawZone();
}
