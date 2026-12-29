/** Built-in interactive `:tutor` keyboard lesson.
 *  Zero network requests and zero vault writes: progress lives in device storage (`reader.tutor.v1`),
 *  key labels come from `keys.listed()`, and completion fires only from parser-accepted events. */
import {escapeHTML as esc} from './logic.mjs';
import {keyLabel,parseKeys} from './keys.mjs';

export const TUTOR_STORAGE_KEY='reader.tutor.v1';

const matchesHint=(entry,pattern)=>pattern.test(entry.hint||'')||pattern.test(entry.help||'');

export const TUTOR_STEPS=[
  {
    id:'scroll',
    title:'Scroll the page',
    instruction:'In Pages, choose Scroll in the footer and reopen :tutor. Then scroll down or up through the text.',
    findKeys:listed=>listed.filter(e=>e.mode.includes('normal')&&e.runs&&matchesHint(e,/^scroll (down|up)/i)),
    matchEvent:e=>e.kind==='accept'&&e.mode==='normal'&&matchesHint(e,/^scroll (down|up)/i),
  },
  {
    id:'heading',
    title:'Jump between headings',
    instruction:'Move directly to the next or previous section heading.',
    findKeys:listed=>listed.filter(e=>e.mode.includes('normal')&&e.runs&&matchesHint(e,/(next|previous) heading/i)),
    matchEvent:e=>e.kind==='accept'&&e.mode==='normal'&&matchesHint(e,/(next|previous) heading/i),
  },
  {
    id:'leader',
    title:'Open the leader menu',
    instruction:'Press the leader key and read the hints in the status line.',
    findKeys:()=>[{keys:'<Space>'}],
    matchEvent:e=>e.kind==='pending'&&e.keys[0]==='<Space>',
  },
  {
    id:'outline',
    title:'Toggle the outline',
    instruction:'Open or close the document outline.',
    findKeys:listed=>listed.filter(e=>e.mode.includes('normal')&&e.runs&&matchesHint(e,/\boutline\b/i)),
    matchEvent:e=>(e.kind==='accept'&&e.mode==='normal'&&matchesHint(e,/\boutline\b/i))||(e.kind==='command'&&e.name==='outline'),
  },
  {
    id:'search',
    title:'Search passages',
    instruction:'Open library search or in-document find.',
    findKeys:listed=>listed.filter(e=>e.mode.includes('normal')&&e.runs&&matchesHint(e,/^(search|find)\b/i)),
    matchEvent:e=>(e.kind==='accept'&&e.mode==='normal'&&matchesHint(e,/^(search|find)\b/i))||(e.kind==='command'&&(e.name==='search'||e.name==='find')),
  },
  {
    id:'mark',
    title:'Set a mark',
    instruction:'Mark your current place with a letter a–z.',
    findKeys:listed=>listed.filter(e=>e.mode.includes('normal')&&e.runs&&matchesHint(e,/mark your place/i)),
    matchEvent:e=>e.kind==='accept'&&e.mode==='normal'&&matchesHint(e,/mark your place/i),
  },
  {
    id:'jump',
    title:'Jump to a mark',
    instruction:'Return to a saved mark (or press the key twice to jump back).',
    findKeys:listed=>listed.filter(e=>e.mode.includes('normal')&&e.runs&&matchesHint(e,/return to a mark/i)),
    matchEvent:e=>e.kind==='accept'&&e.mode==='normal'&&matchesHint(e,/return to a mark/i),
  },
  {
    id:'command',
    title:'Use the command line',
    instruction:'Run a command. Try typing outl, then press Tab and Enter to toggle the outline.',
    findKeys:listed=>listed.filter(e=>e.mode.includes('normal')&&e.runs&&matchesHint(e,/type a command in the status line/i)),
    matchEvent:e=>e.kind==='command',
  },
  {
    id:'highlight',
    title:'Highlight a passage',
    instruction:'Enter VISUAL mode, select text, and highlight it.',
    findKeys:listed=>{
      const enter=listed.filter(e=>e.mode.includes('normal')&&e.runs&&matchesHint(e,/select from the keyboard/i));
      const mark=listed.filter(e=>e.mode.includes('visual')&&e.runs&&matchesHint(e,/highlight/i));
      return [...enter,...mark];
    },
    matchEvent:e=>e.kind==='accept'&&e.mode==='visual'&&matchesHint(e,/highlight/i),
  },
  {
    id:'escape',
    title:'Return with Escape',
    instruction:'Cancel a pending sequence or leave a mode with Escape.',
    findKeys:()=>[{keys:'<Esc>'}],
    matchEvent:e=>e.kind==='escape',
  },
];

function formatBinding(raw){
  return parseKeys(raw).map(keyLabel).join(' ');
}

/** Resolve human-readable key labels for a step directly from the live keymap table. */
export function resolveStepKeys(step,listed=[]){
  const matches=step.findKeys?step.findKeys(listed):[];
  const out=[],seen=new Set();
  for(const entry of matches){
    if(!entry.keys)continue;
    const label=formatBinding(entry.keys);
    if(label&&!seen.has(label)){seen.add(label);out.push(label);}
  }
  return out;
}

