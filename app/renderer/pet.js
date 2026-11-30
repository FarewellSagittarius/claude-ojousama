// Claude大小姐 renderer: 60 fps canvas, sprite frames + procedural motion
// (breathing, eased blinks, crossfades, walk bob, drag pendulum, gravity + squash on landing).
// If assets/clips/<state>.webm exists (transparent VP9 loop), it replaces the sprite for that state.
'use strict';
const cv = document.getElementById('c');
const ctx = cv.getContext('2d', { willReadFrequently: true });
const W = cv.width, H = cv.height;
const DPR = window.devicePixelRatio || 1;          // crisp on HiDPI laptop screens
cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
cv.style.width = W + 'px'; cv.style.height = H + 'px';
ctx.imageSmoothingQuality = 'high';
// Offscreen layers. Crossfades are done as a premultiplied lerp ('lighter' = add), so where both
// images are opaque the result stays fully opaque -- plain source-over mixing dips to ~75 % alpha
// mid-fade, which showed up as a dark flash on the desktop.
function layerCanvas() { const c = document.createElement('canvas'); c.width = cv.width; c.height = cv.height; return c; }
const layer = layerCanvas(), lg = layer.getContext('2d'); lg.imageSmoothingQuality = 'high';
const snap = layerCanvas(), sg = snap.getContext('2d');
const S = 0.5;                    // 512 px sprites drawn at 256 px
const FOOT = { x: 160, y: 322 };  // where her feet sit in the window
const PIVOT = { x: 160, y: 16 };  // drag pivot (top of head) in the window

const M = pet.manifest();
const img = {};                   // "state/frame" -> HTMLImageElement
const clip = {};                  // state -> HTMLVideoElement
const CM = pet.clipsMeta();       // state -> {scale_vs_sprite, foot:[x,y], size}
for (const [st, d] of Object.entries(M.states)) {
  for (const f of d.frames) { const i = new Image(); i.src = pet.url('sprites/' + f); img[f.replace('.png', '')] = i; }
  if (CM[st] && pet.exists(`clips/${st}.webm`)) {
    const v = document.createElement('video');
    Object.assign(v, { src: pet.url(`clips/${st}.webm`), loop: true, muted: true, playsInline: true });
    v.ready = false;
    const onFrame = () => { v.ready = true; v.requestVideoFrameCallback(onFrame); };
    v.requestVideoFrameCallback(onFrame);
    clip[st] = v;
  }
}
for (const st of Object.keys(CM)) {
  if (clip[st] || !pet.exists(`clips/${st}.webm`)) continue;
  const v = document.createElement('video');
  Object.assign(v, { src: pet.url(`clips/${st}.webm`), loop: true, muted: true, playsInline: true });
  v.ready = false;
  const onFrame = () => { v.ready = true; v.requestVideoFrameCallback(onFrame); };
  v.requestVideoFrameCallback(onFrame);
  clip[st] = v;
}
const has = (k) => !!img[k];
// which clip plays now: walking uses a direction-specific clip (no mirroring: the hair ornament is one-sided)
function clipKey() {
  if (P.mode !== 'ground') return 'drag';
  if (P.state === 'walk') return P.walk.dir < 0 ? 'walk_left' : 'walk_right';
  return P.state;
}
function playClip() {
  const k = clipKey();
  for (const [n, v] of Object.entries(clip)) {
    if (n === k) { if (v.paused) { v.ready = false; v.currentTime = 0; v.play().catch(() => {}); } }
    else if (!v.paused) v.pause();
  }
}

// ---------- helpers ----------
const rand = (a, b) => a + Math.random() * (b - a);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const ease = (x) => x * x * (3 - 2 * x);
function pick(weights) {
  let r = Math.random() * Object.values(weights).reduce((a, b) => a + b, 0);
  for (const [k, w] of Object.entries(weights)) if ((r -= w) <= 0) return k;
  return 'idle';
}

