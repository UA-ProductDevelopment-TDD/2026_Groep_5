// Python scripts tab, "Legen": the sitting, shaking and holding values of legen/legen.py (see legenzone.py). Every change is
// handed over at once; Opslaan writes them into parameters.py. scripts.js shows the block for that script.
const $ = id => document.getElementById(id);
const SLIDERS = {zit_wacht: v => `${v.toFixed(1)} s`, aantal: v => `${v}×`, hoek: v => `${v}°`,
  tempo: v => `${v.toFixed(2)} s`, houden: v => `${v.toFixed(1)} s`};
let values = {schud_manier: 'voorpoten', zit_wacht: 2, aantal: 4, hoek: 10, tempo: 0.4, houden: 2};
let timer = null;

function status(text, error = false) {
  $('legenStatus').textContent = text;
  $('legenStatus').classList.toggle('error', error);
}

async function json(url, body) {
  const response = await fetch(url, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : undefined);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `${response.status} ${response.statusText}`);
  return data;
}

function label(key) {
  $(`legenWaarde-${key}`).textContent = SLIDERS[key](values[key]);
}

function draw() {
  $('legenManier').value = values.schud_manier;
  for (const key of Object.keys(SLIDERS)) {
    $(`legen-${key}`).value = values[key];
    label(key);
  }
}

function change() {
  values = {schud_manier: $('legenManier').value};
  for (const key of Object.keys(SLIDERS)) {
    values[key] = Number($(`legen-${key}`).value);
    label(key);
  }
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try {
      await json('/api/legen', {values});
      status('Doorgegeven: het script gebruikt dit bij de volgende keer legen.');
    } catch (error) { status(`Niet doorgegeven: ${error.message}`, true); }
  }, 120);
}

async function save() {
  try {
    await json('/api/legen/opslaan', {values});
    status('Opgeslagen in parameters.py.');
  } catch (error) { status(`Opslaan mislukt: ${error.message}`, true); }
}

export async function startLegen() {
  $('legenManier').addEventListener('change', change);
  for (const key of Object.keys(SLIDERS)) $(`legen-${key}`).addEventListener('input', change);
  $('legenSave').addEventListener('click', save);
  try {
    values = await json('/api/legen');
    status('Begonnen met de waarden uit parameters.py.');
  } catch (error) { status(`Legen kon niet laden: ${error.message}`, true); }
  draw();
}
