import './jail_guard.cjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {createKeys} from '../src/reader_mcp/web_ui/keys.mjs';

// Oracle: ADR 0002's active-sequence, outcome and completion contracts; ADR 0004 for waiting sequences.
// Far past the deadlines the keymap once had (650 ms, 1,200 ms after the leader).
const PAUSE=60_000;
function setup(t){
  t.mock.timers.enable({apis:['setTimeout']});
  let editing=false;const ran=[];
  const keys=createKeys({storage:null,guard:()=>editing});
  keys.map({keys:'gg',hint:'Go to top',run:()=>ran.push('top')},
    {keys:'gx',hint:'Open link',run:()=>ran.push('link')},
    {keys:'j',hint:'Move down',run:()=>ran.push('down')},
    {keys:'m{a-z}',hint:'Set mark',run:({args})=>ran.push(args[0])},
    {keys:'<Space>m{a-z}',hint:'Set mark',run:({args})=>ran.push(args[0])},
    {keys:'z',hint:'Unavailable',run:()=>false});
  const press=(key,extra={})=>{const event={key,preventDefault(){this.defaultPrevented=true;},...extra};keys.handle(event);return event;};
  return {keys,ran,press,edit:()=>{editing=true;},model:()=>keys.feedback().keyboard};
}

test('accepted sequences keep their command label and clear the active sequence',t=>{
  const {press,model}=setup(t);press('2');press('g');press('g');
  assert.deepEqual(model()?.history.map(({tokens,label,outcome})=>({tokens,label,outcome})),
    [{tokens:['2','g','g'],label:'Go to top',outcome:'accepted'}],'history pairs the whole accepted sequence with its applied command');
  assert.deepEqual(model().active,[]);
  press('g');assert.deepEqual(model().active,['g'],'new input contains no accepted keys');
});

test('a new valid command cancels an unfinished sequence',t=>{
  const {press,model,ran}=setup(t);press('g');press('j');
  assert.deepEqual(model()?.history.map(row=>[row.tokens,row.outcome]),[[['g'],'cancelled'],[['j'],'accepted']],'cancelled prefix precedes replacement command');
  assert.deepEqual(ran,['down']);
});

test('unrecognized sequences and declined commands cannot appear accepted',t=>{
  const {press,model}=setup(t);press('g');press('!');press('z');
  assert.deepEqual(model()?.history.map(row=>[row.tokens,row.outcome]),[[['g','!'],'invalid'],[['z'],'invalid']],'invalid and unavailable input have rejection outcomes');
});

test('Tab and Right Arrow execute the highlighted ghost completion once',t=>{
  const {press,model,ran}=setup(t);press('g');
  assert.deepEqual(model()?.ghost,['g'],'first choice supplies the inline ghost');
  press('ArrowDown');assert.deepEqual(model().ghost,['x']);
  assert.equal(press('Tab').defaultPrevented,true);
  press('g');assert.equal(press('ArrowRight').defaultPrevented,true);
  assert.deepEqual(ran,['link','top']);assert.deepEqual(model().active,[]);
});

test('completion stops before a required argument rather than inventing one',t=>{
  const {press,model,ran}=setup(t);press(' ');
  assert.deepEqual(model()?.ghost,['m'],'only literal keys are offered');
  press('Tab');assert.deepEqual(model().active,['Space','m']);
  assert.deepEqual(model().ghost,[]);assert.equal(press('Tab').defaultPrevented,undefined);
  assert.equal(press('ArrowRight').defaultPrevented,undefined,'without a ghost or Right binding, browser navigation remains native');
  assert.deepEqual(ran,[]);press('q');assert.deepEqual(ran,['q']);
});

test('completion forwards the completed key and modifiers to the command',t=>{
  const {keys,press}=setup(t);const seen=[];
  keys.map({keys:'<Space><C-d>',hint:'Half page',run:({event})=>seen.push([event.key,event.ctrlKey])});
  press(' ');press('ArrowDown');press('Tab');
  assert.deepEqual(seen,[['d',true]],'command sees Ctrl-d, never Tab');
});

test('declining one candidate preserves count for the accepted fallback',t=>{
  const {keys,press,model}=setup(t);const counts=[];
  keys.map({keys:'x',run:()=>false},{keys:'x',hint:'Fallback',run:({count})=>counts.push(count)});
  press('4');press('x');
  assert.deepEqual(counts,[4],'declining a binding cannot erase the count');
  assert.equal(model().history.at(-1).label,'Fallback');
});

test('Escape records cancellation without executing a suggestion',t=>{
  const {press,model,ran}=setup(t);press('g');press('Escape');
  assert.equal(model().history.at(-1).outcome,'cancelled','Escape archives the unfinished chord');
  assert.deepEqual(model().choices,[]);assert.deepEqual(ran,[]);
});

test('editing and composition preserve native completion keys',t=>{
  const {press,model,edit,ran}=setup(t);press('g');edit();
  assert.equal(press('Tab').defaultPrevented,undefined);
  assert.equal(press('ArrowRight').defaultPrevented,undefined);
  assert.equal(press('x',{isComposing:true}).defaultPrevented,undefined);
  assert.deepEqual(model()?.active,['g'],'guarded keys do not alter the pending chord');assert.deepEqual(ran,[]);
});

