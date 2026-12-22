// Claude大小姐 renderer (overlay version).
// The window covers the work area and never moves. Her 320x330 canvas is positioned with a CSS
// transform, and every video clip is drawn in *screen space*: clip pixel u lands at originX + u*k,
// where originX only changes at clip boundaries. Walking clips really travel across their canvas, so
// her feet stay exactly where the video model planted them; the canvas just follows her (its own
// offset is compensated in the same frame, so tracking errors never show).
// Loops start/end on the state's keyframe; transitions go keyframe A -> keyframe B.
'use strict';
const cv = document.getElementById('c');
// overall size (12-15, user: tray menu 大小). Everything in the pet canvas is laid out for 100%; the canvas,
// the sprite scale S and the feet / pivot points grow with it, clips follow through kOf (S). The menu
// stores the value in the main process and reloads this page.
const ZOOM = Math.min(1.6, Math.max(0.5, Number(pet.zoom && pet.zoom()) || 1));
cv.width = Math.round(320 * ZOOM); cv.height = Math.round(330 * ZOOM);
const ctx = cv.getContext('2d', { willReadFrequently: true });
const W = cv.width, H = cv.height;
const DPR = window.devicePixelRatio || 1;
cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
cv.style.width = W + 'px'; cv.style.height = H + 'px';
function layerCanvas() { const c = document.createElement('canvas'); c.width = cv.width; c.height = cv.height; return c; }
const layer = layerCanvas(), lg = layer.getContext('2d');
const snap = layerCanvas(), sg = snap.getContext('2d');
for (const g of [ctx, lg, sg]) g.imageSmoothingQuality = 'high';

const S = 0.5 * ZOOM;                          // 512 px sprite canvas drawn at 256 px (at 100%)
const FOOT = { x: 160 * ZOOM, y: 322 * ZOOM };  // feet inside the pet canvas
const PIVOT = { x: 160 * ZOOM, y: 16 * ZOOM };  // drag pivot inside the pet canvas (top of head)

// ---------- assets ----------
const M = pet.manifest(), CM = pet.clipsMeta(), TM = pet.transMeta();
const img = {};
for (const d of Object.values(M.states)) for (const f of d.frames) { const i = new Image(); i.src = pet.url('sprites/' + f); img[f.replace('.png', '')] = i; }
// Seamless loops (12-09): a looping <video> seeks back to 0 at every wrap and the decoder stalls ~25 ms
// (STALL in the probe at every restart: she held the last frame a beat each cycle). Two elements take
// turns instead: the waiting one sits paused on frame 0, already decoded, and starts the moment the
// other ends. Same interface as a plain clip (currentTime, duration, readyState, mt, wraps, ready...).
class LoopVideo {
  // auto = false: a take of a loop with variants. It plays once and reports `ended`; the state machine then
  // swaps it (same take again) or resumes another parked take, so there is no seek at the hand-over either.
  constructor(src, auto = true) {
    this.auto = auto; this.done = false;
    this.els = [0, 1].map(() => {
      const e = document.createElement('video');
      Object.assign(e, { src, loop: false, muted: true, playsInline: true, preload: 'auto' });
      return e;
    });
    this.i = 0; this.loop = true; this.ready = false; this.mt = 0; this.wraps = 0; this.playing = false;
    for (const e of this.els) {
      const onFrame = (_now, md) => {
        if (e === this.front) { this.mt = md.mediaTime; this.ready = true; }
        e.requestVideoFrameCallback(onFrame);
      };
      e.requestVideoFrameCallback(onFrame);
      e.addEventListener('ended', () => { if (e === this.front && this.playing) { if (this.auto) this.swap(); else this.done = true; } });
    }
  }
  get front() { return this.els[this.i]; }
  get back() { return this.els[1 - this.i]; }
  swap() {
    const old = this.front;
    this.i = 1 - this.i; this.wraps++; this.mt = 0; this.done = false;
    this.front.play().catch(() => {});
    old.pause(); try { old.currentTime = 0; } catch (_) {}
  }
  // start from the parked, already decoded frame 0 (no seek, `ready` is not reset)
  resume() {
    this.done = false; this.playing = true; this.mt = 0; this.wraps = 0;
    if (this.front.readyState >= 2) this.ready = true;
    this.back.pause(); this.front.play().catch(() => {});
  }
  park() { this.playing = false; this.done = false; this.i = 0; for (const e of this.els) { e.pause(); try { e.currentTime = 0; } catch (_) {} } }
  get currentTime() { return this.front.currentTime; }
  set currentTime(t) { this.i = 0; for (const e of this.els) { try { e.currentTime = t; } catch (_) {} } this.back.pause(); }
  get duration() { return this.front.duration; }
  get readyState() { return this.front.readyState; }
  get paused() { return !this.playing; }
  get ended() { return this.done; }
  get playbackRate() { return this.els[0].playbackRate; }
  set playbackRate(r) { for (const e of this.els) { e.playbackRate = r; e.defaultPlaybackRate = r; } }
  play() { this.playing = true; this.done = false; this.back.pause(); return this.front.play(); }
  pause() { this.playing = false; for (const e of this.els) e.pause(); }
}
function video(rel, loop) {
  if (loop) return new LoopVideo(pet.url(rel));
  const v = document.createElement('video');
  Object.assign(v, { src: pet.url(rel), loop, muted: true, playsInline: true, preload: 'auto' });
  // mt = media time of the frame actually presented; wraps counts loop restarts (for world travel)
  v.ready = false; v.mt = 0; v.wraps = 0;
  const onFrame = (_now, md) => {
    if (v.ready && md.mediaTime + 0.2 < v.mt) v.wraps++;
    v.mt = md.mediaTime; v.ready = true;
    v.requestVideoFrameCallback(onFrame);
  };
  v.requestVideoFrameCallback(onFrame);
  return v;
}
// loop restarts as seen by the canvas: drawImage can already get the restarted frame 0 before the frame
// callback has counted the wrap, which drew her one stride back for a frame (12-03, 2-cycle strolls)
function wrapsOf(v) { return v.wraps + (v.ready && v.loop && v.currentTime + 0.2 < v.mt ? 1 : 0); }
// normalise metadata: old in-place clips become "world" clips with no travel
function norm(m) {
  if (!m) return m;
  if (m.world) return m;
  const sz = m.size || 640;
  return { ...m, size: [sz, sz], foot0: m.foot || [sz / 2, sz - 30], end_dx: 0, track_x: null };
}
const loops = {}, trans = {};
// Resting loops can come as several takes with the same start/end keyframe ("idle", "idle~2" with variant_of
// "idle"), generated with a set number of blinks each (12-03: blinks are chosen at generation time, never
// edited). One is picked at random (weight) every cycle, so blinks come at natural, irregular times.
const VAR = {};
for (const k of Object.keys(CM)) if (CM[k].variant_of && pet.exists(`clips/${k}.webm`))
  (VAR[CM[k].variant_of] ||= [CM[k].variant_of]).push(k);
