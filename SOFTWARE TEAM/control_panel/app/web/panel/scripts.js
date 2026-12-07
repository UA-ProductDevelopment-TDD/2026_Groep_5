// Python scripts tab: shows the team's main algorithm as text and runs it with ▶; the server streams its output.
const $ = id => document.getElementById(id);
let after = 0, running = false;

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

function show(data) {
  running = data.running;
  $('scriptRun').disabled = running;
  $('scriptStop').disabled = !running;
  $('scriptName').textContent = data.file;
  $('scriptPath').textContent = `SOFTWARE TEAM/${data.folder}/${data.file}`;
  $('lightRobot').classList.toggle('on', data.robot_connected);
  $('lightRobot').title = data.robot_connected ? `Robot connected (${data.transport})` : 'Robot not connected: Robot tab → Connect Bittle';
  $('lightCamera').classList.toggle('on', Boolean(data.camera));
  $('lightCamera').title = data.camera ? `Camera ${data.camera.host}` : 'Camera not connected: Camera tab → Connect';
  if (data.lines.length) {
    const output = $('scriptOutput'), atEnd = output.scrollTop + output.clientHeight >= output.scrollHeight - 4;
    output.textContent += data.lines.map(line => line.text).join('\n') + '\n';
    after = data.lines.at(-1).n;
    if (atEnd) output.scrollTop = output.scrollHeight;
  }
}

async function reload() {
  try {
    const data = await call('/api/main?source=true&after=0');
    $('scriptSource').textContent = data.source;
    $('scriptOutput').textContent = '';
    after = 0;
    show(data);
    if (!running) status('');
  } catch (error) {
    $('scriptSource').textContent = '';
    status(error.message, true);
  }
}

async function poll() {
  try { show(await call(`/api/main?after=${after}`)); } catch {}
  setTimeout(poll, running ? 300 : 1000);
}

async function run() {
  status('');
  try {
    await reload();  // show exactly the text that is about to run
    $('scriptOutput').textContent = '';
    after = 0;
    show(await call('/api/main/run', {method: 'POST'}));
  } catch (error) { status(error.message, true); }
}

async function stop() {
  try { show(await call('/api/main/stop', {method: 'POST'})); } catch (error) { status(error.message, true); }
}

export function startScripts() {
  $('scriptRun').addEventListener('click', run);
  $('scriptStop').addEventListener('click', stop);
  reload();
  poll();
  return {reload};
}
