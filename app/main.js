// Claude大小姐 desktop pet — Electron main process.
// One transparent, click-through, always-on-top overlay covering the work area. The window never moves:
// she is drawn in screen space inside it, so walking/dragging/falling have no window-move latency and
// video pixels map 1:1 to fixed screen positions (feet stay where the video plants them).
// Claude Code status: HTTP hooks (app/hooks-install.js) POST each lifecycle event to 127.0.0.1:PORT/hook;
// it is boiled down (claude-text.js) and passed to the renderer -> her state + a speech bubble.
const { app, BrowserWindow, ipcMain, screen, Menu, Tray, nativeImage, Notification } = require('electron');
const path = require('path');
const http = require('http');
const hooks = require('./hooks-install');
const cowork = require('./cowork-watch');
const { fromHook } = require('./claude-text');
const approvals = require('./approvals');

const PORT = Number(process.env.CLAUDE_PET_PORT) || 47233;
let win, tray;
const opts = { notify: true, auto: true, cowork: true };
// hide / show (12-05): tray left-click or the menu. While hidden she still comes out by herself when Claude
// waits for an approval (the whole point of the bubble), and goes away again once it's answered.
let hidden = false, peek = false;
function applyVisible() {
  if (!win || win.isDestroyed()) return;
  const show = !hidden || peek;
  if (show && !win.isVisible()) { win.showInactive(); win.setAlwaysOnTop(true, 'screen-saver'); }
  if (!show && win.isVisible()) win.hide();
  win.webContents.send('visible', show);
  if (process.env.CLAUDE_PET_SNAP) require('fs').appendFileSync(path.join(process.env.CLAUDE_PET_SNAP, 'visible.log'),
    `${new Date().toISOString()} hidden=${hidden} peek=${peek} visible=${win.isVisible()}\n`);
}
function setHidden(h) {
  hidden = h; peek = false;
  applyVisible();
  if (tray) { tray.setToolTip(hidden ? 'Claude 大小姐（已隐藏，点一下显示）' : 'Claude 大小姐'); tray.setContextMenu(buildMenu()); }
}
let coworkW = null;

if (!app.requestSingleInstanceLock()) app.quit();
app.setAppUserModelId('Claude.Pet.Ojousama');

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

// ---------- Claude Code hook endpoint (localhost only) ----------
function startServer() {
  const srv = http.createServer((req, res) => {
    const perm = req.url === '/permission';
    if (req.method !== 'POST' || (req.url !== '/hook' && !perm)) { res.writeHead(404); return res.end(); }
    let body = '';
    req.setEncoding('utf8');
    req.on('data', (d) => { body += d; if (body.length > 16 * 1024 * 1024) req.destroy(); });   // Write inputs can be big
    req.on('end', () => {
      let e; try { e = JSON.parse(body); } catch (_) { e = null; }
      if (!perm) { res.writeHead(204); res.end(); }  // status hooks: empty reply, never influences Claude
      if (!e || typeof e.hook_event_name !== 'string') { if (perm) { res.writeHead(204); res.end(); } return; }
      const view = fromHook(e);
      toRenderer(view);
      if (perm) approvals.fromHookRequest(e, view, res);   // held open until you click 批准 / 拒绝 (or it times out)
      else approvals.hookEvent(e);
    });
  });
  srv.on('error', (err) => console.error('hook server:', err.message));
  srv.listen(PORT, '127.0.0.1');
}

let hookCount = 0;
function toRenderer(e) {
  hookCount++;
  if (win && !win.isDestroyed()) win.webContents.send('claude', e);
}
// local Cowork sessions: tail their audit.jsonl (read-only)
function setCowork(on) {
  opts.cowork = on;
  if (on && !coworkW) coworkW = cowork.start((e) => { if (opts.cowork) toRenderer(e); });
  if (!on && coworkW) { coworkW.stop(); coworkW = null; }
}

// renderer asks for a Windows notification (needs-you / long task finished)
ipcMain.on('notify', (_e, n) => {
  if (!opts.notify || !Notification.isSupported()) return;
  const toast = new Notification({ title: n.title, body: n.body, silent: !!n.silent,
    icon: path.join(__dirname, '..', 'assets', 'sprites', 'idle', 'open.png') });
  toast.on('click', () => win.webContents.send('seen', n.sid));
  toast.show();
});

app.whenReady().then(() => {
  createWindow();
  startServer();
  setCowork(true);
  approvals.init((ch, data) => {
    if (ch === 'approvals') { const want = hidden && data.length > 0; if (want !== peek) { peek = want; applyVisible(); } }
    if (win && !win.isDestroyed()) win.webContents.send(ch, data);
  });
  win.webContents.on('did-finish-load', () => { win.webContents.send('approvals', approvals.list()); win.webContents.send('quiet', quietUntil); });
  const icon = nativeImage.createFromPath(path.join(__dirname, '..', 'assets', 'sprites', 'idle', 'open.png')).resize({ width: 32, height: 32 });
  tray = new Tray(icon);
  tray.setToolTip('Claude 大小姐');
  tray.setContextMenu(buildMenu());
  tray.on('right-click', () => tray.setContextMenu(buildMenu()));
  tray.on('click', () => setHidden(!hidden));
  if (process.env.CLAUDE_PET_PROBE === 'hide') setTimeout(() => setHidden(true), 3000);   // test: hide, then an approval should bring her out
});
app.on('window-all-closed', () => app.quit());
app.on('will-quit', () => approvals.stop());
ipcMain.on('decide', (_e, key, decision) => approvals.decide(key, decision));

