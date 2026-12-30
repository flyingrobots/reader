/* #423. Mount the shipped controls with a synthetic trail and all four dense badges. */
require('./jail_guard.cjs');
const assert = require('node:assert/strict');
const {chromium} = require(process.env.READER_PLAYWRIGHT || 'playwright-core');

(async () => {
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.READER_CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    args: ['--disable-gpu', '--disable-background-networking', '--renderer-process-limit=1', '--num-raster-threads=1'],
  });
  try {
    const page = await browser.newPage({offline: true, reducedMotion: 'reduce'});
    const assets = 'src/reader_mcp/web_ui/';
    await page.route('https://reader.test/', route => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><div id="reader-controls-root"></div><footer id="statusline" class="statusline"></footer>',
    }));
    await page.route('https://reader.test/controls.js', route => route.fulfill({path: assets + 'controls/reader-controls.js'}));
    for (const [width, size] of [[699, '12px'], [700, '12px'], [701, '10px']]) {
      // Start at each width so the previous layout's font transitions cannot affect the reading.
      await page.setViewportSize({width, height: 844});
      await page.goto('https://reader.test/');
      await page.addStyleTag({path: assets + 'style.css'});
      await page.addStyleTag({path: assets + 'controls/reader-controls.css'});
      const fonts = await page.evaluate(async () => {
        const {installControls, setStatus} = await import('/controls.js');
        setStatus({
          trail: {items: [{label: 'Notes', current: true}], hidden: [], path: 'library/notes.md'},
          split: {label: '1/2', title: 'Pane 1'}, search: {query: 'note', at: 0, total: 1},
          section: 'Intro', position: '20%',
        });
        installControls({api: async () => ({jobs: [], arrivals: []})}, {theme: 'paper'});
        // The phone grid hides the badges. Check their computed styles even when they have no box.
        const font = selector => getComputedStyle(document.querySelector(selector)).fontSize;
        return {
          breadcrumb: font('#status-location [aria-current="page"]'),
          split: font('#split-indicator'), search: font('#search-chip'),
          section: font('#status-section'), position: font('#status-position'),
        };
      });
      assert.deepEqual(fonts, {breadcrumb: size, split: size, search: size, section: size, position: size},
        `Status line typography at ${width}px`);
      console.log(`${width}px — breadcrumb and four dense badges ${size}`);
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
