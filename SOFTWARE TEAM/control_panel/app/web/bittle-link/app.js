import {createLink} from './link.js';
import {initConsole} from './console.js';
import {createLocalStore, downloadJson, listFolderPacks, loadFolderPack, pickJson, saveFolderPack} from './pack.js';
import {initSerialMonitor} from './serial-monitor.js';
import {initGyroLijst, initGyroStatus} from './gyro.js';

// Standalone Bittle Link: the robot console without the simulator. Buttons and imported skills live in this browser;
// packs are shared through the repository's saved-motions/ folder.
const $ = id => document.getElementById(id);
let toastTimer;
function toast(message, error = false) { $('toast').textContent = message; $('toast').className = 'show' + (error ? ' error' : ''); clearTimeout(toastTimer); toastTimer = setTimeout(() => $('toast').className = '', 4500); }

const link = createLink();
const local = createLocalStore();

link.addEventListener('state', ({detail}) => {
  $('connect').disabled = detail.connected; $('disconnect').disabled = !detail.connected;
  $('transport').disabled = detail.connected;
  $('developerMode').checked = detail.developerMode;
});

async function importPack(pack, label) {
  const result = local.importPack(pack); await panel.reload(); $('importDialog').close();
  toast(`Imported ${label}: ${result.controls} buttons and ${result.skills} Studio functions.`);
}
async function openImport() {
  const list = $('packList'); list.replaceChildren(Object.assign(document.createElement('p'), {className: 'note', textContent: 'Loading…'}));
  $('importDialog').showModal();
  try {
    const packs = await listFolderPacks();
    list.replaceChildren(...(packs.length ? packs.map(pack => {
      const row = document.createElement('div'); row.className = 'pack-row';
      const text = document.createElement('div'); text.append(Object.assign(document.createElement('b'), {textContent: pack.name}), Object.assign(document.createElement('small'), {textContent: `${pack.file} · ${pack.controls} buttons · ${pack.skills} Studio functions`}));
      const button = Object.assign(document.createElement('button'), {type: 'button', className: 'primary', textContent: 'Import'});
      button.onclick = () => loadFolderPack(pack.file).then(data => importPack(data, pack.name)).catch(error => toast(error.message, true));
      row.append(text, button); return row;
    }) : [Object.assign(document.createElement('p'), {className: 'note', textContent: 'No packs yet. In Bittle Studio use Console → Save pack.'})]));
  } catch (error) { list.replaceChildren(Object.assign(document.createElement('p'), {className: 'note', textContent: `${error.message} Use “From another file…” instead.`})); }
}
async function savePack() {
  const name = prompt('Name for this pack (saved in the saved-motions folder; the same name replaces the older file):', 'bittle-link-buttons');
  if (!name) return;
  try { const saved = await saveFolderPack(name, local.exportPack()); toast(`Saved saved-motions/${saved.file}.`); }
  catch (error) { downloadJson(local.exportPack(), 'bittle-link-pack.json'); toast(`${error.message} Downloaded the pack instead.`, true); }
}

const panel = initConsole($('console'), {
  link, toast, offlineHint: 'Not connected. Choose a connection above and press Connect Bittle.',
  // Sub-tabs (Move, Postures, Skills, Joints, Buttons, Robot settings): the whole console on one page was too much to scan.
  tabs: true,
  store: local.store, library: local.library,
  tools: [
    {label: 'Import pack', title: 'Load buttons and Studio functions from the saved-motions folder', onClick: openImport},
    {label: 'Save pack', title: 'Save these buttons and skills to the saved-motions folder', onClick: savePack},
  ],
});

$('importFile').onclick = () => pickJson().then(data => importPack(data, 'file')).catch(error => toast(error.message, true));
document.querySelectorAll('[data-close]').forEach(button => button.onclick = () => button.closest('dialog').close());
$('connect').onclick = () => link.connect($('transport').value).catch(error => toast(error.message, true));
$('disconnect').onclick = () => link.disconnect().catch(error => toast(error.message, true));
$('developerMode').onchange = () => link.setDeveloperMode($('developerMode').checked).catch(error => toast(error.message, true));
initSerialMonitor($('serialMonitor'), {link});
initGyroStatus(link);
initGyroLijst();   // alleen zichtbaar als het paneel-server antwoordt

// Inside the control panel, the Python scripts tab drives the robot through this page's connection: the script queues
// commands at the panel server, and this page fetches and sends them. Standalone Bittle Link has no such server.
if (window.parent !== window && window.parent.location.pathname === '/panel') {
  let after = null;
  const report = () => fetch('/api/robot/state', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({connected: link.connected, transport: link.status().transport || null, gyro: !link.developerMode})}).catch(() => {});
  link.addEventListener('state', report);
  // Python scripts read the servo angles (lees_hoeken): pass on each j answer the robot gives.
  link.addEventListener('joints', ({detail}) => fetch('/api/robot/joints', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({angles: detail.angles})}).catch(() => {}));
  // The raw reply of the robot too (robot.ruw_antwoord): a script can then show what really comes back, e.g. after "f".
  // One after the other, in the order received: parallel requests could swap rows of a fast stream (like the f stream).
  let rxSending = Promise.resolve();
  link.addEventListener('rx', ({detail}) => {
    rxSending = rxSending.then(() => fetch('/api/robot/rx', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({text: detail.text})})).catch(() => {});
  });
  setInterval(report, 2000);
  report();
  (async function relay() {
    for (;;) {
      try {
        const box = await fetch(`/api/robot/outbox?after=${after ?? 0}`).then(r => r.json());
        // Commands queued before this page opened are stale: start from the newest one.
        if (after === null) after = box.last;
        else for (const {n, command} of box.commands) {
          after = n;
          // "#pose 8 54 9 54 ..." (servo angle pairs): all those servos in ONE binary pose packet, so they move together.
          // Several "i" commands one after the other move the legs one group after the other.
          if (link.connected && command.startsWith('#pose ')) await link.sendPose(command.slice(6).trim().split(/\s+/).map(Number), 'Python script').catch(error => toast(error.message, true));
          // "#gang wkF 25 4" starts a gait streamed from this page, legs only (the arm is never touched); "#gang stop" ends it. It returns at once.
          else if (link.connected && command === '#gang stop') link.gangStop();
          else if (link.connected && command.startsWith('#gang ')) { const [, name, hz, step] = command.split(/\s+/); await link.gangStart(name, hz, step).catch(error => toast(error.message, true)); }
          // A plain "i" joint command goes straight to the robot: press() also stops the running motion and redraws the state, which makes a swing hakkelig.
          // A task-queue command (q...): long, so link.sendQueue writes it as several BLE packets and one newline.
          else if (link.connected && command.startsWith('q')) await Promise.resolve().then(() => link.sendQueue(command, 'Python script')).catch(error => toast(error.message, true));
          else if (link.connected && /^i[ \d-]+$/.test(command)) await Promise.resolve().then(() => link.sendCommand(command, 'Python script')).catch(error => toast(error.message, true));
          else if (link.connected) await link.press(command, 'Python script').catch(error => toast(error.message, true));
        }
      } catch {}
      await new Promise(resolve => setTimeout(resolve, 15));   // short, so the angles of a swing arrive evenly instead of in bursts every 100 ms
    }
  })();
}
document.addEventListener('visibilitychange', () => { if (document.hidden && link.status().busy) link.stop().catch(() => {}); });
window.addEventListener('pagehide', () => link.cleanup());