const STATES = [['idle', '待机'], ['walk', '散步'], ['think', '看书'], ['write', '写字'], ['ponder', '托腮思考'],
  ['search', '查书'], ['talk', '说话'], ['happy', '开心'], ['shy', '害羞'], ['pout', '鼓腮'], ['sad', '委屈'], ['sleep', '睡觉']];

// overall size (12-15): kept in <userData>/settings.json; changing it reloads the page at the new size
const SETTINGS = () => path.join(app.getPath('userData'), 'settings.json');
let settings = { zoom: 1 };
try { settings = { ...settings, ...JSON.parse(require('fs').readFileSync(SETTINGS(), 'utf8')) }; } catch (_) { /* first run */ }
const ZOOMS = [0.7, 0.8, 0.9, 1, 1.15, 1.3, 1.5];
ipcMain.on('get-zoom', (e) => { e.returnValue = settings.zoom; });
function setZoom(z) {
  if (z === settings.zoom) return;
  settings.zoom = z;
  try { require('fs').writeFileSync(SETTINGS(), JSON.stringify(settings, null, 1)); } catch (err) { console.error('settings:', err.message); }
  if (win && !win.isDestroyed()) win.webContents.reload();
  if (tray) tray.setContextMenu(buildMenu());
}
// 安静 30 分钟 (12-21): the renderer keeps her resting and quiet until then; Claude poses / approvals still work
let quietUntil = 0, quietTimer = null;
function setQuiet(ms) {
  quietUntil = ms ? Date.now() + ms : 0;
  if (win && !win.isDestroyed()) win.webContents.send('quiet', quietUntil);
  clearTimeout(quietTimer);
  if (ms) quietTimer = setTimeout(() => setQuiet(0), ms);
  if (tray) tray.setContextMenu(buildMenu());
}
function quietItem() {
  const left = quietUntil - Date.now();
  return left > 0 ? { label: `取消安静（还剩 ${Math.ceil(left / 60000)} 分钟）`, click: () => setQuiet(0) }
    : { label: '安静 30 分钟', click: () => setQuiet(30 * 60 * 1000) };
}
function buddyLabel() {
  const b = approvals.buddy();
  if (!b.connected) return 'Hardware Buddy：未连接（USB）';
  const s = b.sessions;
  return `Hardware Buddy：${b.dev}` + (s ? `，Desktop ${s.total} 个会话` + (s.ble ? '' : '（蓝牙未连）') : '');
}
function buildMenu() {
  const on = hooks.status();
  return Menu.buildFromTemplate([
    { label: hidden ? '显示大小姐' : '隐藏大小姐（点托盘图标也行）', click: () => setHidden(!hidden) },
    { type: 'separator' },
    { label: '动作', submenu: STATES.map(([id, label]) => ({ label, click: () => win.webContents.send('set-state', id) })) },
    { label: `大小（${Math.round(settings.zoom * 100)}%）`, submenu: ZOOMS.map((z) => ({
      label: `${Math.round(z * 100)}%`, type: 'radio', checked: Math.abs(z - settings.zoom) < 1e-6, click: () => setZoom(z) })) },
    { type: 'separator' },
    quietItem(),
    { label: '自由活动', type: 'checkbox', checked: opts.auto, click: (m) => { opts.auto = m.checked; win.webContents.send('auto', m.checked); } },
    { label: '回到右下角', click: () => win.webContents.send('home') },
    { type: 'separator' },
    { label: on ? `Claude Code 联动：已连接（收到 ${hookCount} 个事件）` : 'Claude Code 联动：未连接', enabled: false },
    ...(on && !hooks.complete() ? [{ label: '更新 Claude Code 联动（加入「整理笔记」提示）', click: () => { hooks.install(); tray.setContextMenu(buildMenu()); } }] : []),
    on ? { label: '断开 Claude Code 联动', click: () => { hooks.uninstall(); tray.setContextMenu(buildMenu()); } }
       : { label: '连接 Claude Code（写入 ~/.claude/settings.json）', click: () => { hooks.install(); tray.setContextMenu(buildMenu()); } },
    { label: `Cowork 本地会话：读日志（${coworkW ? coworkW.count() : 0} 个会话）`, type: 'checkbox', checked: opts.cowork, click: (m) => setCowork(m.checked) },
    { label: '在气泡里批准 / 拒绝', type: 'checkbox', checked: approvals.enabled, click: (m) => approvals.setEnabled(m.checked) },
    { label: buddyLabel(), enabled: false },
    { label: '需要确认/完成时弹系统通知', type: 'checkbox', checked: opts.notify, click: (m) => { opts.notify = m.checked; } },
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
    ipcMain.on('capture', (_e, rect, name) => win.webContents.capturePage(rect)
      .then((im) => fs.writeFileSync(path.join(process.env.CLAUDE_PET_SNAP, `cap_${name}.png`), im.toPNG())));
  });
}