for (const k of Object.keys(CM)) if (pet.exists(`clips/${k}.webm`)) {
  CM[k] = norm(CM[k]);
  if (k.startsWith('act_')) { trans[`idle__${k}`] = video(`clips/${k}.webm`, false); TM[`idle__${k}`] = CM[k]; }
  else { const b = CM[k].variant_of || k; loops[k] = VAR[b] ? new LoopVideo(pet.url(`clips/${k}.webm`), false) : video(`clips/${k}.webm`, true); CM[k].state = b; }
}
const baseOf = (k) => (CM[k] && CM[k].variant_of) || k;
function pickVar(k) {
  const ks = VAR[k]; if (!ks) return k;
  let r = Math.random() * ks.reduce((s, x) => s + (CM[x].weight ?? 1), 0);
  for (const x of ks) if ((r -= CM[x].weight ?? 1) <= 0) return x;
  return ks[0];
}
// Walk speed (12-09): the two generated walks cover the ground at different speeds (left 140, right 91.5
// clip px/s at 1x; 1.53x apart). Play left slower and right faster so both stroll at ~113 px/s. The
// figure's travel follows media time (track_x, end_dx per wrap), so the planted boot stays put at any rate.
const RATE = { walk_left: 0.70, walk_right: 1.30 };   // 12-15 w2 left 318 px / 36 fr, w1 right 304 px / 64 fr (was 0.81 / 1.24)
for (const [k, r] of Object.entries(RATE)) if (loops[k]) loops[k].playbackRate = r;
const ACTS = Object.keys(CM).filter((k) => k.startsWith('act_'));
for (const k of Object.keys(TM)) if (pet.exists(`clips/trans/${k}.webm`)) { TM[k] = norm(TM[k]); trans[k] = video(`clips/trans/${k}.webm`, false); }
// the start/stop clips of a walk play at that walk's rate too, or her pace would step at the hand-over (12-10)
for (const [k, r] of Object.entries(RATE)) for (const t of [`idle__${k}`, `${k}__idle`])
  if (trans[t]) { trans[t].playbackRate = r; trans[t].defaultPlaybackRate = r; }
const has = (k) => !!img[k];

// ---------- helpers ----------
const now_ = () => performance.now() / 1000;
const rand = (a, b) => a + Math.random() * (b - a);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const ease = (x) => x * x * (3 - 2 * x);
function pick(w) { let r = Math.random() * Object.values(w).reduce((a, b) => a + b, 0); for (const [k, x] of Object.entries(w)) if ((r -= x) <= 0) return k; return 'idle'; }
const SW = () => window.innerWidth, SH = () => window.innerHeight;
const groundY = () => SH() - 6;

// ---------- state ----------
const P = {
  mode: 'ground',               // ground | drag | fall
  state: 'idle', dir: -1,
  since: 0, until: rand(8, 14),
  auto: true, lastTouch: now_(),
  anim: { kind: 'sprite' },     // {kind:'loop'|'trans', key|name, v, m}
  plan: [], target: null, pending: null, lastT: 0,
  anchorX: 0,                   // screen x of the figure anchor at the start of the current clip
  cx: 0, cy: 0,                 // pet canvas top-left in the window
  fade: 1, fadeDur: 0.22, holdUntil: 0,
  blink: { next: rand(2, 5), t: -1 },
  talk: { open: true, next: 0 },
  walk: { phase: 0 },
  swing: { th: 0, w: 0, lastX: null, lastA: 0, vx: 0, t: 0 },
  fall: { vy: 0 },
  squash: { v: 1, vel: 0 },
  hop: 0, zz: [],
};
const vkey = (st, dir = P.dir) => (st === 'walk' ? (dir < 0 ? 'walk_left' : 'walk_right') : st);
const kOf = (m) => S / m.scale_vs_sprite;
// Display size per state. The state keyframes were drawn with different head sizes (talk/happy +10%,
// sad +18%, sleeping sitting pose almost as tall as standing), so the head visibly grew on every
// idle->talk/happy/sad/sleep change. Shrink those states (most of the head difference, a little of
// the body); transitions ramp from one state's size to the other's, scaled about the feet.
const DISP = { talk: 0.93, happy: 0.923, shy: 0.96, pout: 0.967, sad: 0.874, sleep: 0.886 };
// Clips generated at the unified size can still come out a little off: think (reading) is 1.7% taller than idle
// (its keyframe; 12-13 user: "she grows when she reads"). Same ramp over the transitions in and out.
const BAKED_FIX = {};               // 12-14: think redone on a keyframe at idle size (think_p_00010) -> no fix needed
function bakedFix(a) {
  const m = a.m;
  if (a.kind !== 'trans') return BAKED_FIX[m.state] || 1;
  const [f, t] = String(a.name || '').split('__');
  const d0 = BAKED_FIX[f] || 1, d1 = BAKED_FIX[t] || 1;
  if (d0 === d1) return d0;
  const x = a.v.duration ? Math.min(1, a.v.currentTime / a.v.duration) : 0;
  return d0 + (d1 - d0) * x * x * (3 - 2 * x);
}
function dispOf(a) {
  const m = a.m;
  if (m.disp_baked) return bakedFix(a);                 // generated at the unified size (clip.py KF_SCALE)
  if (!m.from || !m.to) return DISP[m.state] || 1;      // loops; act_* clips have no state -> idle size
  if (m.disp && a.v.duration) {                         // per-frame table from scripts/head_scale.py
    const n = m.disp.length, x = Math.min(n - 1, (a.v.currentTime / a.v.duration) * (n - 1));
    const i = Math.floor(x), f = x - i;
    return m.disp[i] + (m.disp[Math.min(n - 1, i + 1)] - m.disp[i]) * f;
  }
  const d0 = DISP[m.from] || 1, d1 = DISP[m.to] || 1;
  if (d0 === d1) return d0;
  const t = a.v.duration ? Math.min(1, a.v.currentTime / a.v.duration) : 0;
  return d0 + (d1 - d0) * t * t * (3 - 2 * t);
}

