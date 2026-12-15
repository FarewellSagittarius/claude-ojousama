// Claude Code status -> Claude大小姐 (loaded after pet.js; uses its P / request / now_).
// Sessions are tracked by session_id. What she does:
//   working (prompt submitted / tools running)  -> reads her book (think), small grey bubble: project · step
//   needs you (permission / question dialog)    -> talks to you (talk), orange pulsing bubble + Windows notification
//   finished                                    -> one happy hop, green bubble with the start of the reply (until clicked)
//   waiting for your reply (idle_prompt)        -> blue bubble "在等你回复"
// Clicking the bubble (or the notification) dismisses it. Everything stays on this machine.
'use strict';
const CL = { sessions: new Map(), want: null };
const bubble = document.getElementById('bubble');
const bT = bubble.querySelector('.t'), bD = bubble.querySelector('.d');
const STALE = 10 * 60;            // no event for 10 min while "working": treat as interrupted (Esc fires no Stop)
const PRI = { ask: 4, wait: 3, done: 2, work: 1, idle: 0 };
const LABEL = { work: '工作中', ask: '需要你确认', done: '完成啦', wait: '在等你回复' };
// Her mouth only moves when she is really saying something, so talking always comes with a line.
const CH = { since: -1, text: '' };
const LINES = ['今天会遇到什么有意思的东西呢？', '这本书写得还算不错。', '有什么新发现，我也想听听。', '一直盯着屏幕，眼睛会累的。',
  '喝口水吧，我也正好想歇一会儿。', '本小姐今天心情不错。', '你在研究什么？说来听听。', '坐太久了，起来活动一下。', '我在这儿看书，有意思的地方待会儿讲给你听。'];
function chatterLine() {
  const h = new Date().getHours() + new Date().getMinutes() / 60;
  const timed = h >= 6 && h < 10 ? '早安。今天想去看点什么新鲜的？' : h >= 11.5 && h < 13.5 ? '到饭点了，先去吃饭。'
    : h >= 22 ? '很晚了，早点睡。' : h < 5 ? '这个时间还醒着？身体可不是这么用的。' : null;
  if (timed && Math.random() < 0.5) return timed;
  let l; do { l = LINES[Math.floor(Math.random() * LINES.length)]; } while (l === CH.text && LINES.length > 1);
  return l;
}

function sess(e) {
  let s = CL.sessions.get(e.sid);
  if (!s) { s = { sid: e.sid, proj: e.proj || 'Claude', phase: 'idle', detail: '', t0: now_(), hidden: false }; CL.sessions.set(e.sid, s); }
  if (e.proj) s.proj = e.proj;
  s.last = now_();
  return s;
}
function setPhase(s, phase, detail) {
  if (phase !== s.phase) { s.hidden = false; s.since = now_(); s.esc = 0; }
  s.phase = phase;
  if (detail !== undefined) s.detail = detail;
}
function notify(s, title, body, silent) { if (pet.snap) console.log('NOTIFY ' + title); pet.notify({ sid: s.sid, title, body, silent }); }

