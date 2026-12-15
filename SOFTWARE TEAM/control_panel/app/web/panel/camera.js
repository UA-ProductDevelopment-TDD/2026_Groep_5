// Camera tab: the browser reads the XIAO directly, since its firmware allows any origin;
// the Studio server only turns what was typed into the stream and control addresses.
const $ = id => document.getElementById(id);
let camera = null;      // {stream, control} while connected
let settings = [];
// The settings the Opslaan button keeps (the server accepts exactly these).
const SAVED = ['brightness', 'ae_level', 'aec', 'aec_value', 'contrast', 'saturation', 'awb', 'framesize', 'quality'];
// Quick picks for the resolution: firmware framesize numbers (QVGA, VGA, SVGA).
const RESOLUTIONS = [[6, '320×240'], [10, '640×480'], [11, '800×600']];

function status(text, error = false) {
  $('cameraStatus').textContent = text;
  $('cameraStatus').classList.toggle('error', error);
}

async function json(url, options) {
  const response = await fetch(url, options);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || `${response.status} ${response.statusText}`);
  return body;
}

function field(setting) {
  const label = document.createElement('label');
  label.className = `setting ${setting.kind}`;
  let input;
  if (setting.kind === 'select') {
    input = document.createElement('select');
    for (const [value, text] of setting.options) input.add(new Option(text, value));
  } else {
    input = document.createElement('input');
    input.type = setting.kind === 'check' ? 'checkbox' : 'range';
    if (setting.kind === 'range') Object.assign(input, { min: setting.min, max: setting.max, step: 1 });
  }
  input.dataset.var = setting.var;
  input.disabled = true;
  const value = document.createElement('output');
  input.addEventListener('input', () => { value.textContent = setting.kind === 'range' ? input.value : ''; });
  input.addEventListener('change', () => send(setting.var, setting.kind === 'check' ? Number(input.checked) : Number(input.value)));
  label.append(Object.assign(document.createElement('span'), { textContent: setting.label }), input, value);
  return label;
}

function fill(state) {
  for (const button of $('cameraResolutions').children) button.disabled = !camera;
  for (const input of document.querySelectorAll('#cameraSettings [data-var]')) {
    const value = state?.[input.dataset.var];
    input.disabled = !camera || value === undefined;
    if (value === undefined) continue;
    if (input.type === 'checkbox') input.checked = Boolean(value);
    else input.value = value;
    input.dispatchEvent(new Event('input'));
  }
}

async function send(name, value) {
  if (!camera) return;
  try {
    const response = await fetch(`${camera.control}/control?var=${encodeURIComponent(name)}&val=${value}`);
    if (!response.ok) throw new Error(`the camera answered ${response.status}`);
    status(`Connected to ${camera.host}. Set ${name} to ${value}.`);
    if (name === 'framesize') reloadStream();
  } catch (error) {
    status(`Could not change ${name}: ${error.message}. Check that the camera is still on the Wi-Fi.`, true);
  }
}

function reloadStream() {
  // A new query string makes the browser open a fresh connection instead of reusing the old frame.
  $('cameraImage').src = `/api/camera/stream?t=${Date.now()}`;   // the server passes on the XIAO's stream
}

async function connect(event) {
  event.preventDefault();
  disconnect(false);  // the new address follows; telling the server "none" first could arrive after it
  let address;
  try {
    address = await json(`/api/camera/address?text=${encodeURIComponent($('cameraAddress').value)}`);
  } catch (error) {
    status(error.message, true);
    return;
  }
  camera = address;
  status(`Connecting to ${camera.host}…`);
  await tellServer(camera.host);
  $('cameraDisconnect').disabled = $('cameraSnapshot').disabled = $('cameraSave').disabled = false;
  const image = $('cameraImage');
  image.onload = () => { image.hidden = false; $('cameraEmpty').hidden = true; status(`Connected to ${camera.host}.`); };
  image.onerror = () => {
    if (!camera) return;
    status(`No picture from ${camera.stream} (through the server). Is the XIAO on, on the same Wi-Fi, and not streaming to another viewer?`, true);
  };
  reloadStream();
  try {
    fill(await json(`${camera.control}/status`));
  } catch (error) {
    status(`No settings from ${camera.control}/status (${error.message}). Check the address.`, true);
    return;
  }
  await restoreSaved();
}

