// Python scripts tab: pick a script from robot_scripts (per folder), read its docstring, run it with ▶.
// ▶ stays grey until what the script needs (NODIG: robot and/or camera) is connected; the server streams the output
// and stops the script (and sends kbalance) when a connection it needs drops.
const $ = id => document.getElementById(id);
let after = 0, running = false, asking = false, scripts = new Map(), blocked = '', problem = '';

function status(text, error = false) {
  $('scriptStatus').textContent = text;
  $('scriptStatus').classList.toggle('error', error);
}

async function call(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `The control panel answered ${response.status}.`);
  return data;
}

const chosen = () => scripts.get($('scriptSelect').value);

function refreshButtons() {
  $('scriptRun').disabled = running || !chosen() || Boolean(blocked);
  $('scriptStop').disabled = !running;
  $('scriptSelect').disabled = running;
  if (!running) status(problem || (chosen() ? blocked : ''), Boolean(problem));
}

function describe() {
  const script = chosen();
  $('legenBlok').hidden = script?.id !== 'legen/legen.py';
  $('naderBlok').hidden = script?.id !== 'zoeken/naderen.py';
  $('draaiBlok').hidden = !['zoeken/draai_naar_blokje.py', 'zoeken/naderen.py'].includes(script?.id);
  $('tagBlok').hidden = !['zoeken/naar_dropzone.py', 'zoeken/opruimen.py'].includes(script?.id);
  $('scriptPath').textContent = script
    ? `SOFTWARE TEAM/robot_scripts/${script.id}   ·   NODIG: ${script.needs.join(', ') || 'niets'}` : '';
  $('scriptDoc').textContent = script ? (script.doc || '(dit script heeft geen docstring)') : 'Geen scripts gevonden in robot_scripts.';
  if (script && script.warning) $('scriptDoc').textContent += `\n\n⚠ ${script.warning}`;
}

function show(data) {
  running = data.running;
  $('lightRobot').classList.toggle('on', data.robot_connected);
  $('lightRobot').title = data.robot_connected ? `Robot connected (${data.transport})` : 'Robot not connected: Robot tab → Connect Bittle';
  $('lightCamera').classList.toggle('on', Boolean(data.camera));
  $('lightCamera').title = data.camera ? `Camera ${data.camera.host}` : 'Camera not connected: Camera tab → Connect';
  if ('blocked' in data) blocked = data.blocked;
  // Some answers (answer, stop) carry the whole output again: show every line only once.
  const fresh = data.lines.filter(line => line.n > after);
  if (fresh.length) {
    const output = $('scriptOutput'), atEnd = output.scrollTop + output.clientHeight >= output.scrollHeight - 4;
    for (const line of fresh) {
      if (line.image) {
        const picture = new Image();
        picture.alt = 'Afbeelding van het script';
        picture.src = line.image;
        output.append(picture);
        if (atEnd) picture.onload = () => { output.scrollTop = output.scrollHeight; };
      } else output.append(line.text + '\n');
    }
    after = fresh.at(-1).n;
    if (atEnd) output.scrollTop = output.scrollHeight;
  }
  showQuestion(data.question);
  showLive(data.live);
  refreshButtons();
}

// A script that called robot.toon_live(): one picture above the output that the script keeps replacing.
let liveNo = 0;
function showLive(number) {
  if (number === liveNo) return;
  liveNo = number;
  $('scriptLive').hidden = !number;
  if (number) $('scriptLive').src = `/api/main/live?n=${number}`;
}

// A script that called vraag(): the input box under the output opens until the answer is sent.
function showQuestion(text) {
  const waiting = Boolean(text);
  $('scriptAnswer').disabled = $('scriptAnswerSend').disabled = !waiting;
  $('scriptAnswerForm').classList.toggle('waiting', waiting);
  $('scriptAnswer').placeholder = waiting ? text : 'Het script wacht niet op een antwoord';
  if (waiting && !asking) $('scriptAnswer').focus();
  if (!waiting) $('scriptAnswer').value = '';
  asking = waiting;
}

async function answer(event) {
  event.preventDefault();
  try {
    show(await call('/api/main/answer', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({text: $('scriptAnswer').value})}));
  } catch (error) { problem = error.message; refreshButtons(); }
}

async function loadList() {
  const keep = $('scriptSelect').value;
  const {groups} = await call('/api/robot-scripts');
  scripts = new Map();
  const select = $('scriptSelect');
  select.replaceChildren();
  for (const {group, scripts: items} of groups) {
    const optgroup = document.createElement('optgroup');
    optgroup.label = group;
    for (const item of items) {
      scripts.set(item.id, item);
      optgroup.append(new Option(item.name, item.id));
    }
    select.append(optgroup);
  }
  if (scripts.has(keep)) select.value = keep;
  describe();
}

async function reload() {
  try {
    await loadList();
    await poll(false);
  } catch (error) {
    problem = error.message;
    refreshButtons();
  }
}

async function poll(again = true) {
  try {
    const script = $('scriptSelect').value;
    show(await call(`/api/main?after=${after}${script ? `&script=${encodeURIComponent(script)}` : ''}`));
  } catch {}
  if (again) setTimeout(poll, running ? 300 : 1000);
}

async function run() {
  problem = '';
  try {
    await loadList();
    const script = $('scriptSelect').value;
    $('scriptOutput').textContent = '';
    after = 0;
    show(await call('/api/main/run', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({script})}));
  } catch (error) { problem = error.message; refreshButtons(); }
}

async function stop() {
  try { show(await call('/api/main/stop', {method: 'POST'})); } catch (error) { problem = error.message; refreshButtons(); }
}

export function startScripts() {
  $('scriptRun').addEventListener('click', run);
  $('scriptStop').addEventListener('click', stop);
  $('scriptAnswerForm').addEventListener('submit', answer);
  $('scriptSelect').addEventListener('change', () => { problem = ''; describe(); blocked = 'Even kijken…'; refreshButtons(); poll(false); });
  reload();
  poll();
  return {reload};
}
