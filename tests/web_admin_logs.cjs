/* Admin › LLM logs table layout (#223): a long run title or fallback run identifier stays complete, readable text and a
   working link; the run column never collapses below its minimum; all six columns stay reachable because the table's own
   scroll region (keyboard-focusable, labelled) takes the overflow, never the page. Synthetic rows only: /api/logs is
   answered by the test, and the fixture server is a plain one. Other tables keep their layout. */
require('./jail_guard.cjs');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const {mkdirSync}=require('node:fs');
const {join}=require('node:path');
const {chromium}=require(process.env.READER_PLAYWRIGHT||'playwright-core');
const shots=process.env.READER_SHOTS||'.reader/web-dev';
const LONG='Unbroken'+'x'.repeat(190)+'_run_identifier';
const rows=Array.from({length:30},(_,i)=>({path:`coding-job/2026-11-01/run-${i}`,kind:'coding-job',run_id:i===0?LONG:i===1?'run-1':`run-${i}`,
  title:i===0?null:i===1?'A long readable title for a synthetic run that wraps at word breaks instead of every few letters':`Synthetic ${i}`,
  status:'ok',outcome:'ok',started_at:'2026-11-01T10:00:00Z',ended_at:'2026-11-01T10:01:00Z',agent:'fake',bytes:2048,artifacts:[],sealed:true}));
(async()=>{
 const fixture=spawn(process.env.READER_PYTHON||'.venv/bin/python',['tests/web_fixture.py'],{stdio:['ignore','pipe','inherit']});let browser;const failures=[];
 try{
  const {url}=await new Promise((resolve,reject)=>{createInterface({input:fixture.stdout}).once('line',line=>resolve(JSON.parse(line)));fixture.once('exit',code=>reject(new Error('Fixture exited '+code)));});
  browser=await chromium.launch({headless:true,executablePath:process.env.READER_CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-gpu','--disable-background-networking','--disable-breakpad']});
  mkdirSync(shots,{recursive:true});
  const measure=async(width,{dark=false,zoom=1,reference=true}={})=>{
   const context=await browser.newContext({viewport:{width:Math.round(width/zoom),height:900},deviceScaleFactor:zoom,colorScheme:dark?'dark':'light',reducedMotion:'reduce'});
   await context.addInitScript(()=>{try{localStorage.setItem('reader.preferences.v1',JSON.stringify({smooth:false,nextReads:false,backlinks:false}));}catch{}});
   const page=await context.newPage();
   await page.route('**/api/logs?**',route=>route.fulfill({json:{runs:rows,next:null,kinds:['coding-job'],retention:'kept forever'}}));
   await page.goto(url+'#admin/logs');await page.waitForSelector('[data-log-row]',{timeout:10000});
   const m=await page.evaluate(()=>{
    const region=document.querySelector('[data-admin-panel=logs] [data-slot=table-container]');
    const th=[...document.querySelectorAll('[data-admin-panel=logs] thead th')];
    const link=document.querySelector('[data-log-row] a');const first=document.querySelector('[data-log-row] td');
    return {docOverflow:document.documentElement.scrollWidth-document.documentElement.clientWidth,runWidth:th[0].getBoundingClientRect().width,
     columns:th.length,scrolls:region.scrollWidth>region.clientWidth,tabindex:region.getAttribute('tabindex'),role:region.getAttribute('role'),label:region.getAttribute('aria-label'),
     linkText:link.textContent,href:link.getAttribute('href'),cellClipped:first.scrollWidth>first.clientWidth+1,tableWidth:region.querySelector('table').getBoundingClientRect().width,regionWidth:region.clientWidth};
   });
   if(reference)await page.screenshot({path:join(shots,`admin-logs-${width}${dark?'-dark':''}.png`)});
   await page.keyboard.press('Tab');
   const focusable=await page.evaluate(()=>{const region=document.querySelector('[data-admin-panel=logs] [data-slot=table-container]');region.focus();return document.activeElement===region;});
   await context.close();return {...m,focusable};
  };
  const check=async(name,body)=>{try{await body();console.log('ok   '+name);}catch(error){failures.push(name);console.log('FAIL '+name+': '+String(error?.message||error).split('\n')[0].slice(0,300));}};
  for(const [name,width,opts] of [['1440',1440,{}],['834',834,{}],['390',390,{}],['390 dark',390,{dark:true}],['200% zoom at 1440',1440,{zoom:2}]])
   await check('layout at '+name,async()=>{
    const m=await measure(width,opts);
    assert.equal(m.columns,6,'all six columns');
    assert.ok(m.docOverflow<=0,'the page does not scroll sideways: '+m.docOverflow);
    assert.ok(m.runWidth>=224-1,'the run column keeps its minimum: '+m.runWidth);
    assert.ok(m.tableWidth>=720-1,'the table keeps its minimum: '+m.tableWidth);
    assert.equal(m.linkText,LONG,'the full identifier is shown');
    assert.ok(!m.cellClipped,'the run cell is not clipped');
    assert.equal(m.tabindex,'0','the scroll region is a tab stop');assert.equal(m.role,'region');assert.match(m.label||'',/Archived LLM runs/);
    assert.ok(m.focusable);
    if(m.regionWidth<720)assert.ok(m.scrolls,'overflow stays inside the region');
   });
 }finally{await browser?.close();fixture.kill();}
 if(failures.length){console.log('\n'+failures.length+' failed');process.exit(1);}
 console.log('\nall passed');
})().catch(e=>{console.error(e);process.exit(1);});