// CAMERA_INSTELLINGEN from parameters.py goes back onto the camera on every connect.
async function restoreSaved() {
  const mine = camera;
  try {
    const saved = (await json('/api/camera/settings')).settings;
    const names = Object.keys(saved);
    if (!names.length) return;
    for (const name of names) {
      const response = await fetch(`${mine.control}/control?var=${encodeURIComponent(name)}&val=${saved[name]}`);
      if (!response.ok) throw new Error(`the camera answered ${response.status} for ${name}`);
    }
    if (camera !== mine) return;
    if ('framesize' in saved) reloadStream();   // a new resolution needs a fresh stream connection
    fill(await json(`${mine.control}/status`));
    status(`Connected to ${mine.host}. Saved settings restored (${names.length}).`);
  } catch (error) {
    status(`Could not restore the saved settings: ${error.message}`, true);
  }
}

async function save() {
  const values = {};
  for (const name of SAVED) {
    const input = document.querySelector(`#cameraSettings [data-var="${name}"]`);
    if (input && !input.disabled) values[name] = input.type === 'checkbox' ? Number(input.checked) : Number(input.value);
  }
  try {
    const saved = (await json('/api/camera/settings', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({settings: values})})).settings;
    status(`Saved ${Object.keys(saved).length} settings as CAMERA_INSTELLINGEN in parameters.py.`);
  } catch (error) {
    status(`Could not save: ${error.message}`, true);
  }
}

// The Python scripts tab takes its photos from the camera shown here, so the server needs to know which one.
// The server also reads the XIAO's stream from then on (the XIAO has just that one stream connection), so tell it BEFORE the picture is asked for.
function tellServer(host) {
  return fetch('/api/camera/connected', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({address: host})})
    .catch(() => status('The control panel server did not answer; the camera picture and Python scripts need it.', true));
}

function disconnect(tell = true) {
  if (camera && tell) tellServer(null);
  const image = $('cameraImage');
  image.onload = image.onerror = null;
  // Clearing src closes the MJPEG connection, which frees the camera for another viewer.
  image.removeAttribute('src');
  image.hidden = true;
  $('cameraEmpty').hidden = false;
  if (camera) status('Not connected.');
  camera = null;
  $('cameraDisconnect').disabled = $('cameraSnapshot').disabled = $('cameraSave').disabled = true;
  fill(null);
}

export async function startCamera() {
  try {
    settings = (await json('/web/panel/camera-settings.json')).settings;
    $('cameraSettings').replaceChildren(...settings.map(field));
    $('cameraResolutions').replaceChildren(...RESOLUTIONS.map(([value, text]) => {
      const button = Object.assign(document.createElement('button'), {type: 'button', textContent: text, disabled: true});
      button.dataset.framesize = value;
      button.addEventListener('click', async () => {
        await send('framesize', value);
        const select = document.querySelector('#cameraSettings [data-var="framesize"]');
        if (select) select.value = value;
      });
      return button;
    }));
    const fromParameters = await json('/api/camera/address');
    if (fromParameters.host) {
      $('cameraAddress').value = fromParameters.host;
      status(`Not connected. Address ${fromParameters.host} taken from CAMERA_BRON in parameters.py.`);
    }
  } catch (error) {
    status(`Camera tab could not start: ${error.message}. Restart the Studio server.`, true);
  }
  $('cameraForm').addEventListener('submit', connect);
  $('cameraDisconnect').addEventListener('click', disconnect);
  $('cameraSave').addEventListener('click', save);
  $('cameraSnapshot').addEventListener('click', () => camera && window.open(`${camera.control}/capture?t=${Date.now()}`, '_blank', 'noopener'));
}
