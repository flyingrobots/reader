/* A debate overview is a selection screen, not a visit to the selected article. */
require('./jail_guard.cjs');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const {chromium}=require(process.env.READER_PLAYWRIGHT||'playwright-core');

(async()=>{
 const fixture=spawn(process.env.READER_PYTHON||'.venv/bin/python',['tests/web_fixture.py'],{stdio:['ignore','pipe','inherit']});
 let browser;
 try{
  const {url}=await new Promise((resolve,reject)=>{
   createInterface({input:fixture.stdout}).once('line',line=>resolve(JSON.parse(line)));
   fixture.once('exit',code=>reject(new Error('Fixture exited '+code)));
  });
  browser=await chromium.launch({headless:true,executablePath:process.env.READER_CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
  const path='library/thought.md';
  const doc=await (await fetch(url+'/api/document?path='+encodeURIComponent(path))).json();
  assert.ok(doc.sha256);
  const item={path,sha:doc.sha256,seat:'A',round:1};
  const edition={
   title:'Garden',date:'Today',headline:'A vote',summary:'A review',identities:['Eve','Max'],
   seats:[{id:'A',name:'Eve',model:'Synthetic'},{id:'B',name:'Max',model:'Synthetic'}],
   items:[{...item,view:'compare',label:'Proposal'},{...item,view:'ruling',label:'Decision'},
          {...item,view:'timeline',label:'Challenge',round:3}],
   cases:[['A','Seeds','C1','What grew?','Flowers']],questions:[{label:'Q',text:'What grew?',answers:['Flowers','Fruit']}],
  };
  for(const [index,target,open,back] of [[0,0,'Full submission','Back to comparison'],[1,2,'Read challenge','Back to ruling']]){
   const page=await browser.newPage({reducedMotion:'reduce'});
   const seen=[],errors=[];
   page.on('request',r=>{if(new URL(r.url()).pathname==='/api/seen')seen.push(r);});
   page.on('pageerror',e=>errors.push(e.message));
   await page.route('**/api/document?*',route=>{
    if(new URL(route.request().url()).searchParams.get('path')==='library/debates/garden.json')
     return route.fulfill({json:{text:JSON.stringify(edition)}});
    return route.continue();
   });
   // Invoke the same save callback as Settings without navigating away to Admin.
   await page.route('**/assets/app.mjs',async route=>{
    const response=await route.fetch();
    await route.fulfill({response,body:await response.text()+'\nwindow.saveTestPreferences=applyPreferences;'});
   });
   const hash='#read='+encodeURIComponent(path)+'&debate=garden&item='+index;
   await page.goto(url+hash);
   const action=page.locator('.debate').getByRole('button',{name:open}).first();
   await action.waitFor();
   assert.deepEqual(seen,[]);
   const theme=await page.evaluate(()=>document.documentElement.dataset.theme==='ink'?'paper':'ink');
   await page.evaluate(theme=>window.saveTestPreferences({theme}),theme);
   assert.equal(await page.locator('html').getAttribute('data-theme'),theme);
   assert.ok(await action.isVisible(),open+' survives preference changes');
   assert.equal(new URL(page.url()).hash,hash);
   assert.equal(await page.locator('#article').count(),0);
   assert.ok(await page.locator('#statusline').isVisible());
   assert.deepEqual(seen,[]);
   const [receipt]=await Promise.all([
    page.waitForResponse(response=>new URL(response.url()).pathname==='/api/seen'),
    action.click(),
   ]);
   assert.ok(receipt.ok());
   assert.equal(receipt.request().method(),'POST');
   assert.deepEqual(receipt.request().postDataJSON().items,[doc.item]);
   assert.equal(seen.length,1);
   await page.locator('.document-shell:not(.resume-pending) #article').waitFor();
   assert.equal(new URL(page.url()).hash,'#read='+encodeURIComponent(path)+'&debate=garden&item='+target+'&full='+edition.items[index].view);
   await page.getByRole('button',{name:back}).click();
   await action.waitFor();
   assert.equal(await page.locator('#article').count(),0);
   assert.equal(new URL(page.url()).hash,hash);
   assert.equal(seen.length,1);
   assert.deepEqual(errors,[]);
   await page.close();
  }
 }finally{await browser?.close();fixture.kill();}
})().catch(error=>{console.error(error);process.exitCode=1;});
