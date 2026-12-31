/* Publish can lose the delivery reply after the server has stored the upload. */
require('./jail_guard.cjs');
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const {chromium} = require(process.env.READER_PLAYWRIGHT || 'playwright-core');

(async () => {
  const fixture = spawn(process.env.READER_PYTHON || '.venv/bin/python', ['tests/web_fixture.py','--inbox'],
    {stdio:['ignore','pipe','inherit']});
  let browser;
  try {
    const {url} = await new Promise((resolve,reject)=>{
      createInterface({input:fixture.stdout}).once('line', line=>resolve(JSON.parse(line)));
      fixture.once('exit', code=>reject(new Error('fixture exited '+code)));
    });
    browser = await chromium.launch({headless:true, executablePath:process.env.READER_CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', args:['--disable-gpu']});
    const page = await browser.newPage({reducedMotion:'reduce'});
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', error=>errors.push(error.message));
    await page.route('**/api/private', route=>route.fulfill({json:{installed:true,initialized:true,unlocked:true,items:[]}}));
    await page.goto(url+'#admin/publish');
    await page.locator('[data-private-state=unlocked]').waitFor();
    const submit = page.locator('#publish-submit'), badge = page.locator('[data-publish-badge]');
    const steps = page.locator('#publish-steps'), note = page.locator('#publish-note');
    const error = page.locator('#publish-error');
    const send = async (name,handler) => {
      await page.locator('#publish-files').setInputFiles({name,mimeType:'text/markdown',buffer:Buffer.from('# Test report')});
      await page.route('**/api/inbox/deliveries',handler,{times:1});
      await submit.click();
      await error.waitFor();
    };
    // Let the real synthetic server store the document, then lose the reply.
    let receipt;
    await send('report.md',async route=>{
      const response = await route.fetch();
      receipt = await response.json();
      await route.abort('failed');
    });
    assert.equal(receipt.integrity,'intact');
    assert.equal(receipt.status,'awaiting_filing');
    assert.equal(await badge.textContent(),'Upload unconfirmed','the upload reached Reader even though the reply was lost');
    assert.doesNotMatch(await steps.textContent(),/failed|receipt checked/i);
    await note.getByRole('link',{name:'Check Inbox'}).waitFor();
    assert.equal(await submit.isEnabled(),true);
    const toast = page.locator('[data-sonner-toast]').filter({hasText:/Reader isn’t reachable|Reader is reachable again/});
    await toast.waitFor();
    assert.doesNotMatch(await toast.textContent(),/Your last change wasn’t saved/);

    await send('refused.md',route=>route.fulfill({status:429,json:{error:'Too many uploads'}}));
    assert.equal(await error.textContent(),'Too many uploads');
    assert.match(await steps.textContent(),/The upload failed/);

    await page.locator('[data-publish-level=machine-only] [data-slot=radio-group-item]').click();
    await send('local.md',route=>route.abort('failed'));
    assert.equal(await badge.textContent(),'Upload unconfirmed');
    assert.doesNotMatch(await steps.textContent(),/failed|stored|receipt checked/i);
    assert.doesNotMatch(await note.textContent(),/Inbox/);
    assert.equal(await note.getByRole('link',{name:'Check Encrypted'}).getAttribute('href'),'#admin/encrypted');
    assert.deepEqual(errors,[]);
    console.log('Publish lost upload replies passed: stored receipt, explicit error and machine-only recovery.');
  } finally {
    await browser?.close();
    if (fixture.exitCode===null && fixture.signalCode===null) fixture.kill('SIGTERM');
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
