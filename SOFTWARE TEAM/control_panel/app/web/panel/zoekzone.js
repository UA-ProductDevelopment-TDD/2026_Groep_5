// Camera tab, "Zoekhouding en zones": the arm angle (the arm follows at once), the viewing zone (part of the picture,
// from the bottom up, that is searched), the line between VER (top) and DICHT (bottom) inside it, the smallest blob
// per zone, how much the colour limits are loosened in VER and the noise filter. Both lines are drawn on the live
// picture. Opslaan writes the matching lines in parameters.py (see zoekzone.py for the names).
const $ = id => document.getElementById(id);
const percent = v => `${v}%`;
// scale: the slider shows value * scale. Areas are parts of the whole picture, shown in hundredths of a percent.
const SLIDERS = [
  {key: 'arm', label: 'Armhoek (°)', min: -90, max: 90, show: v => `${v}`},
  {key: 'nader_arm', label: 'Nader-armhoek (°, naderhouding: lager dan armhoek)', min: -90, max: 90, show: v => `${v}`},
  {key: 'zone', label: 'Kijkzone (% van onder)', min: 10, max: 100, scale: 100, show: percent},
  {key: 'scheiding', label: 'Scheiding ver/dicht (% van de zone, van boven)', min: 5, max: 95, scale: 100, show: percent},
  {key: 'soepeler', label: 'Ver: S en V min zoveel lager', min: 0, max: 100, show: v => `${v}`},
  {key: 'min_ver', label: 'Ver: kleinste vlek (% van het beeld)', min: 1, max: 100, scale: 10000, show: v => `${(v / 100).toFixed(2)}`},
  {key: 'min_dicht', label: 'Dicht: kleinste vlek (% van het beeld)', min: 1, max: 100, scale: 10000, show: v => `${(v / 100).toFixed(2)}`},
  {key: 'erode', label: 'Dicht: ruisfilter erosie', min: 0, max: 5, show: v => `${v}`},
  {key: 'dilateer', label: 'Dicht: ruisfilter dilatatie', min: 0, max: 5, show: v => `${v}`},
  {key: 'ver_erode', label: 'Ver: ruisfilter (0 = uit)', min: 0, max: 5, show: v => `${v}`},
  {key: 'masker', label: 'Maskers tonen in het script', check: true},
  {key: 'doelvak_x', label: 'Doelvak: midden (% van links)', min: 0, max: 100, scale: 100, show: percent},
  {key: 'doelvak_y', label: 'Doelvak: midden (% van boven)', min: 0, max: 100, scale: 100, show: percent},
  {key: 'doelvak_b', label: 'Doelvak: breedte (% van het beeld)', min: 2, max: 100, scale: 100, show: percent},
  {key: 'doelvak_h', label: 'Doelvak: hoogte (% van het beeld)', min: 2, max: 100, scale: 100, show: percent},
  {key: 'doellijn', label: 'Doellijn (OUD, wordt niet meer gebruikt)', min: 5, max: 99, scale: 100, show: percent},
  {key: 'doellijn_marge', label: 'Doellijn: marge (OUD, wordt niet meer gebruikt)', min: 0, max: 20, scale: 100, show: percent},
];
let values = {arm: -25, nader_arm: -20, zone: 0.6, scheiding: 0.5, soepeler: 20, min_ver: 0.0004, min_dicht: 0.002,
              erode: 1, dilateer: 1, ver_erode: 0, masker: true,
              doellijn: 0.8, doellijn_marge: 0.03,
              doelvak_x: 0.5, doelvak_y: 0.66, doelvak_b: 0.3, doelvak_h: 0.12};
let timer = null;
let busy = false;       // a slider is being dragged or a change is not handed over yet: do not overwrite the values
let moveNext = false;   // false, or the name of the slider whose angle the arm goes to ('arm' or 'nader_arm')
const MOVES = ['arm', 'nader_arm'];

function status(text, error = false) {
  $('zoekStatus').textContent = text;
  $('zoekStatus').classList.toggle('error', error);
}

async function json(url, body) {
  const response = await fetch(url, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : undefined);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `${response.status} ${response.statusText}`);
  return data;
}

