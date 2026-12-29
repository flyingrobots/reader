/* An empty inbox is a successful idle state, even though filing is disabled. */
require('./jail_guard.cjs');
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const {chromium} = require(process.env.READER_PLAYWRIGHT || 'playwright-core');

(async () => {
  const fixture = spawn(process.env.READER_PYTHON || '.venv/bin/python', ['tests/web_fixture.py'],
    {stdio: ['ignore', 'pipe', 'inherit']});
  let browser;
  try {
    const {url} = await new Promise((resolve, reject) => {
      createInterface({input:fixture.stdout}).once('line', line => resolve(JSON.parse(line)));
      fixture.once('exit', code => reject(new Error('Fixture exited '+code)));
    });
    browser = await chromium.launch({executablePath:process.env.READER_CHROME ||
      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', args:['--disable-gpu']});
    const page = await browser.newPage();
    for (const [reason, message, expected] of [
      ['empty', 'The inbox is empty.', 'Nothing to file.'],
      ['claims', 'Filing already assigned to another reader.', 'Filing already assigned.'],
      ['error', 'First error. Second error.', 'Check the inbox errors above.'],
    ]) {
      await page.route('**/api/inbox', route => route.fulfill({json:{
        arrivals:[], blocked:{reason,message}, pending:false, runner:{status:'finished',message:'Intake verified and committed.'},
      }}));
      await page.goto(url+'#admin/inbox');
      await page.locator('#inbox-blocked[data-reason='+reason+']').waitFor();
      assert.equal(await page.locator('#inbox-mail-note').textContent(), expected);
      assert.ok(await page.locator('#inbox-mail').isDisabled());
      await page.goto('about:blank');
      await page.unroute('**/api/inbox');
    }
  } finally {
    await browser?.close();
    fixture.kill();
  }
})().catch(error => {console.error(error);process.exitCode=1;});