// she mostly stays at home: bottom-right by default, or wherever you last put her down
function home() { P.anchorX = SW() - 200; P.homeX = P.anchorX; }
const SLEEP_AFTER = 300;          // s without any touch / Claude activity
// 12-12 (user: "she sleeps too much, no sleeping by day"): she only falls asleep, or dozes off, between 23:00 and 7:00.
const isNight = () => { const h = new Date().getHours(); return h >= 23 || h < 7; };
const AWAY = 120;                 // px from home that counts as 'away'
const AUTO_WALK = false;          // 12-13: no strolls / walking home on her own (tray "散步" still walks)
home();

function snapshot(now, dur = 0.22) {
  sg.setTransform(1, 0, 0, 1, 0, 0);
  sg.clearRect(0, 0, snap.width, snap.height);
  sg.drawImage(cv, 0, 0);
  P.snapCx = P.cx; P.snapCy = P.cy;            // the snapshot stays where it was on screen
  P.fade = 0; P.fadeDur = dur; P.holdUntil = now + 0.6;
}
function stopVideos(except) {
  for (const v of [...Object.values(loops), ...Object.values(trans)]) if (v !== except && !v.paused) v.pause();
}
function startVideo(v) { v.ready = false; v.wraps = 0; v.mt = 0; v.currentTime = 0; v.play().catch(() => {}); stopVideos(v); }

// track offset (clip px) of the figure vs frame 0 at media time t
function trackAt(m, t) {
  if (!m.track_x) return 0;
  const f = clamp(t * m.fps, 0, m.track_x.length - 1), i = Math.floor(f), j = Math.min(i + 1, m.track_x.length - 1);
  return m.track_x[i] + (m.track_x[j] - m.track_x[i]) * (f - i);
}
// where the figure anchor is on screen right now (used to hand over between clips)
function figureX() {
  const a = P.anim;
  if (P.mode !== 'ground' || a.kind === 'sprite' || !a.m) return P.anchorX;
  const k = kOf(a.m);
  return P.anchorX + (a.v.wraps * a.m.end_dx + trackAt(a.m, a.v.mt)) * k;
}

function enterState(st, now = now_(), fadeDur = 0.06) {
  if (pet.snap) console.log('ENTER ' + st);
  P.state = st; P.since = now; P.plan = []; P.target = null; P.pending = null;
  P.until = now + (st === 'idle' ? rand(40, 90) : st === 'sleep' ? 1e9 : st === 'walk' ? rand(8, 16)
    : st === 'think' ? rand(10, 18) : rand(5, 8));
  snapshot(now, fadeDur);
  const key = pickVar(vkey(st)), v = loops[key];
  if (v) { P.anim = { kind: 'loop', key, v, m: CM[key] }; startVideo(v); P.lastT = 0; }
  else { P.anim = { kind: 'sprite' }; stopVideos(); }
}

function route(fromK, toK) {
  if (fromK === toK) return [];
  if (trans[`${fromK}__${toK}`]) return [`${fromK}__${toK}`];
  if (fromK !== 'idle' && toK !== 'idle' && trans[`${fromK}__idle`] && trans[`idle__${toK}`]) return [`${fromK}__idle`, `idle__${toK}`];
  return null;
}

function playNextTrans(now) {
  const name = P.plan.shift();
  if (pet.snap) console.log('TRANS ' + name);
  snapshot(now, 0.06);
  P.anim = { kind: 'trans', name, v: trans[name], m: TM[name] };
  startVideo(trans[name]);
  const nextV = P.plan.length ? trans[P.plan[0]] : P.target && loops[vkey(P.target.st, P.target.dir ?? P.dir)];
  if (nextV && nextV.paused) { try { nextV.currentTime = 0; } catch (_) {} }
}

// hand-over point: the figure's anchor becomes the next clip's frame-0 anchor
function handOver(completedCycles) {
  const a = P.anim;
  if (a.kind === 'sprite' || !a.m) return;
  const k = kOf(a.m);
  P.anchorX += (completedCycles ? a.v.wraps * a.m.end_dx : 0) * k;
}

function request(st, { urgent = false, dir } = {}) {
  const now = now_();
  if (st === 'walk' && dir === undefined) dir = pickWalkDir();
  if (P.mode !== 'ground') { P.state = st; if (dir) P.dir = dir; return; }
  if (P.anim.kind === 'trans') { P.target = { st, dir }; return; }
  const fromK = P.anim.kind === 'loop' ? baseOf(P.anim.key) : vkey(P.state);
  const toK = vkey(st, dir ?? P.dir);
  const path = route(fromK, toK);
  if (path && path.length === 0 && st === P.state) return;
  const go = (atWrap) => {
    if (atWrap) handOver(true); else P.anchorX = figureX();
    if (dir) P.dir = dir;
    if (!path || P.anim.kind !== 'loop') { enterState(st, now_(), 0.22); return; }
    P.plan = path.slice(); P.target = { st, dir }; P.pending = null; playNextTrans(now_());
  };
  if (urgent || P.anim.kind !== 'loop') { snapshot(now, 0.18); go(false); P.fadeDur = 0.18; }
  else P.pending = () => go(true);
}

function pickWalkDir() {
  const x = figureX();
  if (x < 260) return 1;
  if (x > SW() - 260) return -1;
  return Math.random() < 0.5 ? -1 : 1;
}

// ---------- one-shot resting actions (Agent-Musume-style small touches) ----------
// played from the idle loop's wrap (same keyframe on both ends), then straight back to resting
let lastAct = '';
// reactions to Claude Code (claude.js queues them) and timed acts never come up at random
const EVENT_ACTS = new Set(['act_done', 'act_oops']);
function pickAct() {
  const h = new Date().getHours();
  const ok = ACTS.filter((k) => k !== lastAct && !EVENT_ACTS.has(k) && !TIMED[k] &&
    (k !== 'act_doze' || isNight()));
  const k = ok.length ? ok[Math.floor(Math.random() * ok.length)] : '';
  if (k) lastAct = k;
  return k;
}
function playAct(k) {
  const key = `idle__${k}`;
  if (!k || !trans[key] || P.mode !== 'ground' || P.state !== 'idle' || P.anim.kind !== 'loop') return false;
  P.pending = () => { handOver(true); P.plan = [key]; P.target = { st: 'idle' }; P.pending = null; playNextTrans(now_()); };
  return true;
}

