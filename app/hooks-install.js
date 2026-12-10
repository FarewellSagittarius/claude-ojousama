// Add / remove the Claude大小姐 hooks in ~/.claude/settings.json (user-level Claude Code settings).
// HTTP hooks: Claude Code POSTs each event straight to the pet on 127.0.0.1 -- no extra process.
// If the pet isn't running the POST just fails, which Claude Code treats as a non-blocking error.
// Safe merge: other settings and other hooks are left untouched; ours are recognised by the URL (or the
// old hook.js command). A one-time backup is written next to the file before the first change.
// CLI: node app/hooks-install.js install | uninstall | status
'use strict';
const fs = require('fs'), os = require('os'), path = require('path');

const PORT = Number(process.env.CLAUDE_PET_PORT) || 47233;
const SETTINGS = path.join(os.homedir(), '.claude', 'settings.json');
const URL = `http://127.0.0.1:${PORT}/hook`;
// PermissionRequest goes to /permission and may wait for your click on her bubble (approvals.js holds it
// up to 110 s, then answers "no opinion" so Claude Code shows its own dialog).
const PERM_URL = `http://127.0.0.1:${PORT}/permission`;
const PERM_TIMEOUT = 120;
const EVENTS = ['SessionStart', 'SessionEnd', 'UserPromptSubmit', 'PreToolUse', 'PostToolUse', 'PostToolUseFailure',
  'PermissionRequest', 'Notification', 'Stop', 'StopFailure', 'PreCompact'];
// Added after the first release: an install made before 12-11 lacks these. The link still counts as connected
// (status), the tray just offers to update it (complete).
const LATER = new Set(['PreCompact']);

function read() {
  if (!fs.existsSync(SETTINGS)) return {};
  const t = fs.readFileSync(SETTINGS, 'utf8').replace(/^﻿/, '').trim();
  return t ? JSON.parse(t) : {};          // throws on invalid JSON: never overwrite a file we can't parse
}
function write(s) {
  fs.mkdirSync(path.dirname(SETTINGS), { recursive: true });
  const bak = SETTINGS + '.before-claude-ojousama';
  if (fs.existsSync(SETTINGS) && !fs.existsSync(bak)) fs.copyFileSync(SETTINGS, bak);
  const tmp = SETTINGS + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(s, null, 2) + '\n', 'utf8');
  fs.renameSync(tmp, SETTINGS);
}
const ours = (h) => h && ((h.type === 'http' && typeof h.url === 'string' && /^http:\/\/127\.0\.0\.1:\d+\/(hook|permission)$/.test(h.url)) ||
  (typeof h.command === 'string' && h.command.replace(/\\/g, '/').includes('claude-pet/app/hook.js')));

function strip(s) {
  if (!s.hooks) return s;
  for (const ev of Object.keys(s.hooks)) {
    s.hooks[ev] = (s.hooks[ev] || []).map((g) => ({ ...g, hooks: (g.hooks || []).filter((h) => !ours(h)) }))
      .filter((g) => g.hooks.length);
    if (!s.hooks[ev].length) delete s.hooks[ev];
  }
  if (!Object.keys(s.hooks).length) delete s.hooks;
  return s;
}

function install() {
  const s = strip(read());
  s.hooks = s.hooks || {};
  for (const ev of EVENTS) {
    s.hooks[ev] = s.hooks[ev] || [];
    s.hooks[ev].push({ matcher: '', hooks: [ev === 'PermissionRequest'
      ? { type: 'http', url: PERM_URL, timeout: PERM_TIMEOUT }
      : { type: 'http', url: URL, timeout: 3 }] });
  }
  write(s);
}
function uninstall() { write(strip(read())); }
function complete() { return status(true); }
function status(all) {
  try {
    const s = read();
    return EVENTS.filter((ev) => all || !LATER.has(ev)).every((ev) => (s.hooks?.[ev] || []).some((g) => (g.hooks || []).some((h) => ours(h) && h.type === 'http' &&
      (ev !== 'PermissionRequest' || h.url.endsWith('/permission')))));
  } catch (_) { return false; }
}

module.exports = { install, uninstall, status, complete, SETTINGS };

if (require.main === module) {
  const cmd = process.argv[2] || 'status';
  if (cmd === 'install') install();
  else if (cmd === 'uninstall') uninstall();
  console.log(`${SETTINGS}: claude-ojousama hooks ${status() ? 'installed' : 'not installed'}`);
}
