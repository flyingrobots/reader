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
  const {writeFileSync,appendFileSync}=require('node:fs');
  const {join}=require('node:path');
  const path='library/bookmark-edge.md';
  const openEdge=async (layout,demo=false,documentPath=path)=>{
    const page=await browser.newPage({viewport:{width:1300,height:800},reducedMotion:'reduce'});
    page.setDefaultTimeout(5000);
    const requests=[];
    page.on('request',req=>{if(req.url().endsWith('/api/named-bookmarks'))requests.push(req.postDataJSON());});
    await page.addInitScript(({layout,demo})=>{
      localStorage.setItem('reader.preferences.v1',JSON.stringify({layout,smooth:false,nextReads:false,participant:'Edge '+layout}));
      if(demo)window.readerStaticDemo={serves:{}};
    },{layout,demo});
    const opened=page.waitForResponse(response=>response.url().endsWith('/api/history'));
    await page.goto(url+'#read='+encodeURIComponent(documentPath));
    await ready(page);await opened;
    return {page,requests};
  };
  const recovery={};
  const settle=page=>page.evaluate(async()=>{
    for(let frame=0;frame<4;frame++)await new Promise(requestAnimationFrame);
  });
  {
    const path='library/recovery.md';
    writeFileSync(join(root,path),'# Start\n\n'+'A paragraph.\n\n'.repeat(100));
    const {page,requests}=await openEdge('scroll',false,path);
    await page.evaluate(()=>{
      const el=document.querySelectorAll('#article p[data-source-start]')[50];
      const middle=(el.previousElementSibling.getBoundingClientRect().bottom+el.getBoundingClientRect().top)/2;
      scrollTo(0,scrollY+middle-innerHeight*.22);
    });
    await settle(page);
    assert.ok(await page.evaluate(()=>{
      const el=document.querySelectorAll('#article p[data-source-start]')[50],line=innerHeight*.22;
      return el.previousElementSibling.getBoundingClientRect().bottom<line&&line<el.getBoundingClientRect().top;
    }));
    await page.keyboard.press('B');
    await page.getByText('No source block here.',{exact:false}).first().waitFor();
    recovery.margin=requests.every(r=>r.action!=='add');
    const command=async text=>{
      await page.keyboard.press(':');await page.keyboard.type(text);await page.keyboard.press('Enter');
    };
    const saved=page.waitForResponse(r=>r.url().endsWith('/api/named-bookmarks')&&r.request().postDataJSON().whole);
    await command('bookmarkdoc Home');await saved;
    for(const [name,bookmark] of [['missing',null],['stale',{source_sha256:'old',progress:.9}]]){
      await page.evaluate(()=>scrollTo(0,1500));
      await command('bookmarks');
      const row=page.locator('#list-body .list-item').filter({hasText:'Home'});
      await row.waitFor();
      assert.ok(await page.evaluate(()=>scrollY>500));
      await page.route('**/api/document?*',async route=>{
        const response=await route.fetch();
        await route.fulfill({response,json:{...await response.json(),bookmark}});
      },{times:1});
      const resumed=page.waitForResponse(r=>r.url().includes('/api/document?'));
      await row.press('Enter');await (await resumed).finished();await settle(page);
      recovery[name]=await page.evaluate(()=>scrollY===0);
    }
    recovery.cancelled=await page.evaluate(async()=>{
      const {installReading}=await import('./assets/reading.mjs');
      const effects=[];
      const state={prefs:{participant:'One'},doc:{path:'old',sha256:'current'}};
      const reader=installReading({state,controls:{update(){}},scrollToPosition:()=>effects.push('seek'),api:()=>effects.push('write')});
      for(const change of ['participant','document']){
        const pending=reader.restore({...state.doc,bookmark:{source_sha256:'current',source_offset:null,progress:.75}});
        if(change==='participant')state.prefs.participant='Two';
        else state.doc={path:'new',sha256:'other'};
        await pending;await reader.save();
      }
      return effects.length===0;
    });
    await page.close();
  }
  {
    const pdf='library/pages.pdf';
    const {page}=await openEdge('scroll',false,pdf);
    await page.locator('#article [data-pdf-page]').first().waitFor();
    await page.locator('#article').evaluate(el=>el.style.paddingTop='400px');
    const firstPage=page.waitForResponse(r=>r.url().endsWith('/api/named-bookmarks')&&r.request().postDataJSON().action==='add');
    await page.keyboard.press('B');
    recovery.pdf=(await (await firstPage).json()).items[0].pdf_page===1;
    assert.deepEqual(recovery,{margin:true,missing:true,stale:true,cancelled:true,pdf:true});
    await page.locator("#article [data-pdf-page]").nth(1).evaluate(el=>el.scrollIntoView());
    const saved=page.waitForResponse(r=>r.url().endsWith('/api/named-bookmarks')&&r.request().postDataJSON().action==='add');
    await page.keyboard.press('B');
    assert.ok((await (await saved).json()).items[0].pdf_page);
    appendFileSync(join(root,pdf),'\n% changed fixture edition\n');
    const loaded=page.waitForResponse(r=>r.url().endsWith('/api/history'));
    await page.reload();await ready(page);await loaded;
    await page.keyboard.press(':');await page.keyboard.type('bookmarks');await page.keyboard.press('Enter');
    const row=page.locator('#list-body .list-item').first();
    const lookups=[];
    page.on('request',req=>{if(req.url().includes('/api/versions?'))lookups.push(req.url());});
    assert.match(await row.innerText(),/Not found.*older PDFs/i);
    await row.press('Enter');
    await page.getByText('Reader cannot open older PDFs from history.',{exact:false}).last().waitFor();
    assert.deepEqual(lookups,[]);
    await page.close();
  }
  {
    const path='library/bookmark-gap.md';
    writeFileSync(join(root,path),'# Start\n\n'+'Some text.\n\n'.repeat(100));
    const {page,requests}=await openEdge('scroll',false,path);
    const gap=page.locator('#article p[data-source-start]').nth(50);
    await gap.evaluate(el=>{
      el.removeAttribute('data-source-start');el.removeAttribute('data-source-end');
      el.style.height='500px';
      scrollTo(0,scrollY+el.getBoundingClientRect().top-80);
    });
    await page.waitForFunction(()=>scrollY>500);
    await page.keyboard.press('B');
    await page.getByText('No source block here.',{exact:false}).first().waitFor();
    assert.equal(requests.filter(req=>req.action==='add').length,0);
    const first=await page.evaluate(()=>{
      const article=document.querySelector('#article');
      article.style.paddingTop='350px';
      scrollTo(0,0);
      return +article.querySelector('[data-source-start]').dataset.sourceStart;
    });
    await page.waitForFunction(()=>scrollY===0);
    const saved=page.waitForResponse(r=>r.url().endsWith('/api/named-bookmarks')&&r.request().postDataJSON().action==='add');
    await page.keyboard.press('B');
    assert.equal((await saved).request().postDataJSON().start,first);
    await page.close();
  }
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
    await settle(page);
    if(layout==='scroll'){
      // Closing the dock can put the reading line in a margin. Choose a real source block.
      await page.locator('#article p[data-source-start]').nth(10).evaluate(el=>{
        scrollTo(0,scrollY+el.getBoundingClientRect().top-innerHeight*.22+8);
      });
    }
    await page.keyboard.press('B');
    await marker.waitFor({state:'attached'});
    const wholeSaved=page.waitForResponse(response=>response.url().endsWith('/api/named-bookmarks')&&response.request().postDataJSON().whole);
    await command('bookmarkdoc Reference');
    const savedDocument=await wholeSaved;
    assert.ok(savedDocument.ok());
    assert.ok((await savedDocument.json()).items.some(item=>item.label==='Reference'&&item.location.status==='document'));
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
