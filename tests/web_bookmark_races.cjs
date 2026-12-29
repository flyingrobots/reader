/* Deterministic bookmark response ordering in the real list and bookmark modules. */
require('./jail_guard.cjs');
const assert=require('node:assert/strict');
const {chromium}=require(process.env.READER_PLAYWRIGHT||'playwright-core');
const {resolve}=require('node:path');
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.READER_CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--no-sandbox','--disable-gpu']});
  try{
    const page=await browser.newPage();
    await page.route('https://fixture.invalid/**',route=>{
      const name=new URL(route.request().url()).pathname.slice(1);
      if(!name)return route.fulfill({contentType:'text/html',body:'<main id="main" tabindex="-1"></main>'});
      if(!/^[a-z-]+\.mjs$/.test(name))return route.abort();
      return route.fulfill({contentType:'text/javascript',path:resolve('src/reader_mcp/web_ui',name)});
    });
    await page.goto('https://fixture.invalid/');
    const results=await page.evaluate(async()=>{
      const {installLists}=await import('./lists.mjs');
      const {installNamedBookmarks}=await import('./named-bookmarks.mjs');
      const doc={path:'library/a.md',sha256:'now'};
      const state={doc,prefs:{participant:'One'},routeId:1};
      const mark=id=>({id,label:id,source_sha256:'old',location:{status:'orphaned'},anchor:{start:42,quote:'missing'}});
      let renameReply,delayRename=false,reader,items=[mark('A'),mark('B')],lists,historyStarted,historyReply,finishNavigation;
      const writes=[],effects=[];
      const api=async (url,body)=>{
        if(url.startsWith('api/versions')){
          historyStarted();
          return new Promise(resolve=>{historyReply=()=>resolve({history:{[doc.path]:[{commit:'abc',sha256:'old'}]}});});
        }
        if(url.startsWith('api/document'))return {...doc,bookmark:null};
        if(body.action==='rename'&&delayRename){
          await new Promise(resolve=>{renameReply=resolve;});
          items=items.map(item=>item.id===body.id?{...item,label:body.label}:item);
        }
        if(body.action==='delete')items=items.filter(item=>item.id!==body.id);
        if(body.id)writes.push([body.action,body.id]);
        return {items,source_sha256:'now'};
      };
      const bookmarks=installNamedBookmarks({state,api,unavailable:()=>false,panels:()=>lists,
        reading:()=>reader||({finishReflow(){}}),toast(){},report(error){throw error;},
        navigate:async()=>{state.routeId++;effects.push('navigate');finishNavigation();},
        restorePlace:()=>effects.push('seek')});
      ({lists}=installLists({namedBookmarks:bookmarks,state,showPanel(){
        document.body.insertAdjacentHTML('beforeend','<aside id="list-panel"><h2 id="list-title" tabindex="-1"></h2><div id="list-body"></div></aside>');
      },hidePanel(){document.querySelector('#list-panel').remove();}}));
      window.prompt=()=> 'renamed';window.confirm=()=>true;
      const key=key=>document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true}));
      const idle=bookmarks.rows().length;
      await bookmarks.show();
      const stale=document.activeElement;
      items=[mark('B'),mark('A'),mark('C')];
      await bookmarks.add('C',true);
      const refreshed=document.querySelectorAll('.list-item').length;
      key('r');await Promise.resolve();await Promise.resolve();
      document.querySelectorAll('.list-item')[1].focus();
      items=[mark('D'),mark('A'),mark('B')];
      await bookmarks.load();
      key('Delete');await Promise.resolve();await Promise.resolve();
      const focusAfterDelete=[document.activeElement.dataset.listIndex];
      for(const move of ['k','ArrowDown','ArrowUp','j']){
        key(move);
        focusAfterDelete.push(document.activeElement.dataset.listIndex);
      }
      key('Delete');await Promise.resolve();await Promise.resolve();
      focusAfterDelete.push(document.activeElement.dataset.listIndex);
      key('Delete');await Promise.resolve();await Promise.resolve();
      focusAfterDelete.push(document.activeElement.id);
      items=[mark('A'),mark('B')];
      const races={};
      let clicked;
      historyStarted=()=>{clicked=true;};
      finishNavigation=()=>{};
      await stale.onclick();
      const staleIgnored=!clicked;
      lists.close();
      await bookmarks.load();
      const closed=!lists.isOpen();
      for(const mode of ['idle','newer','route','wrongPath','superseded','success','refresh','rename','participant','removed']){
        state.doc=doc;state.routeId++;effects.length=0;state.prefs.participant='One';
        items=[mark('A'),{...mark('B'),pdf_page:2}];
        await bookmarks.show();
        const started=new Promise(resolve=>{historyStarted=resolve;});
        finishNavigation=()=>{
          state.doc={path:mode==='wrongPath'?'library/b.md':doc.path,sha256:'old',historical:true,commit:'abc'};
          if(mode==='superseded')state.routeId++;
        };
        delayRename=mode==='rename';
        const renaming=delayRename?bookmarks.rows()[0].edit('r'):null;
        const pending=document.querySelector('.list-item').onclick();
        await started;
        if(mode==='newer'){
          await bookmarks.show();
          await bookmarks.rows()[1].open();
        }
        if(mode==='refresh')await bookmarks.load();
        if(mode==='rename'){renameReply();await renaming;}
        if(mode==='participant')state.prefs.participant='Two';
        if(mode==='removed'){items=items.slice(1);await bookmarks.load();}
        if(mode==='route')state.routeId++;
        if(mode==='idle')state.doc=null;
        historyReply();await pending;
        races[mode]=effects.slice();
      }
      // A second selection can finish while the first is still waiting for fonts on the same route.
      state.doc=doc;state.routeId++;effects.length=0;
      document.querySelector('main').innerHTML='<article id="article"><p data-source-start="1" data-source-end="5">text</p></article>';
      const {installReading}=await import('./reading.mjs');
      reader=installReading({state,controls:{update(){}},scrollToPosition:()=>effects.push('late resume')});
      items=[{id:'home',location:{status:'document'}},{id:'text',location:{status:'exact',start:1,end:5}}];
      await bookmarks.show();
      const passageJump=bookmarks.rows()[1].open();
      await bookmarks.load();
      await passageJump;
      const refreshedPassage=effects.splice(0);
      await bookmarks.show();
      let waiting,release;
      const started=new Promise(resolve=>{waiting=resolve;});
      const fonts=new Promise(resolve=>{release=resolve;});
      Object.defineProperty(document.fonts,'ready',{get(){waiting();return fonts;}});
      const [whole]=bookmarks.rows();
      const pending=whole.open();
      await started;
      await bookmarks.load();
      await bookmarks.rows()[1].open();
      release();await pending;
      return {refreshed,writes,races,staleIgnored,closed,idle,focusAfterDelete,refreshedPassage,delayed:effects};
    });
    assert.deepEqual(results,{refreshed:3,writes:[['rename','A'],['delete','A'],['delete','B'],['delete','D'],['rename','A']],staleIgnored:true,closed:true,idle:0,
      focusAfterDelete:['1','0','1','0','1','0','list-title'],refreshedPassage:['seek'],delayed:['seek'],
      races:{idle:[],newer:[],route:[],wrongPath:['navigate'],superseded:['navigate'],success:['navigate','seek'],refresh:['navigate','seek'],rename:['navigate','seek'],participant:[],removed:[]}});
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