// Zone 0.6 = the lowest 60% is searched, so the yellow line is 40% from the top. The purple line divides that zone.
function drawLines() {
  const image = $('cameraImage');
  for (const id of ['zoekLijn', 'zoekScheiding']) {
    $(id).hidden = image.hidden;
    if (image.hidden) continue;
    $(id).style.left = `${image.offsetLeft}px`;
    $(id).style.width = `${image.offsetWidth}px`;
  }
  const top = image.offsetTop + image.offsetHeight * (1 - values.zone);
  $('zoekLijn').style.top = `${top}px`;
  $('zoekScheiding').style.top = `${top + image.offsetHeight * values.zone * values.scheiding}px`;
  $('doelLijn').hidden = true;   // the old blue line is replaced by the DOELVAK
  // The DOELVAK: the centre of the block must lie inside this rectangle (the same fractions the scripts use).
  const box = $('doelVak');
  box.hidden = image.hidden || !image.offsetWidth;
  if (box.hidden) return;
  const w = image.offsetWidth, h = image.offsetHeight;
  Object.assign(box.style, {left: `${image.offsetLeft + w * (values.doelvak_x - values.doelvak_b / 2)}px`,
                            top: `${image.offsetTop + h * (values.doelvak_y - values.doelvak_h / 2)}px`,
                            width: `${w * values.doelvak_b}px`, height: `${h * values.doelvak_h}px`});
}

// A script (blokje_volgen.py) can set values: fetch them every 2 s, unless a slider is being used.
async function refresh() {
  if (busy || document.hidden) return;
  try {
    const now = await json('/api/zoek');
    if (busy || JSON.stringify(now) === JSON.stringify(values)) return;
    values = now;
    build();
    drawLines();
    status('Bijgewerkt door een script. Klik op Opslaan om ze in parameters.py te zetten.');
  } catch (error) { /* the next round tries again */ }
}

function push(move) {
  busy = true;
  moveNext = move || moveNext;
  clearTimeout(timer);
  timer = setTimeout(async () => {
    timer = null;
    const body = {values, move: moveNext};
    moveNext = false;
    try {
      const answer = await json('/api/zoek', body);
      status(body.move ? (answer.moved ? 'Doorgegeven; de arm beweegt.' : 'Doorgegeven (de Bittle is niet verbonden: de arm beweegt niet).') : 'Doorgegeven: het script gebruikt dit bij de volgende foto.');
    } catch (error) { status(`Niet doorgegeven: ${error.message}`, true); }
    busy = false;
  }, 120);   // not faster than this: every arm move is a Bluetooth command
}

function build() {
  $('zoekSliders').replaceChildren(...SLIDERS.map(item => {
    const label = document.createElement('label');
    label.className = 'setting range';
    const input = Object.assign(document.createElement('input'), item.check
      ? {type: 'checkbox', checked: values[item.key]}
      : {type: 'range', min: item.min, max: item.max, step: 1, value: Math.round(values[item.key] * (item.scale || 1))});
    const output = document.createElement('output');
    if (!item.check) output.textContent = item.show(input.value);
    input.addEventListener('pointerdown', () => { busy = true; });
    input.addEventListener('pointerup', () => { if (!timer) busy = false; });
    input.addEventListener('input', () => {
      values[item.key] = item.check ? input.checked : Number(input.value) / (item.scale || 1);
      if (!item.check) output.textContent = item.show(input.value);
      drawLines();
      push(MOVES.includes(item.key) ? item.key : false);
    });
    label.append(Object.assign(document.createElement('span'), {textContent: item.label}), input, output);
    return label;
  }));
}

async function save() {
  try {
    await json('/api/zoek/opslaan', {values});
    status('Opgeslagen in parameters.py.');
  } catch (error) { status(`Opslaan mislukt: ${error.message}`, true); }
}

export async function startZoekzone() {
  $('zoekSave').addEventListener('click', save);
  const image = $('cameraImage');
  image.addEventListener('load', drawLines);
  addEventListener('resize', drawLines);
  new MutationObserver(drawLines).observe(image, {attributes: true, attributeFilter: ['hidden', 'src']});
  // The picture has no size while the Camera tab is closed: draw again as soon as it gets one (tab opened, stream size changed).
  new ResizeObserver(drawLines).observe(image);
  document.getElementById('tab-camera').addEventListener('click', () => requestAnimationFrame(drawLines));
  addEventListener('hashchange', () => requestAnimationFrame(drawLines));
  try {
    values = await json('/api/zoek');
    status('Begonnen met de waarden uit parameters.py.');
  } catch (error) { status(`Zoekhouding kon niet laden: ${error.message}`, true); }
  build();
  drawLines();
  setInterval(refresh, 2000);
}
