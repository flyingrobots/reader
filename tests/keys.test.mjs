// The keymap's sequence parser: tokens, counts, "a registers, multi-key sequences, leader swallowing,
// declining bindings and the mode stack's Escape. No DOM: keys.mjs only touches the page when it exists.
import './jail_guard.cjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {createKeys,keyToken,parseKeys,matchKeys,keyLabel,closest} from '../src/reader_mcp/web_ui/keys.mjs';

// Far past the deadlines the keymap once had (650 ms, 1,200 ms after the leader, 1,500 ms after Ctrl-w).
const PAUSE=60_000;
const key=(k,extra={})=>({key:k,ctrlKey:false,metaKey:false,altKey:false,isComposing:false,defaultPrevented:false,target:{},prevented:false,preventDefault(){this.prevented=true;this.defaultPrevented=true;},...extra});
function setup(options={}){
  const calls=[],escapes=[];
  const keys=createKeys({escape:()=>escapes.push('page'),storage:null,...options});
  const log=name=>context=>{calls.push({name,count:context.count,register:context.register,args:context.args});};
  return {keys,calls,escapes,log,type:(...ks)=>ks.map(k=>{const event=typeof k==='string'?key(k):k;keys.handle(event);return event;})};
}

test('tokens and notation', () => {
  assert.equal(keyToken(key(' ')),'<Space>');
  assert.equal(keyToken(key('d',{ctrlKey:true})),'<C-d>');
  assert.equal(keyToken(key('Enter')),'<CR>');
  assert.equal(keyToken(key('F10')),'<F10>');
  assert.equal(keyToken(key('Shift')),null);
  assert.deepEqual(parseKeys('<Space>,t'),['<Space>',',','t']);
  assert.deepEqual(parseKeys("m{a-z}"),['m','{a-z}']);
  assert.deepEqual(parseKeys('<'),['<']);
  assert.deepEqual(matchKeys(parseKeys("'{mark}"),["'","'"]),{kind:'exact',args:["'"]});
  assert.equal(matchKeys(parseKeys('m{a-z}'),['m','A']),null);
  assert.equal(matchKeys(parseKeys(']]'),[']']).kind,'prefix');
  assert.equal(keyLabel('<C-o>'),'Ctrl o');
  assert.equal(closest('chnages',['changes','chat','check']),'changes');
  assert.equal(closest('zzzzzz',['changes']),null);
});

test('single keys run at once; unknown keys are left to the browser', () => {
  const {keys,calls,log,type}=setup();
  keys.map({keys:'j',run:log('j')});
  const [j,x]=type('j','x');
  assert.deepEqual(calls.map(c=>c.name),['j']);
  assert.equal(j.prevented,true);assert.equal(x.prevented,false);
});

test('counts and registers reach the binding', () => {
  const {keys,calls,log,type}=setup();
  keys.map({keys:'j',run:log('j')},{mode:'visual',keys:'y',run:log('y')});
  type('1','2','j');
  assert.equal(calls[0].count,12);
  keys.defineMode('visual',{label:()=>'VISUAL',escape:()=>keys.leave('visual')});keys.enter('visual');
  type('"','a','y');
  assert.equal(calls[1].register,'a');
  type('y');assert.equal(calls[2].register,null,'the register applies to one action only');
  type('"','A','y');assert.equal(calls[3].register,null,'an invalid register name cancels it');
});

test('a prefix waits for the rest of its sequence with no deadline', t => {
  t.mock.timers.enable({apis:['setTimeout']});
  const {keys,calls,log,type}=setup();
  keys.map({keys:'gg',run:log('gg')},{keys:'j',run:log('j')});
  type('g');t.mock.timers.tick(PAUSE);
  assert.deepEqual(keys.pending().keys,['g'],'a lone g is still pending after a long pause');
  type('g');assert.deepEqual(calls.map(c=>c.name),['gg'],'the sequence completes exactly once after the pause');
  type('g','j');assert.deepEqual(calls.map(c=>c.name),['gg','j'],'a broken sequence retries the last key on its own');
});

test('a command that also starts a longer one waits for Enter or the next key, never for a clock', t => {
  t.mock.timers.enable({apis:['setTimeout']});
  const {keys,calls,log,type}=setup();
  keys.map({keys:']',run:log(']')},{keys:']q',run:log(']q')},{keys:'j',run:log('j')});
  type(']');t.mock.timers.tick(PAUSE);
  assert.deepEqual(calls.map(c=>c.name),[],'no idle timer runs the shorter command');
  assert.deepEqual(keys.pending().keys,[']'],'no idle timer rejects it either');
  const [enter]=type('Enter');
  assert.deepEqual(calls.map(c=>c.name),[']'],'Enter runs the shorter command');assert.equal(enter.prevented,true);
  type(']','q');assert.deepEqual(calls.map(c=>c.name),[']',']q'],'the longer command still completes');
  type(']','j');assert.deepEqual(calls.map(c=>c.name),[']',']q',']','j'],'a key that cannot extend it runs it, then counts on its own');
  type(']','Escape');assert.deepEqual(calls.map(c=>c.name),[']',']q',']','j'],'Escape cancels it without running it');
  assert.deepEqual(keys.pending().keys,[]);
});

test('arguments: m{a-z} and \'{mark}', () => {
  const {keys,calls,log,type}=setup();
  keys.map({keys:'m{a-z}',run:log('m')},{keys:"'{mark}",run:log("'")});
  type('m','q',"'","'");
  assert.deepEqual(calls.map(c=>[c.name,c.args[0]]),[['m','q'],["'","'"]]);
});

