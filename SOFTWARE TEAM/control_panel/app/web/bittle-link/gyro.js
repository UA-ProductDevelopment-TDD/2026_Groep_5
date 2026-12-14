// Robot tab: "Gyro: aan/uit" of the robot now, and (inside the control panel only) the list "Gyro per handeling": a tick per action
// (tick = gyro on). Every tick is handed to the panel at once, scripts use it at their next action (robot.gyro_voor); Opslaan writes
// GYRO_PER_ACTIE in parameters.py (see gyro_acties.py).
const $ = id => document.getElementById(id);
const LABELS = {wandelen: 'Wandelen', draaien: 'Draaien', grijpen: 'Zakken en grijpen', stilstaan: 'Stilstaan', rondkijken: 'Rondkijken (zoekhouding)',
  naar_bakje: 'Zwaai naar het bakje', legen: 'Zitten en legen'};

async function json(url, body) {
  const response = await fetch(url, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : undefined);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `${response.status} ${response.statusText}`);
  return data;
}

// The robot's gyro now: !developerMode (gb = off, gB = on), whoever sent the command (this page, a button or a script).
export function initGyroStatus(link) {
  const show = () => {
    const status = link.status();
    $('gyroStatus').textContent = !status.connected ? 'Gyro: onbekend (niet verbonden)' : status.developerMode ? 'Gyro: uit' : 'Gyro: aan';
    $('gyroStatus').classList.toggle('active', status.connected && !status.developerMode);
  };
  link.addEventListener('state', show);
  show();
}

export async function initGyroLijst() {
  const melding = text => { $('gyroMelding').textContent = text; };
  let values;
  try { values = await json('/api/gyro'); } catch (error) { return; }
  $('gyroActies').hidden = false;
  let timer = null;
  $('gyroLijst').replaceChildren(...Object.keys(values).map(action => {
    const label = document.createElement('label');
    label.className = 'check';
    const box = Object.assign(document.createElement('input'), {type: 'checkbox', checked: values[action]});
    box.addEventListener('change', () => {
      values[action] = box.checked;
      clearTimeout(timer);
      timer = setTimeout(() => json('/api/gyro', {values}).then(() => melding('Doorgegeven: scripts gebruiken dit bij hun volgende handeling.'))
        .catch(error => melding(`Niet doorgegeven: ${error.message}`)), 120);
    });
    label.append(box, ` ${LABELS[action] || action}`);
    return label;
  }));
  $('gyroOpslaan').addEventListener('click', () => json('/api/gyro/opslaan', {values}).then(() => melding('Opgeslagen in parameters.py.'))
    .catch(error => melding(`Opslaan mislukt: ${error.message}`)));
}
