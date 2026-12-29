require('./jail_guard.cjs');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const {chromium}=require(process.env.READER_PLAYWRIGHT||'playwright-core');
const essay='library/essays/tidal/';
(async()=>{
 const fixture=spawn(process.env.READER_PYTHON||'.venv/bin/python',['tests/web_fixture.py','--editions','--versions'],{stdio:['ignore','pipe','inherit']});let browser;
 try{
  const {url,root}=await new Promise((resolve,reject)=>{createInterface({input:fixture.stdout}).once('line',line=>resolve(JSON.parse(line)));fixture.once('exit',code=>reject(new Error('Fixture exited '+code)));});
  browser=await chromium.launch({headless:true,executablePath:process.env.READER_CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--no-sandbox','--disable-gpu']});
  const errors=[];
  const ready=page=>page.waitForFunction(()=>document.querySelector('#article')&&!document.querySelector('.resume-pending'));
  const {writeFileSync}=require('node:fs');
  const {join}=require('node:path');
  const path='library/bookmark-edge.md';
  const openEdge=async (layout,demo=false)=>{
    const page=await browser.newPage({viewport:{width:1300,height:800},reducedMotion:'reduce'});
    page.setDefaultTimeout(5000);
    const requests=[];
    page.on('request',req=>{if(req.url().endsWith('/api/named-bookmarks'))requests.push(req.postDataJSON());});
    await page.addInitScript(({layout,demo})=>{
      localStorage.setItem('reader.preferences.v1',JSON.stringify({layout,smooth:false,nextReads:false,participant:'Edge '+layout}));
      if(demo)window.readerStaticDemo={serves:{}};
    },{layout,demo});
    const opened=page.waitForResponse(response=>response.url().endsWith('/api/history'));
    await page.goto(url+'#read='+encodeURIComponent(path));
    await ready(page);await opened;
    return {page,requests};
  };
  const results={};
  {
    const table=i=>'| Table '+i+' | Value |\n|---|---|\n'+Array.from({length:12},(_,j)=>'| row '+j+' | data |').join('\n');
    writeFileSync(join(root,path),'# Header\n\n'+Array.from({length:14},(_,i)=>table(i)).join('\n\n')+'\n');
    const {page}=await openEdge('spread');
    await page.keyboard.press('G');
    await page.waitForFunction(()=>+document.querySelector('#progress-slider').getAttribute('aria-valuenow')>60);
    const expected=await page.evaluate(()=>[...document.querySelectorAll('#article table[data-place-start]')]
      .filter(el=>{const r=el.getBoundingClientRect();return r.left>=0&&r.left<innerWidth;}).map(el=>+el.dataset.placeStart));
    assert.ok(expected.length&&expected[0]>500,'a late table is on screen');
    const added=page.waitForResponse(r=>r.url().endsWith('/api/named-bookmarks')&&r.request().postDataJSON().action==='add');
    await page.keyboard.press('B');
    results.table=(await added).request().postDataJSON().start===expected[0];
    await page.close();
  }
  {
    const quote='Unique passage.';
    writeFileSync(join(root,path),quote+'\n');
    const {page}=await openEdge('scroll');
    const added=page.waitForResponse(r=>r.url().endsWith('/api/named-bookmarks')&&r.request().postDataJSON().action==='add');
    await page.keyboard.press('B');
    assert.ok((await added).ok());
    writeFileSync(join(root,path),'Earlier paragraph.\n\n'.repeat(80)+'Added context. '+quote+'\n');
    const listed=page.waitForResponse(r=>r.url().endsWith('/api/named-bookmarks'));
    await page.reload();await ready(page);
    assert.equal((await (await listed).json()).items[0].location.status,'relocated');
    await page.keyboard.press(':');await page.keyboard.type('bookmarks');await page.keyboard.press('Enter');
    results.relocated=(await page.locator('#list-body .list-item').innerText()).includes('Passage');
    await page.keyboard.press('Enter');
    await page.waitForFunction(()=>{
      const el=document.querySelector('#article [data-named-bookmark]');
      return el?.textContent.includes('Added context.')&&el.getBoundingClientRect().top<innerHeight;
    });
    await page.close();
  }
  {
    const {page,requests}=await openEdge('scroll',true);
    await page.keyboard.press('B');
    results.demo=requests.length===0;
    if(results.demo)await page.getByText('Needs Reader on your computer',{exact:false}).first().waitFor();
    await page.close();
  }
  assert.deepEqual(results,{table:true,relocated:true,demo:true});
  for(const layout of ['scroll','spread']){
    const page=await browser.newPage({viewport:{width:1300,height:800},reducedMotion:'reduce'});
    page.setDefaultTimeout(4500);
    page.on('pageerror',error=>errors.push(error.message));
    await page.addInitScript(value=>localStorage.setItem('reader.preferences.v1',value),
      JSON.stringify({layout,smooth:false,nextReads:false,participant:'Named '+layout}));
    const opened=page.waitForResponse(response=>response.url().endsWith("/api/history"));
    await page.goto(url+'#read='+encodeURIComponent(essay+'tidal.v3.md'));
    await ready(page);await opened;
    const command=async text=>{
      await page.keyboard.press(':');
      await page.keyboard.type(text);
      await page.keyboard.press('Enter');
    };
    const writes=[];
    page.on('request',req=>{if(req.method()==='POST'&&/api\/(seen|queue|annotations)/.test(req.url()))writes.push(req.url());});
    await page.keyboard.press('G');
    await page.waitForFunction(()=>+document.querySelector('#progress-slider').getAttribute('aria-valuenow')>60);
    await command('bookmark Tide');
    const marker=page.locator('#article [data-named-bookmark]').first();
    await marker.waitFor({state:'attached'});
    await page.keyboard.press('g');await page.keyboard.press('g');
    await page.waitForFunction(()=>+document.querySelector('#progress-slider').getAttribute('aria-valuenow')<10);
    await command('bookmarks');
    const row=page.locator('#list-body .list-item').first();
    await row.waitFor();
    assert.match(await row.innerText(),/Tide/);
    await page.keyboard.press('Enter');
    await page.waitForFunction(()=>{
      const r=document.querySelector('[data-named-bookmark]').getBoundingClientRect();
      return r.left<innerWidth&&r.right>0&&r.bottom>0&&r.top<innerHeight;
    });
    await command('bookmarks');
    await row.waitFor();
    page.once('dialog',dialog=>dialog.accept('Sea'));
    await page.keyboard.press('r');
    await page.locator('#list-body').getByText('Sea',{exact:false}).waitFor();
    page.once('dialog',dialog=>dialog.accept());
    await page.keyboard.press('Delete');
    await marker.waitFor({state:'detached'});
    await page.keyboard.press('Escape');
    await page.keyboard.press('B');
    await marker.waitFor({state:'attached'});
    const wholeSaved=page.waitForResponse(response=>response.url().endsWith('/api/named-bookmarks')&&response.request().postDataJSON().whole);
    await command('bookmarkdoc Reference');
    await wholeSaved;
    await command('bookmarks');
    const documentRow=page.locator('#list-body .list-item').filter({hasText:'Reference'});
    await documentRow.waitFor();
    assert.match(await documentRow.innerText(),/Document/);
    const resumed=page.waitForResponse(response=>response.url().includes('/api/document?'));
    await documentRow.press('Enter');
    assert.ok((await resumed).ok());
    await documentRow.waitFor({state:'detached'});
    assert.deepEqual(writes,[]);
    await page.close();
  }
  assert.deepEqual(errors,[]);
 }finally{await browser?.close();if(fixture.exitCode===null&&fixture.signalCode===null){fixture.kill('SIGTERM');await new Promise(resolve=>fixture.once('exit',resolve));}}
})().catch(error=>{console.error(error);process.exitCode=1;});
