#!/usr/bin/env node
/*
 * Frame-accurate renderer for the composition in ../index.html.
 *
 * The page exposes window.__ready (Promise) and window.__seek(t).  We start a
 * tiny static server, open N Chromium pages, split the frame range between
 * them and screenshot every (sub)frame.  Motion blur is done later in ffmpeg
 * by averaging the sub-frames that fall inside the shutter window.
 *
 *   node tools/render.js --out <dir> [--fps 30] [--sub 3] [--workers 4]
 *                        [--from 0] [--to <seconds>] [--only 12.3,15,20]
 */
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const args = Object.fromEntries(process.argv.slice(2).reduce((a, v, i, arr) => {
  if (v.startsWith('--')) a.push([v.slice(2), arr[i + 1] && !arr[i + 1].startsWith('--') ? arr[i + 1] : true]);
  return a;
}, []));
const FPS = +(args.fps || 30);
const SUB = +(args.sub || 1);            // sub-frames per output frame
const SHUTTER = +(args.shutter || 0.5);  // fraction of the frame interval the shutter is open
const WORKERS = +(args.workers || 4);
const OUT = path.resolve(args.out || path.join(ROOT, 'frames'));
const FORMAT = args.png ? 'png' : 'jpeg';
fs.mkdirSync(OUT, { recursive: true });

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.json': 'application/json', '.webp': 'image/webp' };
function serve() {
  return new Promise(res => {
    const srv = http.createServer((req, rsp) => {
      const p = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
      if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { rsp.writeHead(404); return rsp.end(); }
      rsp.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
      fs.createReadStream(p).pipe(rsp);
    });
    srv.listen(0, '127.0.0.1', () => res(srv));
  });
}

(async () => {
  const srv = await serve();
  const url = `http://127.0.0.1:${srv.address().port}/index.html?render=1`;
  const browser = await chromium.launch({ args: ['--font-render-hinting=none'] });

  // figure out duration from the page
  const probe = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  await probe.goto(url);
  const DURATION = await probe.evaluate(async () => { await window.__ready; return window.__duration; });
  if (args.sfx) {
    const cues = await probe.evaluate(() => window.__sfx);
    fs.writeFileSync(path.resolve(args.sfx), JSON.stringify(cues, null, 1));
    console.log(`wrote ${cues.length} sfx cues -> ${args.sfx}`);
  }
  await probe.close();
  if (args['sfx-only']) { await browser.close(); srv.close(); return; }

  // list of [index, time] jobs
  const jobs = [];
  if (args.only) {
    String(args.only).split(',').map(Number).sort((a, b) => a - b).forEach((t, i) => jobs.push([i, t, `still_${t.toFixed(2)}`]));
  } else {
    const from = +(args.from || 0), to = Math.min(+(args.to || DURATION), DURATION);
    const f0 = Math.round(from * FPS), f1 = Math.round(to * FPS);
    for (let f = f0; f < f1; f++) for (let s = 0; s < SUB; s++) {
      const t = f / FPS + (SUB > 1 ? (s / SUB) * (SHUTTER / FPS) : 0);
      const idx = (f - f0) * SUB + s;
      jobs.push([idx, t, String(idx).padStart(6, '0')]);
    }
  }
  console.log(`duration ${DURATION.toFixed(2)}s, ${jobs.length} images, ${WORKERS} workers -> ${OUT}`);

  const t0 = Date.now(); let done = 0;
  const chunk = Math.ceil(jobs.length / WORKERS);
  await Promise.all(Array.from({ length: WORKERS }, async (_, w) => {
    const mine = jobs.slice(w * chunk, (w + 1) * chunk);
    if (!mine.length) return;
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
    page.on('console', m => { if (m.type() === 'error') console.log(`[w${w}]`, m.text()); });
    page.on('pageerror', e => console.log(`[w${w}] pageerror`, e.message));
    await page.goto(url);
    await page.evaluate(() => window.__ready);
    const cdp = await page.context().newCDPSession(page);
    // Warm-up: play the timeline forward in frame steps up to this worker's
    // first frame so lazily-initialised tweens record the same start values
    // they would during a linear playback.
    await page.evaluate(([t1, fps]) => { for (let t = 0; t < t1; t += 1 / fps) window.__seek(t); }, [mine[0][1], FPS]);
    let prev = mine[0][1];
    for (const [, t, name] of mine) {
      if (args.only && t - prev > 1 / FPS) await page.evaluate(([a, b, fps]) => { for (let x = a; x < b; x += 1 / fps) window.__seek(x); }, [prev, t, FPS]);
      prev = t;
      await page.evaluate(t => { window.__seek(t); }, t);
      const shot = await cdp.send('Page.captureScreenshot', FORMAT === 'png'
        ? { format: 'png', optimizeForSpeed: true }
        : { format: 'jpeg', quality: 94, optimizeForSpeed: true });
      fs.writeFileSync(path.join(OUT, `${name}.${FORMAT === 'png' ? 'png' : 'jpg'}`), Buffer.from(shot.data, 'base64'));
      if (++done % 200 === 0) {
        const el = (Date.now() - t0) / 1000;
        console.log(`  ${done}/${jobs.length}  ${(done / el).toFixed(1)} img/s  eta ${((jobs.length - done) / (done / el)).toFixed(0)}s`);
      }
    }
    await page.close();
  }));
  console.log(`rendered ${jobs.length} images in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  await browser.close();
  srv.close();
})().catch(e => { console.error(e); process.exit(1); });