// ---------- timed acts (Agent-Musume batch 3): festivals by date, meals by the clock ----------
// each plays at most once a day, then she says one line (talk + bubble); festivals come first
const TOJI = { 2026: '12-22', 2027: '12-22' };                 // 冬至, 国立天文台 暦要項
const md = (d) => String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
const hm = (d) => d.getHours() + d.getMinutes() / 60;
// 節分 = the day before 立春, 中秋の名月 = lunar 8/15 (both from 国立天文台 暦要項; add a line per year)
const SETSUBUN = { 2027: '02-03' }, TSUKIMI = { 2027: '09-15' };
const TIMED = {
  act_newyear: { when: (d) => md(d) >= '01-01' && md(d) <= '01-03' && hm(d) >= 8, say: '新年快乐。今年也一起去看看还没见过的东西吧。' },
  act_toji: { when: (d) => md(d) === (TOJI[d.getFullYear()] || '12-22') && hm(d) >= 9, say: '今天冬至。柚子汤还是汤圆？我两样都要。' },
  act_xmas: { when: (d) => (md(d) === '12-24' && hm(d) >= 17) || md(d) === '12-25', say: '圣诞快乐。礼物只是顺手准备的，别想太多。' },
  act_setsubun: { when: (d) => md(d) === (SETSUBUN[d.getFullYear()] || '02-03') && hm(d) >= 9, say: '今天节分。豆子我备好了，鬼要是敢来，就交给你撒。' },
  act_hanami: { when: (d) => md(d) >= '03-27' && md(d) <= '04-05' && hm(d) >= 10 && hm(d) < 17,
    say: ['樱花开了。待在屏幕前可看不到，出去走走？', '花期就这么几天，错过要等一年。', '我折了一小枝……是地上捡的，别误会。'] },
  act_tanabata: { when: (d) => md(d) === '07-07' && hm(d) >= 9, say: '今天七夕。愿望写好了，内容保密。' },
  act_tsukimi: { when: (d) => md(d) === TSUKIMI[d.getFullYear()] && hm(d) >= 17, say: '今晚中秋。团子分你一半，记得抬头看看月亮。' },
  act_tea: { when: (d) => hm(d) >= 7 && hm(d) < 9.5, say: '早安。一天从一杯红茶开始，才算有格调。' },
  act_lunch: { when: (d) => hm(d) >= 11.75 && hm(d) < 13.5, say: '午饭时间。下午还有好多想看的东西，先吃饱再说。' },
  act_dinner: { when: (d) => hm(d) >= 18 && hm(d) < 20, say: '晚饭时间到了。我先去用餐，你也别拖着。' },
};
const timedPlayed = (() => { try { return JSON.parse(localStorage.getItem('ojousama.timed') || '{}'); } catch { return {}; } })();
function dueTimed() {
  const d = new Date(), day = d.toDateString();
  return Object.keys(TIMED).find((k) => trans[`idle__${k}`] && timedPlayed[k] !== day && TIMED[k].when(d)) || '';
}
function playTimed(k) {
  if (!playAct(k)) return false;
  timedPlayed[k] = new Date().toDateString();
  try { localStorage.setItem('ojousama.timed', JSON.stringify(timedPlayed)); } catch { /* in-memory only */ }
  const say = TIMED[k].say;
  if (say) P.sayNext = Array.isArray(say) ? say[Math.floor(Math.random() * say.length)] : say;
  return true;
}

// ---------- strolls: walk away a little, then walk straight back home ----------
// out: 1-2 gait cycles away from home; back: walk toward home and stop at the cycle boundary that ends
// closest to it (the walk->idle transition's own travel included), so she always ends up where she was.
function startStroll(returning) {
  const x = figureX();
  let dir;
  if (returning) dir = P.homeX > x ? 1 : -1;
  else dir = x < 420 ? 1 : x > SW() - 420 ? -1 : (Math.random() < 0.5 ? -1 : 1);
  P.stroll = { phase: returning ? 'back' : 'out', dir, cycles: Math.random() < 0.35 ? 2 : 1 };
  request('walk', { dir });
}
function strollStep(a) {
  const s = P.stroll, k = kOf(a.m), step = a.m.end_dx * k;
  if (s.phase === 'out' && P.dir === s.dir && a.v.wraps >= s.cycles - 1) {
    s.phase = 'back'; request('walk', { dir: -s.dir });            // turn at the end of this cycle
  } else if (s.phase === 'back' && P.dir === Math.sign(P.homeX - P.anchorX || -s.dir)) {
    const tr = TM[`${vkey('walk')}__idle`], tk = tr ? tr.end_dx * kOf(tr) : 0;
    const endHere = P.anchorX + (a.v.wraps + 1) * step + tk;       // stop after this cycle
    const endNext = endHere + step;                                // ... or one more
    if (Math.abs(endHere - P.homeX) <= Math.abs(endNext - P.homeX)) { s.phase = 'home'; request('idle'); }
  }
}

