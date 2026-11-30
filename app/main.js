// Claude大小姐 desktop pet — Electron main process.
// Transparent, frameless, always-on-top window; click-through except on her pixels.
const { app, BrowserWindow, ipcMain, screen, Menu, Tray, nativeImage } = require('electron');
const path = require('path');

const W = 320, H = 330;            // window size (sprite drawn at 256 px, room for swing)
let win, tray, dragTimer = null;

function createWindow() {
  const wa = screen.getPrimaryDisplay().workArea;
  win = new BrowserWindow({
    width: W, height: H,
    x: wa.x + wa.width - W - 40, y: wa.y + wa.height - H,
    transparent: true, frame: false, resizable: false, hasShadow: false,
    skipTaskbar: true, alwaysOnTop: true, focusable: true, backgroundColor: '#00000000',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, sandbox: false },
  });
  win.setAlwaysOnTop(true, 'screen-saver');
  win.setIgnoreMouseEvents(true, { forward: true });
  win.loadFile(path.join(__dirname, 'renderer', 'index.html'));
}

app.whenReady().then(() => {
  createWindow();
  const icon = nativeImage.createFromPath(path.join(__dirname, '..', 'assets', 'sprites', 'idle', 'open.png')).resize({ width: 32, height: 32 });
  tray = new Tray(icon);
  tray.setToolTip('Claude 大小姐');
  tray.setContextMenu(buildMenu());
});
app.on('window-all-closed', () => app.quit());

const STATES = [['idle', '待机'], ['walk', '散步'], ['think', '看书'], ['talk', '说话'], ['happy', '开心'],
  ['shy', '害羞'], ['pout', '鼓腮'], ['sad', '委屈'], ['sleep', '睡觉']];
function buildMenu() {
  return Menu.buildFromTemplate([
    ...STATES.map(([id, label]) => ({ label, click: () => win.webContents.send('set-state', id) })),
    { type: 'separator' },
    { label: '自由活动', type: 'checkbox', checked: true, click: (m) => win.webContents.send('auto', m.checked) },
    { label: '回到右下角', click: () => { const wa = screen.getPrimaryDisplay().workArea; place(wa.x + wa.width - W - 40, wa.y + wa.height - H); } },
    { type: 'separator' },
    { label: '退出', click: () => app.quit() },
  ]);
}

// Always set the full bounds: on Windows with fractional DPI, setPosition() alone slowly
// changes the window size (and squeezes the canvas).
function place(x, y) { win.setBounds({ x: Math.round(x), y: Math.round(y), width: W, height: H }); }

// ---- IPC from the renderer -------------------------------------------------
ipcMain.on('hit', (_e, over) => win.setIgnoreMouseEvents(!over, { forward: true }));
ipcMain.on('menu', () => buildMenu().popup({ window: win }));
ipcMain.handle('bounds', () => ({ win: win.getBounds(), work: screen.getDisplayMatching(win.getBounds()).workArea }));
ipcMain.on('move-to', (_e, x, y) => place(x, y));

// Drag: main polls the cursor (works even when it leaves the window) and streams positions back.
ipcMain.on('drag-start', (_e, grabX, grabY) => {
  clearInterval(dragTimer);
  dragTimer = setInterval(() => {
    const p = screen.getCursorScreenPoint();
    const x = p.x - grabX, y = p.y - grabY;
    place(x, y);
    win.webContents.send('drag-pos', p.x, p.y);
  }, 1000 / 60);
});
ipcMain.on('drag-end', () => { clearInterval(dragTimer); dragTimer = null; });

// Debug: CLAUDE_PET_SNAP=<dir> saves a few window captures (used for automated visual checks).
if (process.env.CLAUDE_PET_SNAP) {
  app.whenReady().then(() => {
    const fs = require('fs');
    let n = 0;
    const t = setInterval(async () => {
      const im = await win.webContents.capturePage();
      fs.writeFileSync(path.join(process.env.CLAUDE_PET_SNAP, `snap_${n}.png`), im.toPNG());
      if (++n >= 6) { clearInterval(t); if (process.env.CLAUDE_PET_SNAP_QUIT) app.quit(); }
    }, 700);
    win.webContents.on('console-message', (e) => fs.appendFileSync(path.join(process.env.CLAUDE_PET_SNAP, 'console.log'), `${e.level} ${e.message}\n`));
    if (process.env.CLAUDE_PET_STATE) win.webContents.once('did-finish-load', () => setTimeout(() => win.webContents.send('set-state', process.env.CLAUDE_PET_STATE), 300));
  });
}
