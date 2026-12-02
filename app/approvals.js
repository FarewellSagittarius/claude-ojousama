// Approve / deny Claude's permission requests from her speech bubble.
// Two sources:
//   hook  — Claude Code PermissionRequest HTTP hook (POST /permission). The request is held open until you
//           click; the reply carries hookSpecificOutput.decision. If you don't answer within HOLD_S the
//           hook gets an empty 204 and Claude Code falls back to its own dialog.
//   buddy — Claude Desktop (Cowork / Code) via the M5StickC PLUS2 Hardware Buddy: the stick mirrors the
//           prompt to USB serial (buddy_serial.py) and forwards our "!perm <id> once|deny" back over BLE.
// Everything stays on this machine.
'use strict';
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

const HOLD_S = 110;                 // < the hook's own timeout (hooks-install.js PERM_TIMEOUT)
const pending = new Map();          // key -> { key, src, id, sid, proj, tool, detail, t, res?, timer? }
let send = () => {};                // renderer channel
let enabled = true;
let buddy = null, buddyState = { connected: false, dev: '', sessions: null };

function local() {
  // app/local.json (git-ignored): { "python": "<python with pyserial>", "buddyPort": "COM5" }
  try { return JSON.parse(fs.readFileSync(path.join(__dirname, 'local.json'), 'utf8').replace(/^﻿/, '')); } catch (_) { return {}; }
}
function list() { return [...pending.values()].map(({ res, timer, ...a }) => a); }
function push() { send('approvals', list()); }

function add(a) {
  a.t = Date.now();
  pending.set(a.key, a);
  push();
}
function drop(key, decision) {
  const a = pending.get(key);
  if (!a) return;
  pending.delete(key);
  if (a.timer) clearTimeout(a.timer);
  if (a.res && !a.res.writableEnded) {
    if (decision) {
      const d = { behavior: decision === 'allow' ? 'allow' : 'deny' };
      if (d.behavior === 'deny') d.message = '在桌宠上被拒绝了';
      a.res.writeHead(200, { 'Content-Type': 'application/json' });
      a.res.end(JSON.stringify({ hookSpecificOutput: { hookEventName: 'PermissionRequest', decision: d } }));
    } else { a.res.writeHead(204); a.res.end(); }      // no opinion -> Claude Code asks as usual
  }
  push();
}

// renderer clicked 批准 / 拒绝
function decide(key, decision) {
  const a = pending.get(key);
  if (!a) return;
  if (a.src === 'buddy') {
    if (buddy && buddy.stdin.writable) buddy.stdin.write(`!perm ${a.id} ${decision === 'allow' ? 'once' : 'deny'}\n`);
    drop(key);                       // the stick confirms with @ack / @clear; nothing to send back here
  } else drop(key, decision);
}

// ---- Claude Code hook -------------------------------------------------------------------------
// e: parsed hook body, view: fromHook(e) (detail text / project), res: the open HTTP response
function fromHookRequest(e, view, res) {
  if (!enabled) { res.writeHead(204); return res.end(); }
  const key = 'h:' + (e.session_id || '') + ':' + Date.now();
  const a = { key, src: 'hook', sid: e.session_id || '', proj: view.proj || 'Claude Code', tool: e.tool_name || '',
    detail: view.detail || e.tool_name || '', res };
  a.timer = setTimeout(() => drop(key), HOLD_S * 1000);
  res.on('close', () => { if (pending.has(key) && !res.writableEnded) { pending.delete(key); clearTimeout(a.timer); push(); } });
  add(a);
}
// any later event from that session means the request was settled elsewhere (e.g. in the terminal)
function hookEvent(e) {
  if (!e || !e.session_id) return;
  if (!/^(PostToolUse|PostToolUseFailure|UserPromptSubmit|Stop|StopFailure|SessionEnd)$/.test(e.hook_event_name)) return;
  for (const a of [...pending.values()]) if (a.src === 'hook' && a.sid === e.session_id) drop(a.key);
}

// ---- Hardware Buddy (USB serial) ----------------------------------------------------------------
function startBuddy() {
  if (buddy) return;
  const py = process.env.CLAUDE_PET_PYTHON || local().python || 'python';
  const env = { ...process.env, PYTHONIOENCODING: 'utf-8' };
  if (local().buddyPort && !env.CLAUDE_PET_BUDDY_PORT) env.CLAUDE_PET_BUDDY_PORT = local().buddyPort;
  try { buddy = spawn(py, ['-u', path.join(__dirname, 'buddy_serial.py')], { env, windowsHide: true }); }
  catch (err) { console.error('buddy:', err.message); buddy = null; return; }
  let buf = '';
  buddy.stdout.setEncoding('utf8');
  buddy.stdout.on('data', (d) => {
    buf += d;
    let i;
    while ((i = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, i).trim(); buf = buf.slice(i + 1);
      if (line) { try { onBuddy(JSON.parse(line)); } catch (_) {} }
    }
  });
  buddy.stderr.on('data', (d) => console.error('buddy:', String(d).trim()));
  buddy.on('error', (err) => { console.error('buddy:', err.message); });
  buddy.on('exit', () => {
    buddy = null; buddyState.connected = false;
    for (const a of [...pending.values()]) if (a.src === 'buddy') drop(a.key);
    setTimeout(startBuddy, 10000);
  });
}
function onBuddy(m) {
  switch (m.t) {
    case 'port':
      buddyState.connected = !!m.connected; buddyState.dev = m.dev || '';
      if (!m.connected) for (const a of [...pending.values()]) if (a.src === 'buddy') drop(a.key);
      break;
    case 'state': buddyState.sessions = { total: m.total, running: m.running, waiting: m.waiting, msg: m.msg, ble: m.ble }; break;
    case 'prompt':
      if (!enabled || !m.id) break;
      add({ key: 'b:' + m.id, src: 'buddy', id: m.id, proj: 'Claude Desktop', tool: m.tool || '',
        detail: [m.tool, m.hint].filter(Boolean).join('：') || m.msg || '' });
      break;
    case 'clear': case 'ack': case 'stale': case 'decided':
      if (m.id) drop('b:' + m.id);
      break;
  }
}

function setEnabled(on) {
  enabled = on;
  if (!on) for (const a of [...pending.values()]) drop(a.key);
}
function init(sendFn) { send = sendFn; startBuddy(); }
function stop() { if (buddy) { buddy.removeAllListeners('exit'); buddy.kill(); buddy = null; } }

module.exports = { init, stop, decide, fromHookRequest, hookEvent, setEnabled, list,
  get enabled() { return enabled; }, buddy: () => buddyState };
