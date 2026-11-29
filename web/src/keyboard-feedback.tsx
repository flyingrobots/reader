import {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {Card, CardContent} from './components/ui/card';
import {Item, ItemContent, ItemGroup, ItemTitle} from './components/ui/item';
import {Kbd} from './components/ui/kbd';
import {cn} from 'cn';

type HistoryEntry={id:number;tokens:string[];label:string;outcome:'accepted'|'cancelled'|'invalid'};
export type KeyboardModel={active:string[];ghost:string[];choices:{keys:string[];tokens:string[];label:string}[];selected:number;history:HistoryEntry[];activity:number};
export const emptyKeyboard:KeyboardModel={active:[],ghost:[],choices:[],selected:0,history:[],activity:0};
const keycaps=(tokens:string[])=>tokens.map((token,index)=><Kbd key={index}>{token}</Kbd>);

function HistoryRow({entry,activity,layoutVersion}:{entry:HistoryEntry;activity:number;layoutVersion:number}){
  const [phase,setPhase]=useState<'visible'|'fading'|'gone'>('visible');
  const element=useRef<HTMLDivElement>(null),previousTop=useRef<number|null>(null);
  useLayoutEffect(()=>{
    const node=element.current;if(!node)return;
    const top=node.getBoundingClientRect().top,previous=previousTop.current;previousTop.current=top;
    if(previous!==null&&previous!==top&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
      const animation=node.animate([{transform:`translateY(${previous-top}px)`},{transform:'translateY(0)'}],{duration:160,easing:'ease-out'});
      return ()=>animation.cancel();
    }
  },[activity,layoutVersion]);
  useEffect(()=>{
    // Input postpones fading, but never resurrects an entry that already disappeared.
    if(phase==='gone')return;
    setPhase('visible');
    const delay=entry.outcome==='invalid'?180:1200;
    const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
    const fade=setTimeout(()=>setPhase(reduced?'gone':'fading'),delay);
    const remove=setTimeout(()=>setPhase('gone'),delay+(reduced?0:400));
    return ()=>{clearTimeout(fade);clearTimeout(remove);};
    // Phase is the result of these timers, not a reason to restart them.
  },[entry.id,entry.outcome,activity]);
  if(phase==='gone')return null;
  return <Item ref={element} role="listitem" size="xs" variant="outline" data-key-outcome={entry.outcome} data-phase={phase}
    className="bg-card text-foreground transition-opacity duration-400 ease-linear data-[phase=fading]:opacity-0 data-[key-outcome=invalid]:animate-pulse [animation-duration:180ms] [animation-iteration-count:1] motion-reduce:animate-none motion-reduce:transition-none">
    <span className={cn('flex shrink-0 gap-1',entry.outcome==='accepted'&&'[--secondary:var(--primary)] [--muted-foreground:var(--primary-foreground)]',entry.outcome==='invalid'&&'[--secondary:var(--destructive)] [--muted-foreground:var(--destructive-foreground)]')} aria-label="Key sequence">{keycaps(entry.tokens)}</span>
    <ItemContent><ItemTitle><span className="sr-only">{entry.outcome==='accepted'?'Accepted: ':''}</span>{entry.label}</ItemTitle></ItemContent>
  </Item>;
}

export function KeyboardFeedback({model,accept,pending=''}:{model:KeyboardModel;accept:(index:number)=>void;pending?:string}){
  const selected=model.choices[model.selected];
  const menu=useRef<HTMLDivElement>(null);
  useLayoutEffect(()=>{menu.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({block:'nearest'});},[model.selected,model.active.join(' ')]);
  return <div id="key-feedback" data-status-priority="3" className="relative flex self-stretch items-center gap-1 [--primary:#166534] [--primary-foreground:#ffffff] [--destructive:#991b1b] [--destructive-foreground:#ffffff]" aria-label="Keyboard feedback">
    <ItemGroup id="keyboard-history" aria-label="Keyboard history" className="pointer-events-none absolute bottom-[calc(100%+28px)] left-0 w-[min(22rem,calc(100vw-24px))] gap-1.5">
      {model.history.map(entry=><HistoryRow key={entry.id} entry={entry} activity={model.activity} layoutVersion={model.history.at(-1)?.id||0}/>)}
    </ItemGroup>
    {model.active.length||pending?<span id="status-pending" className="flex items-center gap-1" aria-label="Current chord">{keycaps(model.active.length?model.active:[pending])}</span>:null}
    {model.ghost.length?<span id="keyboard-ghost" className="flex items-center gap-1 opacity-50" aria-label="Suggested continuation">{keycaps(model.ghost)}</span>:null}
    <span id="key-suggestions-live" className="sr-only" aria-live="polite" aria-atomic="true">{selected?`${selected.keys.join(' ')}: ${selected.label}${model.ghost.length?'. Tab or Right Arrow to accept.':''}`:''}</span>
    <span className="sr-only" aria-live="polite" aria-atomic="true">{model.history.at(-1)?.tokens.join(' ')} {model.history.at(-1)?.label}</span>
    {model.choices.length>1?<Card id="key-suggestions" size="sm" className="absolute bottom-[calc(100%+28px)] left-0 w-[min(24rem,calc(100vw-24px))] max-h-[min(45vh,24rem)] overflow-auto" aria-label="Key completions">
      <CardContent className="p-1"><ItemGroup ref={menu} role="listbox" aria-label="Key completions" aria-activedescendant={'key-choice-'+model.selected} className="gap-0">
        {model.choices.map((option,index)=><Item key={option.keys.join(' ')} id={'key-choice-'+index} role="option" aria-selected={index===model.selected}
          variant={index===model.selected?'muted':'default'} size="xs" render={<button type="button" tabIndex={-1}/>}
          onMouseDown={event=>event.preventDefault()} onClick={()=>accept(index)}>
          <span className="flex gap-1">{keycaps(option.keys)}</span><ItemContent><ItemTitle>{option.label}</ItemTitle></ItemContent>
        </Item>)}
      </ItemGroup></CardContent>
    </Card>:null}
  </div>;
}
