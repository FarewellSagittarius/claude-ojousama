// Watches the Claude desktop app's LOCAL Cowork sessions (run in the VM on this PC) by tailing each
// session's audit.jsonl, and turns its records into the same events the Claude Code hook sends:
//   user prompt -> UserPromptSubmit, assistant tool_use -> PreToolUse, system permission_request ->
//   PermissionRequest, permission_response -> PostToolUse, result -> Stop.
// Read-only; history is not replayed (files already there are read from their current end).
// Cloud Cowork sessions leave no such log on this PC, so they can't be seen this way.
'use strict';
const fs = require('fs');
const path = require('path');
const { short, plain, toolText } = require('./claude-text');

const ROOTS = (process.env.CLAUDE_PET_COWORK_ROOT ? [process.env.CLAUDE_PET_COWORK_ROOT] : [
  path.join(process.env.APPDATA || '', 'Claude', 'local-agent-mode-sessions'),
  path.join(process.env.LOCALAPPDATA || '', 'Packages', 'Claude_pzs8sxrjxfjjc', 'LocalCache', 'Roaming', 'Claude', 'local-agent-mode-sessions'),
]);
const SKIP = new Set(['skills-plugin', '.claude', '.project-cache', 'outputs', 'uploads', 'uploads-tmp', 'host-cwd', 'memory', 'node_modules']);

function findAudits(dir, depth, out) {
  if (depth > 6) return;
  let ents; try { ents = fs.readdirSync(dir, { withFileTypes: true }); } catch (_) { return; }
  for (const e of ents) {
    if (e.isDirectory()) { if (!SKIP.has(e.name)) findAudits(path.join(dir, e.name), depth + 1, out); }
    else if (e.name === 'audit.jsonl') out.push(path.join(dir, e.name));
  }
}

// the session's title lives in local_<id>.json next to its folder (<id8>/ or local_ditto_*/)
function titleFor(file) {
  const dir = path.dirname(file), name = path.basename(dir), parent = path.dirname(dir);
  try {
    const cand = fs.readdirSync(parent).filter((f) => f.endsWith('.json') &&
      (f === name + '.json' || f.startsWith('local_' + name)));
    for (const f of cand) { const j = JSON.parse(fs.readFileSync(path.join(parent, f), 'utf8').replace(/^﻿/, '')); if (j.title) return short(j.title, 24); }
  } catch (_) {}
  return 'Cowork';
}

function start(emit, { pollMs = 1000, rescanMs = 15000 } = {}) {
  const files = new Map();          // path -> { off, rest, sid, proj }
  const t0 = Date.now();
  let lastScan = 0;

  function line(f, l) {
    let j; try { j = JSON.parse(l); } catch (_) { return; }
    const base = { sid: 'cowork:' + f.sid, proj: f.proj, src: 'cowork' };
    const msg = j.message || {};
    if (j.type === 'user' && !j.parent_tool_use_id) {
      const c = msg.content;
      const isPrompt = typeof c === 'string' || (Array.isArray(c) && c.some((b) => b.type === 'text') && !c.some((b) => b.type === 'tool_result'));
      if (isPrompt) emit({ ...base, ev: 'UserPromptSubmit' });
    } else if (j.type === 'assistant' && Array.isArray(msg.content)) {
      for (const b of msg.content) if (b.type === 'tool_use') emit({ ...base, ev: 'PreToolUse', tool: b.name, detail: toolText(b.name, b.input) });
    } else if (j.type === 'system' && j.subtype === 'permission_request') {
      emit({ ...base, ev: 'PermissionRequest', tool: j.tool_name, detail: toolText(j.tool_name, j.tool_input) });
    } else if (j.type === 'system' && j.subtype === 'permission_response') {
      emit({ ...base, ev: 'PostToolUse', tool: j.tool_name, detail: toolText(j.tool_name, {}) + (j.granted ? '' : '（已拒绝）') });
    } else if (j.type === 'result') {
      emit({ ...base, ev: 'Stop', text: short(plain(j.result || (j.is_error ? '出错停下了' : '')), 140) });
    }
  }

  function poll() {
    const now = Date.now();
    if (now - lastScan > rescanMs) {
      lastScan = now;
      const found = [];
      for (const r of ROOTS) findAudits(r, 0, found);
      for (const p of found) if (!files.has(p)) {
        let st; try { st = fs.statSync(p); } catch (_) { continue; }
        const fresh = st.birthtimeMs > t0 - 2000;             // created while we run: read it from the start
        files.set(p, { off: fresh ? 0 : st.size, rest: '', sid: path.basename(path.dirname(p)), proj: titleFor(p) });
      }
    }
    for (const [p, f] of files) {
      let size; try { size = fs.statSync(p).size; } catch (_) { files.delete(p); continue; }
      if (size < f.off) f.off = 0;                            // truncated / replaced
      if (size === f.off) continue;
      const n = Math.min(size - f.off, 4 * 1024 * 1024);
      const buf = Buffer.alloc(n);
      try { const fd = fs.openSync(p, 'r'); fs.readSync(fd, buf, 0, n, f.off); fs.closeSync(fd); } catch (_) { continue; }
      f.off += n;
      const text = f.rest + buf.toString('utf8');
      const lines = text.split('\n');
      f.rest = lines.pop();
      if (f.proj === 'Cowork') f.proj = titleFor(p);
      for (const l of lines) if (l.trim()) line(f, l);
    }
  }
  const timer = setInterval(() => { try { poll(); } catch (_) {} }, pollMs);
  poll();
  return { stop: () => clearInterval(timer), count: () => files.size };
}
module.exports = { start, ROOTS };
