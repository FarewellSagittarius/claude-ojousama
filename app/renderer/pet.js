// Claude大小姐 renderer.
// Every expression state is a seamless video loop that starts and ends on the state's keyframe, and
// every change between states plays a transition clip generated from keyframe A to keyframe B, so the
// character moves continuously: loop(A) -> [A->idle] -> [idle->B] -> loop(B). Sprites + procedural motion
// cover what video can't (drag pendulum, falling, landing squash) and act as a fallback.
'use strict';
const cv = document.getElementById('c');
const ctx = cv.getContext('2d', { willReadFrequently: true });
const W = cv.width, H = cv.height;
const DPR = window.devicePixelRatio || 1;
cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
cv.style.width = W + 'px'; cv.style.height = H + 'px';
// Offscreen layers. Fades are a premultiplied lerp ('lighter' = add) so the figure stays fully opaque
// mid-fade; plain source-over mixing dips to ~75 % alpha and flashes the desktop through.
function layerCanvas() { const c = document.createElement('canvas'); c.width = cv.width; c.height = cv.height; return c; }
const layer = layerCanvas(), lg = layer.getContext('2d');
const snap = layerCanvas(), sg = snap.getContext('2d');
for (const g of [ctx, lg, sg]) g.imageSmoothingQuality = 'high';

const S = 0.5;                    // 512 px sprite canvas drawn at 256 px
const FOOT = { x: 160, y: 322 };  // feet position in the window
const PIVOT = { x: 160, y: 16 };  // drag pivot (top of head)

// ---------- assets ----------
const M = pet.manifest(), CM = pet.clipsMeta(), TM = pet.transMeta();
const img = {};
for (const d of Object.values(M.states)) for (const f of d.frames) { const i = new Image(); i.src = pet.url('sprites/' + f); img[f.replace('.png', '')] = i; }
function video(rel, loop) {
  const v = document.createElement('video');
  Object.assign(v, { src: pet.url(rel), loop, muted: true, playsInline: true, preload: 'auto' });
  v.ready = false;
  const onFrame = () => { v.ready = true; v.requestVideoFrameCallback(onFrame); };
  v.requestVideoFrameCallback(onFrame);
  return v;
}
const loops = {}, trans = {};
for (const k of Object.keys(CM)) if (pet.exists(`clips/${k}.webm`)) loops[k] = video(`clips/${k}.webm`, true);
for (const k of Object.keys(TM)) if (pet.exists(`clips/trans/${k}.webm`)) trans[k] = video(`clips/trans/${k}.webm`, false);
const has = (k) => !!img[k];

// ---------- helpers ----------
const now_ = () => performance.now() / 1000;
const rand = (a, b) => a + Math.random() * (b - a);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const ease = (x) => x * x * (3 - 2 * x);
function pick(w) { let r = Math.random() * Object.values(w).reduce((a, b) => a + b, 0); for (const [k, x] of Object.entries(w)) if ((r -= x) <= 0) return k; return 'idle'; }

// ---------- state ----------
const P = {
  mode: 'ground',               // ground | drag | fall
  state: 'idle', dir: -1,       // logical state; dir for walking (-1 left, +1 right)
  since: 0, until: rand(8, 14),
  auto: true, lastTouch: now_(),
  anim: { kind: 'sprite' },     // {kind:'loop', key, v} | {kind:'trans', name, v} | {kind:'sprite'}
  plan: [], target: null,       // remaining transition names and the state they lead to
  pending: null,                // non-urgent change waiting for the loop to wrap onto its keyframe
  lastT: 0,
  fade: 1, fadeDur: 0.22, holdUntil: 0,
  blink: { next: rand(2, 5), t: -1 },
  talk: { open: true, next: 0 },
  walk: { phase: 0, x: 0, y: 0, minX: 0, maxX: 0 },
  swing: { th: 0, w: 0, lastX: null, lastA: 0, vx: 0, t: 0 },
  fall: { x: 0, y: 0, vy: 0, ground: 0 },
  squash: { v: 1, vel: 0 },
  hop: 0, zz: [],
};
const vkey = (st, dir = P.dir) => (st === 'walk' ? (dir < 0 ? 'walk_left' : 'walk_right') : st);

