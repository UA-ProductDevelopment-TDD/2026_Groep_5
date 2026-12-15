// Python scripts tab, "Naderen": the steps, the wait after a movement and the time limit of zoeken/naderen.py (see naderzone.py). Every
// change is handed over at once; Opslaan writes them into parameters.py. scripts.js shows the block for that script.
const $ = id => document.getElementById(id);
const SLIDERS = {stap: v => `${v.toFixed(2)} s`, klein: v => `${v.toFixed(2)} s`, max: v => `${v} s`,
  wacht: v => `${v.toFixed(2)} s`, stap_min: v => `${v.toFixed(2)} s`, draai_min: v => `${v.toFixed(2)} s`,
  stop_lijn: v => v.toFixed(2), vooruitkijk: v => `${v} beelden`, achteruit: v => `${v.toFixed(2)} s`, pogingen: v => `${v} keer`,
  arm_gpp: v => `${v.toFixed(2)} °/px`, arm_max: v => `±${v}°`, fijn_zone: v => v.toFixed(2), fijn_gpp: v => `${v.toFixed(2)} °/px`,
  fijn_max: v => `±${v}°`, tol_x: v => `±${v} px`, tol_y: v => `±${v} px`};
// arm_richting and fijn_richting (ARM_DRAAI_RICHTING, FIJN_RICHTING) have no control: the script learns them and saves them; the page never sends them, so it cannot overwrite them.
let values = {stap: 0.5, klein: 0.2, max: 150, wacht: 0.15, stap_min: 0.05, draai_min: 0.1, manier: 'doorlopend', stop_lijn: 0.45, vooruitkijk: 2, achteruit: 0.2, pogingen: 2,
  arm_gpp: 0.4, arm_max: 20, fijn_zone: 0.25, fijn_gpp: 0.1, fijn_max: 10, tol_x: 10, tol_y: 10};
let timer = null;

function status(text, error = false) {
  $('naderStatus').textContent = text;
  $('naderStatus').classList.toggle('error', error);
}

async function json(url, body) {
  const response = await fetch(url, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : undefined);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `${response.status} ${response.statusText}`);
  return data;
}

function label(key) {
  $(`naderWaarde-${key}`).textContent = SLIDERS[key](values[key]);
}

function draw() {
  $('nader-manier').value = values.manier;
  for (const key of Object.keys(SLIDERS)) {
    $(`nader-${key}`).value = values[key];
    label(key);
  }
}

function change() {
  values = {manier: $('nader-manier').value};
  for (const key of Object.keys(SLIDERS)) {
    values[key] = Number($(`nader-${key}`).value);
    label(key);
  }
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try {
      await json('/api/nader', {values});
      status('Doorgegeven: het script gebruikt dit bij de volgende stap.');
    } catch (error) { status(`Niet doorgegeven: ${error.message}`, true); }
  }, 120);
}

async function save() {
  try {
    await json('/api/nader/opslaan', {values});
    status('Opgeslagen in parameters.py.');
  } catch (error) { status(`Opslaan mislukt: ${error.message}`, true); }
}

export async function startNader() {
  for (const key of Object.keys(SLIDERS)) $(`nader-${key}`).addEventListener('input', change);
  $('nader-manier').addEventListener('change', change);
  $('naderSave').addEventListener('click', save);
  try {
    values = await json('/api/nader');
    status('Begonnen met de waarden uit parameters.py.');
  } catch (error) { status(`Naderen kon niet laden: ${error.message}`, true); }
  draw();
}