/** Stateful step tracker backed by device storage. Does not touch the DOM. */
export function createTutorState({keys,storage=globalThis.localStorage,isActive=()=>true,onChange=()=>{}}={}){
  let done=new Set();
  try{
    const saved=JSON.parse(storage?.getItem(TUTOR_STORAGE_KEY)||'[]');
    if(Array.isArray(saved))done=new Set(saved.filter(id=>typeof id==='string'&&TUTOR_STEPS.some(s=>s.id===id)));
  }catch{}

  function persist(){
    try{storage?.setItem(TUTOR_STORAGE_KEY,JSON.stringify([...done]));}catch{}
  }

  function handleEvent(event){
    if(!isActive())return;
    for(const step of TUTOR_STEPS){
      if(done.has(step.id))continue;
      if(step.matchEvent(event)){
        done.add(step.id);
        persist();
        onChange({type:'complete',step,completed:new Set(done)});
      }
    }
  }

  const unsub=keys?.onEvent?keys.onEvent(handleEvent):()=>{};

  return {
    completed:()=>new Set(done),
    steps:()=>TUTOR_STEPS,
    reset(){
      done=new Set();
      persist();
      onChange({type:'reset',completed:new Set(done)});
    },
    destroy:unsub,
  };
}

/** Mount the `:tutor` panel UI in the browser. */
export function createTutor({keys,storage=globalThis.localStorage,openHelp=()=>{},hasDoc=()=>true}={}){
  let panel=null,live=null;
  const isOpen=()=>!!panel&&!panel.hidden;
  const tracker=createTutorState({
    keys,
    storage,
    isActive:isOpen,
    onChange(change){
      if(!panel)return;
      render();
      if(change.type==='complete'&&live){
        live.textContent=`Completed: ${change.step.title}`;
      }else if(change.type==='reset'&&live){
        live.textContent='Tutor progress reset.';
      }
    },
  });

  function render(){
    if(!panel)return;
    const done=tracker.completed();
    const listed=keys.listed();
    const nextIndex=TUTOR_STEPS.findIndex(s=>!done.has(s.id));
    const count=done.size,total=TUTOR_STEPS.length;

    const list=panel.querySelector('[data-tutor-steps]');
    if(list){
      list.innerHTML=TUTOR_STEPS.map((step,idx)=>{
        const status=done.has(step.id)?'complete':idx===nextIndex?'current':'pending';
        const statusLabel=status==='complete'?'Complete':status==='current'?'Current':'Pending';
        const keyBadges=resolveStepKeys(step,listed).map(k=>`<kbd>${esc(k)}</kbd>`).join(' ');
        return `<li data-tutor-step="${esc(step.id)}" data-status="${status}">`
          +`<div>`
          +`<span>${esc(statusLabel)}</span> `
          +`<strong>${esc(step.title)}</strong> `
          +`<span>${keyBadges}</span>`
          +`</div>`
          +`<p class="quiet">${esc(step.instruction)}</p>`
          +`</li>`;
      }).join('');
    }
    const progress=panel.querySelector('[data-tutor-progress]');
    if(progress)progress.textContent=`${count} of ${total} complete`;
    const docNote=panel.querySelector('[data-tutor-doc-note]');
    if(docNote)docNote.hidden=!!hasDoc();
  }

  function open(){
    if(!globalThis.document)return;
    if(!panel){
      panel=document.createElement('section');
      panel.id='tutor-panel';
      panel.className='queue-panel thread-panel tutor-panel';
      panel.setAttribute('role','region');
      panel.setAttribute('aria-label','Interactive keyboard tutor');
      panel.setAttribute('data-slot','card');
      panel.tabIndex=-1;
      panel.innerHTML=
        `<header class="help-keys-head">`
        +`<div><strong>Keyboard tutor</strong> <span class="quiet" data-tutor-progress></span></div>`
        +`<div class="diagram-zoom">`
        +`<button type="button" data-tutor-reset>Reset</button>`
        +`<button type="button" data-tutor-close aria-label="Close keyboard tutor">Close</button>`
        +`</div>`
        +`</header>`
        +`<p class="quiet sm:hidden">This interactive lesson needs a keyboard. <a href="#" data-tutor-guide>Open the keyboard guide</a> instead.</p>`
        +`<div class="callout">`
        +`<h2>Practice notes</h2>`
        +`<p class="quiet">Try each key here. Progress saves on this device and never writes to your vault (practice highlights are suppressed while this lesson is open).</p>`
        +`<p class="quiet" data-tutor-doc-note hidden>Some steps (heading jumps and highlight) require an open document. Open any document, then run <code>:tutor</code> again to complete them.</p>`
        +`</div>`
        +`<ol data-tutor-steps></ol>`
        +`<p class="sr-only" role="status" aria-live="polite" data-tutor-live></p>`;
      document.body.prepend(panel);
      live=panel.querySelector('[data-tutor-live]');
      panel.querySelector('[data-tutor-reset]')?.addEventListener('click',()=>tracker.reset());
      panel.querySelector('[data-tutor-close]')?.addEventListener('click',()=>close());
      panel.querySelector('[data-tutor-guide]')?.addEventListener('click',event=>{event.preventDefault();close();openHelp();});
    }
    panel.hidden=false;
    render();
    panel.scrollIntoView?.({block:'start'});
    panel.focus?.({preventScroll:true});
  }

  function close(){
    if(panel)panel.hidden=true;
  }

  return {open,close,isOpen,reset:()=>tracker.reset(),completed:()=>tracker.completed(),destroy:()=>{tracker.destroy();panel?.remove();panel=null;}};
}
