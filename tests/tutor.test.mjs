import './jail_guard.cjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {createKeys} from '../src/reader_mcp/web_ui/keys.mjs';
import {TUTOR_STEPS, createTutor, createTutorState, resolveStepKeys} from '../src/reader_mcp/web_ui/tutor.mjs';

function memoryStorage(){
  const map=new Map();
  return {
    getItem:k=>map.has(k)?map.get(k):null,
    setItem:(k,v)=>map.set(k,String(v)),
    removeItem:k=>map.delete(k),
  };
}

test('tutor key labels are derived from the keymap table',()=>{
  const keys=createKeys({storage:memoryStorage()});
  keys.map({keys:'x',hint:'Scroll down',run:()=>{}});
  const step=TUTOR_STEPS.find(s=>s.id==='scroll');
  const labels=resolveStepKeys(step,keys.listed());
  assert.deepEqual(labels,['x']);
});

test('tutor completes steps only on parser-accepted events and supports out-of-order',()=>{
  const storage=memoryStorage();
  const keys=createKeys({storage});
  keys.map(
    {keys:'j',hint:'Scroll down',run:()=>{}},
    {keys:'k',hint:'Scroll up',run:()=>false},
    {keys:']]',hint:'Next heading',run:()=>{}},
  );
  const tutor=createTutorState({keys,storage});
  assert.equal(tutor.completed().size,0);

  // Declined binding must NOT complete the step.
  keys.feed('k');
  assert.equal(tutor.completed().has('scroll'),false);

  // Out-of-order heading jump completes heading step.
  keys.feed(']');
  keys.feed(']');
  assert.equal(tutor.completed().has('heading'),true);
  assert.equal(tutor.completed().has('scroll'),false);

  // Accepted scroll completes scroll step and persists.
  keys.feed('j');
  assert.equal(tutor.completed().has('scroll'),true);
  assert.deepEqual(JSON.parse(storage.getItem('reader.tutor.v1')),['heading','scroll']);

  // Reset clears progress.
  tutor.reset();
  assert.equal(tutor.completed().size,0);
  assert.equal(storage.getItem('reader.tutor.v1'),'[]');
});

test('tutor detects leader pending state and escape',()=>{
  const storage=memoryStorage();
  const keys=createKeys({storage});
  keys.map({keys:'<Space>o',hint:'outline',run:()=>{}});
  const tutor=createTutorState({keys,storage});

  keys.feed('<Space>');
  assert.equal(tutor.completed().has('leader'),true);

  keys.handle({key:'Escape',isComposing:false,defaultPrevented:false,preventDefault(){}});
  assert.equal(tutor.completed().has('escape'),true);
});

test('tutor detects command-line and visual highlight acceptance',()=>{
  const storage=memoryStorage();
  const keys=createKeys({storage});
  keys.defineMode('visual',{label:()=>'VISUAL',escape:()=>keys.leave('visual')});
  keys.map(
    {mode:'normal',keys:'v',run:()=>keys.enter('visual')},
    {mode:'visual',keys:'h',help:'Highlight selection',run:()=>{}},
  );
  keys.command({name:'outline',help:'Toggle outline',run:()=>{}});
  const tutor=createTutorState({keys,storage});

  keys.feed('v');
  keys.feed('h');
  assert.equal(tutor.completed().has('highlight'),true);

  // Verify command acceptance completes outline and command steps.
  return keys.execute('outline').then(()=>{
    assert.equal(tutor.completed().has('outline'),true);
    assert.equal(tutor.completed().has('command'),true);
  });
});

test('tutor captures dispatch mode when handler exits visual and ignores events while inactive',()=>{
  const storage=memoryStorage();
  const keys=createKeys({storage});
  let active=false;
  keys.defineMode('visual',{label:()=>'VISUAL',escape:()=>keys.leave('visual')});
  keys.map(
    {mode:'normal',keys:'j',hint:'Scroll down',run:()=>{}},
    {mode:'normal',keys:'v',run:()=>keys.enter('visual')},
    {mode:'visual',keys:'h',help:'Highlight selection',run:()=>keys.leave('visual')},
  );
  const tutor=createTutorState({keys,storage,isActive:()=>active});

  // Inactive: scrolling must not complete the step.
  keys.feed('j');
  assert.equal(tutor.completed().has('scroll'),false);

  // Active: highlight handler synchronously exits visual mode, yet step completes.
  active=true;
  keys.feed('v');
  keys.feed('h');
  assert.equal(keys.mode(),'normal');
  assert.equal(tutor.completed().has('highlight'),true);
});