test('leader: comma is an alias, unknown keys are swallowed, status names the next keys', t => {
  t.mock.timers.enable({apis:['setTimeout']});
  const {keys,calls,log,type}=setup();
  keys.group('<Space>,','more');
  keys.map({keys:'<Space>e',run:log('files'),hint:'files'},{keys:'<Space>,t',run:log('theme'),hint:'theme editor'},{keys:'x',run:log('x')});
  type(' ');
  assert.equal(keys.status().mode,'LEADER');
  assert.match(keys.status().keys,/<kbd>e<\/kbd> files <kbd>,<\/kbd> more/);
  type(',');assert.match(keys.status().keys,/theme editor/);
  type('t');assert.deepEqual(calls.map(c=>c.name),['theme']);
  type(',','e');assert.deepEqual(calls.map(c=>c.name),['theme','files'],'comma starts the leader');
  const [,x]=type(' ','x');assert.equal(x.prevented,true);assert.deepEqual(calls.map(c=>c.name),['theme','files','x'],'a new valid command cancels the leader');
  type(' ');t.mock.timers.tick(PAUSE);assert.equal(keys.status()?.mode,'LEADER','the leader keeps waiting through a long pause');
  type('e');assert.deepEqual(calls.map(c=>c.name),['theme','files','x','files'],'its continuation runs exactly once after the pause');
  type(' ','Escape');assert.equal(keys.status(),null,'Escape cancels the leader');
});

test('when() and declining bindings choose between rows for one key', () => {
  const {keys,calls,type}=setup();let book=false;
  keys.map({keys:'j',when:()=>book,run:()=>{calls.push('turn');}},{keys:'h',run:()=>false},{keys:'j',run:()=>{calls.push('scroll');}});
  type('j');book=true;type('j');
  assert.deepEqual(calls,['scroll','turn']);
  const [h]=type('h');assert.equal(h.prevented,false,'a declined key goes to the browser');
});

test('Escape: pending keys first, then the mode, then the page', () => {
  const {keys,escapes,type}=setup();let left=0;
  keys.map({keys:'gg',run:()=>{}});
  keys.defineMode('visual',{label:()=>'VISUAL',escape:()=>{left++;keys.leave('visual');}});
  keys.enter('visual');type('3');
  type('Escape');assert.equal(keys.pending().count,'');assert.equal(left,0,'the count is cancelled first');
  type('Escape');assert.equal(left,1);assert.equal(keys.mode(),'normal');
  type('Escape');assert.deepEqual(escapes,['page']);
});

test('the guard keeps keys out of fields, except global bindings', () => {
  let typing=true;const {keys,calls,log,type}=setup({guard:()=>typing});
  keys.map({keys:'j',run:log('j')},{keys:'<F10>',global:true,run:log('f10')});
  type('j','F10');assert.deepEqual(calls.map(c=>c.name),['f10']);
  typing=false;type('j');assert.deepEqual(calls.map(c=>c.name),['f10','j']);
});

test('intercept hooks see keys first; listed() reports every row', () => {
  const {keys,calls,log,type}=setup();
  keys.map({keys:'q',run:log('q'),help:'Queue it'},{keys:'',display:'Tab Enter',help:'Documented only'});
  keys.intercept(event=>event.key==='q'&&event.target.inPanel);
  type(key('q',{target:{inPanel:true}}));assert.deepEqual(calls,[]);
  type('q');assert.equal(calls.length,1);
  assert.deepEqual(keys.listed().map(e=>[e.keys,e.runs]),[['q',true],['',false]]);
});

test('commands: exact names, aliases and unique prefixes; typos suggest', async () => {
  const notes=[];const {keys}=setup({notify:message=>notes.push(message)});const ran=[];
  keys.command({name:'theme',args:'<id>',run:args=>ran.push('theme '+args)});
  keys.command({name:'changes',aliases:['diff'],run:()=>ran.push('changes')});
  keys.command({name:'check',run:()=>ran.push('check')});
  await keys.execute('theme paper');await keys.execute('diff');await keys.execute('chec');await keys.execute(':the ink');
  assert.deepEqual(ran,['theme paper','changes','check','theme ink']);
  await keys.execute('ch');assert.match(notes.at(-1),/Not a command: :ch\./,'an ambiguous prefix does not guess');
  await keys.execute('chnages');assert.match(notes.at(-1),/Did you mean :changes\?/);
});

test('a prefix family (Ctrl-w) labels the status line, waits with no deadline and swallows unknown keys', t => {
  t.mock.timers.enable({apis:['setTimeout']});
  const {keys,calls,log,type}=setup();
  keys.prefix('<C-w>',{label:'WINDOW'});
  keys.map({keys:'<C-w>v',run:log('vsplit'),hint:'side by side'},{keys:'<C-w>s',run:log('split'),hint:'stacked'},{keys:'j',run:log('j')});
  type(key('w',{ctrlKey:true}));
  assert.deepEqual(keys.status(),{mode:'WINDOW',keys:'<kbd>v</kbd> side by side <kbd>s</kbd> stacked'});
  t.mock.timers.tick(PAUSE);assert.equal(keys.status()?.mode,'WINDOW','the family keeps waiting through a long pause');
  type('v');
  assert.deepEqual(calls.map(c=>c.name),['vsplit'],'the second key runs exactly once after the pause');
  const [,x]=type(key('w',{ctrlKey:true}),'x');
  assert.equal(x.prevented,true,'an unknown key after the prefix is swallowed');
  assert.equal(keys.status(),null);
  type('j');assert.deepEqual(calls.map(c=>c.name),['vsplit','j']);
  // Another binding can enter the family (Space W).
  keys.map({keys:'<Space>W',run:()=>{keys.feed('<C-w>');}});
  type(' ','W','s');assert.deepEqual(calls.map(c=>c.name),['vsplit','j','split']);
});