// ---------- per-frame logic ----------
function step(now, dt) {
  const sq = P.squash; sq.vel += (-(sq.v - 1) * 220 - sq.vel * 16) * dt; sq.v += sq.vel * dt;
  const sw = P.swing;
  sw.w += (-50 * sw.th - 5 * sw.w - sw.lastA / 260) * dt; sw.th = clamp(sw.th + sw.w * dt, -0.7, 0.7); sw.lastA *= 0.6;

  if (P.mode === 'fall') {
    P.fall.vy += 2600 * dt; P.cy += P.fall.vy * dt;
    const landTop = groundY() - FOOT.y;
    if (P.cy >= landTop) {
      P.cy = landTop; P.mode = 'ground'; P.anchorX = P.cx + FOOT.x; P.homeX = P.anchorX; P.stroll = null;
      sq.v = clamp(1 - P.fall.vy / 6000, 0.78, 0.95); sq.vel = 0;
      enterState(P.fall.vy > 1400 ? 'pout' : 'idle', now, 0.2);
    }
    return;
  }
  if (P.mode !== 'ground') return;

  const a = P.anim;
  // Stroll turnaround: the two walk loops each keep their own natural stride (forcing one stride onto
  // the other makes the stance foot slide), so out-and-back would leave a few px of residual (n cycles x
  // stride difference). She shuffles in place while turning anyway, so the residual is absorbed there,
  // eased over the whole turn clip; the walk back then ends exactly at home.
  if (a.kind === 'trans' && P.stroll && P.stroll.phase === 'back' && /^walk_(left|right)__walk_/.test(a.name)) {
    const s = P.stroll;
    if (!s.fix) {
      const back = vkey('walk', -s.dir), mb = CM[back], tb = TM[`${back}__idle`];
      const end = P.anchorX + s.cycles * mb.end_dx * kOf(mb) + (tb ? tb.end_dx * kOf(tb) : 0);
      const dx = P.homeX - end;
      s.fix = { base: P.anchorX, dx: Math.abs(dx) <= 40 ? dx : 0 };
    }
    P.anchorX = s.fix.base + s.fix.dx * ease(clamp(a.v.mt / (a.m.frames / a.m.fps), 0, 1));
    if (a.v.ended) P.anchorX = s.fix.base + s.fix.dx;
  }
  if (a.kind === 'trans' && a.v.ended) {
    P.anchorX += a.m.end_dx * kOf(a.m);            // the end keyframe sits end_dx further on
    if (P.plan.length) playNextTrans(now);
    else {
      const t = P.target || { st: P.state }; if (t.dir) P.dir = t.dir;
      // the target may have changed while this clip played (e.g. asked to stand up during idle->sleep):
      // route from where this clip actually ends, else she would pop from its end pose into the target loop
      const endK = /^idle__act_/.test(a.name) ? 'idle' : a.name.split('__')[1];
      const path = endK ? route(endK, vkey(t.st, t.dir ?? P.dir)) : null;
      if (path && path.length) { if (pet.snap) console.log('REROUTE ' + endK + ' -> ' + t.st); P.plan = path.slice(); P.target = t; playNextTrans(now); }
      else enterState(t.st, now);
    }
    return;
  }
  // a loop with variants plays each take once: at its end pick the next take (this is the wrap / hand-over point)
  if (a.kind === 'loop' && VAR[baseOf(a.key)] && a.v.ended) {
    if (P.pending) { const f = P.pending; P.pending = null; P.pendingT = undefined; P.pendingW = undefined; f(); return; }
    const key = pickVar(baseOf(a.key));
    // seamless hand-over (12-11): startVideo() would seek + wait for a decoded frame (a held frame at every
    // wrap). Same take again: its second element is parked on frame 0. Another take: it is parked there too.
    const nv = loops[key];
    if (nv === a.v) nv.swap();
    else { nv.resume(); a.v.park(); }
    P.anim = { kind: 'loop', key, v: nv, m: CM[key] }; P.lastT = 0;
    if (pet.snap) console.log('CYCLE ' + key);
    return;
  }
  // hand-over points: the wrap, and (blink-edited long loops, scripts/blinks.py) every keys_at time where the
  // loop shows the keyframe pose again, so she doesn't wait up to 16 s to start an action
  const kt = a.kind === 'loop' && a.m && a.m.keys_at;
  const atKey = kt && P.pending && P.pendingT !== undefined && a.v.mt >= P.pendingT &&
    kt.some((k) => k > 0 && P.pendingT < k && a.v.mt >= k);
  if (a.kind === 'loop' && P.pending && (a.v.wraps > (P.pendingW ?? a.v.wraps) || atKey)) {
    const f = P.pending; P.pending = null; P.pendingT = undefined; f(); return;
  }
  if (a.kind === 'loop' && P.pending && P.pendingW === undefined) P.pendingW = a.v.wraps;
  if (a.kind === 'loop' && P.pending) P.pendingT = a.v.mt;
  if (!P.pending) { P.pendingW = undefined; P.pendingT = undefined; }

  // walking: turn around before the next cycle would carry her off screen (decided at the cycle wrap)
  if (P.state === 'walk' && a.kind === 'loop' && a.m.world && !P.pending && P.stroll) strollStep(a);
  else if (P.state === 'walk' && a.kind === 'loop' && a.m.world && !P.pending) {
    const next = P.anchorX + (a.v.wraps + 2) * a.m.end_dx * kOf(a.m);
    if (next < 120 || next > SW() - 120) request('walk', { dir: -P.dir });
  }
  if (P.state === 'walk' && a.kind === 'sprite') {
    P.walk.phase += dt * 7; P.anchorX += P.dir * 46 * dt;
    if (P.anchorX < 140 || P.anchorX > SW() - 140) P.dir *= -1;
  }
  if (P.state === 'talk' && now >= P.talk.next) { P.talk.open = !P.talk.open; P.talk.next = now + rand(0.09, 0.22); }
  P.hop = P.state === 'happy' && a.kind === 'sprite' && now - P.since < 2.7 ? Math.max(0, Math.sin((now - P.since) * Math.PI * 2 / 0.9)) * 7 : P.hop * 0.85;
  if (P.state === 'sleep' && a.kind !== 'trans' && Math.random() < dt * 0.7) P.zz.push({ x: 196 * ZOOM, y: 120 * ZOOM, t: now });

  if (P.sayUntil && now > P.sayUntil) { if (P.state !== 'talk') P.sayNext = null; P.sayUntil = 0; }   // a poke answer a minute late is odd
  // something asked for a one-shot action (finished turn, error): play it once she is back to resting
  if (P.queueAct && P.mode === 'ground' && P.state === 'idle' && a.kind === 'loop' && !P.pending) {
    const k = P.queueAct; P.queueAct = null;
    if (!playAct(k) && P.queueFallback) request(P.queueFallback, { urgent: true });
    P.queueFallback = null;
  } else if (P.sayNext && !quiet(now) && P.mode === 'ground' && P.state === 'idle' && a.kind === 'loop' && !P.pending && !P.queueAct) {
    request('talk');                                  // claude.js picks up P.sayNext as her line
  }
  // a stroll interrupted by something else (Claude, a click...) is dropped; she walks home later if needed
  if (P.stroll && P.state !== 'walk' && P.stroll.phase !== 'home' && !P.pending && a.kind !== 'trans') P.stroll = null;
  // Claude Code sessions (claude.js) take priority over free behaviour while they are working / need you
  const cw = typeof claudeState === 'function' ? claudeState() : null;
  // morning: she fell asleep on her own during the night -> gets up at 7 (sleep has no time limit of its own).
  // A sleep you picked from the tray menu is left alone.
  if (P.autoSleep && P.state === 'sleep' && !isNight() && !P.pending && a.kind !== 'trans') {
    P.autoSleep = false; P.lastTouch = now; request('idle');
  }
  if (P.state !== 'sleep' && a.kind !== 'trans' && !P.pending) P.autoSleep = false;
  if (cw) {
    if (now > P.until && !P.pending && a.kind !== 'trans') { if (P.state !== cw) request(cw); else P.until = now + rand(5, 10); }
  } else if (P.auto && now > P.until && !P.pending && a.kind !== 'trans' && !P.stroll) {
    const tk = dueTimed();
    if (tk && P.state === 'sleep') P.lastTouch = now;           // meal time / festival: she wakes up for it
    if (now - P.lastTouch > SLEEP_AFTER && isNight()) { P.autoSleep = true; request('sleep'); }   // 12-12: never by day
    else if (P.state !== 'idle') request('idle');               // every action comes back to resting
    // 12-13 (user): walking never starts by itself for now (the walk clips don't look good enough yet).
    // Moved away from home: that spot becomes home. Walking from the tray menu still works.
    else if (Math.abs(figureX() - P.homeX) > AWAY) { if (AUTO_WALK) startStroll(true); else P.homeX = figureX(); }
    else if (quiet(now)) P.until = now + rand(20, 40);         // 12-21 tray 安静: she just rests (Claude still moves her)
    else if (tk && Math.random() < 0.35 && playTimed(tk)) { /* meal / festival */ }
    else {
      const next = pick({ rest: 32, act: ACTS.length ? 15 : 0, stroll: AUTO_WALK ? 14 : 0, think: 14, happy: 6, shy: 6, talk: 6, pout: 3, sad: 3 });
      if (next === 'rest') P.until = now + rand(30, 60);
      else if (next === 'act') { if (!playAct(pickAct())) P.until = now + rand(20, 40); }
      else if (next === 'stroll') startStroll(false);
      else request(next);
    }
  }
  if (P.stroll && P.stroll.phase === 'home' && P.state === 'idle' && a.kind === 'loop') { P.stroll = null; P.until = now + rand(40, 90); }
}