test('tutor mounts as a fixed scrollable panel above two-page reading layer',()=>{
  const storage=memoryStorage();
  const keys=createKeys({storage});
  let prepended=null,focused=false,scrolled=false;
  const makeEl=()=>({
    id:'',className:'',tabIndex:0,hidden:false,innerHTML:'',textContent:'',
    attrs:{},listeners:{},
    setAttribute(k,v){this.attrs[k]=v;},
    addEventListener(k,fn){this.listeners[k]=fn;},
    querySelector(){return makeEl();},
    scrollIntoView(){scrolled=true;},
    focus(){focused=true;},
    remove(){},
  });
  const prevDoc=globalThis.document;
  globalThis.document={
    createElement:()=>makeEl(),
    body:{prepend(el){prepended=el;}},
  };
  try{
    const tutor=createTutor({keys,storage});
    tutor.open();
    assert.ok(prepended,'panel should be prepended to document.body');
    const classes=prepended.className.split(/\s+/);
    assert.ok(classes.includes('queue-panel'),`expected fixed overlay class queue-panel, got ${prepended.className}`);
    assert.ok(classes.includes('thread-panel'),`expected scrollable padded class thread-panel, got ${prepended.className}`);
    assert.equal(scrolled,true);
    assert.equal(focused,true);
    tutor.destroy();
  }finally{
    globalThis.document=prevDoc;
  }
});

test('tutor scroll ignores non-scroll j bindings and resolves visual entry + highlight + remapped command line',()=>{
  const storage=memoryStorage();
  const keys=createKeys({storage});
  keys.map(
    {mode:'normal',keys:'j',hint:'Next spread',run:()=>{}},
    {mode:'normal',keys:'v',help:'Select from the keyboard',run:()=>{}},
    {mode:'visual',keys:'h',help:'Highlight selection',run:()=>{}},
    {mode:'normal',keys:';',help:'Type a command in the status line',run:()=>{}},
  );
  const tutor=createTutorState({keys,storage});

  // Turning a spread with j must NOT complete the scroll step.
  keys.feed('j');
  assert.equal(tutor.completed().has('scroll'),false);

  const highlightStep=TUTOR_STEPS.find(s=>s.id==='highlight');
  assert.deepEqual(resolveStepKeys(highlightStep,keys.listed()),['v','h']);

  const commandStep=TUTOR_STEPS.find(s=>s.id==='command');
  assert.deepEqual(resolveStepKeys(commandStep,keys.listed()),[';']);
});

test('tutor ignores Escape without a pending sequence or active mode',()=>{
  const storage=memoryStorage();
  const keys=createKeys({storage});
  const tutor=createTutorState({keys,storage});
  keys.handle({key:'Escape',preventDefault(){}});
  assert.equal(tutor.completed().has('escape'),false);
});

test('tutor does not credit opening a command line without running a command',()=>{
  const storage=memoryStorage();
  const keys=createKeys({storage});
  keys.map({keys:':',help:'Type a command in the status line',run:()=>{}});
  const tutor=createTutorState({keys,storage});
  keys.feed(':');
  assert.equal(tutor.completed().has('command'),false);
});

test('tutor ignores retired keys reused for unrelated bindings',()=>{
  const storage=memoryStorage();
  const keys=createKeys({storage});
  keys.map(
    {keys:':',hint:'Toggle sidebar',run:()=>{}},
    {keys:';',help:'Type a command in the status line',run:()=>{}},
    {keys:'/',help:'Toggle sidebar',run:()=>{}},
    {keys:'s',help:'Search every passage',run:()=>{}},
  );
  const tutor=createTutorState({keys,storage});
  keys.feed('/');
  assert.equal(tutor.completed().has('search'),false);
  const labels=id=>resolveStepKeys(TUTOR_STEPS.find(step=>step.id===id),keys.listed());
  assert.deepEqual(labels('search'),['s']);
  assert.deepEqual(labels('command'),[';']);
});

test('tutor never displays a fallback binding after it was unregistered',()=>{
  const keys=createKeys({storage:memoryStorage()});
  keys.map({keys:'/',help:'Toggle sidebar',run:()=>{}});
  assert.deepEqual(resolveStepKeys(TUTOR_STEPS.find(s=>s.id==='search'),keys.listed()),[]);
});

test('tutor directs readers out of Pages before practicing scroll',()=>{
  const step=TUTOR_STEPS.find(s=>s.id==='scroll');
  assert.match(step.instruction,/Pages.*choose Scroll.*footer/i);
});