function snapshot(now, dur = 0.22) {
  sg.setTransform(1, 0, 0, 1, 0, 0);
  sg.clearRect(0, 0, snap.width, snap.height);
  sg.drawImage(cv, 0, 0);
  P.fade = 0; P.fadeDur = dur; P.holdUntil = now + 0.6;   // hold (max 0.6 s) until the next video has a frame
}
function stopVideos(except) {
  for (const v of [...Object.values(loops), ...Object.values(trans)]) if (v !== except && !v.paused) v.pause();
}
function startVideo(v) { v.ready = false; v.currentTime = 0; v.play().catch(() => {}); stopVideos(v); }

// enter the loop (or sprite fallback) of a state; the loop starts on the keyframe the transition ended on
async function enterState(st, now = now_(), fadeDur = 0.06) {
  P.state = st; P.since = now; P.plan = []; P.target = null; P.pending = null;
  P.until = now + (st === 'walk' ? rand(5, 10) : st === 'sleep' ? 1e9 : rand(7, 15));
  snapshot(now, fadeDur);
  const v = loops[vkey(st)];
  if (v) { P.anim = { kind: 'loop', key: vkey(st), v }; startVideo(v); P.lastT = 0; }
  else { P.anim = { kind: 'sprite' }; stopVideos(); }
  if (st === 'walk') {
    const b = await pet.bounds();
    Object.assign(P.walk, { x: b.win.x, y: b.win.y, minX: b.work.x - 20, maxX: b.work.x + b.work.width - W + 20 });
  }
}

// transition route from the current visual key to the target's: direct, else via idle
function route(fromK, toK) {
  if (fromK === toK) return [];
  if (trans[`${fromK}__${toK}`]) return [`${fromK}__${toK}`];
  if (fromK !== 'idle' && toK !== 'idle' && trans[`${fromK}__idle`] && trans[`idle__${toK}`]) return [`${fromK}__idle`, `idle__${toK}`];
  return null;
}

function playNextTrans(now) {
  const name = P.plan.shift();
  snapshot(now, 0.06);                       // endpoints match, so this is only a guard against a late first frame
  P.anim = { kind: 'trans', name, v: trans[name] };
  startVideo(trans[name]);
  // pre-decode the next leg and the target loop so the hand-over doesn't wait on a seek (was 40-55 ms)
  const nextV = P.plan.length ? trans[P.plan[0]] : P.target && loops[vkey(P.target.st, P.target.dir ?? P.dir)];
  if (nextV && nextV.paused) { try { nextV.currentTime = 0; } catch (_) {} }
}

// ask for a new state. urgent = user interaction (start now); otherwise wait for the loop to wrap
function request(st, { urgent = false, dir } = {}) {
  const now = now_();
  if (st === 'walk' && dir === undefined) dir = pickWalkDir();
  if (P.mode !== 'ground') { P.state = st; if (dir) P.dir = dir; return; }
  if (P.anim.kind === 'trans') { P.target = { st, dir }; return; }   // re-routed when the transition ends
  const fromK = P.anim.kind === 'loop' ? P.anim.key : vkey(P.state);
  const toK = vkey(st, dir ?? P.dir);
  const path = route(fromK, toK);
  if (path && path.length === 0 && st === P.state) return;
  if (!path || P.anim.kind !== 'loop') { if (dir) P.dir = dir; enterState(st, now, 0.22); return; }
  const go = () => { if (dir) P.dir = dir; P.plan = path.slice(); P.target = { st, dir }; P.pending = null; playNextTrans(now_()); };
  if (urgent) { snapshot(now, 0.18); go(); P.fadeDur = 0.18; }       // short blend from mid-loop into the transition
  else P.pending = go;
}

let B = null;                                        // cached window/work-area bounds
async function refreshBounds() { B = await pet.bounds(); }
refreshBounds(); setInterval(refreshBounds, 1000);
function pickWalkDir() {
  if (!B) return Math.random() < 0.5 ? -1 : 1;
  if (B.win.x < B.work.x + 120) return 1;
  if (B.win.x > B.work.x + B.work.width - W - 120) return -1;
  return Math.random() < 0.5 ? -1 : 1;
}


