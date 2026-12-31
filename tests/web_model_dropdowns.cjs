/* Admin → Models. A saved ID must not hide the other local text models. */
require('./jail_guard.cjs');
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const {chromium} = require(process.env.READER_PLAYWRIGHT || 'playwright-core');

(async () => {
  const fixture = spawn(process.env.READER_PYTHON || '.venv/bin/python', ['tests/web_fixture.py', '--local-model'],
    {stdio:['ignore', 'pipe', 'inherit']});
  let browser;
  try {
    const {url} = await new Promise((resolve,reject) => {
      createInterface({input:fixture.stdout}).once('line', line => resolve(JSON.parse(line)));
      fixture.once('exit', code => reject(new Error('fixture exited '+code)));
    });
    browser = await chromium.launch({headless:true, executablePath:process.env.READER_CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', args:['--disable-gpu']});
    const page = await browser.newPage({viewport:{width:1300,height:900}, reducedMotion:'reduce'});
    page.setDefaultTimeout(10000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(url+'#admin/models');
    await page.locator('[data-model="qwen3.6-27b-mtp"]').waitFor();

    // The fake provider lists Gemma, Qwen and an embedding model. Only the first two produce text.
    const gemma = 'google/gemma-4-e4b', qwen = 'qwen3.6-27b-mtp';
    const provider = page.locator('#lm-model');
    assert.equal(await provider.inputValue(), gemma);
    await provider.focus();
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Enter');
    assert.equal(await provider.inputValue(), qwen, 'keyboard can replace the saved provider model without clearing it');
    assert.equal(await page.locator('#lm-provider-save').isEnabled(), true, 'choosing a model leaves an unsaved draft');
    await provider.click();
    const option = name => page.getByRole('option',{name,exact:true});
    await option(gemma).waitFor();
    assert.deepEqual(await page.getByRole('option').allTextContents(), [gemma,qwen]);
    await option(gemma).click();
    assert.equal(await provider.inputValue(), gemma);

    const standfirst = page.locator('#lm-model-standfirst');
    await standfirst.click();
    await option(qwen).click();
    assert.equal(await standfirst.inputValue(), qwen);
    await page.locator('#lm-model-keyterms').click();
    await option(gemma).click();
    assert.equal(await page.locator('#lm-model-keyterms').inputValue(), gemma);

    const filing = page.locator('#model-order-model');
    await filing.click();
    await option(qwen).click();
    assert.equal(await filing.inputValue(), qwen);
    const tasks = page.locator('[data-lm=task-models]');
    const local = tasks.locator('[data-model-slot=local] input:visible');
    await local.fill('custom/offline-model');
    await local.press('Escape');
    await local.click();
    await option(gemma).waitFor();
    await page.waitForResponse(response => response.url()===url+'/api/local-model' && response.request().method()==='GET');
    await option(gemma).click();
    assert.equal(await local.inputValue(), gemma, 'task model selection survives a provider status poll');
    await tasks.getByRole('button',{name:'Save task models'}).click();
    await tasks.getByRole('status').filter({hasText:'Saved'}).waitFor();
    await page.reload();
    assert.equal(await local.inputValue(), gemma, 'selected model is restored after saving');
    assert.deepEqual(errors, []);
    console.log('Model dropdowns passed for provider, both queue tasks, filing and task overrides across a status poll.');
  } finally {
    await browser?.close();
    if (fixture.exitCode===null && fixture.signalCode===null) fixture.kill('SIGTERM');
  }
})().catch(error => {console.error(error); process.exitCode=1;});
