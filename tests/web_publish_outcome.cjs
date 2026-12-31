/* Publish watches one upload's run. A receipt moves before commit, and the latest run can change between polls. */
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
    await page.goto(url+'#admin/publish');
    const submit = page.locator('#publish-submit'), files = page.locator('#publish-files');
    const badge = page.locator('[data-publish-badge]'), note = page.locator('#publish-note');
    const steps = page.locator('#publish-steps');
    await files.setInputFiles({name:'report.md',mimeType:'text/markdown',buffer:Buffer.from('# Report')});

    // Replay responses from the two independent APIs. web_publish.cjs covers an actual upload and commit.
    const commit = {hash:'a'.repeat(40),short:'a'.repeat(12),subject:'File report'};
    const active = {run_id:'ours',status:'running'};
    const finished = {...active,status:'finished',filed:1,commit};
    let runner = active, delivery = 'filed';
    await page.route('**/api/inbox/deliveries*', route=>{
      const id = new URL(route.request().url()).searchParams.get('id');
      return route.fulfill({json:{id,status:delivery,integrity:'intact',bundle_path:'library/report'}});
    });
    await page.route('**/api/inbox', route=>{
      if (route.request().method()==='POST') return route.fulfill({json:{run_id:active.run_id,state:active}});
      const model_chain = {run_id:runner.run_id,steps:[{message:runner.run_id+' '+runner.status}]};
      return route.fulfill({json:{runner,model_chain,arrivals:[]}});
    });

    await submit.click();
    await steps.filter({hasText:'ours running'}).waitFor();
    assert.equal(await badge.textContent(),'Filing','moving the receipt does not confirm a commit');
    assert.equal(await submit.isDisabled(),true);
    runner = finished;
    await note.filter({hasText:'Filed and committed'}).waitFor();
    assert.equal(await badge.textContent(),'Filed');

    const unconfirmed = async (next,status) => {
      runner = next;
      delivery = status;
      await submit.click();
      await note.waitFor();
      assert.equal(await badge.textContent(),'Filing unconfirmed',JSON.stringify(next));
      assert.match(await note.textContent(),/Check Inbox/);
      assert.doesNotMatch(await note.textContent(),/Filed and committed|stays safely in the inbox/);
      assert.equal(await submit.isEnabled(),true);
      assert.equal(await files.isEnabled(),true);
    };
    await unconfirmed({...finished,commit:null},'filed');
    await unconfirmed({...finished,filed:0},'filed');
    await unconfirmed(finished,'not_found');
    await unconfirmed({...active,status:'failed',message:'Commit failed.'},'filed');
    assert.match(await note.textContent(),/failed/i);
    await unconfirmed({...active,status:'stopped',message:'Filing stopped.'},'filed');
    assert.match(await note.textContent(),/stopped/i);

    // A resumed tab sees another run's result. Neither its commit nor its activity belongs to this upload.
    runner = active;
    delivery = 'awaiting_filing';
    await submit.click();
    await steps.filter({hasText:'ours running'}).waitFor();
    runner = {...finished,run_id:'replacement'};
    await note.filter({hasText:'Check Inbox'}).waitFor();
    assert.equal(await badge.textContent(),'Filing unconfirmed');
    assert.doesNotMatch(await steps.textContent(),/replacement/);
    assert.equal(await submit.isEnabled(),true,'a newer run releases the form even for a still-waiting upload');
    await unconfirmed(runner,'filed');
    // Our batch committed another file and deferred this upload. A retry moves
    // this receipt between the first terminal run read and the delivery read.
    runner = {...finished,deferred:1};
    await page.route(target=>target.pathname==='/api/inbox/deliveries' && target.searchParams.has('id'), route=>{
      runner = {...active,run_id:'retry'};
      return route.fallback();
    }, {times:1});
    await submit.click();
    await note.waitFor();
    const crossed = {badge:await badge.textContent(),note:await note.textContent()};
    assert.equal(runner.run_id,'retry','the receipt read actually crossed into the retry');

    // A start request can be accepted even if the reply never reaches the browser.
    await page.route('**/api/inbox',route=>route.request().method()==='POST' ? route.abort('failed') : route.fallback());
    await submit.click();
    await note.waitFor();
    const lost = {badge:await badge.textContent(),note:await note.textContent()};
    assert.deepEqual([crossed.badge,lost.badge],['Filing unconfirmed','Filing unconfirmed'],
      'neither a previous batch commit nor a lost start response establishes the outcome');
    assert.match(crossed.note,/Check Inbox/);
    assert.doesNotMatch(lost.note,/safely in the inbox|didn’t start/);
    assert.equal(await submit.isEnabled(),true);
    await note.getByRole('link',{name:'Check Inbox'}).click();
    await page.locator('#inbox').waitFor();
    assert.deepEqual(errors,[]);
    console.log('Publish outcomes passed: move before commit, missing commit, failure, stop and supersession.');
  } finally {
    await browser?.close();
    if (fixture.exitCode===null && fixture.signalCode===null) fixture.kill('SIGTERM');
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
