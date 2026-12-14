// Python scripts tab, "Draaien": the step, middle zone and tries of zoeken/draai_naar_blokje.py (see draaizone.py). Every
// change is handed over at once; Opslaan writes them into parameters.py. scripts.js shows the block for that script.
const $ = id => document.getElementById(id);
const SLIDERS = {stap: v => `${v.toFixed(2)} s`, marge: v => `± ${v.toFixed(2)}`, pogingen: v => `${v}×`};
let values = {stap: 0.4, marge: 0.15, pogingen: 12};
let timer = null;

function status(text, error = false) {
  $('draaiStatus').textContent = text;
  $('draaiStatus').classList.toggle('error', error);
}

async function json(url, body) {
  const response = await fetch(url, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : undefined);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `${response.status} ${response.statusText}`);
  return data;
}

function label(key) {
  $(`draaiWaarde-${key}`).textContent = SLIDERS[key](values[key]);
}

function draw() {
  for (const key of Object.keys(SLIDERS)) {
    $(`draai-${key}`).value = values[key];
    label(key);
  }
}

function change() {
  values = {};
  for (const key of Object.keys(SLIDERS)) {
    values[key] = Number($(`draai-${key}`).value);
    label(key);
  }
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try {
      await json('/api/draai', {values});
      status('Doorgegeven: het script gebruikt dit bij het volgende beeld.');
    } catch (error) { status(`Niet doorgegeven: ${error.message}`, true); }
  }, 120);
}

async function save() {
  try {
    await json('/api/draai/opslaan', {values});
    status('Opgeslagen in parameters.py.');
  } catch (error) { status(`Opslaan mislukt: ${error.message}`, true); }
}

export async function startDraai() {
  for (const key of Object.keys(SLIDERS)) $(`draai-${key}`).addEventListener('input', change);
  $('draaiSave').addEventListener('click', save);
  try {
    values = await json('/api/draai');
    status('Begonnen met de waarden uit parameters.py.');
  } catch (error) { status(`Draaien kon niet laden: ${error.message}`, true); }
  draw();
}
