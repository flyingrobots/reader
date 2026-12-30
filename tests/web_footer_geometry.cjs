/* #420. Exercise the shipped styles together. At 300px tall, Chat and Versions
   hit the available-height limit even without a progress rail. */
require('./jail_guard.cjs');
const assert = require('node:assert/strict');
const {chromium} = require(process.env.READER_PLAYWRIGHT || 'playwright-core');

async function geometry(page, progress) {
  return page.evaluate(state => {
    const rail = document.querySelector('#reading-progress');
    rail.hidden = state === 'hidden';
    if (state === 'absent') rail.remove();
    const rect = selector => document.querySelector(selector).getBoundingClientRect();
    const inset = selector => innerHeight - rect(selector).bottom;
    const measured = {
      status: rect('#statusline').height,
      progress: rail.getBoundingClientRect().height,
      slider: rail.querySelector('.progress-slider').getBoundingClientRect().height,
      find: inset('.find-bar'),
      queue: inset('.queue-panel'),
      chat: inset('.chat-panel'),
      chatTop: rect('.chat-panel').top,
      sheet: inset('[data-panel-sheet]'),
      versions: inset('[data-panel-sheet="versions-panel"]'),
      versionsHeight: rect('[data-panel-sheet="versions-panel"]').height,
      articlePadding: parseFloat(getComputedStyle(document.querySelector('.document-shell')).paddingBottom),
      summon: inset('.summon'),
      explorer: inset('.file-explorer'),
      scratch: innerHeight - rect('.scratch').height,
    };
    if (innerWidth < 700) measured.split = inset('.split-pane');
    document.body.classList.add('two-page');
    measured.pages = inset('#smooth-wrapper');
    document.body.classList.remove('two-page');
    if (state === 'absent') document.querySelector('#statusline').append(rail);
    return measured;
  }, progress);
}

(async () => {
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.READER_CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    args: ['--disable-gpu', '--disable-background-networking', '--renderer-process-limit=1', '--num-raster-threads=1'],
  });
  try {
    const page = await browser.newPage();
    // Overlay hosts from otherwise mutually exclusive Reader views. A tall child
    // makes the Versions sheet use its real max-height instead of fitting content.
    await page.setContent(`<!doctype html>
      <div id="smooth-wrapper"><div class="document-shell"></div></div>
      <button class="summon"></button><aside class="file-explorer"></aside>
      <div class="scratch"></div><div class="split-root split-narrow"><div class="split-pane focused"></div></div>
      <div id="find-bar" class="find-bar" data-ui="shadcn"><div>Find</div></div>
      <aside class="queue-panel"></aside><aside class="chat-panel"></aside>
      <div class="fixed" data-panel-sheet="thread-panel"></div>
      <div class="fixed" data-panel-sheet="versions-panel"><div style="height:100vh"></div></div>
      <footer id="statusline" class="statusline"><nav id="reading-progress" class="reading-progress">
        <div id="progress-controls-slot"><div class="progress-rail"><div class="progress-slider"></div></div></div>
      </nav></footer>`);
    for (const path of ['style.css', 'controls/reader-controls.css']) {
      await page.addStyleTag({path: 'src/reader_mcp/web_ui/' + path});
    }
    const cdp = await page.context().newCDPSession(page);
    let cases = 0;
    // On taller phones Chat is capped at 74vh (592px at 800px) or 640px.
    for (const [width, height, chatCap] of [[701,300], [700,300], [640,300], [700,800,592], [700,1000,640]]) {
      await page.setViewportSize({width, height});
      const phone = width <= 700;
      const footer = phone ? 112 : 48;
      for (const safe of [0, 34]) {
        await cdp.send('Emulation.setSafeAreaInsetsOverride', {insets: {bottom: safe}});
        for (const state of ['shown', 'hidden', 'absent']) {
          const actual = await geometry(page, state);
          const label = `${width}x${height}, safe area ${safe}px, progress ${state}`;
          const progress = state === 'shown' ? (phone ? 25 : 18) : 0;
          const chrome = footer + safe + progress;
          const sheet = footer + (phone ? safe : 0);
          // Only Find, queue and Chat track the optional rail. Other surfaces
          // keep their own spacing and safe-area policies (docs/web.md).
          assert.deepEqual(actual, {
            status: footer + safe, progress, slider: progress, find: chrome + 12, queue: chrome,
            chat: chrome, chatTop: chatCap ? height - chrome - chatCap : 0,
            sheet, versions: sheet, versionsHeight: height - sheet,
            articlePadding: footer + (phone ? 60 : 92) + safe,
            summon: footer + (phone ? 40 : 15), explorer: sheet + 3,
            scratch: footer, pages: footer + 3, ...(width < 700 ? {split: footer} : {}),
          }, label);
          cases++;
        }
      }
    }
    console.log(`Footer geometry passed (${cases} cases)`);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