// Window travel locked to the planted foot: clips.json carries, per video frame, how far the foot on the
// ground slides (clip px). Integrating that over the video's own clock keeps her feet glued to the
// taskbar -- no skating while her feet pause, no slow-motion while she steps quickly.
const groundCum = {};
function groundDist(key, f) {
  const g = CM[key].ground_px;
  if (!groundCum[key]) { const c = [0]; for (const x of g) c.push(c[c.length - 1] + x); groundCum[key] = c; }
  const c = groundCum[key], n = g.length, i = Math.floor(f) % n;
  return c[i] + (f - Math.floor(f)) * g[i];
}
function groundStep(a) {
  const m = CM[a.key];
  if (!m || !m.ground_px) return 46 / 60;                     // old clips: constant speed
  const f = a.v.currentTime * m.fps;
  const prev = a.gf ?? f;
  a.gf = f;
  let d = groundDist(a.key, f) - groundDist(a.key, prev);
  if (f < prev) d += groundCum[a.key][m.ground_px.length];    // the loop wrapped
  return Math.max(0, d) * S / m.scale_vs_sprite;
}

// ---------- per-frame logic ----------
function step(now, dt) {
  const sq = P.squash; sq.vel += (-(sq.v - 1) * 220 - sq.vel * 16) * dt; sq.v += sq.vel * dt;
  const sw = P.swing;
  sw.w += (-50 * sw.th - 5 * sw.w - sw.lastA / 260) * dt; sw.th = clamp(sw.th + sw.w * dt, -0.7, 0.7); sw.lastA *= 0.6;

  if (P.mode === 'fall') {
    const f = P.fall; f.vy += 2600 * dt; f.y += f.vy * dt;
    if (f.y >= f.ground) {
      f.y = f.ground; pet.moveTo(f.x, f.y); P.mode = 'ground';
      sq.v = clamp(1 - f.vy / 6000, 0.78, 0.95); sq.vel = 0;
      enterState(f.vy > 1400 ? 'pout' : 'idle', now, 0.2);
    } else pet.moveTo(f.x, f.y);
    return;
  }
  if (P.mode !== 'ground') return;

  const a = P.anim;
  // transition finished -> next leg, or the target loop (which starts on the same keyframe)
  if (a.kind === 'trans' && a.v.ended) {
    if (P.plan.length) playNextTrans(now);
    else {
      const t = P.target || { st: P.state };
      if (t.dir) P.dir = t.dir;
      enterState(t.st, now);
    }
    return;
  }
  // loop wrapped onto its keyframe -> a waiting change can start without any visible cut
  if (a.kind === 'loop') {
    const t = a.v.currentTime;
    if (P.pending && (t < P.lastT - 0.5 || (a.v.duration && t > a.v.duration - 0.04))) P.pending();
    P.lastT = t;
  }

  if (P.state === 'walk' && P.anim.kind === 'loop') {
    P.walk.x += P.dir * groundStep(P.anim);
    if ((P.dir < 0 && P.walk.x < P.walk.minX) || (P.dir > 0 && P.walk.x > P.walk.maxX)) {
      P.walk.x = clamp(P.walk.x, P.walk.minX, P.walk.maxX);
      request('walk', { urgent: true, dir: -P.dir });          // turn around (turn transition clip)
    }
    pet.moveTo(P.walk.x, P.walk.y);
  } else if (P.state === 'walk' && P.anim.kind === 'sprite') {
    P.walk.phase += dt * 7; P.walk.x += P.dir * 46 * dt;
    if (P.walk.x < P.walk.minX || P.walk.x > P.walk.maxX) { P.dir *= -1; P.walk.x = clamp(P.walk.x, P.walk.minX, P.walk.maxX); }
    pet.moveTo(P.walk.x, P.walk.y);
  }
  if (P.state === 'talk' && now >= P.talk.next) { P.talk.open = !P.talk.open; P.talk.next = now + rand(0.09, 0.22); }
  P.hop = P.state === 'happy' && P.anim.kind === 'sprite' && now - P.since < 2.7 ? Math.max(0, Math.sin((now - P.since) * Math.PI * 2 / 0.9)) * 7 : P.hop * 0.85;
  if (P.state === 'sleep' && P.anim.kind !== 'trans' && Math.random() < dt * 0.7) P.zz.push({ x: 196, y: 120, t: now });

  if (P.auto && now > P.until && !P.pending && P.anim.kind !== 'trans') {
    if (now - P.lastTouch > 180) request('sleep');
    else {
      const next = pick({ idle: 30, walk: 24, think: 14, talk: 6, happy: 6, shy: 6, pout: 4, sad: 3 });
      if (next === P.state && next !== 'walk') P.until = now + rand(5, 10); else request(next);
    }
  }
}

