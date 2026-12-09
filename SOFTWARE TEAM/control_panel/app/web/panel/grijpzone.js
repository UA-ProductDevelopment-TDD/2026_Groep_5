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
];
let values = {zak_voor: 0, zak_achter: 0, klauw_open: 40, klauw_dicht: 0, klauw_snelheid: 20, pauze_onder: 0.5, zak_snelheid: 0.6};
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
  try {
    values = await json('/api/grijp');
    status('Begonnen met de waarden uit parameters.py.');
  } catch (error) { status(`Grijpbeweging kon niet laden: ${error.message}`, true); }
  build();
}