// ---------- placement + drawing ----------
// choose the canvas position for this frame (integer px), then draw clips compensated for it
function place(now) {
  if (P.mode === 'drag' || P.mode === 'fall') return;          // set by the mouse / gravity
  const a = P.anim;
  let fx = P.anchorX;
  if ((a.kind === 'loop' || a.kind === 'trans') && a.m && a.v.ready) fx = figureX();
  P.cx = Math.round(fx - FOOT.x);
  P.cy = Math.round(groundY() - FOOT.y);
}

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

function drawSprite(g, source, alpha, now) {
  if (!source || alpha <= 0.001 || !source.complete) return;
  g.save(); g.globalAlpha = alpha;
  if (P.mode !== 'ground') {
    g.translate(PIVOT.x, PIVOT.y); g.rotate(P.swing.th);
    g.drawImage(source, -256 * S, -24 * S, 512 * S, 512 * S);
  } else {
    const breathe = P.state === 'sleep' ? 0.022 * Math.sin(now * 2 * Math.PI / 4.2) : 0.011 * Math.sin(now * 2 * Math.PI / 3.1);
    const bob = P.state === 'walk' ? -Math.abs(Math.sin(P.walk.phase * Math.PI / 2)) * 3.5 : -P.hop;
    g.translate(FOOT.x, FOOT.y + bob);
    g.scale((2 - P.squash.v) * (1 - breathe * 0.4), P.squash.v * (1 + breathe));
    g.drawImage(source, -256 * S, -500 * S, 512 * S, 512 * S);
  }
  g.restore();
}

// a clip frame in screen space: clip pixel u -> anchorX + (u - foot0x + wraps*end_dx)*k
function drawClip(g, a) {
  const m = a.m, k = kOf(m) * dispOf(a);
  const originX = P.anchorX + (wrapsOf(a.v) * m.end_dx - m.foot0[0]) * k;
  const originY = groundY() - m.foot0[1] * k;
  g.save();
  // landing squash around the feet (in canvas coordinates)
  g.translate(FOOT.x, FOOT.y); g.scale(2 - P.squash.v, P.squash.v); g.translate(-FOOT.x, -FOOT.y);
  g.drawImage(a.v.front || a.v, originX - P.cx, originY - P.cy, m.size[0] * k, m.size[1] * k);
  g.restore();
  if (pet.snap) {        // debug: any sudden change of where/how big the clip is drawn
    const r = [originX, originY, m.size[0] * k, a.v];
    if (lastRect && lastRect[3] === a.v && (Math.abs(r[2] - lastRect[2]) > 4 || Math.abs(r[0] - lastRect[0]) > 6 || Math.abs(r[1] - lastRect[1]) > 6))
      console.log(`JUMP ${a.name || P.state} x${(r[0] - lastRect[0]).toFixed(1)} y${(r[1] - lastRect[1]).toFixed(1)} w${(r[2] - lastRect[2]).toFixed(1)}`);
    lastRect = r;
  }
}

let lastRect = null;
function composeLayer(now) {
  const a = P.anim;
  if (P.mode === 'ground' && (a.kind === 'loop' || a.kind === 'trans')) {
    // a clip that isn't decodable yet (start / seek / decoder stall): keep showing the last frame.
    // Falling back to the old still sprites here made her jump in size and pose for a moment.
    if (!(a.v.ready && a.v.readyState >= 2)) { if (pet.snap && now > P.holdUntil) console.log('STALL ' + (a.name || a.key || P.state)); return false; }
    lg.setTransform(DPR, 0, 0, DPR, 0, 0);
    lg.clearRect(0, 0, W, H);
    lg.globalCompositeOperation = 'source-over';
    drawClip(lg, a);
    return true;
  }
  lg.setTransform(DPR, 0, 0, DPR, 0, 0);
  lg.clearRect(0, 0, W, H);
  lg.globalCompositeOperation = 'source-over';
  if (pet.snap && P.mode === 'ground') console.log('SPRITE ' + P.state);
  const key = baseKey();
  const blinkKey = key.replace(/\/(open|step_l|step_r)$/, '/blink');
  const bw = P.mode === 'ground' && has(blinkKey) && !/step_/.test(key) ? blinkWeight(now) : 0;
  drawSprite(lg, img[key], 1 - bw, now);
  if (bw > 0) { lg.globalCompositeOperation = 'lighter'; drawSprite(lg, img[blinkKey], bw, now); lg.globalCompositeOperation = 'source-over'; }
  return true;
}