// ---------- state ----------
const P = {
  mode: 'ground',           // ground | drag | fall
  state: 'idle', since: 0, until: rand(8, 14),
  auto: true, lastTouch: performance.now() / 1000,
  prev: null, fade: 1,      // crossfade from previous base image
  blink: { next: rand(2, 5), t: -1 },
  talk: { open: true, next: 0 },
  walk: { dir: -1, phase: 0, x: 0, y: 0 },
  swing: { th: 0, w: 0, lastX: null, lastA: 0, vx: 0, t: 0 },
  fall: { x: 0, y: 0, vy: 0, ground: 0 },
  squash: { v: 1, vel: 0 },
  hop: 0, zz: [],
};

async function setState(st, now = performance.now() / 1000) {
  if (!M.states[st] && st !== 'drag') st = 'idle';
  snapshot(now);
  P.state = st; P.since = now;
  P.until = now + (st === 'walk' ? rand(4, 9) : st === 'sleep' ? 1e9 : rand(7, 15));
  for (const v of Object.values(clip)) v.pause();
  if (st === 'walk') {
    const b = await pet.bounds();
    Object.assign(P.walk, { x: b.win.x, y: b.win.y, minX: b.work.x - 20, maxX: b.work.x + b.work.width - W + 20 });
    if (P.walk.x < b.work.x + 100) P.walk.dir = 1; else if (P.walk.x > b.work.x + b.work.width - W - 100) P.walk.dir = -1;
    else P.walk.dir = Math.random() < 0.5 ? -1 : 1;
  }
  playClip();
}

// which sprite frame is the base for the current moment (without blink overlay)
function baseKey(now) {
  const st = P.mode === 'drag' || P.mode === 'fall' ? 'drag' : P.state;
  if (st === 'walk') {
    const seq = ['step_l', 'open', 'step_r', 'open'];
    return 'walk/' + seq[Math.floor(P.walk.phase) % 4];
  }
  if (st === 'talk') return P.talk.open ? 'talk/open' : 'talk/closed';
  return st + '/open';
}

// blink weight 0..1 with eased close (70 ms) / hold (60 ms) / open (90 ms)
function blinkWeight(now) {
  const b = P.blink;
  if (b.t < 0 && now >= b.next) b.t = now;
  if (b.t < 0) return 0;
  const e = now - b.t;
  if (e < 0.07) return ease(e / 0.07);
  if (e < 0.13) return 1;
  if (e < 0.22) return 1 - ease((e - 0.13) / 0.09);
  b.t = -1; b.next = now + (Math.random() < 0.15 ? 0.25 : rand(2.5, 6));   // sometimes a double blink
  return 0;
}

// ---------- physics / behaviour step ----------
function step(now, dt) {

  // squash spring (critically-ish damped)
  const sq = P.squash; sq.vel += (-(sq.v - 1) * 220 - sq.vel * 16) * dt; sq.v += sq.vel * dt;

  // pendulum: driven by horizontal acceleration of the pivot while dragged/falling
  const sw = P.swing;
  sw.w += (-50 * sw.th - 5 * sw.w - sw.lastA / 260) * dt; sw.th = clamp(sw.th + sw.w * dt, -0.7, 0.7);
  sw.lastA *= 0.6;

  if (P.mode === 'fall') {
    const f = P.fall; f.vy += 2600 * dt; f.y += f.vy * dt;
    if (f.y >= f.ground) {
      f.y = f.ground; pet.moveTo(f.x, f.y); P.mode = 'ground';
      sq.v = clamp(1 - f.vy / 6000, 0.78, 0.95); sq.vel = 0;
      setState(f.vy > 1400 ? 'pout' : 'idle', now);
    } else pet.moveTo(f.x, f.y);
    return;
  }
  if (P.mode !== 'ground') return;

  if (P.state === 'walk') {
    P.walk.phase += dt * 7;                                  // 7 steps/s, 4-frame cycle
    P.walk.x += P.walk.dir * 52 * dt;
    if (P.walk.x < P.walk.minX || P.walk.x > P.walk.maxX) { P.walk.dir *= -1; P.walk.x = clamp(P.walk.x, P.walk.minX, P.walk.maxX); snapshot(now); playClip(); }
    pet.moveTo(P.walk.x, P.walk.y);
  }
  if (P.state === 'talk' && now >= P.talk.next) { P.talk.open = !P.talk.open; P.talk.next = now + rand(0.09, 0.22); }
  if (P.state === 'happy' && !clip.happy) P.hop = Math.max(0, Math.sin((now - P.since) * Math.PI * 2 / 0.9)) * (now - P.since < 2.7 ? 7 : 0);
  else P.hop *= 0.85;
  if (P.state === 'sleep' && Math.random() < dt * 0.7) P.zz.push({ x: 196, y: 120, t: now });

  // autonomous behaviour
  if (P.auto && now > P.until) {
    if (now - P.lastTouch > 180) setState('sleep', now);
    else setState(pick({ idle: 40, walk: 22, think: 14, talk: 6, happy: 6, shy: 5, pout: 4, sad: 3 }), now);
  }
}

