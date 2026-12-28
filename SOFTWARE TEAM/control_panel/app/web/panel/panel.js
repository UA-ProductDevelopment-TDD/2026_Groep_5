import { startCamera } from './camera.js';
import { startScripts } from './scripts.js';
import { startKleurgrenzen } from './kleurgrenzen.js';
import { startZoekzone } from './zoekzone.js';
import { startGrijpzone } from './grijpzone.js';
import { startLegen } from './legen.js';
import { startDraai } from './draai.js';
import { startNader } from './nader.js';
import { startTag } from './tag.js';

const tabs = [...document.querySelectorAll('[role=tab]')];

function show(name) {
  if (!tabs.some(tab => tab.dataset.tab === name)) name = 'robot';
  for (const tab of tabs) {
    const open = tab.dataset.tab === name;
    tab.setAttribute('aria-selected', open);
    document.getElementById(tab.dataset.tab).hidden = !open;
  }
  const frame = document.querySelector(`#${name} iframe[data-src]`);
  if (frame && !frame.src) frame.src = frame.dataset.src;
  // The hash keeps the open tab across a reload and lets a link open a given tab.
  if (location.hash !== `#${name}`) history.replaceState(null, '', `#${name}`);
}

for (const tab of tabs) tab.addEventListener('click', () => show(tab.dataset.tab));
addEventListener('hashchange', () => show(location.hash.slice(1)));
show(location.hash.slice(1));
startCamera();
startKleurgrenzen();
startZoekzone();
startGrijpzone();
startLegen();
startDraai();
startNader();
startTag();
const scripts = startScripts();
document.getElementById('tab-scripts').addEventListener('click', () => scripts.reload());
