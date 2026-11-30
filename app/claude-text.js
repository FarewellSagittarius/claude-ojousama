// Short human-readable text for the pet's bubble, and the Claude Code hook-event -> pet-event mapping
// (used by main.js for HTTP hooks and by cowork-watch.js for local Cowork logs).
'use strict';
const fs = require('fs');
const base = (p) => String(p || '').replace(/[\\/]+$/, '').split(/[\\/]/).pop();
const short = (s, n) => { s = String(s || '').replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
const plain = (s) => String(s || '').replace(/[#*`>_]/g, '').replace(/([。，！？；：、])\s+/g, '$1');

function toolText(name, inp) {
  inp = inp || {};
  switch (name) {
    case 'Bash': case 'PowerShell': return '运行 ' + short(inp.command, 60);
    case 'Read': return '读取 ' + base(inp.file_path);
    case 'Edit': case 'MultiEdit': case 'Write': case 'NotebookEdit': return '修改 ' + base(inp.file_path || inp.notebook_path);
    case 'Grep': return '搜索 ' + short(inp.pattern, 40);
    case 'Glob': return '查找 ' + short(inp.pattern, 40);
    case 'WebFetch': return '读网页 ' + short((inp.url || '').replace(/^https?:\/\//, ''), 40);
    case 'WebSearch': return '搜索网页 ' + short(inp.query, 40);
    case 'Task': case 'Agent': return '派出子代理 ' + short(inp.description, 30);
    case 'TodoWrite': case 'TaskCreate': case 'TaskUpdate': return '整理待办';
    case 'ToolSearch': return '准备工具';
    default: {
      const m = /^mcp__(.+?)__(.+)$/.exec(name || '');
      if (!m) return String(name || '');
      const cmd = inp.command || inp.script || inp.path || inp.url || inp.query || '';
      return `${m[1].replace(/_/g, ' ')} · ${m[2]}` + (cmd ? ' ' + short(cmd, 40) : '');
    }
  }
}

// last assistant text: from the event (newer Claude Code sends it), else from the transcript tail
function lastText(e) {
  if (e.last_assistant_message) return e.last_assistant_message;
  try {
    const fd = fs.openSync(e.transcript_path, 'r'), size = fs.fstatSync(fd).size, n = Math.min(size, 256 * 1024);
    const buf = Buffer.alloc(n); fs.readSync(fd, buf, 0, n, size - n); fs.closeSync(fd);
    for (const l of buf.toString('utf8').split('\n').reverse()) {
      let j; try { j = JSON.parse(l); } catch (_) { continue; }
      const c = j && j.type === 'assistant' && j.message && j.message.content;
      if (Array.isArray(c)) { const t = c.filter((x) => x.type === 'text').map((x) => x.text).join(' '); if (t.trim()) return t; }
    }
  } catch (_) {}
  return '';
}

// raw Claude Code hook input -> the small event the renderer understands
function fromHook(e) {
  const ev = e.hook_event_name;
  const out = { ev, sid: e.session_id, proj: base(e.cwd), agent: e.agent_type || '' };
  if (/^(PreToolUse|PermissionRequest|PostToolUse|PostToolUseFailure)$/.test(ev)) { out.tool = e.tool_name; out.detail = toolText(e.tool_name, e.tool_input); }
  if (ev === 'PostToolUseFailure') out.interrupt = !!e.is_interrupt;
  if (ev === 'Notification') { out.ntype = e.notification_type || ''; out.msg = short(e.message, 120); }
  if (ev === 'Stop') out.text = short(plain(lastText(e)), 140);
  if (ev === 'StopFailure') out.text = short(e.error || e.reason || '', 120);
  if (ev === 'SessionEnd') out.reason = e.reason || '';
  return out;
}
module.exports = { base, short, plain, toolText, fromHook };
