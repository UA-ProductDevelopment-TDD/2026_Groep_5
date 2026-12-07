// Camera tab: the browser reads the XIAO directly, since its firmware allows any origin;
// the Studio server only turns what was typed into the stream and control addresses.
const $ = id => document.getElementById(id);
let camera = null;      // {stream, control} while connected
let settings = [];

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
  $('cameraImage').src = `${camera.stream}?t=${Date.now()}`;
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
  tellServer(camera.host);
  status(`Connecting to ${camera.host}…`);
  $('cameraDisconnect').disabled = $('cameraSnapshot').disabled = false;
  const image = $('cameraImage');
  image.onload = () => { image.hidden = false; $('cameraEmpty').hidden = true; status(`Connected to ${camera.host}.`); };
  image.onerror = () => {
    if (!camera) return;
    status(`No picture from ${camera.stream}. Is the XIAO on, on the same Wi-Fi, and not streaming to another viewer?`, true);
  };
  reloadStream();
  try {
    fill(await json(`${camera.control}/status`));
  } catch (error) {
    status(`No settings from ${camera.control}/status (${error.message}). Check the address.`, true);
  }
}

// The Python scripts tab takes its photos from the camera shown here, so the server needs to know which one.
function tellServer(host) {
  fetch('/api/camera/connected', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({address: host})})
    .catch(() => status('The control panel server did not answer; Python scripts cannot take photos.', true));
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
  $('cameraDisconnect').disabled = $('cameraSnapshot').disabled = true;
  fill(null);
}

export async function startCamera() {
  try {
    settings = (await json('/web/panel/camera-settings.json')).settings;
    $('cameraSettings').replaceChildren(...settings.map(field));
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
  $('cameraSnapshot').addEventListener('click', () => camera && window.open(`${camera.control}/capture?t=${Date.now()}`, '_blank', 'noopener'));
}
