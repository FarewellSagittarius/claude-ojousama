// Short human-readable text for the pet's bubble (shared by hook.js and cowork-watch.js).
'use strict';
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
module.exports = { base, short, plain, toolText };
