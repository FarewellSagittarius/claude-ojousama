// Add / remove the Claude大小姐 hooks in ~/.claude/settings.json (user-level Claude Code settings).
// Safe merge: other settings and other hooks are left untouched; ours are recognised by the hook.js
// path. A one-time backup is written next to the file before the first change.
// CLI: node app/hooks-install.js install | uninstall | status
'use strict';
const fs = require('fs'), os = require('os'), path = require('path');

const SETTINGS = path.join(os.homedir(), '.claude', 'settings.json');
const HOOK = path.join(__dirname, 'hook.js').replace(/\\/g, '/');
const MARK = 'claude-pet/app/hook.js';
// events Claude Code has had for a long time (an unknown event name could make an old CLI reject the file)
const EVENTS = ['SessionStart', 'SessionEnd', 'UserPromptSubmit', 'PreToolUse', 'PostToolUse', 'PermissionRequest', 'Notification', 'Stop'];

function read() {
  if (!fs.existsSync(SETTINGS)) return {};
  const t = fs.readFileSync(SETTINGS, 'utf8').trim();
  return t ? JSON.parse(t) : {};          // throws on invalid JSON: never overwrite a file we can't parse
}
function write(s) {
  fs.mkdirSync(path.dirname(SETTINGS), { recursive: true });
  const bak = SETTINGS + '.before-claude-pet';
  if (fs.existsSync(SETTINGS) && !fs.existsSync(bak)) fs.copyFileSync(SETTINGS, bak);
  const tmp = SETTINGS + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(s, null, 2) + '\n', 'utf8');
  fs.renameSync(tmp, SETTINGS);
}
const ours = (h) => h && typeof h.command === 'string' && h.command.replace(/\\/g, '/').includes(MARK);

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
    s.hooks[ev].push({ matcher: '', hooks: [{ type: 'command', command: `node "${HOOK}"`, timeout: 5 }] });
  }
  write(s);
}
function uninstall() { write(strip(read())); }
function status() {
  try {
    const s = read();
    return EVENTS.filter((ev) => (s.hooks?.[ev] || []).some((g) => (g.hooks || []).some(ours))).length === EVENTS.length;
  } catch (_) { return false; }
}

module.exports = { install, uninstall, status, SETTINGS };

if (require.main === module) {
  const cmd = process.argv[2] || 'status';
  if (cmd === 'install') install();
  else if (cmd === 'uninstall') uninstall();
  console.log(`${SETTINGS}: claude-pet hooks ${status() ? 'installed' : 'not installed'}`);
}
