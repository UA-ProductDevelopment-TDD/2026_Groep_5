// Camera tab, "Kleurgrenzen": HSV sliders per colour. Every change goes to the server at once, where
// kleur_afstellen.py picks it up for its next photo; Opslaan writes KLEURGRENZEN in parameters.py.
const $ = id => document.getElementById(id);
const AXES = [['h', 'Tint (h)', 179], ['s', 'Verzadiging (s)', 255], ['v', 'Helderheid (v)', 255]];
let limits = {};         // {colour: [[[h,s,v min],[h,s,v max]], ...]}
let timer = null;

function status(text, error = false) {
  $('kleurStatus').textContent = text;
  $('kleurStatus').classList.toggle('error', error);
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
    try { await json('/api/kleur/grenzen', {limits}); status('Doorgegeven: het script gebruikt dit bij de volgende foto.'); }
    catch (error) { status(`Niet doorgegeven: ${error.message}`, true); }
  }, 80);
}

function slider(colour, piece, bound, axis, label, top) {
  const index = AXES.findIndex(a => a[0] === axis);
  const row = document.createElement('div');
  row.className = 'kleur-rij';
  const name = document.createElement('span');
  name.textContent = label;
  row.append(name);
  for (const [side, text] of [[0, 'min'], [1, 'max']]) {
    const input = Object.assign(document.createElement('input'), {type: 'range', min: 0, max: top, step: 1, title: `${label} ${text}`});
    const value = document.createElement('output');
    const set = () => { input.value = limits[colour][piece][side][index]; value.textContent = input.value; };
    set();
    input.addEventListener('input', () => {
      limits[colour][piece][side][index] = Number(input.value);
      // Keep min <= max by pushing the other slider along.
      const other = 1 - side;
      const [low, high] = [limits[colour][piece][0][index], limits[colour][piece][1][index]];
      if (low > high) limits[colour][piece][other][index] = limits[colour][piece][side][index];
      draw();
      push();
    });
    row.append(input, value);
  }
  return row;
}

function draw() {
  const colour = $('kleurKies').value;
  const box = $('kleurSliders');
  const open = document.activeElement && box.contains(document.activeElement) ? document.activeElement : null;
  if (open) return refresh(box, colour);   // do not rebuild under the user's finger: update values in place
  box.replaceChildren();
  (limits[colour] || []).forEach((_, piece) => {
    if (limits[colour].length > 1) box.append(Object.assign(document.createElement('h3'), {textContent: `${colour}: stuk ${piece + 1}`}));
    for (const [axis, label, top] of AXES) box.append(slider(colour, piece, null, axis, label, top));
  });
}

function refresh(box, colour) {
  const rows = [...box.querySelectorAll('.kleur-rij')];
  (limits[colour] || []).forEach((pair, piece) => AXES.forEach(([axis], a) => {
    const inputs = rows[piece * AXES.length + a]?.querySelectorAll('input');
    pair.forEach((triplet, side) => {
      if (!inputs) return;
      inputs[side].value = triplet[a];
      inputs[side].nextElementSibling.textContent = triplet[a];
    });
  }));
}

async function save() {
  try {
    await json('/api/kleur/opslaan', {limits});
    status('Opgeslagen als KLEURGRENZEN in parameters.py.');
  } catch (error) { status(`Opslaan mislukt: ${error.message}`, true); }
}

export async function startKleurgrenzen() {
  $('kleurSave').addEventListener('click', save);
  $('kleurKies').addEventListener('change', draw);
  try {
    limits = (await json('/api/kleur/grenzen')).limits;
    const keep = $('kleurKies').value;
    $('kleurKies').replaceChildren(...Object.keys(limits).map(name => new Option(name, name)));
    if (keep in limits) $('kleurKies').value = keep;
    draw();
    status(Object.keys(limits).length ? 'Begonnen met de waarden uit parameters.py.' : 'KLEURGRENZEN niet gevonden in parameters.py.', !Object.keys(limits).length);
  } catch (error) { status(`Kleurgrenzen konden niet laden: ${error.message}`, true); }
}
