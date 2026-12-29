import {useState} from 'react';
import {Button} from './components/ui/button';

type Chapter={text:string;sha256:string};
declare const READER_GUIDE:Record<string,Chapter>;
const pages=new Map(Object.entries(READER_GUIDE).map(([name,content])=>[':guide/'+name,content] as const));
const contents=':guide/index.md';
const href=(path:string)=>'#read='+encodeURIComponent(path);
export const guideHome=href(contents);

export function guideDocument(path:string){
  const chapter=pages.get(path);
  return chapter?{...chapter,path,kind:'.md',title:'Reader Guide',metadata:{},preview:true,guide:true}:null;
}

// Guide versions travel with the software. Never submit their paths to a vault API.
const mark=(participant:string,path:string)=>'reader.guide.v1:'+JSON.stringify([participant,path]);
export function guideRead(participant:string,path:string){
  const chapter=pages.get(path);
  if(chapter)try{localStorage.setItem(mark(participant,path),chapter.sha256);}catch{/* Storage is optional. */}
}
export function guideLink(link:HTMLAnchorElement,participant:string){
  const target=link.getAttribute('href')??'';
  const [file,heading]=target.split('#',2);
  const path=':guide/'+file;
  const chapter=pages.get(path);
  if(chapter){
    link.href=href(path)+(heading?'&h='+encodeURIComponent(heading):'');
    try{if(localStorage.getItem(mark(participant,path))===chapter.sha256)link.append(' · Read');}catch{/* No saved marks. */}
  }else if(target.startsWith('../')){
    link.href=new URL(target,'https://github.com/flyingrobots/reader/blob/main/docs/guide/').href;
    link.target='_blank';
    link.rel='noopener noreferrer';
  }
}

function passages(query:string){
  const needle=query.trim().toLowerCase();
  if(!needle)return [];
  return Array.from(pages,([path,{text}])=>{
    const title=text.split('\n',1)[0]!.replace(/^# /,'');
    const paragraphs=text.split(/\n\n+/).filter(p=>!p.startsWith('![')).map(p=>
      p.replace(/\[([^\]]+)\]\([^)]+\)/g,'$1').replace(/^#+ /,'').replace(/\s+/g,' '));
    const excerpt=paragraphs.slice(1).find(p=>p.toLowerCase().includes(needle))
      ??(title.toLowerCase().includes(needle)?paragraphs[1]:null);
    if(!excerpt)return null;
    return {path,title,excerpt};
  }).filter(match=>match!==null);
}
const preference='reader.guide.hidden';
export function GuideResults({query}:{query:string}){
  const [hidden,setHidden]=useState(()=>{try{return localStorage.getItem(preference)==='yes';}catch{return false;}});
  const results=passages(query);
  if(!results.length)return null;
  return <section aria-label="Reader Guide">
    <Button variant="ghost" size="sm" aria-expanded={!hidden} onClick={()=>{
      setHidden(!hidden);
      try{localStorage.setItem(preference,hidden?'no':'yes');}catch{/* Session only. */}
    }}>{hidden?'Show':'Hide'} Reader Guide ({results.length})</Button>
    {!hidden&&<ul className="grid gap-2">{results.map(({path,title,excerpt})=>
      <li key={path}><a href={href(path)} className="block text-sm hover:underline">
        <strong>{title}</strong><span className="line-clamp-2 text-muted-foreground">{excerpt}</span>
      </a></li>)}</ul>}
  </section>;
}