function render(now, dt) {
  place(now);
  const ready = composeLayer(now);
  if (ready && P.fade < 1) P.fade = Math.min(1, P.fade + dt / P.fadeDur);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, cv.width, cv.height);
  if (P.fade < 1) {
    const e = ease(P.fade);
    // the snapshot keeps its old screen position even if the canvas moved since
    ctx.globalAlpha = 1 - e; ctx.globalCompositeOperation = 'source-over';
    ctx.drawImage(snap, Math.round((P.snapCx - P.cx) * DPR), Math.round((P.snapCy - P.cy) * DPR));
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
  cv.style.transform = `translate(${P.cx}px, ${P.cy}px)`;
}

let last = now_();
function loop(ms) {
  const now = ms / 1000, dt = Math.min(0.05, now - last); last = now;
  if (!P.hidden) { step(now, dt); render(now, dt); }     // hidden: nothing moves, nothing decodes
  requestAnimationFrame(loop);
}

// ---------- input (the overlay forwards mouse moves; we only grab the mouse over her pixels) ----------
let over = false, down = null;
function opaqueAt(x, y) {
  const lx = x - P.cx, ly = y - P.cy;
  if (lx < 0 || ly < 0 || lx >= W || ly >= H) return false;
  return ctx.getImageData(Math.floor(lx * DPR), Math.floor(ly * DPR), 1, 1).data[3] > 24;
}
window.addEventListener('mousemove', (e) => {
  if (P.mode === 'drag') {
    const now = now_(), sw = P.swing;
    if (sw.lastX !== null) { const dtt = Math.max(1 / 240, now - sw.t), v = (e.clientX - sw.lastX) / dtt; sw.lastA = clamp((v - sw.vx) / dtt, -60000, 60000); sw.vx = v; }
    sw.lastX = e.clientX; sw.t = now;
    P.cx = Math.round(e.clientX - PIVOT.x); P.cy = Math.round(e.clientY - PIVOT.y - 6);
    return;
  }
  const o = opaqueAt(e.clientX, e.clientY) || (typeof overBubble === 'function' && overBubble(e.clientX, e.clientY));
  if (o !== over) { over = o; pet.hit(o); }
  if (down && !down.dragging && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 5) {
    down.dragging = true;
    const now = now_();
    snapshot(now, 0.15); stopVideos();
    P.mode = 'drag'; P.plan = []; P.pending = null; P.lastTouch = now;
    P.swing.lastX = null; P.swing.vx = 0;
    P.cx = Math.round(e.clientX - PIVOT.x); P.cy = Math.round(e.clientY - PIVOT.y - 6);
  }
});
window.addEventListener('mousedown', (e) => { if (e.button === 0) down = { x: e.clientX, y: e.clientY, dragging: false }; });
window.addEventListener('mouseup', (e) => {
  if (e.button !== 0 || !down) return;
  const now = now_();
  P.lastTouch = now;
  if (!down.dragging && typeof claudeSeenAll === 'function') claudeSeenAll();
  P.stroll = null;
  if (down.dragging) { P.mode = 'fall'; P.fall.vy = 0; }
  else if (P.state === 'sleep') request('pout', { urgent: true });
  else clickReaction(now);
  down = null;
});
// 12-21: click reactions take turns (never the same one twice in a row) and include a few one-shot acts;
// poking her four times within 8 s gets a pout and a word about it once she is back to resting.
const CLICK = { happy: 3, shy: 2, act_flower: 1, act_peek: 1, act_hmph: 1 };
const POKE_LINES = ['戳够了没有？本小姐又不是玩具。', '一直戳我做什么，有话直说。', '再戳就不理你了。'];
const pokes = []; let lastClick = '';
function clickReaction(now) {
  pokes.push(now); while (pokes.length && now - pokes[0] > 8) pokes.shift();
  if (pokes.length >= 4) {
    pokes.length = 0; lastClick = 'pout';
    P.sayNext = POKE_LINES[Math.floor(Math.random() * POKE_LINES.length)]; P.sayUntil = now + 60;   // stale later
    return request('pout', { urgent: true });
  }
  const canAct = P.mode === 'ground' && P.state === 'idle' && P.anim.kind === 'loop';
  const opts = Object.fromEntries(Object.entries(CLICK).filter(([k]) => k !== lastClick &&
    (!k.startsWith('act_') || (canAct && trans[`idle__${k}`]))));
  const k = pick(opts);
  lastClick = k;
  if (k.startsWith('act_')) { if (playActNow(k)) return; lastClick = 'happy'; return request('happy', { urgent: true }); }
  request(k, { urgent: true });
}
// a click wants an answer now, not at the idle loop's next wrap: cross-fade into the act like an urgent request
function playActNow(k) {
  const key = `idle__${k}`;
  if (!trans[key] || P.mode !== 'ground' || P.state !== 'idle' || P.anim.kind !== 'loop') return false;
  const now = now_();
  snapshot(now, 0.18); P.anchorX = figureX();
  P.plan = [key]; P.target = { st: 'idle' }; P.pending = null; playNextTrans(now); P.fadeDur = 0.18;
  return true;
}
// tray 安静 30 分钟 (12-21): no free behaviour, no chatter or timed acts; Claude poses, bubbles and approvals stay
P.quietUntil = 0;
const quiet = (now = now_()) => Date.now() < P.quietUntil;
pet.on('quiet', (until) => { P.quietUntil = until || 0; if (quiet() && !P.pending && P.mode === 'ground' && P.state !== 'idle' && !(typeof claudeState === 'function' && claudeState())) request('idle'); });
window.addEventListener('contextmenu', (e) => { e.preventDefault(); pet.menu(); });
pet.on('set-state', (st) => { P.lastTouch = now_(); P.stroll = null; if (P.mode === 'ground') request(st, { urgent: true }); });
pet.on('auto', (on) => { P.auto = on; });
pet.on('home', () => { if (P.mode === 'ground') { home(); enterState('idle', now_(), 0.3); } });
// hidden: stop decoding video; shown again: pick up standing where she was (a half-played transition would pop)
pet.on('visible', (on) => {
  if (!on) { P.hidden = true; stopVideos(); return; }
  if (!P.hidden) return;
  P.hidden = false; P.stroll = null;
  if (P.mode === 'ground') enterState(P.state === 'walk' ? 'idle' : P.state, now_(), 0.25);
});

enterState('idle', now_(), 0.4);
requestAnimationFrame(loop);

