/* Quote retention across an SSE turn replacement after loading historical anchors. */
require('./jail_guard.cjs');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const {chromium}=require(process.env.READER_PLAYWRIGHT||'playwright-core');
(async()=>{
 const fixture=spawn(process.env.READER_PYTHON||'.venv/bin/python',['tests/web_fixture.py','--chat'],{stdio:['ignore','pipe','inherit']});let browser;
 try{
  const {url}=await new Promise((resolve,reject)=>{createInterface({input:fixture.stdout}).once('line',line=>resolve(JSON.parse(line)));fixture.once('exit',code=>reject(new Error('Fixture exited '+code)));});
  browser=await chromium.launch({headless:true,executablePath:process.env.READER_CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-gpu','--disable-background-networking']});
  const page=await browser.newPage({viewport:{width:1300,height:900},reducedMotion:'reduce'});
  // Owned HTTP/SSE fake: drive the documented chat response and done-event boundary, with no voice timing.
  await page.addInitScript(()=>{const Real=window.EventSource;window.EventSource=class extends EventTarget{
   static CLOSED=2;readyState=1;
   constructor(url,...args){super();if(!String(url).includes('api/chat/stream'))return new Real(url,...args);window.quoteStream=this;}
   close(){this.readyState=2;}
  };});
  const completed={state:'done',seconds:0,changed_paths:[],commits:[],commit:null};
  const message=(id,author,body,reply_to=null)=>({id,author,body,reply_to,created_at:'2026-01-01T00:00:00Z',...(author==='Claude'?{turn:completed}:{})});
  const messages=[message('u1','Browser tester','First historical question.\n\n'.repeat(25)),message('v1','Claude','First answer.\n\n'.repeat(15)),message('u2','Browser tester','Second question.\n\n'.repeat(25)),message('v2','Claude','The quoted answer.'),message('u3','Browser tester','Follow up.','v2')];
  const chat={id:'quote-chat',title:'Quote retention',document_path:'library/thought.md',created_at:'2026-01-01T00:00:00Z',revision:1,messages,settings:{chime_ins:'off'}};
  const pending=[{id:'quote-turn',chat_id:chat.id,voice:'Claude',reply_to:'u3',state:'running',message:'Thinking',text:'Streaming reply.\n\n'.repeat(30),rev:1}];
  await page.route('**/api/chats?*',route=>route.fulfill({json:{chats:[{id:chat.id,created_at:chat.created_at,messages:messages.length}],voices:[],configured:true}}));
  await page.route('**/api/chat?*',route=>route.fulfill({json:{chat,pending,voices:[],configured:true,commit:null}}));
  await page.goto(url+'#read=library/thought.md');await page.locator('#article h1').waitFor();await page.locator('#main').focus();await page.keyboard.press('Space');await page.keyboard.press('m');
  await page.locator('[data-chat-turn="quote-turn"]').waitFor();
  await page.locator('[data-chat-quote="v2"]').click();
  const visible=()=>page.locator('[data-chat-message="v2"]').evaluate(el=>{const r=el.getBoundingClientRect(),v=document.querySelector('#chat-panel [data-slot=message-scroller-viewport]').getBoundingClientRect();return r.bottom>v.top&&r.top<v.bottom;});
  assert.ok(await visible(),'the loaded quote is visible before completion');
  await page.evaluate(data=>{window.quoteStream.dispatchEvent(new MessageEvent('done',{data:JSON.stringify(data)}));},{turn_id:'quote-turn',revision:2,message:message('v3','Claude','Completed reply.\n\n'.repeat(30))});
  await page.locator('[data-chat-message="v3"]').waitFor();
  await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(done)))));
  assert.ok(await visible(),'a loaded quote remains visible when the streaming turn becomes a completed message');
  const cdp=await page.context().newCDPSession(page);
  for(const size of [{width:195,height:422,bottom:0},{width:568,height:320,bottom:0},{width:320,height:640,bottom:34}]){
   await page.setViewportSize({width:size.width,height:size.height});
   await cdp.send('Emulation.setSafeAreaInsetsOverride',{insets:{bottom:size.bottom}});
   await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(done)))));
   const sheet=await page.locator('#chat-panel').boundingBox();
   assert.ok(sheet.y>=0,`chat title stays on screen at ${JSON.stringify(size)}: ${JSON.stringify(sheet)}`);
  }
  console.log('Chat quote retention passed across historical load and SSE completion.');
 }finally{await browser?.close();if(fixture.exitCode===null){fixture.kill('SIGTERM');await new Promise(resolve=>fixture.once('exit',resolve));}}
})().catch(error=>{console.error(error);process.exitCode=1;});