// ---------- drawing ----------
function baseKey() {
  if (P.mode !== 'ground') return 'drag/open';
  if (P.state === 'walk') return 'walk/' + ['step_l', 'open', 'step_r', 'open'][Math.floor(P.walk.phase) % 4];
  if (P.state === 'talk') return P.talk.open ? 'talk/open' : 'talk/closed';
  return (has(P.state + '/open') ? P.state : 'idle') + '/open';
}
function blinkWeight(now) {
  const b = P.blink;
  if (b.t < 0 && now >= b.next) b.t = now;
  if (b.t < 0) return 0;
  const e = now - b.t;
  if (e < 0.07) return ease(e / 0.07);
  if (e < 0.13) return 1;
  if (e < 0.22) return 1 - ease((e - 0.13) / 0.09);
  b.t = -1; b.next = now + (Math.random() < 0.15 ? 0.25 : rand(2.5, 6));
  return 0;
}

// sprite (512 canvas, feet at 256,500) or video (meta: scale_vs_sprite, foot, size) into context g
function drawFrame(g, source, alpha, now, meta) {
  if (!source || alpha <= 0.001) return;
  if (source instanceof HTMLImageElement && !source.complete) return;
  g.save();
  g.globalAlpha = alpha;
  if (P.mode !== 'ground') {
    g.translate(PIVOT.x, PIVOT.y); g.rotate(P.swing.th);
    g.drawImage(source, -256 * S, -24 * S, 512 * S, 512 * S);
  } else if (meta) {
    g.translate(FOOT.x, FOOT.y);
    g.scale(2 - P.squash.v, P.squash.v);
    const k = S / meta.scale_vs_sprite;
    g.drawImage(source, -meta.foot[0] * k, -meta.foot[1] * k, meta.size * k, meta.size * k);
  } else {
    const breathe = P.state === 'sleep' ? 0.022 * Math.sin(now * 2 * Math.PI / 4.2) : 0.011 * Math.sin(now * 2 * Math.PI / 3.1);
    const sway = P.state === 'idle' || P.state === 'think' ? 0.012 * Math.sin(now * 2 * Math.PI / 5.3) : 0;
    const bob = P.state === 'walk' ? -Math.abs(Math.sin(P.walk.phase * Math.PI / 2)) * 3.5 : -P.hop;
    g.translate(FOOT.x, FOOT.y + bob); g.rotate(sway);
    g.scale((2 - P.squash.v) * (1 - breathe * 0.4), P.squash.v * (1 + breathe));
    g.drawImage(source, -256 * S, -500 * S, 512 * S, 512 * S);
  }
  g.restore();
}

function composeLayer(now) {
  lg.setTransform(DPR, 0, 0, DPR, 0, 0);
  lg.clearRect(0, 0, W, H);
  lg.globalCompositeOperation = 'source-over';
  const a = P.anim;
  if (P.mode === 'ground' && (a.kind === 'loop' || a.kind === 'trans')) {
    const meta = a.kind === 'loop' ? CM[a.key] : TM[a.name];
    if (a.v.ready && a.v.readyState >= 2) { drawFrame(lg, a.v, 1, now, meta); return true; }
    if (now < P.holdUntil) return false;      // keep showing the last frame until the video has one
  }
  const key = baseKey();
  const blinkKey = key.replace(/\/(open|step_l|step_r)$/, '/blink');
  const bw = P.mode === 'ground' && has(blinkKey) && !/step_/.test(key) ? blinkWeight(now) : 0;
  drawFrame(lg, img[key], 1 - bw, now);
  if (bw > 0) { lg.globalCompositeOperation = 'lighter'; drawFrame(lg, img[blinkKey], bw, now); lg.globalCompositeOperation = 'source-over'; }
  return true;
}

