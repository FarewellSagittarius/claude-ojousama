#!/usr/bin/env node
// Claude Code hook -> Claude大小姐. Registered by app/hooks-install.js for a few lifecycle events.
// Reads the event JSON on stdin, boils it down to what the pet shows (project, tool, short text) and
// POSTs it to the pet on 127.0.0.1. Never prints anything and ALWAYS exits 0, so it can't change or
// block what Claude Code does, whether or not the pet is running.
'use strict';
const PORT = Number(process.env.CLAUDE_PET_PORT) || 47233;
const done = () => process.exit(0);
setTimeout(done, 1500).unref();          // hard cap, whatever happens
process.on('uncaughtException', done);

const base = (p) => String(p || '').replace(/[\\/]+$/, '').split(/[\\/]/).pop();
const short = (s, n) => { s = String(s || '').replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; };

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
    case 'TodoWrite': return '整理待办';
    default: {
      const m = /^mcp__(.+?)__(.+)$/.exec(name || '');
      return m ? `调用 ${m[1]} · ${m[2]}` : String(name || '');
    }
  }
}

// last assistant text: from the event if Claude Code sends it, else from the transcript tail
function lastText(e) {
  if (e.last_assistant_message) return e.last_assistant_message;
  try {
    const fs = require('fs');
    const fd = fs.openSync(e.transcript_path, 'r'), size = fs.fstatSync(fd).size, n = Math.min(size, 256 * 1024);
    const buf = Buffer.alloc(n); fs.readSync(fd, buf, 0, n, size - n); fs.closeSync(fd);
    const lines = buf.toString('utf8').split('\n').reverse();
    for (const l of lines) {
      let j; try { j = JSON.parse(l); } catch (_) { continue; }
      const c = j && j.type === 'assistant' && j.message && j.message.content;
      if (Array.isArray(c)) { const t = c.filter((x) => x.type === 'text').map((x) => x.text).join(' '); if (t.trim()) return t; }
    }
  } catch (_) {}
  return '';
}

let raw = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (d) => { raw += d; });
process.stdin.on('end', () => {
  let e; try { e = JSON.parse(raw); } catch (_) { return done(); }
  const ev = e.hook_event_name;
  const out = { ev, sid: e.session_id, proj: base(e.cwd), agent: e.agent_type || '' };
  if (ev === 'PreToolUse' || ev === 'PermissionRequest' || ev === 'PostToolUse') { out.tool = e.tool_name; out.detail = toolText(e.tool_name, e.tool_input); }
  if (ev === 'Notification') { out.ntype = e.notification_type || ''; out.msg = short(e.message, 120); }
  if (ev === 'Stop') out.text = short(lastText(e).replace(/[#*`>_]/g, '').replace(/([。，！？；：、])\s+/g, '$1'), 140);
  if (ev === 'SessionEnd') out.reason = e.reason || '';
  const body = JSON.stringify(out);
  const req = require('http').request({ host: '127.0.0.1', port: PORT, path: '/hook', method: 'POST', timeout: 800,
    headers: { 'content-type': 'application/json', 'content-length': Buffer.byteLength(body) } }, (res) => { res.resume(); res.on('end', done); });
  req.on('error', done); req.on('timeout', () => { req.destroy(); done(); });
  req.end(body);
});