// ---------- drawing ----------
function drawFrame(g, source, alpha, now) {
  if (!source || alpha <= 0.001) return;
  if (source instanceof HTMLImageElement && !source.complete) return;
  g.save();
  g.globalAlpha = alpha;
  const hanging = P.mode === 'drag' || P.mode === 'fall';
  if (hanging) {
    // sprite head-top (256,24) hangs from the pivot and swings
    g.translate(PIVOT.x, PIVOT.y);
    g.rotate(P.swing.th);
    g.drawImage(source, -256 * S, -24 * S, 512 * S, 512 * S);
  } else {
    const t = now - P.since;
    const breathe = P.state === 'sleep' ? 0.022 * Math.sin(now * 2 * Math.PI / 4.2) : 0.011 * Math.sin(now * 2 * Math.PI / 3.1);
    const sway = P.state === 'idle' || P.state === 'think' ? 0.012 * Math.sin(now * 2 * Math.PI / 5.3) : 0;
    const bob = P.state === 'walk' ? (source instanceof HTMLVideoElement ? 0 : -Math.abs(Math.sin(P.walk.phase * Math.PI / 2)) * 3.5) : -P.hop;
    const sy = P.squash.v * (1 + breathe), sx = (2 - P.squash.v) * (1 - breathe * 0.4);
    const isClip = source instanceof HTMLVideoElement;
    g.translate(FOOT.x, FOOT.y + bob);
    if (!isClip) g.rotate(sway);
    g.scale(isClip ? 2 - P.squash.v : sx, isClip ? P.squash.v : sy);   // clips carry their own breathing
    if (isClip) {
      const m = CM[clipKey()], k = S / m.scale_vs_sprite;
      g.drawImage(source, -m.foot[0] * k, -m.foot[1] * k, m.size * k, m.size * k);
    } else g.drawImage(source, -256 * S, -500 * S, 512 * S, 512 * S);   // sprite feet anchor (256,500)
  }
  g.restore();
}

function snapshot(now) {
  sg.setTransform(1, 0, 0, 1, 0, 0);
  sg.clearRect(0, 0, snap.width, snap.height);
  sg.drawImage(cv, 0, 0);
  P.fade = 0; P.fadeFrom = now; P.holdUntil = now + 0.6;   // wait (max 0.6 s) for a clip's first frame
}

// draw the current moment (sprite+blink or clip) into the offscreen layer
function composeLayer(now) {
  lg.setTransform(DPR, 0, 0, DPR, 0, 0);
  lg.clearRect(0, 0, W, H);
  lg.globalCompositeOperation = 'source-over';
  const v = clip[clipKey()];
  if (v && v.ready && v.readyState >= 2) { drawFrame(lg, v, 1, now); return true; }
  if (v && now < P.holdUntil) return false;                // clip still starting: keep showing the snapshot
  const key = baseKey(now);
  const blinkKey = key.replace(/\/(open|step_l|step_r)$/, '/blink');
  const bw = P.mode === 'ground' && has(blinkKey) && !/step_/.test(key) ? blinkWeight(now) : 0;
  drawFrame(lg, img[key], 1 - bw, now);
  if (bw > 0) { lg.globalCompositeOperation = 'lighter'; drawFrame(lg, img[blinkKey], bw, now); lg.globalCompositeOperation = 'source-over'; }
  return true;
}

