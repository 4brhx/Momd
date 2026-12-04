// Rasterize SVG / HTML files to PNG (or print HTML to PDF) with headless Chromium (Playwright).
// usage: node raster.js jobs.json
//   jobs.json = [{"src": "a.svg", "out": "a.png", "w": 1080, "h": 1080, "bg": false}, ...]
//   w/h = output size in px (the source should be laid out at that size);
//   bg = false keeps transparency; "pdf": true prints the page to a PDF instead (page size from CSS @page).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ deviceScaleFactor: 1 })).newPage();
  for (const j of jobs) {
    await page.setViewportSize({ width: j.w, height: j.h });
    await page.goto('file://' + path.resolve(j.src));
    await page.evaluate(() => document.fonts.ready);
    if (j.pdf) {
      await page.pdf({ path: j.out, printBackground: true, preferCSSPageSize: true });
      continue;
    }
    await page.screenshot({ path: j.out, omitBackground: !j.bg, clip: { x: 0, y: 0, width: j.w, height: j.h } });
  }
  await browser.close();
})();
