/* IB Store — promo reel (1080x1920, 30fps)
 * Every animation lives on one paused GSAP timeline that is driven by
 * window.__seek(t), so any frame can be rendered deterministically.
 * Word timings come from assets/voice_words.json (Whisper large-v3).
 */
gsap.registerPlugin(DrawSVGPlugin, CustomEase);

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const tl = gsap.timeline({ paused: true, defaults: { ease: 'expo.out', duration: 0.6 } });
const hooks = [];            // functions of absolute time, run after every seek
const SFX = [];              // sound-design cue list, exported for the audio mixer
const sfx = (t, type, gain = 1) => SFX.push({ t: +t.toFixed(3), type, gain });
const DURATION = 39.0;
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const lerp = (a, b, p) => a + (b - a) * p;
const easeOut3 = p => 1 - Math.pow(1 - p, 3);
function rng(seed) { return () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
CustomEase.create('snap', 'M0,0 C0.12,0.72 0.18,1 1,1');
CustomEase.create('swift', 'M0,0 C0.6,0 0.1,1 1,1');

/* ------------------------------------------------------------------ icons */
const ICON = {
  search: '<circle cx="11" cy="11" r="7"/><path d="M20.5 20.5l-4-4"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  cart: '<circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"/>',
  home: '<path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
  orders: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z"/><path d="M14 2v5h5M8 13h8M8 17h8"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7"/>',
  check2: '<path d="M2 12.5l4.5 4.5L15 7.5"/><path d="M10.5 16.5l.5.5L20.5 7.5"/>',
  zap: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  up: '<path d="M12 19V5M5 12l7-7 7 7"/>',
  go: '<path d="M7 17L17 7M8 7h9v9"/>',
  clock: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5M9 2h6"/>',
  pad: '<path d="M6 11h4M8 9v4M15 12h.01M18 10h.01"/><path d="M17.32 5H6.68a4 4 0 0 0-3.98 3.59l-.9 8.06A2.5 2.5 0 0 0 6.29 19l2.2-2.2A3 3 0 0 1 10.6 16h2.8a3 3 0 0 1 2.12.88l2.2 2.2a2.5 2.5 0 0 0 4.48-2.35l-.9-8.06A4 4 0 0 0 17.32 5z"/>',
  globe: '<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
  tag: '<path d="M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2.4 2.4 0 0 0 3.4 0l6.6-6.6a2.4 2.4 0 0 0 0-3.4z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
  chat: '<path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 8.6 8.6 0 0 1-3.8-.9L3 21l1.9-5.2A8.4 8.4 0 0 1 12 3a8.4 8.4 0 0 1 9 8.5z"/>',
};
const icon = (n, s, c = 'currentColor', w = 2) =>
  `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" style="display:block;flex:none">${ICON[n]}</svg>`;

/* ---------------------------------------- brand-free category art (original)
 * Gradient app-style tiles with a white glyph — used everywhere a product
 * would otherwise show a third-party logo. */
Object.assign(ICON, {
  playf: '<path d="M9 6.2v11.6c0 .8.9 1.3 1.6.8l8.6-5.8c.6-.4.6-1.2 0-1.6L10.6 5.4C9.9 4.9 9 5.4 9 6.2z" fill="#fff" stroke="none"/>',
  tv: '<rect x="3" y="6" width="18" height="12" rx="2.2"/><path d="M8.5 21h7M9 2.5l3 3.5 3-3.5"/>',
  scissors: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4L8.1 15.9M14.5 14.5L20 20M8.1 8.1L12 12"/>',
  music: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
  pen: '<path d="M12 19l7-7 3 3-7 7-3-3z"/><path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/><path d="M2 2l7.6 7.6"/><circle cx="11" cy="11" r="2"/>',
  sparkle: '<path d="M12 2.8l2.1 6.1 6.1 2.1-6.1 2.1-2.1 6.1-2.1-6.1L3.8 11l6.1-2.1z"/><path d="M19 17.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/>',
  cap: '<path d="M22 9.5L12 4.5 2 9.5l10 5 10-5z"/><path d="M6 11.5v5c3.2 2.6 8.8 2.6 12 0v-5"/><path d="M22 9.5v6"/>',
  cloud: '<path d="M17.5 19H9a7 7 0 1 1 6.7-9h1.8a4.5 4.5 0 1 1 0 9z"/>',
  shield2: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  monitor: '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
  book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V2H6.5A2.5 2.5 0 0 0 4 4.5z"/><path d="M6.5 17H20v5H6.5A2.5 2.5 0 0 1 4 19.5"/>',
  camera: '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3z"/><circle cx="12" cy="13" r="3.2"/>',
  headphones: '<path d="M3 18v-6a9 9 0 0 1 18 0v6"/><path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"/>',
});
const CAT = {
  movies: { ic: 'playf', g: ['#8E74FF', '#4A2ED3'] }, series: { ic: 'tv', g: ['#34D3C0', '#0C766D'] },
  video: { ic: 'scissors', g: ['#4A4954', '#121116'] }, lang: { ic: 'globe', g: ['#FCC24A', '#D97706'] },
  music: { ic: 'music', g: ['#F577B9', '#BE185D'] }, games: { ic: 'pad', g: ['#63A8FF', '#1D4ED8'] },
  online: { ic: 'pad', g: ['#C084FC', '#7E22CE'] }, design: { ic: 'pen', g: ['#FF9A4D', '#C2410C'] },
  ai: { ic: 'sparkle', g: ['#A98BFF', '#0EA5E9'] }, edu: { ic: 'cap', g: ['#47C1FA', '#0369A1'] },
  cloud: { ic: 'cloud', g: ['#9CC9FF', '#3B82F6'] }, vpn: { ic: 'shield2', g: ['#9AA6B8', '#334155'] },
  photo: { ic: 'camera', g: ['#FDA0B0', '#E11D48'] }, audio: { ic: 'headphones', g: ['#C9B8FF', '#7C3AED'] },
  pc: { ic: 'monitor', g: ['#4A4954', '#121116'] }, book: { ic: 'book', g: ['#E8B07A', '#9A5B1E'] },
};
const catArt = k => `<div class="cat" style="background:linear-gradient(140deg,${CAT[k].g[0]},${CAT[k].g[1]})"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICON[CAT[k].ic]}</svg></div>`;
const glyph = (k, s) => icon(CAT[k].ic, s, '#fff', 2.2);
const catBg = k => `background:linear-gradient(140deg,${CAT[k].g[0]},${CAT[k].g[1]})`;

/* IB mark, rebuilt from the store logo (uniform 125-unit strokes) */
const MARK = '<svg class="mark" viewBox="0 0 1127 875"><path class="mi" d="M62.5 0V875"/>' +
  '<path class="mb1" d="M313.5 437.5V62.5H876A62.5 62.5 0 0 1 938.5 125V437.5"/>' +
  '<path class="mb2" d="M313.5 437.5H1002A62.5 62.5 0 0 1 1064.5 500V750A62.5 62.5 0 0 1 1002 812.5H313.5V437.5"/></svg>';
$$('.ib').forEach(el => { el.innerHTML = MARK; });

/* ------------------------------------------------------------- utilities */
function split(el) {
  const words = el.textContent.trim().split(/\s+/);
  el.innerHTML = words.map(w => `<span class="wm"><span class="w">${w}</span></span>`).join(' ');
  return $$('.w', el);
}
// hidden words sit 135% outside their mask so tall Arabic dots never peek through
function rise(ws, t, o = {}) {
  tl.fromTo(ws, { yPercent: 135 }, { yPercent: 0, duration: o.d ?? 0.75, ease: o.ease ?? 'expo.out', stagger: o.st ?? 0 }, t);
}
function sink(ws, t, o = {}) {
  tl.to(ws, { yPercent: -135, duration: o.d ?? 0.42, ease: o.ease ?? 'power3.in', stagger: o.st ?? 0 }, t);
}
/** reveal words one by one at the spoken times */
function speak(ws, times, o = {}) { ws.forEach((w, i) => rise(w, times[i] - (o.lead ?? 0.06), o)); }
function show(sel, tIn, tOut) {
  const el = typeof sel === 'string' ? $(sel) : sel;
  gsap.set(el, { autoAlpha: 0 });
  tl.set(el, { autoAlpha: 1 }, tIn);
  if (tOut != null) tl.set(el, { autoAlpha: 0 }, tOut);
}
function wipe(id, t, x, y, d = 0.75, ease = 'power3.inOut') {
  const el = $(id);
  const R = Math.hypot(Math.max(x, 1080 - x), Math.max(y, 1920 - y)) + 40;
  tl.set(el, { visibility: 'visible' }, t);
  tl.fromTo(el, { clipPath: `circle(0px at ${x}px ${y}px)` },
    { clipPath: `circle(${R}px at ${x}px ${y}px)`, duration: d, ease, immediateRender: false }, t);
}
function hideAt(t, ...ids) { ids.forEach(id => tl.set(id, { visibility: 'hidden' }, t)); }
function el(html, parent) { const d = document.createElement('div'); d.innerHTML = html.trim(); const n = d.firstChild; parent.appendChild(n); return n; }
/** one-shot effects are only visible inside their own time window (order-independent) */
function win(node, t0, t1) { hooks.push(t => { node.style.visibility = (t >= t0 && t <= t1) ? 'visible' : 'hidden'; }); }
function tapAt(x, y, t, dark = false) {
  const tp = el(`<div class="tap" style="left:${x}px;top:${y}px;${dark ? 'background:rgba(255,255,255,.22);border-color:rgba(255,255,255,.55)' : ''}"></div>`, $('#taps'));
  tl.fromTo(tp, { scale: 0.35, opacity: 0.95 }, { scale: 1.7, opacity: 0, duration: 0.6, ease: 'power2.out', immediateRender: false }, t);
  win(tp, t, t + 0.6);
  sfx(t, 'tap', 0.9);
}
function ringAt(x, y, t, color, size = 300, parent = $('#taps')) {
  const r = el(`<div class="ring" style="left:${x - size / 2}px;top:${y - size / 2}px;width:${size}px;height:${size}px;border-color:${color}"></div>`, parent);
  tl.fromTo(r, { scale: 0.45, opacity: 0.7 }, { scale: 2.1, opacity: 0, duration: 0.9, ease: 'power2.out', immediateRender: false }, t);
  win(r, t, t + 0.9);
}

/* grain: new noise offset every frame */
const grain = $('#grain');
hooks.push(t => { const r = rng(Math.floor(t * 30) * 7919 + 13); grain.style.transform = `translate(${Math.floor(r() * 64)}px,${Math.floor(r() * 64)}px)`; });

/* All scene code runs in build(), after every font face has loaded, because a
 * few positions (word centres, tab underline) are measured from the layout. */
function build() {
/* =========================================================== BACKGROUND
 * Layering: every iris wipe sits ABOVE the scene it replaces and BELOW the
 * scene it introduces, so the outgoing scene is cleanly covered. */
const Z = { '#bgBase': 0, '#s1': 10, '#s2': 20, '#w1': 25, '#gHero': 26, '#s3': 30, '#w2': 35, '#s4': 40, '#w7': 45, '#s5': 50,
  '#w3': 55, '#gWhite': 56, '#s7': 60, '#w4': 65, '#s8': 70, '#w5': 72, '#gBlue': 73, '#gGreen': 73, '#gCyan': 73, '#s9': 75,
  '#w6': 78, '#s11': 80, '#s12': 90, '#taps': 100, '#grain': 110 };
Object.entries(Z).forEach(([s, z]) => { $(s).style.zIndex = z; });
wipe('#w1', 4.64, 540, 1290, 0.5, 'power2.inOut');   // → dark  (movies hero)
wipe('#w2', 7.04, 540, 640, 0.42, 'power2.out');     // → light (app wall)
hideAt(7.9, '#w1', '#w2');
wipe('#w7', 9.34, 540, 630, 0.55);                  // light iris clears the app wall
hideAt(10.4, '#w7');
wipe('#w3', 12.36, 362, 1312, 0.7);                 // → dark  (guarantee)
wipe('#w4', 14.9, 540, 900, 0.7);                   // → light (support)
hideAt(15.7, '#w3', '#w4');
wipe('#w5', 21.42, 540, 880, 0.72);                 // → dark  (gaming)
wipe('#w6', 25.98, 540, 960, 0.72);                 // → light (all-in-one)
hideAt(26.8, '#w5', '#w6');

/* ====================================================== S1 — HOOK (0–2.3)
 * Scroll-stopper: opens DARK with punchy word slams on the beat, "رخيص"
 * glitches like an unreliable signal, then on "مضمون" a flash flips the
 * frame to the bright brand theme and مضمون gets the ink highlight. */
gsap.set('#s1', { autoAlpha: 1 });
tl.set('#s1', { autoAlpha: 0 }, 4.0);
tl.fromTo('#s1-sheen', { x: -240 }, { x: 240, duration: 3.9, ease: 'sine.inOut' }, 0);
gsap.set('#s1-sheen', { opacity: 0 });
tl.fromTo('#s1-cam', { scale: 1 }, { scale: 1.022, duration: 2.3, ease: 'sine.inOut' }, 0);
tl.to('#s1-cam', { scale: 1, duration: 0.6, ease: 'power3.inOut' }, 2.3);
/** soft focus-pull rise inside the word mask (used again on the end card) */
function softRise(w, t, d = 0.95) {
  tl.fromTo(w, { yPercent: 135, filter: 'blur(8px)' }, { yPercent: 0, filter: 'blur(0px)', duration: d, ease: 'expo.out' }, t);
}
/** punchy slam: the word shoots up inside its mask while the mask drops onto the line */
function slam(w, t, from = 1.3, d = 0.42, y0 = 135) {
  tl.fromTo(w, { yPercent: y0, filter: 'blur(10px)' }, { yPercent: 0, filter: 'blur(0px)', duration: d * 0.8, ease: 'power4.out' }, t);
  tl.fromTo(w.parentElement, { scale: from }, { scale: 1, duration: d, ease: 'power3.out' }, t);
}
const s1A = $$('#s1-a .w'), s1B = $$('#s1-b .w');
// dark-phase colours (white on near-black)
gsap.set(['#s1-a', '#s1-b'], { color: '#ffffff' });
gsap.set(s1A[3], { color: 'rgba(255,255,255,.92)' });            // رخيص
gsap.set(s1B[0], { color: 'rgba(255,255,255,.55)' });            // يعني
slam(s1A[0], 0, 1.22, 0.42, 42);                                  // already half-way on frame 0
slam(s1A[1], 0.16);
slam(s1A[2], 0.3);
slam(s1A[3], 0.86, 1.55, 0.5);                                    // رخيص
slam(s1B[0], 1.36, 1.2, 0.36);                                    // يعني
slam(s1B[1], 1.7, 1.6, 0.5);                                      // مضمون — lands on the flip
sfx(0.0, 'impact', 0.6);
// "رخيص" glitches: RGB split + jitter + flicker, decaying (deterministic per frame)
{
  const w = s1A[3];
  hooks.push(t => {
    if (t >= 0.9 && t < 1.34) {
      const r = rng(Math.floor(t * 60) * 131 + 7), k = 1 - (t - 0.9) / 0.44;
      const ox = 4 + r() * 12 * k;
      w.style.textShadow = `${-ox}px 0 rgba(255,40,90,.85), ${ox}px 0 rgba(0,215,255,.85)`;
      w.style.translate = `${(r() - 0.5) * 28 * k}px 0`;
      w.style.opacity = r() < 0.14 ? 0.35 : 1;
    } else { w.style.textShadow = 'none'; w.style.translate = '0 0'; w.style.opacity = ''; }
  });
}
sfx(0.88, 'glitch', 0.9);
// camera kicks on the hits + a punch-in on the flip (CSS translate/scale compose with GSAP transforms)
{
  const cam = $('#s1-cam');
  hooks.push(t => {
    if (t > 2.4) { cam.style.translate = '0 0'; cam.style.scale = '1'; return; }
    let dx = 0, dy = 0, sc = 1;
    for (const [t0, amp, dur] of [[0, 9, 0.25], [0.88, 16, 0.32], [1.72, 18, 0.36]]) {
      const p = (t - t0) / dur;
      if (p >= 0 && p < 1) { const r = rng(Math.floor(t * 60) * 17 + Math.round(t0 * 100)), e = (1 - p) ** 2; dx += (r() - 0.5) * 2 * amp * e; dy += (r() - 0.5) * 2 * amp * e; }
    }
    const pf = (t - 1.72) / 0.5;
    if (pf >= 0 && pf < 1) sc = 1 + 0.05 * (1 - pf) ** 3;
    cam.style.translate = `${dx}px ${dy}px`; cam.style.scale = sc;
  });
}
// the flip — dark → bright brand theme on "مضمون"
sfx(1.4, 'riser', 0.6);
tl.fromTo('#hookFlash', { opacity: 0 }, { opacity: 0.92, duration: 0.05, ease: 'none', immediateRender: false }, 1.72)
  .to('#hookFlash', { opacity: 0, duration: 0.38, ease: 'power2.out' }, 1.77);
tl.set('#hookDark', { opacity: 0 }, 1.77);
tl.set(['#s1-a', '#s1-b'], { color: '#121116' }, 1.77);
tl.set([s1A[3], s1B[0]], { color: '#6E6B76' }, 1.77);
tl.to('#s1-sheen', { opacity: 1, duration: 0.6, ease: 'power1.out' }, 1.8);
sfx(1.72, 'impact', 1);
gsap.set('#s1-safe .hibg', { scaleX: 0, transformOrigin: '100% 50%' });
tl.to('#s1-safe .hibg', { scaleX: 1, duration: 0.55, ease: 'expo.inOut' }, 1.94);
tl.to('#s1-safe .w', { color: '#ffffff', duration: 0.25, ease: 'none' }, 2.14);
sfx(1.94, 'whoosh', 0.35);

/* ------------------- "احنا نوفر لك الاثنين": the two promises become ONE line,
 * one ink box stretches across both, and that same box becomes the IB logo. */
show('#s2', 2.3, 5.08);
// everything but the two key words dissolves upward
tl.to([s1A[0], s1A[1], s1A[2], s1B[0]].map(w => w.parentElement),
  { y: -36, opacity: 0, filter: 'blur(10px)', duration: 0.36, ease: 'power2.in', stagger: 0.02 }, 2.24);
// layout of the united line "رخيص + مضمون" (measured — fonts are loaded)
const EM = 112, LINE_Y = 900, LA = 704 + EM * 1.22 / 2, LB = 872 + EM * 1.22 / 2;
const rC = $('#s1-cheap').getBoundingClientRect(), rS = $('#s1-safe').getBoundingClientRect();
const wC = rC.width - 0.16 * EM, wS = rS.width, GAP = 30, PW = 64, PADR = 0.3 * EM;
const total = wS + GAP + PW + GAP + wC;
// RTL order "مضمون + رخيص": مضمون (with its box) on the right, then +, then رخيص —
// each word only travels a short way and the paths never cross.
const R0 = 540 + (total + PADR) / 2;                 // united box spans [R0 - total - PADR, R0]
const cx = { safe: R0 - wS / 2, plus: R0 - wS - GAP - PW / 2, cheap: R0 - wS - GAP - PW - GAP - wC / 2 };
const dS = { x: cx.safe - (rS.left + wS / 2), y: LINE_Y - LB };
const dC = { x: cx.cheap - (rC.left + rC.width / 2), y: LINE_Y - LA };
const LOGO = { x: 540, y: LINE_Y };
tl.to('#s1-cheap', { x: dC.x, y: dC.y, duration: 0.52, ease: 'power3.inOut' }, 2.62);        // …then رخيص, so they never touch
tl.to('#s1-safe', { x: dS.x, y: dS.y, duration: 0.6, ease: 'power3.inOut' }, 2.36);          // moves first…
sfx(2.4, 'whoosh', 0.4);
gsap.set('#s1-plus', { left: cx.plus - PW / 2, top: LINE_Y - 58, width: PW });
tl.fromTo('#s1-plus', { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1, duration: 0.5, ease: 'back.out(1.25)' }, 2.88);
sfx(2.88, 'pop', 0.35);
// the highlight behind مضمون is handed to a stage-level box at the same place
const box0 = { left: rS.left + dS.x, top: rS.top + 0.12 * EM + dS.y, width: wS, height: rS.height - 0.14 * EM, borderRadius: 0.26 * EM };
gsap.set('#uni', { ...box0, opacity: 0 });
tl.set('#uni', { opacity: 1 }, 3.12);
tl.set('#s1-safe .hibg', { opacity: 0 }, 3.12);
// "الاثنين" — one box stretches across both promises, both turn white
tl.to('#uni', { left: R0 - total - PADR, width: total + PADR, duration: 0.42, ease: 'power3.inOut' }, 3.28);   // grows right→left
tl.to('#s1-plus', { color: '#ffffff', duration: 0.2, ease: 'none' }, 3.38);
tl.to('#s1-cheap .w', { color: '#ffffff', duration: 0.2, ease: 'none' }, 3.5);
sfx(3.28, 'whoosh', 0.45);
// "بموقع" — the words dissolve and the same box becomes the IB logo square
tl.to(['#s1-cheap', '#s1-plus', '#s1-safe'], { opacity: 0, filter: 'blur(8px)', duration: 0.2, ease: 'power1.in' }, 3.62);
tl.to('#uni', { left: LOGO.x - 120, top: LOGO.y - 120, width: 240, height: 240, borderRadius: 66, duration: 0.38, ease: 'power3.inOut' }, 3.62);
sfx(3.62, 'whoosh', 0.5);

/* ================================================ S2 — the website (3.6–4.8) */
function chip(k, label) { return `<span class="chip"><span class="ic" style="${catBg(k)}">${glyph(k, 16)}</span>${label}</span>`; }
const SIG = '<svg width="18" height="12" viewBox="0 0 18 12"><rect x="0" y="8" width="3" height="4" rx="1" fill="#121116"/><rect x="5" y="5.5" width="3" height="6.5" rx="1" fill="#121116"/><rect x="10" y="3" width="3" height="9" rx="1" fill="#121116"/><rect x="15" y="0" width="3" height="12" rx="1" fill="#121116"/></svg>';
const BAT = '<svg width="27" height="13" viewBox="0 0 27 13"><rect x=".5" y=".5" width="23" height="12" rx="3.5" fill="none" stroke="#121116" opacity=".4"/><rect x="2.5" y="2.5" width="19" height="8" rx="2" fill="#121116"/><rect x="25" y="4.5" width="1.6" height="4" rx=".8" fill="#121116" opacity=".4"/></svg>';
function buildSite(phone) {
  phone.innerHTML = `<div class="bezel"></div><div class="scr"><div class="site">
    <div class="st-status"><span>9:41</span><span class="sig">${SIG}${BAT}</span></div>
    <div class="st-head"><div class="st-logo ib">${MARK}</div><div class="st-bell">${icon('bell', 20, '#121116', 2)}</div></div>
    <div class="st-search">${icon('search', 22, '#121116', 2.2)}<span class="ph">ابحث عن اشتراك أو لعبة...</span><span class="q"></span><span class="caret"></span></div>
    <div class="st-hero"><div class="imgbox"><div class="hero-art">${catArt('movies')}</div></div><div class="t">Movies Premium</div><div class="p"><small>IQD</small>7,000</div></div>
    <div class="st-dots"><i></i><i></i><i class="on"></i><i></i><i></i><i></i></div>
    <div class="st-tabs"><span class="on">Subscriptions</span><span>Console</span><span>Games</span><span>pc</span></div>
    <div class="st-chips"><span class="chip on">الكل</span>${chip('movies', 'أفلام')}${chip('music', 'موسيقى')}${chip('games', 'ألعاب')}${chip('design', 'تصميم')}</div>
    <div class="st-card c1" style="top:514px"><div class="im"><div class="card-art">${catArt('movies')}</div></div><div class="nm">Movies Premium</div><div class="price"><small>IQD</small>7,000</div><div class="add">${icon('plus', 22, '#fff', 2.4)}</div></div>
    <div class="st-card c2" style="top:808px"><div class="im"><div class="card-art">${catArt('music')}</div></div><div class="nm">Music Premium</div><div class="price"><small>IQD</small>5,000</div><div class="add">${icon('plus', 22, '#fff', 2.4)}</div></div>
    <div class="st-nav"><div class="on">${icon('home', 24, 'currentColor', 2)}الرئيسية</div><div>${icon('cart', 24, 'currentColor', 1.8)}السلة</div><div>${icon('orders', 24, 'currentColor', 1.8)}طلباتي</div><div>${icon('user', 24, 'currentColor', 1.8)}حسابي</div></div>
  </div></div><div class="island"></div><div class="glare"></div>`;
}
buildSite($('#ph1'));
buildSite($('#ph2'));

// "بموقع واحد" — one camera move: pull back from the logo, which is the
// header logo of the store; the site materialises around it.
// header logo centre in the phone (natural layout) = (810.4, 417.7), size 68.66
const P = '#ph1 ', K = 240 / 68.66, T_LOGO = 4.0;
const ph1Logo = $(P + '.st-logo');
// the ink square (#uni) is swapped for the store's header logo at the same size & place
gsap.set(ph1Logo, { opacity: 0 });
tl.set(ph1Logo, { opacity: 1 }, T_LOGO);
gsap.set(P + '.st-logo .mark', { opacity: 0, scale: 0.84, transformOrigin: '50% 50%' });
tl.to(P + '.st-logo .mark', { opacity: 1, scale: 1, duration: 0.34, ease: 'back.out(1.25)' }, T_LOGO);
sfx(T_LOGO, 'impact', 0.35);
gsap.set('#ph1z', { transformOrigin: '810.4px 417.7px' });
tl.fromTo('#ph1z', { x: LOGO.x - 810.4, y: LOGO.y - 417.7, scale: K }, { x: 0, y: 0, scale: 1, duration: 0.56, ease: 'expo.inOut' }, T_LOGO + 0.04);
sfx(T_LOGO + 0.02, 'whoosh', 0.6);
const siteParts = ['.st-status', '.st-bell', '.st-search', '.st-hero', '.st-dots', '.st-tabs', '.st-chips', '.st-card.c1', '.st-card.c2', '.st-nav'].map(s => P + s);
tl.fromTo(siteParts, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: 'power1.inOut', stagger: 0.012 }, T_LOGO + 0.1);
tl.fromTo([P + '.bezel', P + '.island'], { opacity: 0 }, { opacity: 1, duration: 0.32, ease: 'power1.inOut' }, T_LOGO + 0.08);
tl.fromTo([P + '.scr', P + '.site'], { backgroundColor: 'rgba(245,244,247,0)' }, { backgroundColor: 'rgba(245,244,247,1)', duration: 0.3, ease: 'none' }, T_LOGO + 0.08);
// the featured card lifts, and the dark iris opens from it
tl.to(P + '.st-card.c1', { scale: 1.03, boxShadow: '0 22px 46px -14px rgba(108,75,255,.55)', duration: 0.2, ease: 'power2.out' }, 4.46);
// zoom-through into the featured card while the dark iris opens from it
tl.to('#s2-cam', { scale: 3.2, transformOrigin: '540px 1300px', opacity: 0, duration: 0.4, ease: 'power3.in' }, 4.64);
sfx(4.6, 'riser', 0.8);

/* ============================== S3 — movies & series hero (4.76–7.16)
 * Brand-free: original category art, no service names or logos. */
show('#s3', 4.78, 7.62);
tl.fromTo('#gHero', { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1, duration: 1.1, ease: 'power2.out' }, 4.8);
tl.to('#gHero', { scale: 1.08, duration: 0.55, ease: 'sine.inOut', yoyo: true, repeat: 1 }, 5.92);
tl.to('#gHero', { opacity: 0, scale: 0.6, duration: 0.5, ease: 'power2.in' }, 7.05);
// soft light streaks (violet + white)
{
  const r = rng(42), N = 14, st = [];
  for (let i = 0; i < N; i++) {
    const w = 30 + r() * 150, a = 0.18 + r() * 0.42, x = r() * 1080, v = (r() - 0.5) * 220, core = r() > 0.62;
    const c = core ? '255,255,255' : '108,75,255', al = core ? a * 0.45 : a;
    const s = el(`<div class="streak" style="left:${x - w / 2}px;width:${w}px;background:radial-gradient(ellipse 50% 50% at 50% 50%,rgba(${c},${al}) 0%,rgba(${c},0) 100%)"></div>`, $('#s3-streaks'));
    st.push({ s, x, v, ph: r() * 6 });
  }
  hooks.push(t => {
    const env = clamp((t - 4.86) / 0.45) * (1 - clamp((t - 6.95) / 0.3));
    st.forEach(o => { o.s.style.opacity = env * (0.65 + 0.35 * Math.sin(t * 3 + o.ph)); o.s.style.translate = `${(t - 4.78) * o.v}px 0`; });
  });
}
gsap.set('#s3-cam', { transformOrigin: '540px 640px' });
tl.fromTo('#s3-cam', { scale: 1 }, { scale: 1.06, duration: 2.27, ease: 'none' }, 4.78);
$('#heroTile').innerHTML = catArt('movies');
tl.fromTo(['#heroTile', '#heroShine'], { scale: 0.42, y: 380, opacity: 0, filter: 'blur(14px)' }, { scale: 1, y: 0, opacity: 1, filter: 'blur(0px)', duration: 0.82, ease: 'expo.out' }, 4.86);
sfx(4.86, 'impact', 1);
tl.fromTo('#heroShineBar', { x: 0 }, { x: 760, duration: 0.8, ease: 'power2.inOut' }, 5.05);
const s3w = split($('#s3-word'));
rise(s3w, 4.9, { d: 0.8, st: 0.08 });
gsap.set('#s3-pill', { xPercent: -50 });
tl.fromTo('#s3-pill', { y: 50, opacity: 0 }, { y: 0, opacity: 1, duration: 0.7 }, 5.1);
// three more categories dock on the spoken beats
const SATS = [
  { k: 'series', label: 'مسلسلات', x: 880, y: 400, s: 240, rot: 8, t: 5.4, from: [520, -80] },
  { k: 'video', label: 'مونتاج', x: 198, y: 600, s: 220, rot: -8, t: 5.92, from: [-520, 0] },
  { k: 'lang', label: 'لغات', x: 884, y: 790, s: 210, rot: 6, t: 6.48, from: [520, 120] }];
SATS.forEach(o => {
  const d = el(`<div class="tile" style="left:${o.x - o.s / 2}px;top:${o.y - o.s / 2}px;width:${o.s}px;height:${o.s}px">${catArt(o.k)}<div class="lbl">${o.label}</div></div>`, $('#s3-sats'));
  tl.fromTo(d, { x: o.from[0], y: o.from[1], rotation: o.rot * 2, scale: 0.75, opacity: 0 },
    { x: 0, y: 0, rotation: o.rot, scale: 1, opacity: 1, duration: 0.75, ease: 'expo.out' }, o.t - 0.06);
  tl.to(d, { y: -18, duration: 1.2, ease: 'sine.inOut', yoyo: true, repeat: 1 }, o.t + 0.7);
  sfx(o.t - 0.06, 'whoosh', 0.55);
  sfx(o.t + 0.1, 'pop', 0.55);
  o.el = d;
});
tl.to(['#heroTile', '#heroShine'], { scale: 0.92, y: -16, duration: 1.2, ease: 'power2.inOut' }, 5.7);
// exit: everything collapses into the wall's front tile
tl.to('#s3-cam', { scale: 0.32, opacity: 0, duration: 0.5, ease: 'power3.in' }, 7.06);
sfx(7.06, 'whoosh', 0.9);

/* ============================================ S4 — all the apps (7.16–9.54) */
show('#s4', 7.14, 9.95);
const WALL = ['movies', 'music', 'games', 'design', 'ai', 'lang', 'edu', 'cloud', 'vpn', 'photo', 'audio', 'series', 'video', 'book', 'pc', 'online'];
const COLS = 7, ROWS = 11, PITCH = 234, TS = 200;
const cols = [];
{
  const r = rng(7);
  let k = Math.floor(r() * WALL.length);
  for (let c = 0; c < COLS; c++) {
    const col = el(`<div class="abs" style="left:${c * PITCH}px;top:0;width:${TS}px;height:${ROWS * PITCH}px"></div>`, $('#wall'));
    for (let rI = 0; rI < ROWS; rI++) {
      el(`<div class="tile" style="left:0;top:${rI * PITCH}px;width:${TS}px;height:${TS}px">${catArt(WALL[(k += 3) % WALL.length])}</div>`, col);
    }
    cols.push(col);
  }
}
gsap.set('#wall', { rotationX: 26, rotationZ: -15, transformOrigin: '50% 50%' });
const SPEED = [58, -46, 38, 0, -38, 46, -58];
hooks.push(t => { if (t < 7 || t > 10) return; cols.forEach((c, i) => { c.style.translate = `0 ${(t - 8.3) * SPEED[i]}px`; }); });
tl.fromTo('#wall', { scale: 0.42, opacity: 0 }, { scale: 1.02, opacity: 1, duration: 1.1, ease: 'expo.out' }, 7.14);
tl.to('#wall', { scale: 1.1, duration: 1.12, ease: 'none' }, 8.25);
tl.fromTo('#wall .tile', { scale: 0.2 }, { scale: 1, duration: 0.7, ease: 'back.out(1.25)', stagger: { each: 0.004, from: 'center' } }, 7.16);
tl.fromTo('#s4-fade', { opacity: 0 }, { opacity: 1, duration: 0.5, ease: 'power2.out' }, 7.2);
// the hero collapses into the store's own logo tile in front of every app
const s4nf = el(`<div class="tile ib" id="s4nf" style="left:380px;top:470px;width:320px;height:320px;border-radius:88px;background:#121116;box-shadow:0 0 0 9px rgba(108,75,255,1),0 50px 100px -16px rgba(108,75,255,.6)">${MARK}</div>`, $('#s4'));
tl.fromTo(s4nf, { scale: 2.2, opacity: 0, rotation: 0 }, { scale: 1, opacity: 1, rotation: -4, duration: 0.7, ease: 'expo.out' }, 7.16);
tl.to(s4nf, { y: -14, rotation: 3, duration: 0.74, ease: 'sine.inOut', yoyo: true, repeat: 1 }, 7.88);
gsap.set('#s4-box', { transformOrigin: '50% 50%' });
tl.fromTo('#s4-box', { scale: 0.7, opacity: 0, y: 60 }, { scale: 1, opacity: 1, y: 0, duration: 0.7, ease: 'expo.out' }, 7.18);
sfx(7.18, 'impact', 0.6);
const s4a = split($('#s4-l1')), s4b = split($('#s4-l2'));
speak(s4a, [7.24, 7.36]);
speak(s4b, [8.12, 8.28, 8.7, 8.98]);
sfx(8.24, 'tick', 0.4); sfx(8.94, 'tick', 0.4);
// exit: push into the logo tile
tl.to('#s4-box', { scale: 0.85, opacity: 0, duration: 0.3, ease: 'power3.in' }, 9.38);
tl.to(s4nf, { y: -110, scale: 0.75, opacity: 0, duration: 0.36, ease: 'power3.in' }, 9.88 - 0.5);
tl.to('#wall', { scale: 1.6, opacity: 0, duration: 0.4, ease: 'power2.in' }, 9.38);
tl.to('#s4-fade', { opacity: 0, duration: 0.3 }, 9.5);
sfx(9.36, 'whoosh', 0.9);

/* ====================================== S5/S6 — prices + activation (9.5–12.5) */
show('#s5', 9.42, 12.95);
function row(label, price, save, top, on) {
  return `<div class="abs prow" style="left:32px;right:32px;top:${top}px;height:104px;border-radius:34px;background:#fff;box-shadow:inset 0 0 0 ${on ? 5 : 2}px ${on ? '#121116' : '#E6E4EA'}">
    <div class="abs radio" style="right:30px;top:32px;width:40px;height:40px;border-radius:20px;box-shadow:inset 0 0 0 ${on ? 12 : 3}px ${on ? '#121116' : '#CFCCD6'};background:#fff"></div>
    <div class="abs ltr" style="right:94px;top:30px;font:42px/1 var(--fl)">${label}</div>
    ${save ? `<div class="abs save" style="left:300px;top:26px;height:52px;padding:0 20px;border-radius:26px;background:#F0EFF3;display:flex;align-items:center;gap:8px;font:28px var(--fu);color:var(--ink)"><span>وفّر</span><span class="ltr" style="font:28px var(--fl)">${save}</span></div>` : ''}
    <div class="abs ltr price" style="left:34px;top:24px;font:56px/1 var(--fl)"><small style="font-size:22px;color:var(--muted);margin-right:8px">IQD</small><span class="num">${price}</span></div>
  </div>`;
}
$('#sheet').innerHTML = `
  <div class="abs" id="shImg" style="left:20px;right:20px;top:20px;height:300px;border-radius:48px;background:var(--tile);overflow:hidden">
    <div class="art" style="position:absolute;left:50%;top:30px;width:240px;height:240px;margin-left:-120px">${catArt('movies')}</div>
    <div class="pill" id="okPill" style="right:26px;bottom:24px;height:62px;padding:0 26px;background:#fff;color:var(--oktext);font:32px var(--fu);gap:12px"><i style="display:block;width:16px;height:16px;border-radius:8px;background:var(--ok)"></i>متوفر</div>
  </div>
  <div class="abs ltr" style="right:46px;top:344px;font:30px var(--fl);color:var(--muted)">Subscriptions · Movies</div>
  <div class="abs ltr" id="shTitle" style="right:42px;top:392px;font:84px/1 var(--fl)">Movies Premium</div>
  <div class="abs" style="right:46px;top:500px;font:36px var(--fu)">المدة</div>
  ${row('1 Month', '7,000', null, 560, true)}
  ${row('2 Months', '13,000', '1,000', 680, false)}
  ${row('3 Months', '20,000', '1,000', 800, false)}
  <div class="abs" style="right:46px;top:908px;font:28px var(--fu);color:var(--muted)">الإجمالي · <span class="ltr" style="font-family:var(--fl)">1 Month</span></div>
  <div class="abs ltr" style="right:46px;top:948px;font:50px/1 var(--fl)"><small style="font-size:20px;color:var(--muted);margin-right:8px">IQD</small><span id="totalNum">7,000</span></div>
  <div class="abs" id="buyBtn" style="left:32px;top:900px;width:560px;height:104px;border-radius:52px;background:var(--ink);overflow:hidden">
    <div class="abs" id="btnFill" style="left:0;top:0;bottom:0;width:100%;background:linear-gradient(90deg,#2c2b33,#4a4954);transform-origin:100% 50%"></div>
    <div class="abs" id="btnOk" style="inset:0;background:var(--ok)"></div>
    <div class="abs" id="btnLbl" style="inset:0;display:flex;align-items:center;justify-content:center;gap:18px;color:#fff;font:40px var(--fu)">${icon('cart', 44, '#fff', 2)}<span>أضف للسلة</span></div>
    <div class="abs" id="btnZap" style="inset:0;display:flex;align-items:center;justify-content:center;gap:16px;color:#fff;font:700 40px var(--fh)">${icon('zap', 46, '#fff', 2.2)}<span>جاري التفعيل</span></div>
    <div class="abs" id="btnDone" style="inset:0;display:flex;align-items:center;justify-content:center;gap:16px;color:#fff;font:700 44px var(--fh)">${icon('check', 52, '#fff', 3)}<span>تم التفعيل</span></div>
  </div>`;
gsap.set('#sheet', { transformPerspective: 2200, transformOrigin: '50% 30%' });
tl.fromTo('#sheet', { y: 1500, rotationX: 18, scale: 0.9 }, { y: 0, rotationX: 0, scale: 1, duration: 0.9, ease: 'expo.out' }, 9.44);
sfx(9.46, 'whoosh', 0.7);
tl.fromTo('#shImg .art', { scale: 0.5, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.7, ease: 'back.out(1.25)' }, 9.6);
tl.fromTo('#okPill', { scale: 0, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.5, ease: 'back.out(1.25)' }, 9.95);
tl.fromTo('#sheet .prow', { x: -120, opacity: 0 }, { x: 0, opacity: 1, duration: 0.6, ease: 'expo.out', stagger: 0.08 }, 9.66);
tl.fromTo('#sheet .save', { scale: 0, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.45, ease: 'back.out(1.25)', stagger: 0.12 }, 10.12);
sfx(10.12, 'pop', 0.6); sfx(10.24, 'pop', 0.6);
const s5w = split($('#s5-h1'));
speak(s5w, [9.54, 10.1]);
{
  const nums = $$('#sheet .num'), targets = [7000, 13000, 20000], total = $('#totalNum');
  hooks.push(t => {
    const p = easeOut3(clamp((t - 9.72) / 0.75));
    nums.forEach((n, i) => { n.textContent = Math.round(targets[i] * p / 50) * 50 === 0 ? '0' : (Math.round(targets[i] * p / 50) * 50).toLocaleString('en-US'); });
    total.textContent = (Math.round(7000 * p / 50) * 50).toLocaleString('en-US');
  });
  sfx(9.72, 'count', 0.5);
}
// S6 — activation
sink(s5w, 10.7, { st: 0.04 });
const s6w = split($('#s6-h1'));
speak(s6w, [10.82, 11.36, 11.8]);
gsap.set(['#btnZap', '#btnDone', '#btnOk'], { opacity: 0 });
gsap.set('#btnFill', { scaleX: 0 });
tapAt(362, 1332, 10.9);
tl.to('#buyBtn', { scale: 0.97, duration: 0.12, ease: 'power2.out' }, 10.9).to('#buyBtn', { scale: 1, duration: 0.45, ease: 'power2.out' }, 11.02);
tl.to('#btnLbl', { opacity: 0, y: -30, duration: 0.18, ease: 'power2.in' }, 10.98);
tl.fromTo('#btnZap', { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.25, ease: 'power2.out', immediateRender: false }, 11.04);
tl.fromTo('#btnFill', { scaleX: 0 }, { scaleX: 1, duration: 0.56, ease: 'power1.inOut', immediateRender: false }, 11.04);
sfx(11.04, 'charge', 0.7);
tl.to('#btnZap', { opacity: 0, duration: 0.12 }, 11.6);
tl.to('#btnOk', { opacity: 1, duration: 0.18, ease: 'none' }, 11.6);
tl.fromTo('#btnDone', { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.45, ease: 'back.out(1.25)', immediateRender: false }, 11.64);
sfx(11.64, 'ding', 0.9);
tl.to('#okPill', { scale: 1.06, duration: 0.25, ease: 'sine.out' }, 11.7).to('#okPill', { scale: 1, duration: 0.45, ease: 'sine.inOut' }, 11.95);
// sparkle burst from the button
{
  const r = rng(99), cx = 362, cy = 1332;
  for (let i = 0; i < 14; i++) {
    const a = r() * Math.PI * 2, d = 160 + r() * 200, s = 10 + r() * 16;
    const sp = el(`<div class="spark" style="left:${cx}px;top:${cy}px;width:${s}px;height:${s}px;margin:${-s / 2}px;background:${i % 3 ? 'oklch(0.62 0.16 150)' : '#121116'}"></div>`, $('#taps'));
    const ts = 11.66 + r() * 0.06;
    tl.fromTo(sp, { x: 0, y: 0, opacity: 1, scale: 1 }, { x: Math.cos(a) * d, y: Math.sin(a) * d * 0.7, opacity: 0, scale: 0.3, duration: 0.8, ease: 'power3.out', immediateRender: false }, ts);
    win(sp, ts, ts + 0.8);
  }
}
// exit → dark iris from the button
sink(s6w, 12.34, { st: 0.04 });
tl.to('#sheet', { y: 260, scale: 0.86, opacity: 0, duration: 0.5, ease: 'power3.in' }, 12.38);
sfx(12.36, 'whoosh', 0.9);

/* ================================================ S7 — guarantee (12.46–14.98) */
show('#s7', 12.4, 15.4);
tl.fromTo('#s7-cam', { scale: 1 }, { scale: 1.05, duration: 2.6, ease: 'none' }, 12.4);
const s7a = split($('#s7-l0'));
speak(s7a, [12.5, 12.92, 13.02, 13.16]);
gsap.set('#s7-shieldWrap', { transformOrigin: '50% 50%' });
tl.fromTo('#s7-shieldWrap', { scale: 0.55, opacity: 0, rotation: -12 }, { scale: 1, opacity: 1, rotation: 0, duration: 0.75, ease: 'back.out(1.25)' }, 13.36);
tl.fromTo('#shLine', { drawSVG: '0% 0%' }, { drawSVG: '0% 100%', duration: 0.6, ease: 'power2.inOut' }, 13.36);
tl.fromTo('#shFill', { opacity: 0 }, { opacity: 1, duration: 0.5, ease: 'power1.out' }, 13.5);
tl.fromTo('#shCheck', { drawSVG: '0% 0%' }, { drawSVG: '0% 100%', duration: 0.42, ease: 'power3.out' }, 13.84);
tl.fromTo('#gWhite', { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.8, ease: 'power2.out' }, 13.4);
tl.to('#gWhite', { opacity: 0, duration: 0.4 }, 14.9);
ringAt(540, 722, 13.42, 'rgba(255,255,255,.8)', 460, $('#s7-cam'));
ringAt(540, 722, 13.86, 'rgba(255,255,255,.5)', 380, $('#s7-cam'));
sfx(13.38, 'impact', 1); sfx(13.86, 'ding', 0.9);
const s7b = split($('#s7-l1'));
speak(s7b, [13.44, 13.84]);
gsap.set('#s7-pill', { xPercent: -50 });
tl.fromTo('#s7-pill', { scale: 0.4, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.6, ease: 'back.out(1.25)' }, 14.28);
sfx(14.28, 'pop', 0.8);
{
  const r = rng(5), sparks = [];
  for (let i = 0; i < 22; i++) {
    const s = el(`<div class="spark" style="left:${300 + r() * 480}px;top:${560 + r() * 380}px;width:${6 + r() * 10}px;height:${6 + r() * 10}px"></div>`, $('#s7-sparks'));
    sparks.push({ s, t0: 13.45 + r() * 1.2, v: 60 + r() * 140, life: 0.8 + r() * 0.8, dx: (r() - 0.5) * 80 });
  }
  hooks.push(t => sparks.forEach(o => {
    const p = (t - o.t0) / o.life;
    if (p < 0 || p > 1) { o.s.style.opacity = 0; return; }
    o.s.style.opacity = Math.sin(Math.PI * p) * 0.9;
    o.s.style.translate = `${o.dx * p}px ${-o.v * p * o.life}px`;
  }));
}
tl.to('#s7-cam', { scale: 0.8, opacity: 0, duration: 0.42, ease: 'power3.in' }, 14.86);
sfx(14.86, 'whoosh', 0.8);

/* =================================================== S8 — support (14.98–19.86) */
show('#s8', 14.92, 20.3);
$('#chat').innerHTML = `
  <div class="ib" style="right:48px;top:40px;width:104px;height:104px;border-radius:30px">${MARK}</div>
  <div class="abs" style="right:176px;top:44px;font:600 46px var(--fh)">فريق <span class="ltr" style="font:46px var(--fl)">IB Store</span></div>
  <div class="abs" style="right:178px;top:106px;display:flex;align-items:center;gap:12px;font:500 30px var(--fh);color:var(--oktext)"><i id="onDot" style="display:block;width:16px;height:16px;border-radius:8px;background:var(--ok)"></i>متصل الآن</div>
  <div class="abs" style="left:40px;right:40px;top:182px;height:2px;background:var(--line)"></div>
  <div class="abs bub" id="m1" style="right:48px;top:226px;padding:24px 40px 30px;border-radius:44px 44px 12px 44px;background:var(--ink);color:#fff;font:500 44px var(--fh)">مرحبا، عندي سؤال</div>
  <div class="abs bub" id="m2" style="right:48px;top:350px;padding:24px 40px 30px;border-radius:44px 44px 12px 44px;background:var(--ink);color:#fff;font:500 44px var(--fh)">وأحتاج مساعدة</div>
  <div class="abs" id="seen" style="right:56px;top:470px;color:var(--ok)">${icon('check2', 40, 'currentColor', 2.4)}</div>
  <div class="abs bub" id="typing" style="left:48px;top:522px;width:170px;height:96px;border-radius:44px 44px 44px 12px;background:#F2F1F5;display:flex;align-items:center;justify-content:center;gap:14px"><i class="dot"></i><i class="dot"></i><i class="dot"></i></div>
  <div class="abs bub" id="m3" style="left:48px;top:522px;padding:24px 40px 30px;border-radius:44px 44px 44px 12px;background:#F2F1F5;color:var(--ink);font:500 44px var(--fh)">أهلاً بيك! شلون نكدر نساعدك؟</div>`;
$$('#typing .dot').forEach(d => Object.assign(d.style, { display: 'block', width: '18px', height: '18px', borderRadius: '9px', background: '#8E8B96' }));
$('#s8-fast').innerHTML = `${icon('clock', 56, 'currentColor', 2.4)}<span>بأسرع وقت</span>`;
gsap.set('#s8-fast', { xPercent: -50 });
gsap.set('#chat', { height: 680 });
tl.fromTo('#chat', { y: 380, opacity: 0, scale: 0.94 }, { y: 0, opacity: 1, scale: 1, duration: 0.8, ease: 'expo.out' }, 14.98);
sfx(14.98, 'whoosh', 0.6);
gsap.set('#m1', { transformOrigin: '100% 100%' }); gsap.set('#m2', { transformOrigin: '100% 100%' });
gsap.set(['#typing', '#m3'], { transformOrigin: '0% 100%' });
tl.fromTo('#m1', { scale: 0.3, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.5, ease: 'back.out(1.25)' }, 15.34);
tl.fromTo('#m2', { scale: 0.3, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.5, ease: 'back.out(1.25)' }, 16.3);
sfx(15.34, 'msg', 0.8); sfx(16.3, 'msg', 0.8);
tl.fromTo('#seen', { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1, duration: 0.3, ease: 'back.out(1.25)' }, 17.3);
tl.fromTo('#typing', { scale: 0.3, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.4, ease: 'back.out(1.25)' }, 17.46);
tl.to('#typing', { scale: 0.6, opacity: 0, duration: 0.15, ease: 'power2.in' }, 18.06);
tl.fromTo('#m3', { scale: 0.3, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.55, ease: 'back.out(1.25)' }, 18.12);
sfx(18.12, 'msgin', 0.9);
{
  const dots = $$('#typing .dot');
  hooks.push(t => dots.forEach((d, i) => { d.style.translate = `0 ${t > 17.4 && t < 18.2 ? -12 * Math.max(0, Math.sin(t * 9 - i * 0.9)) : 0}px`; }));
}
tl.to('#onDot', { scale: 1.6, duration: 0.3, yoyo: true, repeat: 3, ease: 'sine.inOut' }, 17.48);
const s8q1 = split($('#s8-q1')), s8q2 = split($('#s8-q2'));
speak(s8q1, [15.54, 15.86]);
speak(s8q2, [16.22, 16.78]);
sink(s8q1, 17.38, { st: 0.04 }); sink(s8q2, 17.42, { st: 0.04 });
const s8a1 = split($('#s8-a1')), s8a2 = split($('#s8-a2'));
speak(s8a1, [17.48, 17.92]);
speak(s8a2, [18.38, 18.7, 19.0, 19.42]);
tl.fromTo('#s8-fast', { scale: 0.4, opacity: 0, y: 40 }, { scale: 1, opacity: 1, y: 0, duration: 0.55, ease: 'back.out(1.25)' }, 18.98);
sfx(18.98, 'pop', 0.8);
// exit
sink(s8a1, 19.76, { st: 0.04 }); sink(s8a2, 19.78, { st: 0.03 });
tl.to('#chat', { y: -160, opacity: 0, scale: 0.92, duration: 0.4, ease: 'power3.in' }, 19.74);
tl.to('#s8-fast', { y: 80, opacity: 0, duration: 0.3, ease: 'power3.in' }, 19.74);
sfx(19.74, 'whoosh', 0.7);

/* ========================== S9 — not only apps → S10 gaming (19.86–26.06) */
show('#s9', 19.84, 26.45);
const s9h0 = el(`<div class="hl muted" style="top:420px;font-size:80px;font-weight:600">عروضنا</div>`, $('#s9'));
const s9a = split(s9h0), s9b = split($('#s9-h1'));
speak(s9a, [19.9]);
speak(s9b, [20.4, 20.6, 20.8]);
$('#tabs').innerHTML = `<div id="tabRow" style="position:absolute;left:0;right:0;top:0;display:flex;justify-content:center;gap:56px;font:50px/1.4 var(--fl)">
  <span class="tb" style="color:var(--ink)">Subscriptions</span><span class="tb" style="color:var(--muted)">Console</span><span class="tb" style="color:var(--muted)">Games</span><span class="tb" style="color:var(--muted)">pc</span></div>
  <div id="tabBase" style="position:absolute;left:50px;right:50px;top:84px;height:3px;background:var(--line)"></div>
  <div id="tabLine" style="position:absolute;top:80px;height:8px;border-radius:4px;background:var(--ink);left:0;width:100px"></div>`;
const TB = $$('#tabRow .tb').map(s => { const r = s.getBoundingClientRect(), p = $('#tabs').getBoundingClientRect(); return { x: r.left - p.left, w: r.width }; });
gsap.set('#tabLine', { left: TB[0].x, width: TB[0].w });
tl.fromTo('#tabRow .tb', { y: 50, opacity: 0 }, { y: 0, opacity: 1, duration: 0.6, stagger: 0.05 }, 19.96);
tl.fromTo('#tabBase', { scaleX: 0 }, { scaleX: 1, duration: 0.8, ease: 'expo.out' }, 19.98);
tl.fromTo('#tabLine', { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: 'expo.out' }, 20.2);
$('#s9-chips').innerHTML = `<div style="position:absolute;left:0;right:0;top:0;display:flex;justify-content:center;gap:22px">` +
  [['movies', 'أفلام'], ['music', 'موسيقى'], ['design', 'تصميم']].map(([k, l]) =>
    `<span class="chip s9c" style="height:100px;border-radius:50px;padding:0 14px 0 34px;gap:18px;font:38px var(--fu);border-width:2px"><span class="ic" style="width:72px;height:72px;border-radius:36px;${catBg(k)}">${glyph(k, 36)}</span>${l}</span>`).join('') + `</div>`;
tl.fromTo('.s9c', { y: 60, opacity: 0, scale: 0.8 }, { y: 0, opacity: 1, scale: 1, duration: 0.6, ease: 'back.out(1.25)', stagger: 0.06 }, 20.78);
sfx(20.78, 'pop', 0.5); sfx(20.9, 'pop', 0.4);
// → gaming
sink(s9a, 21.36); sink(s9b, 21.38, { st: 0.04 });
tl.to('.s9c', { x: -260, opacity: 0, duration: 0.4, ease: 'power3.in', stagger: 0.04 }, 21.36);
tl.to('#tabs', { y: -540, duration: 0.7, ease: 'power3.inOut' }, 21.44);
const TBS = $$('#tabRow .tb'), DIM = 'rgba(255,255,255,.42)';
// dark theme: Subscriptions dims, Console becomes active (one tween per tab, no overlaps)
tl.to([TBS[0], TBS[2], TBS[3]], { color: DIM, duration: 0.3, ease: 'none' }, 21.5);
tl.to(TBS[1], { color: '#ffffff', duration: 0.3, ease: 'none' }, 21.5);
tl.to('#tabBase', { backgroundColor: 'rgba(255,255,255,.14)', duration: 0.3, ease: 'none' }, 21.5);
tl.to('#tabLine', { backgroundColor: '#ffffff', duration: 0.3, ease: 'none' }, 21.5);
function tabTo(i, t) {
  tl.to('#tabLine', { left: TB[i].x, width: TB[i].w, duration: 0.5, ease: 'expo.out' }, t);
  if (i > 1) {
    tl.to(TBS[i], { color: '#ffffff', duration: 0.25, ease: 'none' }, t);
    tl.to(TBS[i - 1], { color: DIM, duration: 0.25, ease: 'none' }, t);
  }
  sfx(t, 'tick', 0.6);
}
tabTo(1, 21.62);
sfx(21.44, 'whoosh', 0.9);
// "نوفرلك اشتراكات" fills the beat before the first platform card
const s10h = el(`<div class="hl white" style="top:860px;font-size:118px">نوفرلك اشتراكات</div>`, $('#s9'));
const s10w = split(s10h);
speak(s10w, [21.56, 22.06]);
sink(s10w, 22.44, { st: 0.05, d: 0.3 });
// platform cards
function gameCard(id, imgHtml, name, priceHtml, dark) {
  return el(`<div class="card" id="${id}" style="left:190px;top:470px;width:700px;height:880px">
     <div class="im" style="height:600px;${dark ? 'background:#16151B' : ''}">${imgHtml}</div>
     <div class="nm" style="top:666px">${name}</div>
     ${priceHtml}
   </div>`, $('#s10-cards'));
}
const addBtn = `<div class="add" style="top:650px">${icon('plus', 52, '#fff', 2.4)}</div>`;
const bigArt = k => `<div style="position:relative;width:360px;height:360px">${catArt(k)}</div>`;
const nameAr = s => `<span style="font:600 50px var(--fh)">${s}</span>`;
const okPill = `<div class="pill" style="top:772px;right:40px;height:80px;padding:0 30px;background:var(--okbg);color:var(--oktext);font:34px var(--fu);gap:12px"><i style="display:block;width:14px;height:14px;border-radius:7px;background:var(--ok)"></i>متوفر</div>`;
gameCard('gPS', bigArt('games'), nameAr('اشتراكات الكونسول'), okPill + addBtn);
gameCard('gXB', bigArt('online'), nameAr('ألعاب أونلاين'), okPill + addBtn);
gameCard('gST', `<div style="display:flex;flex-direction:column;align-items:center;gap:26px;color:#fff">${icon('monitor', 230, '#fff', 1.3)}<div style="font:600 64px var(--fh)">ألعاب <span style="font-family:var(--fl)">PC</span></div></div>`, nameAr('ألعاب الكمبيوتر'),
  `<div class="pill" style="top:770px;right:40px;height:84px;padding:0 34px;background:var(--wa);color:#fff;font:36px var(--fu)">${icon('chat', 40, '#fff', 2.2)}اطلب</div>${addBtn}`, true);
gsap.set('#s10-cards', { perspective: 2200 });
const GC = [['#gPS', 22.56, '#gBlue'], ['#gXB', 23.26, '#gGreen'], ['#gST', 23.96, '#gCyan']];
GC.forEach(([id, t, g], i) => {
  tl.fromTo(id, { x: 640, rotationY: -22, scale: 0.88, opacity: 0 }, { x: 0, rotationY: 0, scale: 1, opacity: 1, duration: 0.55, ease: 'expo.out' }, t);
  tl.fromTo(g, { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.45, ease: 'power2.out' }, t);
  sfx(t, 'whoosh', 0.75); sfx(t + 0.12, 'impact', 0.45);
  if (i < 2) {
    const tn = GC[i + 1][1];          // next card's entrance
    tl.to(id, { x: -640, rotationY: 22, scale: 0.88, opacity: 0, duration: 0.45, ease: 'power2.in' }, tn - 0.14);
    tl.to(g, { opacity: 0, duration: 0.4, ease: 'power1.in' }, tn - 0.04);
  }
});
tabTo(2, 23.3);
tabTo(3, 24.0);
// online / offline segmented control
$('#seg').innerHTML = `<div class="knob" id="knob" style="right:10px;width:310px"></div><span id="segOn" style="width:310px;line-height:104px;font:700 48px var(--fh);color:var(--ink)">أونلاين</span><span id="segOff" style="width:310px;line-height:104px;font:700 48px var(--fh);color:rgba(255,255,255,.72)">أوفلاين</span>`;
tl.fromTo('#seg', { y: 80, opacity: 0, scale: 0.9 }, { y: 0, opacity: 1, scale: 1, duration: 0.6, ease: 'back.out(1.25)' }, 24.92);
sfx(24.92, 'pop', 0.7);
tl.to('#knob', { x: -310, duration: 0.38, ease: 'power3.inOut' }, 25.42);
tl.to('#segOn', { color: 'rgba(255,255,255,.72)', duration: 0.2, ease: 'none' }, 25.48);
tl.to('#segOff', { color: '#121116', duration: 0.2, ease: 'none' }, 25.5);
sfx(25.42, 'tick', 0.8);
// exit
tl.to(['#gST', '#seg'], { scale: 0.85, opacity: 0, duration: 0.42, ease: 'power3.in', stagger: 0.04 }, 25.9);
tl.to('#gCyan', { opacity: 0, duration: 0.4 }, 25.9);
tl.to('#tabs', { y: -760, opacity: 0, duration: 0.45, ease: 'power3.in' }, 25.9);
sfx(25.96, 'whoosh', 0.9);

/* ======================================= S11 — everything in one place (26.06–29.5) */
show('#s11', 26.04, 30.4);
const s11a = split($('#s11-l1')), s11b = split($('#s11-l2'));
speak(s11a, [26.46, 26.64]);
speak(s11b, [27.42, 27.84]);
const FLOAT = [ // category, cx, cy, size, rot
  ['movies', 540, 1010, 340, -4], ['series', 215, 720, 240, 7], ['games', 865, 700, 250, -8],
  ['music', 195, 1430, 220, -6], ['design', 880, 1420, 230, 7], ['video', 250, 1080, 170, 10], ['ai', 835, 1060, 170, -10],
  ['edu', 540, 1640, 190, 4], ['lang', 540, 600, 150, -3]];
const floats = FLOAT.map(([n, x, y, s, rot], i) => {
  const d = el(`<div class="tile" style="left:${x - s / 2}px;top:${y - s / 2}px;width:${s}px;height:${s}px;${n === 'movies' ? 'box-shadow:0 0 0 6px rgba(108,75,255,.95),0 40px 80px -20px rgba(108,75,255,.45)' : ''}">${catArt(n)}</div>`, $('#s11-float'));
  tl.fromTo(d, { scale: 0.55, rotation: rot * 1.5, opacity: 0 }, { scale: 1, rotation: rot, opacity: 1, duration: 0.8, ease: 'expo.out' }, 26.1 + i * 0.045);
  // converge into the phone
  tl.to(d, { x: 540 - x, y: 1180 - y, scale: 0.12, rotation: 0, opacity: 0, duration: 0.5, ease: 'power3.in' }, 27.26 + (i === 0 ? 0.12 : i * 0.025));
  return { d, i };
});
sfx(26.1, 'pop', 0.6); sfx(26.25, 'pop', 0.5); sfx(26.4, 'pop', 0.4);
hooks.push(t => { if (t < 26 || t > 27.9) return; floats.forEach(({ d, i }) => { d.style.translate = `${Math.cos(t * 1.3 + i) * 10}px ${Math.sin(t * 1.1 + i * 2) * 16}px`; }); });
sfx(27.26, 'whoosh', 1);
tl.fromTo('#ph2', { y: 1400, rotationX: 20, scale: 0.9 }, { y: 0, rotationX: 0, scale: 1, duration: 0.9, ease: 'expo.out' }, 27.3);
gsap.set('#ph2', { transformPerspective: 2600 });
tl.fromTo('#ph2 .glare', { opacity: 0, x: -300 }, { opacity: 1, x: 300, duration: 0.9, ease: 'power2.inOut' }, 27.5);
tl.fromTo('#ph2 .site', { filter: 'brightness(1.6)' }, { filter: 'brightness(1)', duration: 0.6, ease: 'power2.out' }, 27.62);

sfx(27.72, 'impact', 0.45);
// price tags
const TAGS = [['movies', '7,000', 30, 720, -4, 1.12], ['music', '5,000', 700, 900, 4, 1], ['games', '15,000', 30, 1180, -3, 1], ['design', '5,000', 700, 1380, 3, 1]];
TAGS.forEach(([n, p, x, y, rot, sc], i) => {
  const d = el(`<div class="pill" style="left:${x}px;top:${y}px;height:112px;padding:0 18px 0 34px;background:#fff;box-shadow:0 0 0 2px var(--line),0 30px 60px -20px rgba(18,17,22,.35);direction:ltr">
      <span style="width:80px;height:80px;border-radius:40px;${catBg(n)};display:flex;align-items:center;justify-content:center">${glyph(n, 42)}</span>
      <span style="font:58px var(--fl)"><small style="font-size:24px;color:var(--muted);margin-right:10px">IQD</small>${p}</span>
    </div>`, $('#s11-tags'));
  gsap.set(d, { transformOrigin: x < 500 ? '0% 50%' : '100% 50%' });
  tl.fromTo(d, { scale: sc * 0.7, rotation: rot * 1.5, opacity: 0 }, { scale: sc, rotation: rot, opacity: 1, duration: 0.55, ease: 'expo.out' }, 28.26 + i * 0.14);
  sfx(28.26 + i * 0.14, 'pop', 0.7);
  tl.to(d, { opacity: 0, filter: 'blur(8px)', duration: 0.45, ease: 'power2.in' }, 29.24 + i * 0.03);
});
// headline settles out
sink(s11a, 29.12, { st: 0.04 }); sink(s11b, 29.14, { st: 0.04 });

/* ======================== S12–S14 — brand, CTA, end card (29.3–39)
 * Mirror of the opening: one camera push INTO the store's header logo while
 * the site dissolves around it; then a quiet end card. */
// header logo centre of ph2 (natural layout) = (810.4, 677.7), size 68.66
const P2 = '#ph2 ', END_LOGO = { x: 540, y: 700, size: 300 };
gsap.set('#ph2z', { transformOrigin: '810.4px 677.7px' });
tl.to('#ph2z', { x: END_LOGO.x - 810.4, y: END_LOGO.y - 677.7, scale: END_LOGO.size / 68.66, duration: 0.95, ease: 'expo.inOut' }, 29.24);
sfx(29.24, 'whoosh', 0.55);
const site2 = ['.st-status', '.st-bell', '.st-search', '.st-hero', '.st-dots', '.st-tabs', '.st-chips', '.st-card.c1', '.st-card.c2', '.st-nav'].map(s => P2 + s);
tl.to(site2, { opacity: 0, duration: 0.4, ease: 'power1.inOut' }, 29.3);
tl.to([P2 + '.bezel', P2 + '.island'], { opacity: 0, duration: 0.42, ease: 'power1.inOut' }, 29.32);
tl.to([P2 + '.scr', P2 + '.site'], { backgroundColor: 'rgba(245,244,247,0)', duration: 0.4, ease: 'none' }, 29.32);
// at the end of the push the header logo IS the brand logo (same size & place)
show('#s12', 30.19, null);
tl.set('#s11', { autoAlpha: 0 }, 30.22);
tl.fromTo('#s12-cam', { scale: 1 }, { scale: 1.02, duration: 3.45, ease: 'sine.inOut' }, 30.2);
gsap.set('#brandShine', { opacity: 0 });
// "IB Store" + "الحل الحقيقي" + "لكل مشاكل الاشتراكات والألعاب"
softRise($('#wordmark .w'), 30.16, 1.0);
sfx(30.16, 'impact', 0.3);
const l1 = $$('#s12-l1 .w');
softRise(l1[0], 30.84);
softRise(l1[1], 31.2);
gsap.set('#s12-hi .hibg', { scaleX: 0, transformOrigin: '100% 50%' });
tl.to('#s12-hi .hibg', { scaleX: 1, duration: 0.55, ease: 'expo.inOut' }, 31.36);
tl.to('#s12-hi .w', { color: '#ffffff', duration: 0.25, ease: 'none' }, 31.56);
sfx(31.36, 'whoosh', 0.35);
$$('#s12-l2 .w').forEach((w, i) => softRise(w, [31.74, 31.96, 32.48, 33.26][i]));
// → CTA: the two lines dissolve, the link appears as clean text
tl.to(['#s12-l1', '#s12-l2'], { y: -30, opacity: 0, filter: 'blur(10px)', duration: 0.38, ease: 'power2.in', stagger: 0.04 }, 33.84);
softRise($('#url .w'), 34.14, 1.0);
gsap.set('#urlLine', { scaleX: 0, transformOrigin: '0% 50%' });
tl.to('#urlLine', { scaleX: 1, duration: 0.9, ease: 'expo.inOut' }, 34.42);
sfx(34.12, 'whoosh', 0.35);
$('#bio').innerHTML = `${icon('link', 52, '#fff', 2.4)}<span>الرابط بالبايو</span><span id="bioArrow" style="display:block">${icon('up', 52, '#fff', 2.6)}</span>`;
gsap.set('#bio', { xPercent: -50 });
tl.fromTo('#bio', { y: 36, opacity: 0, filter: 'blur(8px)' }, { y: 0, opacity: 1, filter: 'blur(0px)', duration: 0.85, ease: 'expo.out' }, 34.86);
tl.fromTo('#bio', { boxShadow: '0 0 0 0px rgba(18,17,22,0)' }, { boxShadow: '0 0 0 14px rgba(18,17,22,.07)', duration: 0.7, ease: 'sine.out', immediateRender: false }, 35.84);
sfx(34.86, 'pop', 0.4);
hooks.push(t => { $('#bioArrow').style.translate = `0 ${t > 35.2 ? -7 * Math.sin((t - 35.2) * 3.4) ** 2 : 0}px`; });
// hold: slow drift + one soft light pass over the logo
tl.to('#s12-cam', { scale: 1.035, duration: 5.3, ease: 'sine.inOut' }, 33.66);
tl.set('#brandShine', { opacity: 1 }, 36.6);
tl.fromTo('#brandShineBar', { x: 0 }, { x: 620, duration: 1.3, ease: 'power2.inOut' }, 36.6);
sfx(36.42, 'sting', 1);

tl.set({}, {}, DURATION);
}  // end build()

/* ------------------------------------------------------------------ API */
window.__duration = DURATION;
window.__seek = t => { tl.seek(t, true); for (const h of hooks) h(t); };
window.__ready = (async () => {
  const AR = 'مضمون رخيص', LA = 'IB Store 7,000';
  await Promise.all([
    document.fonts.load("700 100px Plex", AR), document.fonts.load("600 100px Plex", AR), document.fonts.load("500 100px Plex", AR),
    document.fonts.load("400 100px 'SA Hazm'", AR), document.fonts.load("400 100px Thmanyah", LA)]);
  await document.fonts.ready;
  build();
  window.__sfx = SFX.sort((a, b) => a.t - b.t);
  await Promise.all([...document.images].map(i => i.decode().catch(() => {})));
  window.__seek(0);
})();
if (!/render=1/.test(location.search)) {
  // interactive preview: ?t=12.3 to inspect a frame, otherwise play in real time
  const m = location.search.match(/t=([\d.]+)/);
  window.__ready.then(() => {
    if (m) return window.__seek(+m[1]);
    const t0 = performance.now();
    const loop = () => { const t = (performance.now() - t0) / 1000; window.__seek(t % DURATION); requestAnimationFrame(loop); };
    loop();
  });
}