function render(now, dt) {
  const ready = composeLayer(now);
  if (ready && P.fade < 1) P.fade = Math.min(1, P.fade + dt / P.fadeDur);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, cv.width, cv.height);
  if (P.fade < 1) {
    const e = ease(P.fade);
    ctx.globalAlpha = 1 - e; ctx.globalCompositeOperation = 'source-over'; ctx.drawImage(snap, 0, 0);
    ctx.globalAlpha = e; ctx.globalCompositeOperation = 'lighter'; ctx.drawImage(layer, 0, 0);
  } else {
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; ctx.drawImage(layer, 0, 0);
  }
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.save(); ctx.font = 'bold 18px "Segoe UI", sans-serif'; ctx.fillStyle = '#e07a3a';
  P.zz = P.zz.filter((z) => now - z.t < 2.6);
  for (const z of P.zz) { const e = now - z.t; ctx.globalAlpha = Math.sin(Math.PI * e / 2.6); ctx.fillText('z', z.x + 14 * Math.sin(e * 2), z.y - e * 26); }
  ctx.restore();
}

let last = now_();
function loop(ms) {
  const now = ms / 1000, dt = Math.min(0.05, now - last); last = now;
  step(now, dt); render(now, dt);
  requestAnimationFrame(loop);
}

// ---------- input ----------
let over = false, down = null;
function opaqueAt(x, y) {
  if (x < 0 || y < 0 || x >= W || y >= H) return false;
  return ctx.getImageData(Math.floor(x * DPR), Math.floor(y * DPR), 1, 1).data[3] > 24;
}
window.addEventListener('mousemove', (e) => {
  if (P.mode === 'drag') return;
  const o = opaqueAt(e.offsetX, e.offsetY);
  if (o !== over) { over = o; pet.hit(o); }
  if (down && !down.dragging && Math.hypot(e.screenX - down.x, e.screenY - down.y) > 5) {
    down.dragging = true;
    const now = now_();
    snapshot(now, 0.15); stopVideos();
    P.mode = 'drag'; P.plan = []; P.pending = null; P.lastTouch = now;
    pet.dragStart(PIVOT.x, PIVOT.y + 6);
    P.swing.lastX = null;
  }
});
window.addEventListener('mousedown', (e) => {
  if (e.button === 0) down = { x: e.screenX, y: e.screenY, dragging: false };
});
window.addEventListener('mouseup', async (e) => {
  if (e.button !== 0 || !down) return;
  const now = now_();
  P.lastTouch = now;
  if (down.dragging) {
    pet.dragEnd();
    const b = await pet.bounds();
    Object.assign(P.fall, { x: b.win.x, y: b.win.y, vy: 0, ground: b.work.y + b.work.height - H });
    P.mode = 'fall';
  } else if (P.state === 'sleep') {
    request('pout', { urgent: true });                // woken up: wakes, stands, grumbles
  } else {
    request(Math.random() < 0.7 ? 'happy' : 'shy', { urgent: true });
  }
  down = null;
});
window.addEventListener('contextmenu', (e) => { e.preventDefault(); pet.menu(); });

pet.on('drag-pos', (sx) => {
  const sw = P.swing, now = now_();
  if (sw.lastX !== null) {
    const dt = Math.max(1 / 120, now - sw.t), v = (sx - sw.lastX) / dt;
    sw.lastA = clamp((v - sw.vx) / dt, -60000, 60000); sw.vx = v;
  } else sw.vx = 0;
  sw.lastX = sx; sw.t = now;
});
pet.on('set-state', (st) => { P.lastTouch = now_(); if (P.mode === 'ground') request(st, { urgent: true }); });
pet.on('auto', (on) => { P.auto = on; });

enterState('idle', now_(), 0.4);
requestAnimationFrame(loop);

// ---------- debug probe: CLAUDE_PET_PROBE="idle,happy,..." cycles states (urgent) and logs coverage ----------
if (pet.probe) {
  const seq = pet.probe.split(','); let k = 0;
  P.auto = false;
  setInterval(() => { const st = seq[k++ % seq.length]; console.log('SWITCH ' + st); request(st, { urgent: true }); }, 3000);
  const probeLoop = () => {
    const d = ctx.getImageData(0, 0, cv.width, cv.height).data;
    let a = 0; for (let i = 3; i < d.length; i += 4) a += d[i];
    console.log('COV ' + now_().toFixed(3) + ' ' + P.state + ':' + P.anim.kind + ' ' + (a / 255 | 0));
    requestAnimationFrame(probeLoop);
  };
  requestAnimationFrame(probeLoop);
}
