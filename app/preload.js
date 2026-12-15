const { contextBridge, ipcRenderer } = require('electron');
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

const ASSETS = path.join(__dirname, '..', 'assets');
const readJson = (rel, dflt) => { const f = path.join(ASSETS, rel); return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : dflt; };

contextBridge.exposeInMainWorld('pet', {
  manifest: () => readJson('sprites/manifest.json', { states: {} }),
  clipsMeta: () => readJson('clips/clips.json', {}),
  transMeta: () => readJson('clips/trans/trans.json', {}),
  url: (rel) => pathToFileURL(path.join(ASSETS, rel)).href,
  exists: (rel) => fs.existsSync(path.join(ASSETS, rel)),
  probe: process.env.CLAUDE_PET_PROBE || '',
  snap: !!process.env.CLAUDE_PET_SNAP,
  capture: (rect, name) => ipcRenderer.send('capture', rect, name),
  hit: (over) => ipcRenderer.send('hit', over),
  menu: () => ipcRenderer.send('menu'),
  zoom: () => ipcRenderer.sendSync('get-zoom'),
  notify: (n) => ipcRenderer.send('notify', n),
  decide: (key, decision) => ipcRenderer.send('decide', key, decision),
  on: (ch, fn) => ipcRenderer.on(ch, (_e, ...a) => fn(...a)),
});
