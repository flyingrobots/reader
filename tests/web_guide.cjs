/* Built-in help and a same-named library document have different routing and storage. */
require('./jail_guard.cjs');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const {readdirSync,readFileSync,statSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const {chromium}=require(process.env.READER_PLAYWRIGHT||'playwright-core');

function tree(root){
  return readdirSync(root,{recursive:true}).sort().map(path=>{
    const file=join(root,path);
    return [path,statSync(file).isFile()?createHash('sha256').update(readFileSync(file)).digest('hex'):null];
  });
}
(async()=>{
 const fixture=spawn(process.env.READER_PYTHON||'.venv/bin/python',['tests/web_fixture.py','--guide','--search-page'],{stdio:['ignore','pipe','inherit']});let browser;
 try{
  const {url,root}=await new Promise((resolve,reject)=>{createInterface({input:fixture.stdout}).once('line',line=>resolve(JSON.parse(line)));fixture.once('exit',code=>reject(new Error('Fixture exited '+code)));});
  browser=await chromium.launch({headless:true,executablePath:process.env.READER_CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-gpu','--disable-background-networking','--disable-breakpad','--disable-crash-reporter','--disk-cache-size=10485760']});
  const page=await browser.newPage({viewport:{width:1500,height:900},reducedMotion:'reduce'});
  const requests=[],errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(url);
  await page.locator('#home-title').waitFor();
  await page.evaluate(()=>document.fonts.ready);
  const before=tree(root);
  const home=page.locator('.issue-masthead').getByRole('link',{name:'Reader Guide',exact:true});
  assert.ok(await home.isVisible(),'home has a guide entry');
  page.on('request',r=>requests.push(r.url()));
  await page.locator('#main').focus();
  await page.keyboard.type(':guide');await page.keyboard.press('Enter');
  const first=page.locator('#article a').filter({hasText:'First steps'});
  await first.waitFor();
  await page.locator('#outline-rail a').first().waitFor();
  assert.deepEqual(requests,[],'opening guide contents is offline');
  await first.focus();
  await page.keyboard.press('Shift+K');
  const routes=await page.evaluate(async()=>{
    const {guideLink}=await import('./assets/controls/reader-controls.js');
    return ['voices-and-chat.md#read-aloud','themes.md#colors-in-the-prose','reading-and-layouts.md#find-a-word-in-this-document'].map(target=>{
      const link=document.createElement('a');
      link.setAttribute('href',target);
      guideLink(link,'Reader');
      return link.getAttribute('href');
    });
  });
  assert.deepEqual({routes,originals:await page.locator('.document-footer a').count(),api:requests.filter(r=>r.includes('/api/'))},{
    routes:['#read=%3Aguide%2Fvoices-and-chat.md&h=read-aloud','#read=%3Aguide%2Fthemes.md&h=colors-in-the-prose','#read=%3Aguide%2Freading-and-layouts.md&h=find-a-word-in-this-document'],
    originals:0,api:[],
  });
  await first.click();
  await page.locator('.document-shell #article h1.document-title').filter({hasText:'First steps'}).waitFor();
  await page.waitForFunction(()=>document.querySelector('#article img')?.naturalWidth>0);
  await page.locator('#article p').first().selectText();
  await page.keyboard.press('a');
  assert.equal(await page.locator('#selection-tools').isVisible(),false);
  await page.goBack();
  await first.filter({hasText:'Read'}).waitFor();
  assert.deepEqual(requests.filter(r=>r.includes('/api/')),[]);
  assert.deepEqual(tree(root),before);
  await page.evaluate(async()=>{
    const {guideLink}=await import('./assets/controls/reader-controls.js');
    const anchor=document.createElement('a');anchor.href='first-steps.md';
    guideLink(anchor,'Another reader');
    if(anchor.textContent)throw new Error('Another participant inherited the read mark');
  });
  const queue=page.waitForRequest(r=>r.url().includes('/api/queue?'));
  await page.locator('#main').focus();
  await page.keyboard.press('Space');await page.keyboard.press('r');
  assert.equal(new URL((await queue).url()).searchParams.has('current'),false,'queue never treats guide as a library work');
  await page.keyboard.press('Escape');
  await page.keyboard.press('?');
  await page.locator('#help-body').getByRole('link',{name:'Reader Guide'}).click();
  await page.goto(url+'#search='+encodeURIComponent('q=keyboard&mode=words'));
  const group=page.getByRole('region',{name:'Reader Guide'});
  await group.getByRole('link').first().waitFor();
  assert.match(await group.textContent(),/keyboard/i);
  await group.getByRole('button').click();
  assert.equal(await group.getByRole('link').first().isVisible(),false);
  await page.goto(url+'#read='+encodeURIComponent('library/guide.md'));
  await page.locator('#article').filter({hasText:'A vault guide.'}).waitFor();
  assert.deepEqual(errors,[]);
 }finally{await browser?.close();fixture.kill();}
})().catch(error=>{console.error(error);process.exitCode=1;});
