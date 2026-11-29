/* ADR 0002: observable feedback, ghost completion and expiry with a controlled browser clock. */
require('./jail_guard.cjs');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const {chromium}=require(process.env.READER_PLAYWRIGHT||'playwright-core');
(async()=>{
 const fixture=spawn(process.env.READER_PYTHON||'.venv/bin/python',['tests/web_fixture.py','--prose'],{stdio:['ignore','pipe','inherit']});let browser;
 try{
  const {url}=await new Promise((resolve,reject)=>{createInterface({input:fixture.stdout}).once('line',line=>resolve(JSON.parse(line)));fixture.once('exit',code=>reject(new Error('Fixture exited '+code)));});
  browser=await chromium.launch({headless:true,executablePath:process.env.READER_CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-gpu','--disable-background-networking']});
  const page=await browser.newPage({viewport:{width:1300,height:900},reducedMotion:'reduce'}),errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.addInitScript(()=>localStorage.setItem('reader.preferences.v1',JSON.stringify({smooth:false,proseColors:'off',theme:'paper'})));
  await page.goto(url+'#read=library/prose.md');await page.locator('#article').waitFor();await page.locator('#main').focus();
  await page.clock.install();await page.clock.pauseAt(new Date());
  await page.keyboard.press('g');await page.locator('#keyboard-ghost').waitFor();
  assert.equal(await page.locator('#status-pending').innerText(),'g');
  assert.equal(await page.locator('#keyboard-ghost').innerText(),'g');
  assert.ok(await page.locator('#key-suggestions [role=option]').count()>1,'multiple continuations form a completion list');
  await page.keyboard.press('Tab');
  const accepted=page.locator('[data-key-outcome=accepted]').last();await accepted.waitFor();
  assert.match(await accepted.innerText(),/Go to top/,'completion reports the actual command');
  assert.equal(await page.locator('#status-pending').count(),0,'accepted keys leave the footer');
  assert.equal(await accepted.locator('kbd').first().evaluate(el=>getComputedStyle(el).backgroundColor),'rgb(22, 101, 52)','accepted keycaps are green');
  const first=await accepted.boundingBox();
  await page.keyboard.press('j');await page.waitForFunction(()=>document.querySelectorAll('[data-key-outcome=accepted]').length===2);
  const rows=await page.locator('[data-key-outcome=accepted]').all(),older=await rows[0].boundingBox(),newer=await rows[1].boundingBox(),footer=await page.locator('#statusline').boundingBox();
  assert.ok(older.y<first.y&&older.y<newer.y&&newer.y+newer.height<=footer.y,'new outcomes push older rows above the footer: '+JSON.stringify({first,older,newer,footer}));
  await page.keyboard.press('g');await page.keyboard.press('j');await page.locator('[data-key-outcome=cancelled]').waitFor();
  assert.match(await page.locator('[data-key-outcome=cancelled]').innerText(),/Cancelled/);
  await page.keyboard.press('g');await page.keyboard.press('!');const rejected=page.locator('[data-key-outcome=invalid]');await rejected.waitFor();
  assert.equal(await rejected.locator('kbd').first().evaluate(el=>getComputedStyle(el).backgroundColor),'rgb(153, 27, 27)','unrecognized sequence is red');
  await page.clock.runFor(181);assert.equal(await rejected.getAttribute('data-phase'),'fading');
  await page.clock.runFor(400);assert.equal(await rejected.count(),0,'rejection disappears quickly');
  await page.keyboard.press('g');await page.clock.runFor(300);
  assert.equal(await page.locator('#status-pending').innerText(),'g','pending chord does not fade while awaiting input');
  await page.keyboard.press('ArrowRight');await page.locator('[data-key-outcome=accepted]').last().waitFor();
  assert.match(await page.locator('[data-key-outcome=accepted]').last().innerText(),/Go to top/);
  await page.screenshot({path:'.reader/web-dev/keyboard-history.png'});
  await page.clock.runFor(1201);assert.equal(await page.locator('[data-key-outcome=accepted]').last().getAttribute('data-phase'),'fading');
  await page.clock.runFor(400);assert.equal(await page.locator('[data-key-outcome]').count(),0,'idle history expires');
  await page.keyboard.press(':');await page.locator('#command-input').fill('abc');await page.keyboard.press('Home');await page.keyboard.press('ArrowRight');
  assert.equal(await page.locator('#command-input').evaluate(el=>el.selectionStart),1,'editing retains native Right Arrow');
  await page.keyboard.press('Escape');await page.locator('#main').focus();await page.keyboard.press('g');
  await page.setViewportSize({width:390,height:844});assert.equal(await page.locator('#key-feedback').isVisible(),false,'phone behavior remains hidden');
  assert.deepEqual(errors,[]);console.log('Keyboard history passed: paired labels, stack geometry, completion, cancellation, color, timed fade, typing and mobile.');
 }finally{await browser?.close();if(fixture.exitCode===null){fixture.kill('SIGTERM');await new Promise(resolve=>fixture.once('exit',resolve));}}
})().catch(error=>{console.error(error);process.exitCode=1;});