test('a waiting sequence stays active through a long pause and is not cancelled',t=>{
  const {press,model,ran}=setup(t);press('g');t.mock.timers.tick(PAUSE);
  assert.deepEqual(model()?.active,['g'],'the waiting sequence remains visible');
  assert.deepEqual(model().history,[],'no outcome is recorded while the sequence waits');
  press('g');assert.deepEqual(ran,['top'],'the sequence completes after the pause');
});

test('history is bounded and ignores ordinary unbound focus navigation',t=>{
  const {press,model}=setup(t);
  for(let i=0;i<8;i++)press('j');
  assert.equal(model()?.history.length,5,'only the five newest outcomes remain');
  const ids=model().history.map(row=>row.id);
  assert.equal(press('Tab').defaultPrevented,undefined);
  assert.equal(press('ArrowRight').defaultPrevented,undefined);
  assert.deepEqual(model().history.map(row=>row.id),ids);
});

test('a waiting command whose candidates all decline records the full rejected sequence when chosen',t=>{
  const {keys,press,model}=setup(t);
  keys.map({keys:'g',run:()=>false});
  press('3');press('g');press('Enter');
  assert.deepEqual(model().history.map(({tokens,label,outcome})=>({tokens,label,outcome})),
    [{tokens:['3','g'],label:'Unavailable',outcome:'invalid'}],'the rejection keeps its count and unavailable outcome');
  assert.deepEqual(model().active,[]);
});

test('a command the pending keys already spell is offered first and accepted like any completion',t=>{
  const {keys,press,model,ran}=setup(t);
  keys.map({keys:'g',hint:'Go',run:()=>ran.push('go')});
  press('g');
  assert.deepEqual(model().choices[0],{tokens:['<CR>'],keys:['Enter'],label:'Go'},'Enter is the first completion');
  press('Tab');assert.deepEqual(ran,['go'],'accepting the ghost runs the command');
  assert.deepEqual(model().active,[]);
});

for(const [arrow,choices,ghost,accept,command] of [
  ['ArrowUp',1,'Enter','Enter',']'],
  ['ArrowDown',1,'Enter','Tab',']'],
  ['ArrowUp',3,'x','Tab',']x'],
  ['ArrowDown',3,'q','ArrowRight',']q'],
  ['ArrowDown',3,'q','Enter',']'],
]){
  const offers=choices===1?'one completion':'multiple completions';
  test(`${arrow} navigates ${offers} without running a command until ${accept}`,t=>{
    const {keys,press,model,ran}=setup(t);
    let longer=true;
    keys.map({keys:']',run:()=>ran.push(']')},
      {keys:']q',when:()=>longer,run:()=>ran.push(']q')},
      {keys:']x',when:()=>longer,run:()=>ran.push(']x')});
    press(']');
    longer=choices>1; // The longer bindings can become unavailable while the command waits.
    assert.equal(model().choices.length,choices);
    const event=press(arrow);
    assert.deepEqual(ran,[],'navigation must leave the shorter command pending');
    assert.equal(event.defaultPrevented,true);
    assert.deepEqual(model().active,[']']);
    assert.deepEqual(model().history,[]);
    assert.deepEqual(model().ghost,[ghost]);
    press(accept);
    assert.deepEqual(ran,[command]);
    assert.deepEqual(model().active,[]);
  });
}

test('completion navigation keeps the chord and records activity',t=>{
  const {press,model}=setup(t);press('g');const activity=model().activity;
  for(let i=0;i<3;i++){t.mock.timers.tick(PAUSE);press('ArrowDown');}
  assert.deepEqual(model().active,['g'],'a chord stays active while navigating suggestions');
  assert.equal(model().activity,activity+3,'selection input resets feedback idle timers');
  t.mock.timers.tick(PAUSE);assert.deepEqual(model().active,['g'],'an idle chord with open suggestions keeps waiting');
});

test('unavailable restart keys reject the whole chord in the current mode',t=>{
  const {keys,press,model}=setup(t);keys.map({mode:'quiz',keys:'gg',run:()=>{}});keys.enter('quiz');
  for(const key of [',','2','"']){press('g');press(key);assert.deepEqual(model().history.at(-1).tokens,['g',key],'unsupported prefix is part of the rejected sequence');}
});

test('Escape cancellation counts as new feedback activity',t=>{
  const {press,model}=setup(t);press('g');const activity=model().activity;press('Escape');
  assert.equal(model().activity,activity+1,'Escape restarts the visible history idle delay');
});

test('completion accepts a surviving choice when dynamic guards narrow the list',t=>{
  const {keys,press}=setup(t);let available=true;const ran=[];
  keys.map({keys:'qa',run:()=>ran.push('a')},{keys:'qb',when:()=>available,run:()=>ran.push('b')});
  press('q');press('ArrowDown');available=false;press('Tab');
  assert.deepEqual(ran,['a'],'acceptance clamps to a remaining live choice');
});

test('a genuinely unknown leader sequence is swallowed and rejected',t=>{
  const {press,model}=setup(t);press(' ');
  assert.equal(press('!').defaultPrevented,true,'unknown leader input cannot leak to the page');
  assert.deepEqual(model().history.at(-1).tokens,['Space','!']);assert.equal(model().history.at(-1).outcome,'invalid');
});
