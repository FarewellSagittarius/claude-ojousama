const { contextBridge, ipcRenderer } = require('electron');
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

const ASSETS = path.join(__dirname, '..', 'assets');

contextBridge.exposeInMainWorld('pet', {
  manifest: () => JSON.parse(fs.readFileSync(path.join(ASSETS, 'sprites', 'manifest.json'), 'utf8')),
  url: (rel) => pathToFileURL(path.join(ASSETS, rel)).href,
  exists: (rel) => fs.existsSync(path.join(ASSETS, rel)),
  clipsMeta: () => { const f = path.join(ASSETS, 'clips', 'clips.json'); return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : {}; },
  probe: process.env.CLAUDE_PET_PROBE || '',
  hit: (over) => ipcRenderer.send('hit', over),
  menu: () => ipcRenderer.send('menu'),
  bounds: () => ipcRenderer.invoke('bounds'),
  moveTo: (x, y) => ipcRenderer.send('move-to', x, y),
  dragStart: (gx, gy) => ipcRenderer.send('drag-start', gx, gy),
  dragEnd: () => ipcRenderer.send('drag-end'),
  on: (ch, fn) => ipcRenderer.on(ch, (_e, ...a) => fn(...a)),
});
