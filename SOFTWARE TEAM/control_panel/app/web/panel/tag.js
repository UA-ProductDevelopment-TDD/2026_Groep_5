// Python scripts tab, "Tag": how wide the AprilTag must be before zoeken/naar_dropzone.py stops (see tagzone.py), and how wide it is
// now. Moving the slider is handed over at once, letting go writes it into parameters.py. scripts.js shows the block for that script.
const $ = id => document.getElementById(id);
const OLD = 6;   // s without a new measurement: the script is not looking any more
let timer = null;

function status(text, error = false) {
  $('tagStatus').textContent = text;
  $('tagStatus').classList.toggle('error', error);
}

async function json(url, body) {
  const response = await fetch(url, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : undefined);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `${response.status} ${response.statusText}`);
  return data;
}

const values = () => ({stop_px: Number($('tag-stop_px').value)});
const label = () => { $('tagWaarde-stop_px').textContent = `${$('tag-stop_px').value} px`; };

function change() {
  label();
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try {
      await json('/api/tag', {values: values()});
      status('Doorgegeven: het script gebruikt dit bij het volgende beeld.');
    } catch (error) { status(`Niet doorgegeven: ${error.message}`, true); }
  }, 120);
}

async function save() {
  clearTimeout(timer);
  try {
    await json('/api/tag/opslaan', {values: values()});
    status('Bewaard in parameters.py.');
  } catch (error) { status(`Bewaren mislukt: ${error.message}`, true); }
}

async function measured() {
  if ($('tagBlok').offsetParent === null) return;   // another tab or another script
  try {
    const {doel, breedte, oud} = await json('/api/tag/meting');
    $('tagNu').textContent = oud === null || oud > OLD ? 'geen meting'
      : breedte === null ? `tag ${doel} niet in beeld` : `tag ${doel} is ${Math.round(breedte)} px`;
  } catch { $('tagNu').textContent = 'geen meting'; }
}

export async function startTag() {
  $('tag-stop_px').addEventListener('input', change);
  $('tag-stop_px').addEventListener('change', save);
  setInterval(measured, 500);
  try {
    $('tag-stop_px').value = (await json('/api/tag')).stop_px;
    status('Begonnen met de waarde uit parameters.py.');
  } catch (error) { status(`Tag kon niet laden: ${error.message}`, true); }
  label();
}