pet.on('claude', (e) => {
  const now = now_();
  P.lastTouch = now;                                   // Claude activity keeps her awake
  if (e.ev === 'SessionEnd') { CL.sessions.delete(e.sid); return update(); }
  const s = sess(e);
  switch (e.ev) {
    case 'SessionStart': break;
    case 'PreCompact': if (s.phase === 'work' || s.phase === 'idle') setPhase(s, 'work', '整理笔记中…'); break;   // bubble only; she keeps her pose
    case 'UserPromptSubmit': s.t0 = now; s.tool = ''; s.esc = 0; setPhase(s, 'work', '思考中…'); break;
    case 'PreToolUse': setPhase(s, 'work', e.detail); s.tool = e.tool || ''; break;
    case 'PostToolUse': if (s.phase === 'ask') setPhase(s, 'work', e.detail); break;
    case 'PostToolUseFailure':
      if (e.interrupt) setPhase(s, 'idle', '');            // you pressed Esc: no Stop will follow
      else if (s.phase === 'ask') setPhase(s, 'work', e.detail);
      break;
    case 'StopFailure':
      setPhase(s, 'done', '出错停下了' + (e.text ? '：' + e.text : ''));
      notify(s, `${s.proj}：出错停下了`, e.text || '');
      if (P.mode === 'ground' && topActive() === null) { P.queueAct = 'act_oops'; P.queueFallback = 'sad'; request('idle', { urgent: true }); }
      break;
    case 'PermissionRequest':
      if (s.phase !== 'ask') notify(s, `${s.proj}：需要你确认`, e.detail || '');
      setPhase(s, 'ask', '想要' + (/^[A-Za-z]/.test(e.detail || '') ? '用 ' : '') + (e.detail || '执行一个操作'));
      break;
    case 'Notification':
      if (['permission_prompt', 'elicitation_dialog', 'agent_needs_input'].includes(e.ntype) || (!e.ntype && /permission|许可|确认/i.test(e.msg || ''))) {
        if (s.phase !== 'ask') { notify(s, `${s.proj}：需要你确认`, e.msg || ''); setPhase(s, 'ask', e.msg); }
      } else if (e.ntype === 'idle_prompt' && s.phase !== 'work') setPhase(s, 'wait', '这一轮停下来了，回复它就能继续');
      break;
    case 'Stop': {
      const dur = now - s.t0;
      setPhase(s, 'done', e.text || '这一轮做完了');
      if (dur > 45) notify(s, `${s.proj}：完成啦`, e.text || '', true);
      if (P.mode === 'ground' && topActive() === null) {
        P.queueAct = 'act_done'; P.queueFallback = 'happy';
        request('idle', { urgent: true });
        const d = new Date(), h = d.getHours(), night = h >= 23 || h < 4;
        const key = new Date(d.getTime() - 4 * 3600e3).toDateString();   // a 'night' runs until 4 am
        if (night && CL.nightSaid !== key) { CL.nightSaid = key; P.sayNext = '已经这么晚了。今天就探索到这里，剩下的明天再一起看。'; }
      }
      break;
    }
  }
  update();
});
pet.on('seen', (sid) => { const s = CL.sessions.get(sid); if (s) dismiss(s); });

// Permission requests she can answer for you (app/approvals.js): Claude Code hook + Claude Desktop via the
// Hardware Buddy. The oldest one owns the bubble, with 批准 / 拒绝 buttons.
CL.appr = [];
const seenAppr = new Set();
pet.on('approvals', (list) => {
  CL.appr = Array.isArray(list) ? list : [];
  for (const a of CL.appr) {
    if (seenAppr.has(a.key)) continue;
    seenAppr.add(a.key);
    P.lastTouch = now_();
    if (a.src === 'buddy') pet.notify({ sid: '', title: `${a.proj}：需要你确认`, body: a.detail || '' });
  }
  update();
});
function decideAppr(key, decision) {
  const a = CL.appr.find((x) => x.key === key);
  if (!a) return;
  pet.decide(key, decision);
  CL.appr = CL.appr.filter((x) => x.key !== key);
  const s = a.sid && CL.sessions.get(a.sid);
  if (s && s.phase === 'ask') setPhase(s, 'work', decision === 'allow' ? '批准了，继续中…' : '拒绝了');
  update();
}

function dismiss(s) {
  if (s.phase === 'done' || s.phase === 'wait') setPhase(s, 'idle', '');
  else s.hidden = true;
  update();
}
// the state Claude's sessions want her in (null = free to do as she likes)
function topActive() {
  let best = null;
  for (const s of CL.sessions.values()) if ((s.phase === 'ask' && !s.hidden) || s.phase === 'work') if (!best || PRI[s.phase] > PRI[best.phase]) best = s;
  return best;
}
const EDIT_TOOLS = new Set(['Edit', 'MultiEdit', 'Write', 'NotebookEdit']);
const SEARCH_TOOLS = new Set(['Grep', 'Glob', 'WebSearch', 'WebFetch', 'ToolSearch']);
let workPose = 'think', workPoseT = 0;
function claudeState() {
  if (CL.appr.length) return 'talk';
  const s = topActive();
  if (!s) return null;
  if (s.phase === 'ask') return 'talk';
  // What she does while Claude works (12-11): no tool yet since your prompt -> finger on her chin (ponder);
  // looking things up -> magnifying glass (search); editing -> writes; anything else (Bash, Read...) -> reads.
  const want = EDIT_TOOLS.has(s.tool) && loops.write ? 'write' : SEARCH_TOOLS.has(s.tool) && loops.search ? 'search'
    : !s.tool && loops.ponder ? 'ponder' : 'think';
  if (want !== workPose && now_() - workPoseT > 6) { workPose = want; workPoseT = now_(); }
  return workPose;
}

function update() {
  const want = claudeState();
  if (want !== CL.want) {
    CL.want = want;
    if (want && P.mode === 'ground' && P.state !== want) request(want, { urgent: true });
  }
  render_();
}