function render(now, dt) {
  const ready = composeLayer(now);
  if (ready && P.fade < 1) P.fade = Math.min(1, P.fade + dt / 0.22);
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
  // sleep Zzz
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.save(); ctx.font = 'bold 18px "Segoe UI", sans-serif'; ctx.fillStyle = '#e07a3a';
  P.zz = P.zz.filter((z) => now - z.t < 2.6);
  for (const z of P.zz) { const e = now - z.t; ctx.globalAlpha = Math.sin(Math.PI * e / 2.6); ctx.fillText('z', z.x + 14 * Math.sin(e * 2), z.y - e * 26); }
  ctx.restore();
}

let last = performance.now() / 1000;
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
});
window.addEventListener('mousedown', (e) => {
  if (e.button !== 0) return;
  down = { x: e.screenX, y: e.screenY, t: performance.now(), ox: e.offsetX, oy: e.offsetY, dragging: false };
});
window.addEventListener('mousemove', (e) => {
  if (!down || down.dragging) return;
  if (Math.hypot(e.screenX - down.x, e.screenY - down.y) > 5) {
    down.dragging = true; snapshot(performance.now() / 1000); P.mode = 'drag'; P.lastTouch = performance.now() / 1000;
    // grab point -> keep her head pivot under the cursor offset
    pet.dragStart(PIVOT.x, PIVOT.y + 6);
    P.swing.lastX = null;
  }
});
window.addEventListener('mouseup', async (e) => {
  if (e.button !== 0 || !down) return;
  const now = performance.now() / 1000;
  P.lastTouch = now;
  if (down.dragging) {
    pet.dragEnd();
    const b = await pet.bounds();
    Object.assign(P.fall, { x: b.win.x, y: b.win.y, vy: 0, ground: b.work.y + b.work.height - H });
    P.mode = 'fall';
  } else if (P.state === 'sleep') {
    setState('pout', now);                         // woken up: a little grumpy
  } else {
    setState(Math.random() < 0.7 ? 'happy' : 'shy', now);
  }
  down = null;
});
window.addEventListener('contextmenu', (e) => { e.preventDefault(); pet.menu(); });

pet.on('drag-pos', (sx) => {
  const sw = P.swing, now = performance.now() / 1000;
  if (sw.lastX !== null) {
    const dt = Math.max(1 / 120, now - sw.t);
    const v = (sx - sw.lastX) / dt;
    sw.lastA = clamp((v - sw.vx) / dt, -60000, 60000); sw.vx = v;
  } else sw.vx = 0;
  sw.lastX = sx; sw.t = now;
});
pet.on('set-state', (st) => { P.mode = 'ground'; P.lastTouch = performance.now() / 1000; setState(st); });
pet.on('auto', (on) => { P.auto = on; });

setState('idle', performance.now() / 1000);
requestAnimationFrame(loop);

// ---------- debug probe: CLAUDE_PET_PROBE="idle,happy,think" cycles states and logs coverage per frame ----------
if (pet.probe) {
  const seq = pet.probe.split(','); let k = 0;
  P.auto = false;
  setInterval(() => { const st = seq[k++ % seq.length]; console.log('SWITCH ' + st); setState(st); }, 1600);
  const probeLoop = () => {
    const d = ctx.getImageData(0, 0, cv.width, cv.height).data;
    let a = 0; for (let i = 3; i < d.length; i += 4) a += d[i];
    console.log('COV ' + (performance.now() / 1000).toFixed(3) + ' ' + P.state + ' ' + (a / 255 | 0));
    requestAnimationFrame(probeLoop);
  };
  requestAnimationFrame(probeLoop);
}
