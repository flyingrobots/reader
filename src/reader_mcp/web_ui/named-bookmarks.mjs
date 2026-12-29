/** Named bookmarks belong to the participant and the current document. */
import {shownTop} from './place.mjs';

export function installNamedBookmarks({unavailable,state,api,reading,panels,restorePlace,navigate,toast,report}){
  let revision=0,selection=null,items=[],owner=null;
  const valid=()=>state.doc?.path.startsWith('library/')&&!state.doc.historical&&!state.doc.preview;
  const targets=()=>[...document.querySelectorAll('#article [data-source-start],#article [data-place-end],#article [data-pdf-page]')]
    .filter(el=>!el.closest('.document-embed'));
  const start=el=>Number(el.dataset.sourceStart??el.dataset.placeStart);
  const end=el=>Number(el.dataset.sourceEnd??el.dataset.placeEnd);
  function target(location,blocks){
    if(location.page)return blocks.find(el=>+el.dataset.pdfPage===location.page);
    if(location.status!=='exact'&&location.status!=='relocated')return;
    // A unique source quote can now sit inside a larger paragraph. Prefer the innermost
    // source block and refuse an unresolved tie between different rendered containers.
    const matches=blocks.filter(el=>start(el)<=location.start&&end(el)>=location.end);
    const inner=matches.filter(el=>!matches.some(other=>other!==el&&el.contains(other)));
    return inner.length===1?inner[0]:undefined;
  }
  function paint(){
    document.querySelectorAll('[data-named-bookmark]').forEach(el=>el.removeAttribute('data-named-bookmark'));
    const blocks=targets();
    for(const {location} of items){
      const el=location.status==='document'?document.querySelector('#article .document-title')||blocks[0]:target(location,blocks);
      if(el)el.dataset.namedBookmark='';
    }
  }
  function position(){
    const place=reading()?.capture({allowNext:false}),blocks=targets();
    if(place?.pdf_page)return {pdf_page:place.pdf_page};
    // A title can leave the reading line empty at the start. A gap later has no safe anchor.
    const viewport=reading()?.geometry()?.viewport;
    const atStart=viewport?viewport.scrollLeft===0:shownTop(state.smoother)===0;
    const block=place?.source_offset==null?(place&&atStart?blocks[0]:null):
      blocks.filter(el=>start(el)===place.source_offset).sort((a,b)=>end(a)-end(b))[0];
    if(block?.dataset.pdfPage)return {pdf_page:+block.dataset.pdfPage};
    if(!block||!Number.isInteger(end(block)))throw Error('No source block here. Try :bookmarkdoc instead.');
    return {start:start(block),end:end(block)};
  }
  async function request(action,fields={},panel=false){
    if(unavailable())return panel?toast(unavailable()):undefined;
    if(!valid())return toast('Open a current library document first.');
    const doc=state.doc,participant=state.prefs.participant,route=state.routeId,id=++revision;
    try{
      const result=await api('api/named-bookmarks',{participant,path:doc.path,source_sha256:doc.sha256,action,...fields});
      if(state.routeId!==route||state.doc!==doc||participant!==state.prefs.participant||revision!==id)return;
      if(result.source_sha256!==doc.sha256)return toast('Source changed. Reopen the document.');
      owner={doc,participant,route};items=result.items;
      // A refreshed row can replace its label without invalidating a jump already in flight.
      if(selection&&!items.some(item=>item.id===selection.id))selection=null;
      paint();
      if(panel&&action==='list')panels().open('bookmarks');
      else panels().refresh('bookmarks');
      if(action==='add')toast('Bookmark saved. Use :bookmarks to return.');
    }catch(error){report(error);}
  }
  const current=(snapshot=owner)=>snapshot!==null&&snapshot.doc===state.doc&&
    snapshot.participant===state.prefs.participant&&snapshot.route===state.routeId;
  async function original(item,snapshot,selected){
    const {doc,participant,route}=snapshot;
    const active=()=>selection===selected&&state.prefs.participant===participant;
    try{
      const versions=await api('api/versions?path='+encodeURIComponent(doc.path)+'&participant='+encodeURIComponent(participant)+'&hashes=1');
      if(!active()||!current(snapshot))return;
      const found=versions.history?.[doc.path]?.find(entry=>entry.sha256===item.source_sha256);
      if(!found)return toast('Original edition unavailable in vault history.');
      await navigate(doc.path,{commit:found.commit,jump:false});
      // navigate increments the route synchronously, before leaving the old article.
      const opened=state.doc;
      if(!active()||state.routeId!==route+1||!opened?.historical||opened.path!==doc.path||
          opened.commit!==found.commit||opened.sha256!==item.source_sha256)return;
      if(item.anchor)restorePlace({offset:item.anchor.start});
    }catch(error){if(active()&&state.routeId===route)report(error);}
  }
  function rows(){
    if(!current())return [];
    const blocks=targets(),snapshot=owner;
    return items.map((item,index)=>{
      const {location,anchor,label,id}=item,whole=location.status==='document',block=target(location,blocks);
      const missingPdf=item.pdf_page&&!block;
      const status=whole?'Document':missingPdf?'Not found · Older PDFs unavailable':!block?'Not found · Enter for original edition':location.page?'Page '+location.page:'Passage';
      return {id,key:String(index+1),small:(label||'Untitled')+' · '+status,quote:anchor?.quote.slice(0,160),
        async open(){
          if(snapshot!==owner||!current())return;
          const selected={id};
          selection=selected;
          const stillSelected=()=>selected===selection&&current(snapshot);
          if(missingPdf)return toast('Reader cannot open older PDFs from history.');
          panels().close();
          // Closing the dock changes column widths. Finish the pending resize before the jump.
          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
          if(!stillSelected())return;
          reading().finishReflow();
          if(whole){
            const {doc,participant}=snapshot;
            try{
              const fresh=await api('api/document?path='+encodeURIComponent(doc.path)+'&participant='+encodeURIComponent(participant));
              if(!stillSelected())return;
              if(fresh.sha256!==doc.sha256)return toast('Source changed. Reopen the document.');
              return await reading().restore(fresh,{resumeHere:true,stillSelected});
            }catch(error){report(error);return;}
          }
          if(!block)return original(item,snapshot,selected);
          restorePlace({offset:location.start,page:location.page,block});
        },
        edit(key){
          if(snapshot!==owner||!current())return;
          if(key==='r'){
            const value=window.prompt('Bookmark label',label);
            if(value!==null)return request('rename',{id,label:value},true);
          }else if(window.confirm('Delete this bookmark?'))return request('delete',{id},true);
        }};
    });
  }
  return {rows,load:()=>request('list'),show:()=>request('list',{},true),
    add(label='',whole=false){
      if(unavailable())return toast(unavailable());
      if(!valid())return toast('Open a current library document first.');
      try{return request('add',{label,...(whole?{whole}:position())});}catch(error){report(error);}
    }};
}
