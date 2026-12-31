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
    await page.getByRole('listbox').waitFor();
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
    await page.locator('[data-setting=keyterms]').getByRole('button',{name:'Show text models'}).click();
    await option(gemma).click();
    assert.equal(await page.locator('#lm-model-keyterms').inputValue(), gemma);

    await page.setViewportSize({width:390,height:844});
    const filing = page.locator('#model-order-model');
    await filing.click();
    await option(qwen).click();
    assert.equal(await filing.inputValue(), qwen);
    const tasks = page.locator('[data-lm=task-models]');
    const local = tasks.locator('[data-model-slot=local] input[role=combobox]:visible');
    await local.fill('custom/offline-model');
    await local.click();
    await option(gemma).waitFor();
    await page.route('**/api/local-model', async route=>{
      const response = await route.fetch();
      const status = await response.json();
      status.server.available.push({key:'new-on-disk',name:'New on disk',type:'llm'});
      await route.fulfill({response,json:status});
    }, {times:1});
    await option('new-on-disk').waitFor();
    assert.equal(await local.inputValue(), 'custom/offline-model', 'a catalog refresh retains typed text');
    await local.press('Escape');
    await page.getByRole('listbox').waitFor({state:'hidden'});
    assert.equal(await local.inputValue(), 'custom/offline-model', 'Escape retains a typed ID');
    await local.click();
    await option(gemma).click();
    assert.equal(await local.inputValue(), gemma, 'task model selection survives a provider status poll');
    await tasks.getByRole('button',{name:'Save task models'}).click();
    await tasks.getByRole('status').filter({hasText:'Saved'}).waitFor();
    await page.reload();
    assert.equal(await local.inputValue(), gemma, 'selected model is restored after saving');

    // Replay both forms of local-model discovery. LM Studio can expose only IDs
    // when its native metadata and CLI listing are unavailable.
    const suggestions = async (model,loaded,available) => {
      const status = await page.request.get(url+'/api/local-model').then(response=>response.json());
      status.provider.model = status.settings.provider.model = model;
      Object.assign(status.server,{state:'ready',running:true,loaded,available});
      await page.route('**/api/local-model', route=>route.fulfill({json:status}));
      await page.reload();
      await page.locator('[data-lm=server][data-server-state=ready]').waitFor();
      await local.click();
      await option(qwen).waitFor();
      const ids = await page.getByRole('option').allTextContents();
      await local.press('Escape');
      await page.unroute('**/api/local-model');
      return ids;
    };
    const untyped = await suggestions('E5-small', [
      {id:qwen}, {id:'text-embedding-nomic-embed-text-v1.5'}, {id:'BAAI/bge-m3'}, {id:'MiniLM-L6'}
    ], []);
    const typed = await suggestions('vector-only', [
      {id:'vector-only',type:'embedding'}, {id:'other-vector'}, {id:qwen,type:'llm'}
    ], [
      {key:'vendor/other-vector',name:'Other vector',type:'embedding'},
      {key:'e5-text',name:'Explicit text model',type:'llm'}
    ]);
    assert.deepEqual({untyped,typed},{untyped:[qwen],typed:['e5-text',qwen]},
      'exclude embedding IDs from suggestions, including loaded aliases and the configured provider');
    const qualified = await suggestions('vectors/common', [
      {id:qwen,type:'llm'}, {id:'legacy-vector',type:'embeddings'}, {id:'other',type:'embedding'}
    ], [
      {key:'chat/common',name:'Chat',type:'llm'},
      {key:'vectors/common',name:'Vectors',type:'embedding'},
      {key:'vectors/another',name:'Another vector',type:'embeddings'},
      {key:'vendor/other',name:'Alias for a loaded vector',type:'llm'}
    ]);
    assert.deepEqual(qualified,['chat/common',qwen],
      'retain distinct qualified text IDs and exclude both embedding types and unqualified aliases');
    await local.fill('vendor/custom-embed');
    assert.equal(await local.inputValue(), 'vendor/custom-embed', 'discovery heuristics never restrict a manually typed ID');
    // The save API accepts at most 200 characters, including the leading letter, digit or slash.
    const longest = '/'+'a'.repeat(199);
    const valid = await suggestions('invalid..provider', [
      {id:qwen}, {id:'-invalid-prefix'}, {id:longest}, {id:longest+'x'}
    ], [
      {key:'My Model',name:'Invalid ID',type:'llm'},
      {key:'vendor/a._@:+-1',name:'Valid punctuation',type:'llm'}
    ]);
    assert.deepEqual(valid,['vendor/a._@:+-1',qwen,longest], 'suggest only IDs accepted by local_model.model_id');
    await local.fill('My Model');
    assert.equal(await local.inputValue(), 'My Model', 'manual edits remain unrestricted until save');
    assert.deepEqual(errors, []);
    console.log('Model dropdowns passed for provider, both queue tasks, filing and task overrides across a status poll.');
  } finally {
    await browser?.close();
    if (fixture.exitCode===null && fixture.signalCode===null) fixture.kill('SIGTERM');
  }
})().catch(error => {console.error(error); process.exitCode=1;});
