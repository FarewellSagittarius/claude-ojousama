// Claude大小姐 desktop pet — Electron main process.
// One transparent, click-through, always-on-top overlay covering the work area. The window never moves:
// she is drawn in screen space inside it, so walking/dragging/falling have no window-move latency and
// video pixels map 1:1 to fixed screen positions (feet stay where the video plants them).
const { app, BrowserWindow, ipcMain, screen, Menu, Tray, nativeImage } = require('electron');
const path = require('path');

let win, tray;

function createWindow() {
  const wa = screen.getPrimaryDisplay().workArea;
  win = new BrowserWindow({
    x: wa.x, y: wa.y, width: wa.width, height: wa.height,
    transparent: true, frame: false, resizable: false, movable: false, hasShadow: false,
    skipTaskbar: true, alwaysOnTop: true, focusable: false, backgroundColor: '#00000000',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, sandbox: false, backgroundThrottling: false },
  });
  win.setAlwaysOnTop(true, 'screen-saver');
  win.setIgnoreMouseEvents(true, { forward: true });
  win.loadFile(path.join(__dirname, 'renderer', 'index.html'));
  screen.on('display-metrics-changed', () => {
    const w = screen.getPrimaryDisplay().workArea;
    win.setBounds({ x: w.x, y: w.y, width: w.width, height: w.height });
  });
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
    { label: '回到右下角', click: () => win.webContents.send('home') },
    { type: 'separator' },
    { label: '退出', click: () => app.quit() },
  ]);
}

ipcMain.on('hit', (_e, over) => win.setIgnoreMouseEvents(!over, { forward: true }));
ipcMain.on('menu', () => buildMenu().popup({ window: win }));

// Debug: CLAUDE_PET_SNAP=<dir> logs the renderer console (used by the probe).
if (process.env.CLAUDE_PET_SNAP) {
  app.whenReady().then(() => {
    const fs = require('fs');
    win.webContents.on('console-message', (e) => fs.appendFileSync(path.join(process.env.CLAUDE_PET_SNAP, 'console.log'), `${e.message}\n`));
  });
}