function render_() {
  if (CL.appr.length) {
    const a = CL.appr[0];
    bubble.className = 'show ask appr'; bubble.dataset.sid = ''; bubble.dataset.key = a.key;
    bT.textContent = `${a.proj} · 需要你确认` + (CL.appr.length > 1 ? `（还有 ${CL.appr.length - 1} 个）` : '');
    bD.textContent = a.detail || '想执行一个操作';
    if (pet.snap) setTimeout(() => pet.capture({ x: Math.max(0, P.cx - 60), y: Math.max(0, P.cy - 60), width: 440, height: 400 }, 'appr'), 700);
    return;
  }
  bubble.dataset.key = '';
  let top = null, others = 0;
  for (const s of CL.sessions.values()) {
    if (s.phase === 'idle' || s.hidden) continue;
    others++;
    if (!top || PRI[s.phase] > PRI[top.phase] || (PRI[s.phase] === PRI[top.phase] && s.last > top.last)) top = s;
  }
  if ((pet.probe || pet.snap) && CL.sessions.size) console.log('CLAUDE ' + [...CL.sessions.values()].map((s) => `${s.proj}:${s.phase}`).join(',') + ' | want=' + CL.want + ' | ' + (top ? `${top.phase} ${top.detail}` : '-'));
  if (!top) {
    if (P.mode === 'ground' && P.state === 'talk') {
      if (CH.since !== P.since) { CH.since = P.since; CH.text = P.sayNext || chatterLine(); P.sayNext = null; }
      bubble.className = 'show say'; bubble.dataset.sid = '';
      bT.textContent = ''; bD.textContent = CH.text;
      if (pet.snap) setTimeout(() => pet.capture({ x: Math.max(0, P.cx - 60), y: Math.max(0, P.cy - 60), width: 440, height: 400 }, 'say'), 1500);
    } else { bubble.className = ''; bubble.dataset.sid = ''; }
    return;
  }
  bubble.className = 'show ' + top.phase;
  bubble.dataset.sid = top.sid;
  bT.textContent = `${top.proj} · ${LABEL[top.phase]}` + (others > 1 ? `（另有 ${others - 1} 个）` : '');
  bD.textContent = top.detail || '';
  if (pet.snap) setTimeout(() => pet.capture({ x: Math.max(0, P.cx - 60), y: Math.max(0, P.cy - 60), width: 440, height: 400 }, top.phase), 700);
}

// stale sessions + bubble placement (above her head, follows her everywhere, kept on screen)
let lastSt = '';
function tick() {
  const now = now_();
  let changed = false;
  const st = P.mode + P.state + P.since;
  if (st !== lastSt) { lastSt = st; render_(); }
  for (const s of CL.sessions.values()) if ((s.phase === 'work' || s.phase === 'ask') && now - s.last > STALE) { setPhase(s, 'idle', ''); changed = true; }
  if (changed) update();
  for (const s of CL.sessions.values()) {
    if (s.phase !== 'ask' || s.hidden) continue;
    const due = [60, 240, 420][s.esc || 0];
    if (due !== undefined && now - s.since > due) {
      s.esc = (s.esc || 0) + 1;
      notify(s, `${s.proj}：还在等你确认`, s.detail || '');
      if (bubble.dataset.sid === s.sid) { bubble.classList.remove('urgent'); void bubble.offsetWidth; bubble.classList.add('urgent'); }
      if (pet.snap) console.log('URGENT ' + s.esc + ' ' + bubble.className);
    }
  }
  if (bubble.classList.contains('show')) {
    const w = bubble.offsetWidth, h = bubble.offsetHeight;
    const x = clamp(P.cx + FOOT.x - w / 2, 6, window.innerWidth - w - 6);
    const y = clamp(P.cy + 88 * ZOOM - h, 4, window.innerHeight - h - 4);
    bubble.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  }
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);

function overBubble(x, y) {
  if (!bubble.classList.contains('show')) return false;
  const r = bubble.getBoundingClientRect();
  return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
}
bubble.addEventListener('mouseup', (e) => {
  if (e.button !== 0) return;
  e.stopPropagation();
  if (bubble.dataset.key) {                       // approval bubble: only the buttons do anything
    const d = e.target && e.target.dataset && e.target.dataset.d;
    if (d) decideAppr(bubble.dataset.key, d);
    return;
  }
  const s = CL.sessions.get(bubble.dataset.sid);
  if (s) dismiss(s);
  else if (P.state === 'talk') request('idle', { urgent: true });   // she stops talking when you wave her off
});
bubble.addEventListener('mousedown', (e) => e.stopPropagation());

// clicking her also counts as having seen the finished turns
function claudeSeenAll() { for (const s of CL.sessions.values()) if (s.phase === 'done' || s.phase === 'wait') setPhase(s, 'idle', ''); update(); }