// ---------- debug probe ----------
if (pet.probe === 'acts') {
  // play every action once, back to back, logging coverage (flash check) like the normal probe
  P.auto = false; let n = 0;
  setInterval(() => { if (!P.pending && P.state === 'idle' && P.anim.kind === 'loop' && n < ACTS.length) { console.log('ACT ' + ACTS[n]); playAct(ACTS[n++]); } }, 1000);
  const cov = () => { const d = ctx.getImageData(0, 0, cv.width, cv.height).data; let s = 0; for (let i = 3; i < d.length; i += 4) s += d[i];
    console.log('COV ' + now_().toFixed(3) + ' ' + P.state + ':' + P.anim.kind + ' ' + (s / 255 | 0) + ' cx=' + P.cx + ' fx=' + figureX().toFixed(1)); requestAnimationFrame(cov); };
  requestAnimationFrame(cov);
} else if (pet.probe.startsWith('lum')) {
  // brightness of what is actually on screen, every frame: catches dips at hand-overs that the clip files don't have
  // CLAUDE_PET_PROBE=lum (every act once) or lum:think,idle,talk,idle (state switches, non-urgent, 7 s apart)
  P.auto = false; let n = 0;
  const seq = pet.probe.includes(':') ? pet.probe.split(':')[1].split(',') : null;
  const W709 = [0.2126, 0.7152, 0.0722];
  const lum = () => {
    const d = ctx.getImageData(0, 0, cv.width, cv.height).data; let s = 0, a = 0, c = 0, hs = 0, hc = 0;
    for (let i = 0; i < d.length; i += 16) {
      const al = d[i + 3], r = d[i], g = d[i + 1], b = d[i + 2];
      if (al > 230) {
        const y = r * W709[0] + g * W709[1] + b * W709[2]; s += y; c++;
        if (r > g && g > b && r > 150 && g - b > 25 && (r - b) / r > 0.55) { hs += y; hc++; }   // her hair: same material in every pose
      }
      a += al;
    }
    console.log('LUM ' + now_().toFixed(3) + ' ' + P.state + ':' + P.anim.kind + ':' + (P.anim.name || P.anim.key || '') +
      ' t=' + (P.anim.v ? P.anim.v.currentTime.toFixed(3) : '-') + ' Y=' + (c ? (s / c).toFixed(2) : 'nan') + ' A=' + (a / (d.length / 16) | 0) +
      ' fade=' + P.fade.toFixed(2) + ' HY=' + (hc ? (hs / hc).toFixed(2) : 'nan'));
    requestAnimationFrame(lum);
  };
  requestAnimationFrame(lum);
  if (seq) setInterval(() => { if (n < seq.length) { const s = seq[n++]; console.log('SWITCH ' + s); if (s.startsWith('act_')) playAct(s); else request(s); } }, 7000);
  else setInterval(() => { if (!P.pending && P.state === 'idle' && P.anim.kind === 'loop' && n < ACTS.length) { console.log('ACT ' + ACTS[n]); playAct(ACTS[n++]); } }, 9000);
} else if (pet.probe === 'click') {
  // 12-21 click-reaction / quiet test: 4 slow clicks, 4 fast pokes, then 安静 for 40 s with free behaviour forced due
  if (pet.snap) setTimeout(() => console.log('ACTNOW ' + playActNow('act_peek')), 2500);
  const at = [12, 21, 30, 39, 48, 57, 57.8, 58.6, 59.4];
  at.forEach((t) => setTimeout(() => { console.log('CLICK ' + P.state + ':' + P.anim.kind); clickReaction(now_()); }, t * 1000));
  setTimeout(() => { P.quietUntil = Date.now() + 30000; console.log('QUIET on, sayNext=' + P.sayNext); }, 61000);
  setInterval(() => { if (quiet()) { P.until = 0; console.log('QUIETCHK ' + P.state + ' sayNext=' + (P.sayNext || '-')); } }, 5000);
  setTimeout(() => console.log('QUIET over, sayNext=' + (P.sayNext || '-')), 92000);
} else if (pet.probe === 'stroll') {
  // stroll test: walk out and back three times, log where she stands vs home
  P.auto = false; let n = 0;
  P.anchorX = P.homeX = Math.round(SW() / 2);
  setInterval(() => console.log('POS ' + now_().toFixed(2) + ' ' + P.state + ':' + P.anim.kind + ' fx=' + figureX().toFixed(1) + ' home=' + P.homeX + ' phase=' + (P.stroll ? P.stroll.phase : '-')), 250);
  setInterval(() => { if (!P.stroll && P.state === 'idle' && P.anim.kind === 'loop' && n < 4) { n++; startStroll(false); if (n % 2 === 0) P.stroll.cycles = 2; console.log('STROLL ' + n + ' dir=' + P.stroll.dir + ' cycles=' + P.stroll.cycles); } }, 1000);
  // where the figure really is on screen, every rendered frame (centre of the opaque columns): catches one-frame teleports
  const fig = () => {
    const d = ctx.getImageData(0, 0, cv.width, cv.height).data, w = cv.width; let x0 = -1, x1 = -1;
    for (let x = 0; x < w; x += 2) { let on = false; for (let y = 0; y < cv.height; y += 6) if (d[(y * w + x) * 4 + 3] > 128) { on = true; break; } if (on) { if (x0 < 0) x0 = x; x1 = x; } }
    if (x0 >= 0) console.log('FIG ' + now_().toFixed(3) + ' ' + P.state + ':' + P.anim.kind + ' x=' + (P.cx + (x0 + x1) / 2 / DPR).toFixed(1) + ' w=' + (P.anim.v ? P.anim.v.wraps : '-') + ' t=' + (P.anim.v ? P.anim.v.currentTime.toFixed(3) : '-'));
    requestAnimationFrame(fig);
  };
  requestAnimationFrame(fig);
} else if (pet.probe) {
  const seq = pet.probe.split(','); let k = 0;
  P.auto = false;
  setInterval(() => { const st = seq[k++ % seq.length]; console.log('SWITCH ' + st); request(st, { urgent: !st.endsWith('~') }); }, 3000);
  const probeLoop = () => {
    const d = ctx.getImageData(0, 0, cv.width, cv.height).data;
    let a = 0; for (let i = 3; i < d.length; i += 4) a += d[i];
    const an = P.anim;
    console.log('COV ' + now_().toFixed(3) + ' ' + P.state + ':' + an.kind + ' ' + (a / 255 | 0) + ' cx=' + P.cx + ' fx=' + figureX().toFixed(1) + ' w=' + (an.v ? an.v.wraps : '-') + ' mt=' + (an.v ? an.v.mt.toFixed(3) : '-'));
    requestAnimationFrame(probeLoop);
  };
  requestAnimationFrame(probeLoop);
}
