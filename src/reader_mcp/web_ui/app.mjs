import {editionChatSource,editionRoute,parseEdition,nameMask} from './debate.mjs';
import {sectionsForIssue,sectionArticles} from './section-groups.mjs';
import {bodyOf, codePointIndex, escapeHTML as esc, findFragment, formatDate, localizeLibrary, normalize, scopeOf, slugHeadings, occurrences, plainQuote, plural, projectSource, projectText, rawCodePoints, sourceRangeForQuote, visibleQuote} from './logic.mjs';
import {installReading} from './reading.mjs';
import {createTokenFetch} from './request.mjs';
import {installLinks} from './links.mjs';
import {mathPlugin,mathOptions} from './math.mjs';
import {openPDF,pdfPage} from './pdf.mjs';
import {embedPlugin,installEmbeds} from './embeds.mjs';
import {portableLinkPlugin,portableEnvironment} from './portable-links.mjs';
import {installBreadcrumbs} from './breadcrumbs.mjs';
import {readingLogModel,withYou} from './reading-log.mjs';
import {modalOpen} from './modal.mjs';
import {installSpeech} from './speech.mjs';
import {installOutline} from './outline.mjs';
import {installSearch} from './search-page.mjs';
import {installProseColors} from './prose-colors.mjs';
import {installQueue} from './queue.mjs';
import {libraryModel} from './dashboard.mjs';
import {DEFAULT_EXCLUDED_TYPES,currentIssue,isoWeek,issueWindow,issueWeeks,selectIssue,issueModel,animateIssue} from './magazine.mjs';
import {THEMES,oppositeTheme} from './themes.mjs';
import {calloutPlugin} from './callouts.mjs';
import {drawable,fetchShape,paintShape} from './shapes.mjs';
import {artJobs,fetchArt,focusArt,forgetArt,hasArt,paintArt,paintArtThumb,paintPlaceholder} from './art.mjs';
import {closeArtFocus,focusOpen} from './art-focus.mjs';
import {mountDiagramZoom} from './diagram-zoom.mjs';
import {mountDebate,mountDebateNote,guideDocument,guideHome,guideRead,guideLink,renderHelpKeys,getStatus,setStatus,showCommandLine,renderNextReads,showPanel,hidePanel,renderCommandSuggestions,openScratchSave,closeAppDialogs,openAnnotationDialog,openSpeakMenu,openShellDialog,renderVersionsTimeline,renderLinkPreview,renderReadingLog,applyThemes,installControls,mountSkeleton,mountCodeBlocks,decorateCodeBlocks,clearControlsWithin,renderFileExplorer,mountArticleSpeech,mountMagazine,mountSectionPage,mountAdmin,setAdminRoute,mountChangesPanel,mountArtRegenerate,notify as shellNotify,openChat,closeChat,chatOpen,trackSpeech,renderQueuePanel,mountCallouts,mountQuiz,mountWritingPrompt,mountScratchQuestion,startJob,promptCompanion,needsReader,NEEDS_READER,mountPromptCards} from './controls/reader-controls.js';
import {promptPlugin,promptMounts} from './prompt-blocks.mjs';
import {installVersions,chipMarkup,historicalMarkup,splitRef,compareLabel} from './versions.mjs';
import {installSplit,installPane,cleanRoute} from './split.mjs';
import {installScratch} from './scratch.mjs';
import {installQuiz} from './quiz.mjs';
import {installWritingPrompts} from './writing-prompt.mjs';
import {createKeys,closest as keysClosest} from './keys.mjs';
import {createTutor} from './tutor.mjs';
import {installVisual} from './visual.mjs';
import {installPlace,shownTop} from './place.mjs';
import {installNamedBookmarks} from './named-bookmarks.mjs';
import {installLists} from './lists.mjs';
import {installStatusPriority} from './status-priority.mjs';
import {SETTINGS,adminHash,adminPath,adminPathFromHash,adminRoute,isAdminPath,libraryReturn} from './admin-routes.mjs';
import {installDock,pageWidth} from './dock.mjs';

const $ = selector => document.querySelector(selector);
// Split view: a pane is this app in an embedded same-origin iframe (/?pane=1#…); the top document is the shell.
const EMBEDDED=new URLSearchParams(location.search).has('pane')&&window.parent!==window;
if(EMBEDDED)document.documentElement.classList.add('embedded-pane');
let split=null,pane=null;
/** Toasts from a pane appear in the shell's toaster. */
function notify(message,type,options){if(pane){pane.post({type:'toast',message:String(message),kind:type,options:options&&{id:options.id,duration:options.duration}});return;}return shellNotify(message,type,options);}
const defaults = {theme:'ink', participant:null, recent:20, atlas:true, activity:true, smooth:true, layout:'scroll', pace:220, zen:false, pageTurn:'curl', nextReads:true, backlinks:true, outline:true, issueExclude:DEFAULT_EXCLUDED_TYPES.join(', '), proseColors:'clear', shapes:true, art:true, artHero:true, artBy:'', artAuto:'off', articleWidth:'standard'};
// Route sentinels for views that are not documents (document routes are always library/ paths). Reader Admin's are
// ':admin' and ':admin/<section>/…' (admin-routes.mjs); legacy #backstage opens its Overview.
const SEARCH=':search',SCRATCH=':scratch';  // A scratch buffer: ':scratch' (the latest draft) or ':scratch=<id>'.
// Past issues use ':issue=<ISO week>'; the bare homepage (null) is the current issue.
const ISSUE=':issue=',SECTION=':section=';
const isIssue=path=>!path||path.startsWith(ISSUE);
// A passage link carries its line, page and terms: #read=<path>&at=<json>; a heading link #read=<path>&h=<heading id>.
const routeHash=(path,at=null,heading='')=>isAdminPath(path)?adminHash(path):path?.startsWith(SCRATCH)?'#scratch'+path.slice(SCRATCH.length):path===SEARCH?search.hash():path?.startsWith(SECTION)?'#section='+param(path.slice(SECTION.length)):path?.startsWith(ISSUE)?'#issue='+param(path.slice(ISSUE.length)):path?'#read='+param(path)+(at?'&at='+param(JSON.stringify(at)):'')+(heading?'&h='+param(heading):''):location.pathname;
const routeFromHash=()=>adminPathFromHash(location.hash)??(/^#scratch(=[0-9a-f-]{36})?$/.test(location.hash)?SCRATCH+location.hash.slice(8):location.hash.startsWith('#search')?SEARCH:location.hash.startsWith('#section=')?SECTION+decode(location.hash.slice(9)):location.hash.startsWith('#issue=')?ISSUE+decodeURIComponent(location.hash.slice(7)):location.hash.startsWith('#read=')?readRoute().path:null);
/** Path and heading of a #read= route. Hand-made `#read=<path>#<heading>` (raw or %23) also works; a malformed escape never throws. */
const decode=text=>{try{return decodeURIComponent(text);}catch{return text;}};
function readRoute(){
  const [value,...params]=location.hash.slice(6).split('&');
  let path=decode(value.split('#')[0]),heading=value.includes('#')?decode(value.slice(value.indexOf('#')+1)):'';
  const tail=!heading&&path.match(/^(.*\.[A-Za-z0-9]{1,10})#([^/]*)$/);if(tail)[,path,heading]=tail;
  for(const item of params)if(item.startsWith('h='))heading=decode(item.slice(2));
  return {path,heading};
}
const routeHeading=()=>location.hash.startsWith('#read=')?readRoute().heading:'';
function passageFromHash(){
  const match=location.hash.match(/&at=([^&]*)/);if(!match)return null;
  try{const at=JSON.parse(decodeURIComponent(match[1]));if(!at||typeof at!=='object')return null;
    return {line:Number.isInteger(at.line)&&at.line>0?at.line:1,page:Number.isInteger(at.page)&&at.page>0?at.page:null,terms:Array.isArray(at.terms)?at.terms.filter(t=>typeof t==='string'&&t.length<=200).slice(0,32):[],query:typeof at.query==='string'?at.query.slice(0,1000):''};}
  catch{return null;}
}
let reading,controls,links,outline,speech,versions,search,prose,queue,scratch,quiz,writingPrompts,keys,visual,registers,quickfix,marks,jumps,panels;
// Choose the layout preference for this window when it opens. Resizing still reflows the current layout.
let mobileLayout = matchMedia('(max-width: 899px)').matches;
if(EMBEDDED){try{mobileLayout=window.parent.matchMedia('(max-width: 899px)').matches;}catch{}}
const layoutPreferences = prefs => ({...prefs,layout:(mobileLayout?prefs.mobileLayout:prefs.layout)||'scroll'});
let saved = {};
try { saved = JSON.parse(localStorage.getItem('reader.preferences.v1') || '{}'); } catch {}
const state = {prefs:{...defaults,...layoutPreferences(saved)}, data:null, doc:null, threads:[], attention:[], token:null, routeId:0, pdf:null, smoother:null, find:[], findIndex:-1, findQuery:'', findCount:'0 / 0', selected:null, activeThread:null, replyTo:null, visits:[null], cursor:0, ranges:[], leader:null,themeEditorOpen:false,view:null};
const fetchRequest=createTokenFetch({getToken:()=>state.token,setToken:token=>{state.token=token;}});
// Custom theme CSS is cached so a saved custom theme paints before /api/themes answers.
let themeCache={css:'',links:[],ids:[]};
try{const cached=JSON.parse(localStorage.getItem('reader.themes.v2')||'null');if(cached&&typeof cached.css==='string'&&Array.isArray(cached.ids)&&Array.isArray(cached.links))themeCache=cached;}catch{}
if(themeCache.css){const style=document.createElement('style');style.id='reader-user-themes';style.textContent=themeCache.css;document.head.append(style);for(const href of themeCache.links){if(!/^\/fonts\/[a-z0-9-]+\/font\.css$/.test(href))continue;const link=document.createElement('link');link.rel='stylesheet';link.href=href;link.dataset.themeFont='';document.head.append(link);}}
const knownTheme=theme=>THEMES.includes(theme)||themeCache.ids.includes(theme);
const previewTheme=new URLSearchParams(location.search).get('theme');
if(knownTheme(previewTheme))state.prefs.theme=previewTheme;
if(!knownTheme(state.prefs.theme))state.prefs.theme='ink';
document.documentElement.dataset.theme=state.prefs.theme;
/** Continuous reading's article width (style.css); two-page reading ignores it. */
const ARTICLE_WIDTHS={narrow:['640px'],wide:['960px','1070px'],wider:['1200px','1310px'],full:['none','none']};
function applyArticleWidth(){
  const value=String(state.prefs.articleWidth),root=document.documentElement,px=/^\d+$/.test(value)?Number(value):0;
  root.dataset.articleWidth=px?'custom':value;
  const preset=ARTICLE_WIDTHS[value],article=px?px+'px':preset?.[0],shell=px?Math.max(980,px+110)+'px':preset?.[1];
  for(const [name,size] of [['--article-width',article],['--article-shell',shell]]){if(size)root.style.setProperty(name,size);else root.style.removeProperty(name);}
}
applyArticleWidth();
// The browser chrome (and the installed app's status bar) follows the theme's page colour.
const syncThemeColor=()=>{const meta=document.querySelector('meta[name=theme-color]'),bg=getComputedStyle(document.documentElement).getPropertyValue('--background').trim();if(meta&&bg)meta.content=bg;};
new MutationObserver(syncThemeColor).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});addEventListener('load',syncThemeColor,{once:true});
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
// Callouts register before the source-map wrapper below, so their asides receive the blockquote's map.
// reader:prompt blocks (RW-44) are found from these tokens before sanitizing; see prompt-blocks.mjs.
const md = window.markdownit({html:true, linkify:true, breaks:false}).use(mathPlugin).use(calloutPlugin).use(embedPlugin).use(promptPlugin).use(portableLinkPlugin);
for (const type of ['paragraph_open','heading_open','blockquote_open','bullet_list_open','ordered_list_open','math_block','fence','table_open']) {
  const original = md.renderer.rules[type];
  md.renderer.rules[type] = (tokens, index, options, env, self) => {
    const token = tokens[index];
    if (token.map && env.raw) {
      // One scan per render; per-block Array.from(prefix) was quadratic in document size.
      if(!env.lineOffsets){env.lineOffsets=[0];let position=0;for(const line of env.raw.split('\n')){position+=line.length+1;env.lineOffsets.push(position);}env.codePoint=codePointIndex(env.full);}
      const offset = env.offset || 0;
      const begin = offset + env.lineOffsets[token.map[0]];
      const end = offset + env.lineOffsets[token.map[1]];
      // A table is a place to keep, not a passage to annotate, so it stays out of the source-range lookups.
      if(type==='table_open'){
        token.attrSet('data-place-start', env.codePoint(begin));
        token.attrSet('data-place-end', env.codePoint(Math.min(end, env.full.length)));
      }
      else{token.attrSet('data-source-start', env.codePoint(begin));token.attrSet('data-source-end', env.codePoint(Math.min(end, env.full.length)));}
    }
    return original ? original(tokens, index, options, env, self) : self.renderToken(tokens, index, options);
  };
}

// An unreachable server raises one toast, replaced in place, and a probe with backoff clears it.
const OFFLINE_TOAST = 'reader-unreachable';
const offline = {down:false, unsaved:false, delay:1000, timer:0};
function unreachable(write) {
  offline.unsaved ||= write;
  if (!offline.down) { offline.down = true; offline.delay = 1000; }
  notify(`Reader isn’t reachable — retrying…${offline.unsaved ? ' Your last change wasn’t saved.' : ''}`, 'error', {id:OFFLINE_TOAST, duration:Infinity});
  if (!offline.timer) offline.timer = setTimeout(probe, offline.delay);
}
async function probe() {
  offline.timer = 0;
  try { const response = await fetch('/', {cache:'no-store'}); if (!response.ok) throw new Error(String(response.status)); reachable(); }
  catch { offline.delay = Math.min(offline.delay * 2, 30000); offline.timer = setTimeout(probe, offline.delay); }
}
function reachable() {
  if (!offline.down) return;
  clearTimeout(offline.timer);
  const unsaved = offline.unsaved;
  Object.assign(offline, {down:false, unsaved:false, timer:0});
  notify(unsaved ? 'Reader is reachable again. Redo your last change if it’s missing.' : 'Reader is reachable again.', 'success', {id:OFFLINE_TOAST, duration:6000});
}
async function api(path, payload, extra={}) {
  const {contentType,...sent}=extra;
  const options = payload ? {method:'POST', headers:{'Content-Type':contentType||'application/json','X-Reader-Token':state.token}, body:contentType?null:JSON.stringify(payload)} : {};
  let response;
  try { response = await fetchRequest(path, {...options,...sent});
    // Several panes load at once; a busy server's 429 on a read is retried once.
    if (EMBEDDED && !payload && response.status === 429) { await new Promise(resolve => setTimeout(resolve, 400)); response = await fetchRequest(path, {...options,...sent}); } }
  catch (cause) {
    if (cause?.name === 'AbortError') throw cause;
    // A lost reply can follow a stored upload or a started filing run.
    const uncertain = path === 'api/inbox/deliveries' || (path === 'api/inbox' && payload?.action === 'start');
    unreachable(!!payload && !uncertain);
    const error = new Error('Reader isn’t reachable.'); error.offline = true; error.cause = cause;
    throw error;
  }
  reachable();
  let data;
  try { data = await response.json(); } catch { throw new Error('Reader returned an unreadable response.'); }
  if (!response.ok) throw Object.assign(new Error(data.error || 'Reader could not complete that request.'),{status:response.status,data});
  return data;
}
const param = value => encodeURIComponent(value);
const embeds=installEmbeds({api,param,render:renderMarkdown,wire:(root,path)=>wireArticleLinks(root,path),pdfPage,navigate,changed:embedsArrived});
/** Embeds that loaded after the document: lay out again, draw their figures, color them and show their margins. */
function embedsArrived(contents){
  if(!contents.length)return;
  refreshScroll();positionPins();prose?.rescan();
  for(const content of contents){drawDiagrams(content).catch(error=>console.warn('Embedded diagrams',error));}
  if(state.doc&&['.md','.markdown'].includes(state.doc.kind)&&!state.doc.historical)loadEmbedDiscussions().then(paintAnnotations).catch(error=>console.warn('Embedded margins',error));
}
function toast(message) { notify(message); }
function report(error) { if (error?.offline) return; console.error(error); notify(error.message || String(error),'error'); }
// A secondary request (margins, read marks, Read next, ...) must never take down a rendered document.
// It stays quiet when unreachable (one offline toast) or 404 (the document itself reports a missing path).
async function secondary(label, work) {
  try { return await work(); }
  catch (error) { console.warn(label, error); if (!error?.offline && error?.status !== 404) notify(`${label} could not load: ${error.message || error}`); return undefined; }
}
const shown = () => shownTop(state.smoother);
function motion() { return !reduced.matches && state.prefs.smooth; }
function refreshScroll() {
  if (state.smoother) window.ScrollTrigger?.refresh();
  reading?.reflow();
}
function resetScroll() {
  state.smoother?.kill(); state.smoother = null;
  window.scrollTo(0, 0);
  // Reader Admin scrolls natively: the reading smoother never runs against its forms and panels.
  if (motion() && !$('#main .debate') && window.ScrollSmoother && !document.body.classList.contains('two-page') && state.view !== 'admin') {
    gsap.registerPlugin(ScrollTrigger, ScrollSmoother);
    state.smoother = ScrollSmoother.create({wrapper:'#smooth-wrapper',content:'#smooth-content',smooth:.8,smoothTouch:0,normalizeScroll:false,effects:false,onUpdate:()=>reading?.update()});
  }
  requestAnimationFrame(refreshScroll);
}
/** Recover a renderer stranded after a layout refresh without interrupting GSAP's intentional lag.
 * Every scroll/refresh restarts a quiet period at least as long as the configured smoothing duration.
 * An active scrub tween owns its glide; only an idle, still-misaligned renderer may be snapped. */
let smootherCheck=0,lastSmootherSignal=0;
function resyncSmoother(){
  lastSmootherSignal=performance.now();
  if(smootherCheck||!window.gsap)return;
  const from=gsap.ticker.frame;
  const check=()=>{smootherCheck=0;const smoother=state.smoother;
    if(!smoother||smoother.paused()||Math.abs(smoother.scrollTop()-scrollY)<=1)return;
    const quietFor=performance.now()-lastSmootherSignal,grace=(smoother.smooth()+.1)*1000;
    if(gsap.ticker.frame-from<3||quietFor<grace||smoother.scrollTrigger.getTween()?.isActive()){
      smootherCheck=requestAnimationFrame(check);return;
    }
    smoother.scrollTop(scrollY);settleAfterResync(smoother);};
  smootherCheck=requestAnimationFrame(check);
}
/** After a resync the page glides to the scroll position without a scroll event; once it arrives, the section label,
 *  outline and pins measure again. */
function settleAfterResync(smoother,started=performance.now()){
  requestAnimationFrame(()=>{
    if(state.smoother!==smoother)return;
    const shown=-gsap.getProperty('#smooth-content','y');
    if(Math.abs(shown-scrollY)<1||performance.now()-started>4000)reading?.update();else settleAfterResync(smoother,started);
  });
}
addEventListener('scroll',resyncSmoother,{passive:true});
window.ScrollTrigger?.addEventListener('refresh',resyncSmoother);
/** ScrollSmoother maps the scroll position onto the page height it measured when it last refreshed, and refreshes
 *  only once the article has stopped changing height. Far blocks laid out taller than their estimates move a jump's
 *  target past that measure: the page would glide to the old end and, if the refresh came after the glide, stay there,
 *  short of the scroll position, until the next scroll (#156). So measure again before scrolling past it. */
function smoothTo(top, smooth) {
  const trigger = state.smoother.scrollTrigger;
  if (trigger && top > trigger.end - 1) trigger.refresh();
  state.smoother.scrollTo(top, smooth);
}
/** Scroll continuous reading to `top`. A `target` (the element or range the jump is for, or the point `fraction`
 *  of the way down it) stays where it lands while the blocks around it settle their heights. */
function scrollToPosition(top, smooth=true, target=null, fraction=0) {
  const bounded = Math.max(0, Math.min(top, document.documentElement.scrollHeight - innerHeight));
  if (state.smoother) smoothTo(bounded, smooth && motion());
  else window.scrollTo({top:bounded, behavior:smooth && motion() ? 'smooth' : 'instant'});
  if (target) placeKeeper.hold(target, bounded, smooth && motion(), fraction); else placeKeeper.release();
}
let placePips=0;
const placeKeeper = installPlace({content:()=>$('#smooth-content'), smoother:()=>state.smoother,
  scroll:(top,smooth)=>{const bounded=Math.max(0,Math.min(top,document.documentElement.scrollHeight-innerHeight));
    // A correction replaces the smoother's glide toward the old line rather than racing it.
    if(state.smoother){gsap.killTweensOf(state.smoother);smoothTo(bounded,smooth);}else window.scrollTo({top:bounded,behavior:smooth?'smooth':'instant'});},
  onChange:()=>{positionPins();clearTimeout(placePips);placePips=setTimeout(()=>reading?.pips(),250);}});
function moveToRange(range) {
  lateMoved?.(range);
  // A folded callout opens when find or a thread jumps into its body.
  for(let fold=range.startContainer.parentElement?.closest('details.callout-fold:not([open])');fold;fold=fold.parentElement?.closest('details.callout-fold:not([open])'))fold.open=true;
  if(reading?.reveal(range))return;
  const rect = range.getBoundingClientRect();
  scrollToPosition(shown() + rect.top - innerHeight * .36, true, range);
}
async function loadLibrary() {
  const profile = state.prefs.participant ? '?participant=' + param(state.prefs.participant) : '';
  const data = await api('api/library' + profile);
  state.data = localizeLibrary(data); state.token = data.token; state.prefs.participant = data.participant;
  if($('#picker'))updateExplorer();
  return data;
}
function savePrefs() {
  const url=new URL(location.href);if(url.searchParams.has('theme') && url.searchParams.get('theme')!==state.prefs.theme){url.searchParams.delete('theme');history.replaceState(history.state,'',url);}
  try {
    const stored=JSON.parse(localStorage.getItem('reader.preferences.v1')||'{}');
    localStorage.setItem('reader.preferences.v1',JSON.stringify({...state.prefs,
      layout:mobileLayout?(stored.layout||'scroll'):state.prefs.layout,
      mobileLayout:mobileLayout?state.prefs.layout:stored.mobileLayout}));
  } catch {}
  if(split?.active())split.broadcast({type:'prefs-changed'});
}
function issueOptions(){return {today:state.data.today,exclude:state.prefs.issueExclude};}
async function renderHome(path=null,id=state.routeId) {
  state.issuePath=path;
  const works=state.data.works,options=issueOptions(),week=path?.slice(ISSUE.length);
  let span;
  try{span=week?{...issueWindow(works,{week,exclude:options.exclude}),fallback:false}:currentIssue(works,options);}
  catch{span=currentIssue(works,options);notify('That issue does not exist; showing this week’s issue.');}
  let signals={newsletters:[],picks:[],near:[]};
  try{signals=await api('api/issue?start='+param(span.start)+'&end='+param(span.end));}catch{/* Selection works without newsletter picks or embeddings. */}
  if(id!==state.routeId)return;
  const issue=selectIssue(works,{window:span,today:state.data.today,exclude:options.exclude,picks:signals.picks,near:signals.near});
  state.issue=issue;
  const artwork=await issueArt(issue);if(id!==state.routeId)return;
  clearControlsWithin($('#main'));
  const model=issueModel({issue,weeks:issueWeeks(works,{exclude:options.exclude,through:isoWeek(state.data.today).end}),signals,prefs:state.prefs,art:artwork,artMake:state.prefs.art!==false&&!!artProducer(),sections:sectionsForIssue(issue,works)});
  state.magazine=mountMagazine($('#main'),model,{api,openIssue,wire:wireDocumentLinks,queue:path=>queue.add(path),makeArt:commissionArt,admin:()=>openAdmin('library'),writing:needsReader()?null:()=>api('api/writing?participant='+param(state.prefs.participant)).then(data=>(data.pieces||[]).slice(0,10).map(piece=>({path:piece.path,title:piece.title,date:formatDate(piece.date)})))});
  if(!reduced.matches)animateIssue($('#main'));
  prose?.attach($('#main'),{kind:'issue',issue:issue.id});  // Space c colors the issue's standfirsts and note.
  resetScroll();reading?.updateStatus();
  paintIssueArt(artwork,id).catch(error=>console.warn('Article art',error));
  autoCommission(issue,artwork);
}
// Bespoke article art (RW-43): fetched for the cover and features before the issue mounts, so their
// figures are part of the first layout (each request waits at most ART_WAIT ms); painted after mount.
const ART_WAIT=1500;
const art=artJobs({api,notify});
state.artCommissioned=new Set();
/** The producer Settings chose (Art made by), else the server's default: the first available voice. */
function artProducer(){const status=art.status();if(!status)return null;const rows=status.producers||[];return rows.find(r=>r.id===state.prefs.artBy&&r.available)||rows.find(r=>r.id===status.default)||null;}
async function issueArt(issue){
  if(state.prefs.art===false)return {};
  if(!art.status())await art.poll().catch(()=>{});
  const works=[issue.cover,...issue.features].filter(Boolean).map(entry=>entry.work).filter(work=>TEXTUAL.test(work.primary)),found={};
  await Promise.all(works.map(async work=>{try{const data=await Promise.race([fetchArt(api,work.primary),new Promise(resolve=>setTimeout(()=>resolve(null),ART_WAIT))]);if(hasArt(data))found[work.primary]=data;}catch{/* No art for this piece. */}}));
  return found;
}
const artActions={generate:path=>commissionArt(path),version:(path,v)=>showArtVersion(path,v),favorite:(path,a)=>favoriteArt(path,a),focus:(figure,data)=>openArtFocus(figure,data)};
/** The art focus view (#147): the figure's version full screen, with Regenerate this; closing repaints the figure (the focus view held the page's one live canvas). */
async function openArtFocus(figure,data){
  if(!data?.art)return;
  if(!art.status())await art.poll().catch(()=>{});
  const title=state.data?.works.find(w=>w.primary===data.path)?.title||(state.doc?.path===data.path?$('#article .document-title')?.textContent.trim():null)||data.path.split('/').pop();
  await focusArt(data,{api,motion:!reduced.matches,
    restore:()=>{if(!figure.isConnected)return;return figure.classList.contains('article-art')?paintArticleArt(figure,data):paintArt(figure,data,{live:true,motion:!reduced.matches,api,actions:artActions});},
    regenerate:{title,max:2000,mount:mountArtRegenerate,disabled:needsReader('art')?NEEDS_READER:null,
      producers:()=>(art.status()?.producers||[]).filter(p=>p.available&&!p.static_demo),producer:()=>artProducer()?.id||null,
      submit:async(direction,producer)=>{const job=await art.generate(data.path,producer,direction);forgetArt(data.path);notify('Making a new version of the art','info',{description:'With your direction. The version you were looking at is kept.'});return job;}}});
}
/** Space G and :art-focus: the open article's art, else the cover's. */
function focusShownArt(){
  if(focusOpen()){closeArtFocus();return;}
  const figure=$('#article .article-art[data-generation]')||$('#main .cover-art[data-generation]');
  if(!figure?.artData){toast(state.doc?'This article has no art on screen; Space g shows it or offers to make it.':'Open an article with art to focus on it.');return;}
  openArtFocus(figure,figure.artData).catch(report);
}
async function paintIssueArt(found,id){
  // Thumbnails first (still images from the shared renderer), then the cover's live canvas.
  for(const slot of $('#main').querySelectorAll('[data-art-thumb]')){if(id!==state.routeId)return;await paintArtThumb(slot,found[slot.dataset.artThumb],api);}
  const figure=$('#main .cover-art');if(!figure||id!==state.routeId)return;
  await paintArt(figure,found[figure.dataset.art],{live:true,motion:!reduced.matches,api,actions:artActions});
}
/** Make art automatically (Settings): the cover, or the cover and features, once per issue and session. */
function autoCommission(issue,found){
  const mode=state.prefs.artAuto;if(state.prefs.art===false||!['cover','issue'].includes(mode))return;
  const producer=artProducer();if(!producer)return;
  const works=(mode==='cover'?[issue.cover]:[issue.cover,...issue.features]).filter(Boolean).map(entry=>entry.work.primary).filter(path=>TEXTUAL.test(path)&&!found[path]&&!state.artCommissioned.has(path));
  if(!works.length)return;works.forEach(path=>state.artCommissioned.add(path));
  art.commission(works.slice(0,6),producer.id).catch(error=>console.warn('Article art',error));
}
/** No producer for art: Reader Admin's Voices page, which lists the agent command lines Reader found. */
async function openArtSetup(){await openAdmin('voices');}
/** The static web demo (#107): a control that needs a running Reader, disabled with the reason as its tooltip. */
async function commissionArt(path){
  const producer=artProducer();
  if(needsReader('art')){notify('Making art needs Reader on your computer.','info',{description:'This web demo has no server. Run Reader locally: reader demo has a scripted voice that answers art commissions.'});return false;}
  if(!producer){notify('No voice or local model can make art yet.','info',{description:'Add a voice to voices.json or set up a local model. Open Reader Admin › Voices to see which agent command lines Reader found.'});return false;}
  try{const job=await art.generate(path,producer.id);forgetArt(path);showArtJob(path,job);return true;}catch(error){report(error);return false;}
}
function showArtJob(path,job){
  const figure=$('#article .article-art');
  if(figure&&state.doc?.path===path&&(job&&['queued','waiting','running'].includes(job.state)))paintPlaceholder(figure,{path,job,producer:artProducer(),local:needsReader('art')&&NEEDS_READER,generate:commissionArt,cancel:id=>art.cancel(id).catch(report),setup:openArtSetup});
}
async function showArtVersion(path,version){
  try{const data=await fetchArt(api,path,{edition:version.edition,generation:version.generation});const figure=[...document.querySelectorAll('.cover-art,.article-art')].find(f=>f.dataset.art===path);
    if(figure&&hasArt(data))await(figure.classList.contains('article-art')?paintArticleArt(figure,data):paintArt(figure,data,{live:true,motion:!reduced.matches,api,actions:artActions}));}
  catch(error){report(error);}
}
async function favoriteArt(path,chosen){
  try{await api('api/art',{action:'favorite',path,edition:chosen.edition,generation:chosen.generation});forgetArt(path);notify('This version is the one shown from now on.','success');repaintArt();}catch(error){report(error);}
}
/** Show art (Space g): the open article's art above its kicker (or a calm placeholder offering to make it), for this session's articles until toggled off. */
async function toggleArt(){
  if(state.prefs.art===false){toast('Article art is off. Turn it on in Settings (Space p).');return;}
  const doc=state.doc;
  if(!doc||doc.preview||doc.historical||!TEXTUAL.test(doc.path)){toast('Open a Markdown or text article to see its art.');return;}
  const shown=$('#article .article-art');
  if(shown){state.showArt=false;keepPlace(()=>removeArticleArt(shown));return;}
  state.showArt=true;
  const data=await articleArt(doc,state.routeId,true);if(!data)return;
  const hero=heroWanted()&&hasArt(data);let figure;
  keepPlace(()=>{figure=placeArticleArt(doc.path,hero);});
  if(hero&&reading?.hasBook())reading.seekSpread(0,false);else figure.scrollIntoView({block:'nearest'});
  await paintArticleArt(figure,data);
}
/** Change the article above the reader's place, keeping the first visible block in view in two-page reading. */
function keepPlace(change){
  const mark=reading?.hasBook()?reading.capture():null;change();refreshScroll();positionPins();
  const block=mark?.source_offset!=null&&$(`#article [data-source-start="${mark.source_offset}"],#article [data-place-start="${mark.source_offset}"]`);
  if(block){const range=document.createRange();range.selectNode(block);reading.reveal(range,false);}
}
function removeArticleArt(figure){
  figure.artView?.destroy();figure.remove();$('#article').querySelectorAll('.art-hero-spacer').forEach(el=>el.remove());$('#main .document-shell')?.classList.remove('has-hero');
}
/** Open articles with their art (Settings, on by default; #145). */
function heroWanted(){return state.prefs.art!==false&&state.prefs.artHero!==false;}
/** The open article's art for its hero: only /api/art (already asked for with the document), waiting at most ART_WAIT ms. */
async function heroArt(doc,id){
  let data;
  try{data=await Promise.race([fetchArt(api,doc.path),new Promise(resolve=>setTimeout(()=>resolve(null),ART_WAIT))]);}catch{return null;}
  return id===state.routeId&&state.doc===doc?data:null;
}
async function articleArt(doc,id,explicit){
  let data;
  if(!art.status())await art.poll().catch(()=>{});
  try{data=await Promise.race([fetchArt(api,doc.path),new Promise(resolve=>setTimeout(()=>resolve(undefined),ART_WAIT))]);}catch(error){if(explicit)report(error);return null;}
  if(id!==state.routeId||state.doc!==doc)return null;
  if(data===undefined){if(explicit)toast('The art is taking a while to load; try again in a moment.');return null;}
  return data;
}
function placeArticleArt(path,hero=false){
  const figure=document.createElement('figure');figure.className='article-art'+(hero?' art-hero':'');figure.dataset.readerDecoration='';figure.dataset.art=path;
  // In two-page reading the hero covers the first spread; one empty page per column keeps the text off it (CSS shows
  // them only there), so spread math, bookmarks and the page turn see an ordinary first spread.
  if(hero){const spacers=[0,1].map(()=>{const el=document.createElement('div');el.className='art-hero-spacer';el.dataset.readerDecoration='';el.setAttribute('aria-hidden','true');return el;});$('#article').prepend(...spacers);$('#main .document-shell')?.classList.add('has-hero');}
  $('#article').prepend(figure);return figure;
}
/** The hero's opener: the title, kicker and byline over the first spread (two-page reading), and the way into the text. */
function heroOptions(figure){
  const book=!!reading?.hasBook(),text=selector=>$('#article '+selector)?.textContent.trim()||'';
  return {book,kicker:text('.document-kicker'),title:text('.document-title'),byline:text('.document-meta .by'),
    standfirst:book?api('api/standfirst?path='+param(figure.dataset.art)).then(d=>['frontmatter','local-model'].includes(d.source)?d.standfirst:null).catch(()=>null):null,
    go(){if(book){reading.seekSpread(1);$('#main').focus({preventScroll:true});return;}const kicker=$('#article .document-kicker')||$('#article .document-title');if(kicker)scrollToPosition(shown()+kicker.getBoundingClientRect().top-32);}};
}
function paintArticleArt(figure,data){
  figure.classList.add('article-art');
  const hero=figure.classList.contains('art-hero');
  if(hasArt(data))return paintArt(figure,data,{live:hero||!reading?.hasBook(),motion:!reduced.matches,api,actions:artActions,hero:hero?heroOptions(figure):null}).then(f=>{f.classList.add('article-art');return f;});
  paintPlaceholder(figure,{path:data.path,job:data.job,producer:artProducer(),local:needsReader('art')&&NEEDS_READER,generate:commissionArt,cancel:id=>art.cancel(id).catch(report),setup:openArtSetup});figure.classList.add('article-art');return Promise.resolve(figure);
}
document.addEventListener('reader:art-ready',event=>{const job=event.detail;forgetArt(job.path);repaintArt(job.path);});
document.addEventListener('reader:art-jobs',event=>{
  const figure=$('#article .article-art[data-state=working],#article .article-art[data-state=placeholder]');if(!figure||!state.doc)return;
  const job=event.detail.jobs.find(j=>j.path===figure.dataset.art&&['queued','waiting','running'].includes(j.state));if(job)showArtJob(figure.dataset.art,job);
});
/** Draw art again after a theme change, a new version or a favorite: the issue's art, and the open article's. */
function repaintArt(path=null){
  if(state.view==='issue'&&!state.doc&&state.issue&&(!path||$('#main [data-art="'+CSS.escape(path)+'"],#main [data-art-thumb="'+CSS.escape(path)+'"]')||[state.issue.cover,...state.issue.features].some(e=>e?.work.primary===path)))
    issueArt(state.issue).then(found=>{if(path&&found[path]&&!$('#main .cover-art,#main [data-art-thumb]'))renderHome(state.issuePath,state.routeId);else paintIssueArt(found,state.routeId);}).catch(()=>{});
  const figure=$('#article .article-art');
  if(figure&&state.doc&&(!path||state.doc.path===path))fetchArt(api,state.doc.path,{fresh:true}).then(data=>{if(figure.isConnected)paintArticleArt(figure,data);}).catch(()=>{});
}
// The RW-20 data view waits at most SHAPE_WAIT ms for /api/shape.
const SHAPE_WAIT=1500;
const shapeTitle=path=>state.data?.works.find(w=>w.primary===path)?.title||path.split('/').pop();
/** The data view (RW-20, `:shape`): the article's passages projected through meaning-space, above its kicker,
    for this session's articles until toggled off. It is a view of the text, not the article's art. */
async function toggleShape(){
  const doc=state.doc;
  if(!doc||doc.preview||doc.historical||!TEXTUAL.test(doc.path)){toast('Open a Markdown or text article to see its shape.');return;}
  const shown=$('#article .article-shape');
  if(shown){state.showShape=false;shown.remove();refreshScroll();positionPins();return;}
  state.showShape=true;
  const shape=await articleShape(doc,state.routeId,true);if(!shape)return;
  const figure=placeArticleShape(shape);refreshScroll();positionPins();
  figure.scrollIntoView({block:'nearest'});await paintArticleShape(figure,shape);
}
async function articleShape(doc,id,explicit){
  let shape;
  try{shape=await Promise.race([fetchShape(api,doc.path),new Promise(resolve=>setTimeout(()=>resolve(undefined),SHAPE_WAIT))]);}catch(error){if(explicit)report(error);return null;}
  if(id!==state.routeId||state.doc!==doc)return null;
  if(shape===undefined){if(explicit)toast('The shape is taking a while; try again in a moment.');return null;}
  if(!drawable(shape)){if(explicit)toast('This piece is too short to have a shape.');return null;}
  return shape;
}
function placeArticleShape(shape){
  const figure=document.createElement('figure');figure.className='article-shape';figure.dataset.readerDecoration='';figure.dataset.shape=shape.path;
  $('#article').prepend(figure);return figure;
}
function paintArticleShape(figure,shape){
  const path=shape.path;
  return paintShape(figure,shape,{title:shapeTitle(path),live:!reading?.hasBook(),motion:!reduced.matches,
    onPassage:i=>{if(state.doc?.path===path)revealPassage({line:shape.lines[i],page:null,terms:[],query:''});},onNeighbour:target=>navigate(target)});
}
// A theme change repaints the art in the new tokens.
new MutationObserver(()=>{clearTimeout(repaintShapes.timer);repaintShapes.timer=setTimeout(()=>{repaintShapes();repaintArt();},60);}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
function repaintShapes(){
  const figure=$('#article .article-shape');
  if(figure&&state.doc)fetchShape(api,state.doc.path).then(shape=>{if(figure.isConnected)paintArticleShape(figure,shape);}).catch(()=>{});
}
function openIssue(week){
  const current=currentIssue(state.data.works,issueOptions()).week;
  navigate(week===current?null:ISSUE+week);
}
function stepIssue(delta){
  if(!state.issue)return;
  const button=$(`.issue-nav [aria-label="${delta<0?'Previous':'Next'} issue"]`);
  if(button?.dataset.issue)openIssue(button.dataset.issue);else toast(delta<0?'This is the earliest issue.':'This is the latest issue.');
}
function movePiece(delta){
  const pieces=state.magazine?.pieces()||[];if(!pieces.length)return;
  const index=pieces.indexOf(document.activeElement),next=pieces[index<0?(delta>0?0:pieces.length-1):Math.max(0,Math.min(pieces.length-1,index+delta))];
  next.focus({preventScroll:true});const rect=next.getBoundingClientRect();
  if(rect.top<70||rect.bottom>innerHeight-70)scrollToPosition(shown()+rect.top-innerHeight*.3);
}
/** Admin › Library's data and the app actions it needs; the React page renders it (web/src/admin/pages/library.tsx). */
// The model is cached per data and preferences object: Admin re-renders on every status poll, and a new model would redraw the charts.
let libraryCache={data:null,prefs:null,model:null};
const library={
  // Opening a document marks its work read in place, so the read count is part of the key.
  model:()=>{if(!state.data)return null;const read=state.data.works.reduce((n,work)=>n+(work.read?1:0),0);
    if(libraryCache.data!==state.data||libraryCache.prefs!==state.prefs||libraryCache.read!==read)libraryCache={data:state.data,prefs:state.prefs,read,model:libraryModel({data:state.data,prefs:state.prefs})};return libraryCache.model;},
  open:(path,{thread=null,split=false}={})=>{if(split&&path?.startsWith('library/')){openInSplit('#read='+param(path));return;}navigate(path,{thread});},
  picker:()=>openPicker('all'),settings:()=>openSettings(),
  tooltip:(event,title,detail)=>showChartTooltip(event,title,detail),hideTooltip:()=>hideChartTooltip(),
};
function showChartTooltip(event,title,detail='') {
  const tip=floatingTip('chart-tooltip'); tip.replaceChildren();
  const strong=document.createElement('strong');strong.textContent=title;tip.append(strong,document.createTextNode(detail));
  const rect=event.currentTarget.getBoundingClientRect();
  tip.style.left=Math.min(innerWidth-310,Math.max(12,event.clientX || rect.x+rect.width/2))+12+'px';
  tip.style.top=Math.min(innerHeight-100,(event.clientY || rect.y)+15)+'px';tip.classList.add('visible');
}
/** Hover tips exist from their first use. */
function floatingTip(id){let tip=document.getElementById(id);if(!tip){tip=document.createElement('div');tip.id=id;tip.className=id;if(id==='chart-tooltip')tip.setAttribute('role','status');document.body.append(tip);}return tip;}
function hideChartTooltip(){ floatingTip('chart-tooltip').classList.remove('visible'); }
function wireDocumentLinks(root) {
  root.querySelectorAll('[data-path]').forEach(el=>{
    const open=()=>navigate(el.dataset.path,{thread:el.dataset.threadLink});
    el.addEventListener('click',event=>{event.preventDefault();if(event.shiftKey&&el.dataset.path?.startsWith('library/')){openInSplit('#read='+param(el.dataset.path));return;}open();});
    if(el.tagName!=='BUTTON')el.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();open();}});
  });
  root.querySelectorAll('[data-home]').forEach(el=>el.addEventListener('click',e=>{e.preventDefault();navigate(null);}));
}

function closeContext() {
  quiz?.close();writingPrompts?.close();tutor?.close();
  if(visual?.active())visual.exit();panels?.close(false);keys?.closeLine(false);
  closeChat();links?.hide();hideChartTooltip();floatingTip('passage-tooltip').classList.remove('visible');hidePanel('selection-tools');closeThreadPanel();hidePanel('find-bar');versions?.close();
  closeAppDialogs();
  queue?.close(false);state.smoother?.paused(false);
}
function renderSectionPage(){
  mountSectionPage($('#main'),{label:state.sectionLabel,articles:sectionArticles(state.data.works,state.sectionLabel),onOpen:path=>navigate(path),onHome:()=>navigate(null)});
}
const revealedEditions=new Set();
// Mask the displayed text, but anchor annotations against exact source text.
// The mask preserves UTF-16 length, so a DOM range indexes both strings.
const maskedNodes=new WeakMap();
function originalText(node){
  const saved=maskedNodes.get(node);
  return saved?.visible===node.data?saved.original:node.data;
}
function originalSelection(range,quote){
  if(!quote.includes('•'))return quote;
  const root=range.commonAncestorContainer;
  if(root.nodeType===Node.TEXT_NODE)return originalText(root).slice(range.startOffset,range.endOffset);
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  const replacements=[];
  let node;
  while((node=walker.nextNode())){
    if(!range.intersectsNode(node))continue;
    const original=originalText(node);
    const end=node===range.endContainer?range.endOffset:node.length;
    for(let i=node===range.startContainer?range.startOffset:0;i<end;i++){
      if(node.data[i]==='•')replacements.push(original[i]);
    }
  }
  // Preserve the browser's paragraph separators and literal bullets.
  let index=0;
  const result=quote.replace(/•/g,()=>replacements[index++]??'•');
  return index===replacements.length?result:quote;
}
function restoreEdition(doc,article){
  const offset=doc.bookmark?.source_offset;
  if(Number.isSafeInteger(offset)&&article.querySelector('[data-source-start="'+offset+'"],[data-place-start="'+offset+'"]'))return doc;
  return {...doc,bookmark:null};
}
async function debateFor(doc){
  const route=editionRoute(location.hash,doc.path);
  if(!route||doc.historical||doc.preview)return null;
  const file=await api('api/document?path='+param('library/debates/'+route.slug+'.json'));
  const model=parseEdition(file.text,route,doc);
  if(model.range){
    doc.debateRange=model.range;
    doc.debateOffsets=model.range.map(codePointIndex(doc.text));
  }
  return {...model,...route};
}
function maskEditionText(root,mask){
  // Match across inline markup while keeping independent blocks separate.
  // KaTeX can decompose a name into separate glyphs. Keep the masked
  // source visible in that case and preserve data-tex for source copying.
  for(const formula of [root,...root.querySelectorAll('.reader-math[data-tex]')]){
    if(!formula.matches('.reader-math[data-tex]'))continue;
    const tex=formula.dataset.tex,visible=mask(tex);
    if(visible!==tex&&formula.textContent!==visible)formula.textContent=visible;
  }
  for(const el of [root,...root.querySelectorAll('[aria-label],[title],[alt]')]){
    for(const key of ['aria-label','title','alt']){
      const value=el.getAttribute(key);
      if(value&&mask(value)!==value)el.setAttribute(key,mask(value));
    }
  }
  const blocks=new Map(),walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  while(walker.nextNode()){
    const node=walker.currentNode,parent=node.parentElement;
    if(parent.closest('button,script,style'))continue;
    const block=parent.closest('p,h1,h2,h3,h4,h5,h6,li,pre,td,th,div,header,blockquote,figcaption,dt,dd,text,foreignObject,title,desc')||root;
    if(!blocks.has(block))blocks.set(block,[]);
    blocks.get(block).push(node);
  }
  for(const nodes of blocks.values()){
    const masked=mask(nodes.map(originalText).join(''));
    let offset=0;
    for(const node of nodes){
      const visible=masked.slice(offset,offset+node.length);
      offset+=node.length;
      if(visible===node.data)continue;
      maskedNodes.set(node,{visible,original:originalText(node)});
      node.data=visible;
    }
  }
}
function drawDebate(model,article){
  const {edition,item,slug}=model;
  const hidden=!revealedEditions.has(slug);
  const mask=hidden?nameMask(edition.identities):text=>text;
  const host=document.createElement('div');
  $('#main').classList.add('[.two-page_&]:has-[.debate]:flex','[.two-page_&]:has-[.debate]:flex-col','[.two-page_&]:has-[.debate]:h-full','[.two-page_&]:has-[.debate]:[&_.document-shell]:min-h-0','[.two-page_&]:has-[.debate]:[&_.document-shell]:flex-1');
  if(article)host.className='[.two-page_&]:max-h-[30vh] [.two-page_&]:overflow-auto [.two-page_&]:shrink-0';
  $('#main').prepend(host);
  function go(next,full){
    const hash='#read='+param(next.path)+'&debate='+slug+'&item='+edition.items.indexOf(next)+(full?'&full='+full:'');
    if(location.hash===hash)resetScroll();else location.hash=hash;
  }
  function toggle(){
    if(hidden)revealedEditions.add(slug);else revealedEditions.delete(slug);
    navigate(item.path,{record:false});
  }
  function chat(){
    const source=editionChatSource(edition.items,item);
    closeContext();openChat(source.path,edition.title+' · '+mask(source.label),state.prefs.participant);
  }
  mountDebate(host,{edition,slug,item,go,toggle,hidden,mask,chat,full:model.full});
  if(!article)return;
  article.classList.add('[&_.document-title]:text-[clamp(28px,3vw,40px)]!','[&_.document-title]:max-w-full!','[&_.document-title]:text-balance');
  article.closest('.document-shell')?.classList.add('pt-10!');
  const dates=[];
  for(const [label,value] of [['Published',item.written],['Added',item.added]]){
    if(typeof value==='string'&&Number.isFinite(Date.parse(value)))dates.push(label+' '+(value.length===10?value:new Date(value).toLocaleString()));
  }
  if(dates.length)article.querySelector('.document-kicker').textContent=dates.join(' · ');
  if(item.note){
    const target=[...article.querySelectorAll('p,h1,h2,h3,li')].find(el=>el.textContent.includes(item.note[2]));
    if(target){
      const slot=document.createElement('aside');slot.dataset.readerDecoration='';
      target.before(slot);mountDebateNote(slot,item.note.map(mask));
    }
  }
  if(hidden){
    maskEditionText(article,mask);
    // Apply the same spoiler policy to late article content before paint.
    const observer=new MutationObserver(records=>{
      const changed=new Set();
      for(const record of records){
        const target=record.target.nodeType===Node.TEXT_NODE?record.target.parentElement:record.target;
        if(!target||!article.contains(target))continue;
        if(target===article){
          for(const child of record.addedNodes)if(child.nodeType===Node.ELEMENT_NODE)changed.add(child);
        }else changed.add(target.closest('.reader-math,.reader-diagram,.document-embed,p,li,pre')||target);
      }
      for(const root of changed)if(article.contains(root))maskEditionText(root,mask);
    });
    observer.observe(article,{subtree:true,childList:true,characterData:true,attributeFilter:['aria-label','title','alt']});
    for(const el of article.querySelectorAll('.by'))el.textContent=mask(el.textContent);
  }
}

async function navigate(path,{thread=null,fragment='',record=true,commit=null,at=null,jump=true}={}) {
  if(commit&&path)path=path+'@'+commit;
  if(isAdminPath(path)){
    // Administration is the window's layout, never a pane's: a pane asks the shell to open it.
    if(pane){pane.post({type:'open-admin',route:adminHash(path)});if(adminPathFromHash(location.hash))history.replaceState(history.state,'',location.pathname+location.search+(state.doc?'#read='+param(state.doc.path):''));return;}
    // Entering Admin remembers the library view it left (a document, or the whole split layout) for Back to Library.
    if(state.view!=='admin')rememberLibrary(location.hash);
    // From a split layout: every pane saves its place and the panes close; Back (or Back to Library) restores them.
    if(split?.active())await split.detach();
  }
  // While the window is split, the shell's panels (queue, picker, chat links) open documents in the focused pane.
  if(split?.active()){split.openInFocused(path===SEARCH?'#search':cleanRoute(routeHash(path,null,fragment))||'#home');return;}
  // Leaving a document by a link, the picker or the queue is a jump: Ctrl-o comes back to this place.
  if(record&&jump&&state.doc)jumps?.record();
  const id=++state.routeId;await reading?.leave();if(state.view==='scratch'&&!path?.startsWith(SCRATCH))await scratch.leave();if(id!==state.routeId)return;closeContext();
  // The scratch pad's "responds to" defaults to the current document you came from.
  if(state.doc&&!state.doc.preview&&!state.doc.historical)state.lastDocPath=state.doc.path;
  if(state.view==='search'&&path!==SEARCH)search.leave();
  if(record){state.visits=state.visits.slice(0,state.cursor+1);state.visits.push(path);state.cursor++;
    // A pane's pushed entry would join the window's session history, so browser Back would step a background pane.
    if(EMBEDDED)history.replaceState({reader:true,path},'',routeHash(path,at,fragment));else history.pushState({reader:true,path},'',routeHash(path,at,fragment));}
  clearFind();prose?.detach();await state.pdf?.destroy();state.pdf=null;state.ranges=[];state.writingRecords=[];placeKeeper.watch(null);CSS.highlights?.delete('reader-own');CSS.highlights?.delete('reader-other');CSS.highlights?.delete('reader-warning');CSS.highlights?.delete('reader-quiz');
  const quick=isIssue(path)&&state.view==='issue'&&!!state.data,inAdmin=state.view==='admin';
  state.view=isAdminPath(path)?'admin':path===SEARCH?'search':path?.startsWith(SECTION)?'section':path?.startsWith(SCRATCH)?'scratch':isIssue(path)?'issue':null;
  state.editions=null;state.versions=null;state.changes=null;versions?.reset();versions?.update();
  if(path===SEARCH){state.doc=null;reading?.prepare();clearControlsWithin($('#main'));search.render($('#main'),record?null:location.hash);resetScroll();reading?.updateStatus();return;}
  if(path?.startsWith(SECTION)){
    state.doc=null;state.sectionLabel=path.slice(SECTION.length);reading?.prepare();clearControlsWithin($('#main'));
    if(!state.data)await loadLibrary();if(id!==state.routeId)return;
    renderSectionPage();
    resetScroll();$('#section-title')?.focus({preventScroll:true});reading?.updateStatus();return;
  }
  if(path?.startsWith(SCRATCH)){state.doc=null;reading?.prepare();clearControlsWithin($('#main'));resetScroll();await scratch.open($('#main'),path.slice(SCRATCH.length+1)||null);reading?.updateStatus();return;}
  if(state.view==='admin'){state.doc=null;reading?.prepare();renderAdmin(path,inAdmin);return;}
  if(isIssue(path)){state.doc=null;reading?.prepare();if(!quick){mountSkeleton($('#main'),'library');await loadLibrary();}if(id===state.routeId)await renderHome(path,id);return;}
  state.doc=null;reading?.prepare();mountSkeleton($('#main'),'document');
  let rendered=false;
  try {
    // What changed since your receipt arrives with the document, so its banner is part of the first layout.
    // `path@commit` opens a historical version read-only: no receipt, bookmark, annotations or Read next.
    const ref=path;const {path:file,commit:atCommit}=splitRef(ref);path=file;
    // Versions (family, history, read markers) never hold back the text: a cold git history lookup can
    // take longer than rendering the whole document. A timeline that is already here joins the first
    // layout; otherwise the chip and status twin fill in after the reading position is restored (placeLateChip).
    // Inbox arrivals are unfiled previews: they have no versions or read receipt to compare.
    const guide=guideDocument(path);
    const preview=!!guide||path.startsWith('inbox/')||path.startsWith('private/');
    // An article with art opens on it (#145): its art is asked for alongside the document, so the hero costs no extra wait.
    if(heroWanted()&&!atCommit&&!preview&&TEXTUAL.test(path))fetchArt(api,path).catch(()=>{});
    let editions=LATE;
    const pending=preview?Promise.resolve(null):secondary('Versions',()=>api('api/versions?path='+param(path)+'&participant='+param(state.prefs.participant))).then(found=>editions=found??null);
    // Space v pressed before a late timeline arrives waits for it (versions.mjs) instead of reporting a single version.
    state.versionsPending={path,timeline:pending.catch(()=>null)};
    const [doc,changes]=await Promise.all([guide??(atCommit?api('api/version?path='+param(path)+'&commit='+param(atCommit)):api('api/document?path='+param(path)+'&participant='+param(state.prefs.participant))),
      !atCommit&&!preview&&TEXTUAL.test(path)?api('api/changes?path='+param(path)+'&participant='+param(state.prefs.participant)).catch(()=>null):null]); if(id!==state.routeId)return;
    const debate=editionRoute(location.hash,doc.path)?await secondary('Debate',()=>debateFor(doc)):null;
    if(id!==state.routeId)return;
    // Browsing a comparison or ruling is not a visit to its first source.
    if(debate&&!debate.full&&['compare','ruling'].includes(debate.item.view)){
      state.versionsPending=null;
      clearControlsWithin($('#main'));$('#main').replaceChildren();
      state.view='debate';
      drawDebate(debate,null);resetScroll();reading?.updateStatus();
      return;
    }
    const inLayout=editions!==LATE;state.editions=state.versions=inLayout?editions:null;state.changes=changes;const historical=!!doc.historical;
    for(const key of ['file_url','preview_url'])if(/^\/(?!\/)/.test(doc[key]||''))doc[key]=doc[key].slice(1); // The server's URLs are root-absolute; resolve them against the page (#106).
    state.doc=doc;state.threads=[];state.attention=[];state.hostAttention=[];state.embedThreads=new Map();
    const author=Array.isArray(doc.metadata.author)?doc.metadata.author.join(' · '):doc.metadata.author;
    const known=doc.preview?null:state.data.works.find(w=>w.primary===path);
    const title=doc.metadata.title || known?.title || doc.title;
    clearControlsWithin($('#main'));
    const chip=doc.preview?'':chipMarkup(state.versions,doc,param);
    $('#main').innerHTML=`<div class="document-shell resume-pending${historical?' historical':''}"><div class="eyebrow document-kicker">${guide?'Reader Guide':esc(doc.private?'Encrypted · this machine only':doc.preview?'Inbox preview · not yet filed':known?.projects?.[0] || 'From the library')}</div><h1 class="document-title">${esc(title)}</h1><div class="document-meta">${author?`<span class="by">${esc(author)}</span>`:''}${doc.metadata.created||doc.metadata.added?`<span>${formatDate(doc.metadata.created||doc.metadata.added)}</span>`:''}${doc.metadata.document_revision&&!chip?`<span class="document-edition">Edition ${esc(doc.metadata.document_revision)}</span>`:''}<div id="article-speech" class="article-speech" data-reader-decoration></div>${historical||guide?'':`<a class="document-source" data-button="outline sm" href="${esc(doc.file_url)}" target="_blank" rel="noopener noreferrer" title="Open the raw source file · Space u">Source</a>${doc.text!==null?'<button type="button" class="document-copy" data-button="outline sm" aria-label="Copy raw source" title="Copy the raw source to the clipboard"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="14" height="14" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg></button>':''}`}${historical?'':chip}</div><div class="reading-log" data-reader-decoration aria-live="polite"></div>${historical?historicalMarkup(doc,param):''}${changeMarkup(changes)}<article id="article" class="article"></article>${guide?'':`<footer class="document-footer">${esc(path)}${historical?` @ ${esc(doc.short)}\nHistorical text from the vault’s git history · <a href="${esc('#read='+param(path))}" data-path="${esc(path)}">Open the current file</a>`:`\nOriginal source preserved · <a href="${esc(doc.file_url)}" target="_blank" rel="noopener noreferrer">Open original</a>${/^library\/notebook\/[^/]+\.md$/.test(path)&&doc.text!==null?' <button type="button" id="edit-scratch" data-button="outline sm" title="Open this piece in the scratch pad; saving writes a new version">Edit in scratch</button>':''}`}</footer>`}</div>`;
    // A historical view keeps the reading log of the current file (it never adds you: nothing is marked read).
    if(doc.private_files?.length>1)$('.document-meta').insertAdjacentHTML('afterend',`<nav class="document-meta" data-private-files aria-label="Files in this document">${doc.private_files.map(file=>`<a href="#read=${esc(file.path)}"${file.current?' aria-current="page"':''}>${esc(file.name)}</a>`).join('')}</nav>`);
    const article=$('#article');$('.document-copy')?.addEventListener('click',()=>copySource(doc));$('#edit-scratch')?.addEventListener('click',()=>scratch.editSaved(doc,bodyOf(doc.text).text.replace(/^\r?\n/,'')));if(doc.preview){$('.reading-log')?.remove();$('#speak-article')?.remove();}else loadReadingLog(doc,id);
    if(doc.kind==='.md' || doc.kind==='.markdown'){
      await renderMarkdown(article,doc.text,path,0,{defer:true,range:debate?.range,prompts:promptContext(doc)});
    } else if(doc.kind==='.pdf') {
      const controller=await openPDF(article,doc.file_url);if(id!==state.routeId){await controller.destroy();return;}state.pdf=controller;
    } else if(doc.preview_url){
      const frame=document.createElement('iframe');frame.className='document-attachment';frame.title=title;
      frame.setAttribute('sandbox','allow-scripts');frame.referrerPolicy='no-referrer';frame.src=doc.preview_url+(fragment?'#'+param(fragment):'');
      const download=document.createElement('a');download.href=doc.file_url+'&download=1';download.textContent='Download original HTML';download.download='';download.dataset.readerDownload='';
      const note=document.createElement('p');note.textContent='Interactive preview · network features and browser storage are unavailable. ';note.append(download);
      article.append(note,frame);
    } else if(doc.text===null){
      if(/\.(png|jpe?g|gif|webp|svg|avif|bmp|ico)$/i.test(doc.kind))article.innerHTML=`<img class="document-image" src="${esc(doc.file_url)}" alt="${esc(title)}">`;
      else{const fmt=((doc.kind||'').replace(/^\./,'').toUpperCase()||'file');const msg=doc.readable_text===false?`Reader cannot show or search the text of this format yet.`:`The text of this ${esc(fmt)} file could not be displayed as UTF-8.`;article.innerHTML=`<div class="document-unsupported" role="note"><p><strong>${esc(fmt)} file</strong> — ${msg}</p><p><a href="${esc(doc.file_url)}&amp;download=1" download data-reader-download>Download original ${esc(fmt)} file</a></p></div>`;}
    }
    else {const pre=document.createElement('pre');pre.textContent=doc.text;article.append(pre);}
    const speechSlot=$('#article-speech');if(!historical&&!doc.preview&&(doc.text!==null||doc.kind==='.pdf'))mountArticleSpeech(speechSlot,{path:doc.path,sourceSha:doc.sha256,onRead:()=>speech.send('article')});else speechSlot?.remove();
    if(doc.text!==null){
      const placeholder=$('.document-title'),first=article.firstElementChild;
      // Keep the source heading and its coordinates; generate a title only if absent.
      const heading=['.md','.markdown'].includes(doc.kind)&&first?.tagName==='H1'?first:placeholder;
      heading.classList.add('document-title');
      if(heading!==placeholder)placeholder.remove();else heading.dataset.readerDecoration='';
      const kicker=$('.document-kicker'),meta=$('.document-meta');
      kicker.dataset.readerDecoration='';meta.dataset.readerDecoration='';
      article.prepend(kicker,heading,meta,...$('#main').querySelectorAll('.reading-log'),...$('#main').querySelectorAll('.document-shell>.historical-banner,.document-shell>.change-banner'));
    }
    if(id!==state.routeId)return;
    if(debate)drawDebate(debate,article);
    // Show shape is on for this session: reserve the figure before the reading position is restored.
    const shape=state.showShape&&!historical&&!doc.preview&&TEXTUAL.test(path)?await articleShape(doc,id,false):null;
    if(id!==state.routeId)return;
    const shapeFigure=shape?placeArticleShape(shape):null;
    // An article with art opens on it as a hero (#145), unless Space g hid art for this session; with Show art on, an
    // article without art shows its placeholder. Either goes above everything, reserved before the position is restored.
    const artOk=!debate&&state.prefs.art!==false&&!historical&&!doc.preview&&TEXTUAL.test(path)&&state.showArt!==false;
    let artData=null;
    if(artOk&&heroWanted()){const found=await heroArt(doc,id);if(hasArt(found))artData=found;}
    if(artOk&&!artData&&state.showArt)artData=await articleArt(doc,id,false);
    if(id!==state.routeId)return;
    const artFigure=artData?placeArticleArt(path,heroWanted()&&hasArt(artData)):null;
    mountEditions();wireChanges();
    reading?.prepare();resetScroll();placeKeeper.watch(reading?.hasBook()||state.pdf?null:article);
    if(guide){
      article.querySelectorAll('a').forEach(link=>guideLink(link,state.prefs.participant));
    }else wireArticleLinks(article,path);
    await reading?.restore(debate?restoreEdition(doc,article):doc);
    rendered=true; // From here on, failures are secondary: keep the article and toast quietly instead.
    if(!inLayout)pending.then(late=>placeLateChip(late,doc,id));
    if(shapeFigure)paintArticleShape(shapeFigure,shape).catch(error=>console.warn('Article shape',error));
    if(artFigure)paintArticleArt(artFigure,artData).catch(error=>console.warn('Article art',error));
    if(id!==state.routeId)return;drawLate(article,id).catch(error=>console.error(error));await outline?.refresh(article);
    if(id!==state.routeId)return;
    if(guide)guideRead(state.prefs.participant,path);
    // Inbox previews and the built-in guide are plain reading: no discussion, read receipt, recents or Read next.
    if(doc.preview){if(fragment)article.querySelector('#'+CSS.escape(fragment))?.scrollIntoView({block:'start'});settleFocus();return;}
    if(!historical&&(doc.kind==='.md' || doc.kind==='.markdown'))await secondary('Margins',loadDiscussion);
    if(id!==state.routeId)return;
    if(!historical)namedBookmarks.load();
    if(!historical)prose.attach(article,doc);  // Prose colors are for the current edition only.
    if(!historical&&!['changed','unavailable'].includes(changes?.status))await secondary('Read mark',()=>markRead(doc,path,title,author));
    if(id!==state.routeId)return;
    if(!historical)await queue?.opened(doc);  // The open log behind History and queue suggestions; never for a past version.
    if(fragment)showHeading(article,fragment);
    if(at)await secondary('Passage',()=>revealPassage(at));
    if(thread)openThread(thread);
    if($('#picker'))updateExplorer();
    settleFocus();
    // Historical versions are read-only views of the past: no Read next or Linked from for them.
    if(!historical&&!debate){placeQuizControl();showNextReads(path,id).catch(error=>console.warn('Read next',error));links?.backlinks(path,id)?.catch(error=>console.warn('Linked from',error));}
  } catch(error){if(id!==state.routeId)return;if(rendered&&state.doc?.path===path){console.warn(error);notify(error.message || String(error));return;}outline?.clear();clearControlsWithin($('#main'));
    // A missing document gets one clear message on the page, with a way to look for it, instead of a toast.
    if(error.status===404&&!state.doc){$('#main').innerHTML=`<div class="loading-state"><h2>Link target not found</h2><p>No document at <code>${esc(path)}</code>. It may have moved or been renamed.</p><p><button type="button" data-button="outline sm" id="missing-find">Find a document</button></p></div>`;$('#missing-find').onclick=()=>openPicker('all');console.warn(error.message);return;}
    $('#main').innerHTML='<div class="loading-state"><h2>Document unavailable</h2><p>Try opening another document.</p></div>';report(error);}
}
async function markRead(doc,path,title,author){
    await api('api/seen',{participant:state.prefs.participant,items:[doc.item]});
    if(state.doc===doc)youReadNow(doc,state.routeId);
    const work=state.data.works.find(w=>w.primary===path);if(work){work.read=true;work.read_at=new Date().toISOString();}
    state.data.recent=[{...(work||{}),title,primary:path,authors:author?[author]:[],read:true,read_at:new Date().toISOString()},...state.data.recent.filter(w=>w.primary!==path)].slice(0,50);
}
const LATE=Symbol('late');
/** A version timeline that arrived after first render: fill the status twin, then put the chip where the first
 *  layout would have (at the end of the title's row of controls), keeping the reader on the same block as drawLate() does. */
function placeLateChip(late,doc,id){
  if(id!==state.routeId||state.doc!==doc||!late)return;
  state.editions=state.versions=late;versions.update();
  const markup=doc.preview||doc.historical?'':chipMarkup(late,doc,param);if(!markup)return;
  const template=document.createElement('template');template.innerHTML=markup;const line=template.content.firstElementChild;
  versions.wire(template.content);wireDocumentLinks(line);
  for(const button of line.querySelectorAll('[data-compare]'))button.addEventListener('click',()=>openChanges(button.dataset.compare,button.dataset.against));
  const meta=$('#main .document-meta');if(!meta)return;
  const place=readingPlace();
  meta.append(line);meta.querySelector('.document-edition')?.remove();refreshScroll();
  if(!place?.block.isConnected)return;
  if(reading?.geometry()){const range=document.createRange();range.selectNodeContents(place.block);reading.reveal(range,false);}
  else{const shift=place.block.getBoundingClientRect().top-place.top;if(Math.abs(shift)>1)scrollTo(0,scrollY+shift);}
}
const TEXTUAL=/\.(md|markdown|txt)$/i;
/** "Changed since you read it" banner; a quieter line when only another reader saw an earlier edition. */
function changeMarkup(data){
  if(!data)return '';
  const others=(data.others||[]).slice(0,3).map(o=>`<button type="button" data-button="link sm" data-compare="against" data-against="${esc(o.participant)}">Compare with what ${esc(o.participant)} read</button>`).join('');
  const when=data.read_at?' on '+esc(formatDate(data.read_at)):'';
  const caught='<button type="button" data-button="outline xs" data-caught-up>Mark as caught up</button>';
  if(data.status==='changed'&&data.prose_changed===false)return `<aside class="change-banner quiet" data-reader-decoration role="note"><span>Edited since you read it${when}</span><span>only metadata or line wrapping changed; the text reads the same</span>${caught}${others}</aside>`;
  if(data.status==='changed'){const s=data.stats,n=s.added+s.removed+s.reworded;return `<aside class="change-banner" data-reader-decoration role="status"><span>Changed since you read it${when}</span><span>${n} ${n===1?'section':'sections'} changed</span><button type="button" data-button="link sm" data-compare="mine">Show changes</button>${caught}${others}</aside>`;}
  if(data.status==='unavailable')return `<aside class="change-banner" data-reader-decoration role="status"><span>Changed since you read it${when}</span><span>the earlier edition isn’t in the vault history</span>${caught}${others}</aside>`;
  return others?`<aside class="change-banner quiet" data-reader-decoration role="note"><span>Another reader saw an earlier edition</span>${others}</aside>`:'';
}
function wireChanges(){
  for(const button of $('#main').querySelectorAll('[data-compare]'))button.addEventListener('click',()=>openChanges(button.dataset.compare,button.dataset.against));
  $('#main .change-banner [data-caught-up]')?.addEventListener('click',()=>caughtUp().catch(report));
}
async function caughtUp(){
  const doc=state.doc;if(!doc)return;
  const known=state.data.works.find(w=>w.primary===doc.path);
  await markRead(doc,doc.path,doc.metadata.title||known?.title||doc.title,Array.isArray(doc.metadata.author)?doc.metadata.author.join(' · '):doc.metadata.author);
  if(state.doc!==doc)return;
  state.changes={...state.changes,status:'unchanged'};
  $('#main .change-banner')?.remove();reading?.reflow();positionPins();
  notify('Marked as caught up with this edition.','success');
}
/** A comparison from the version explorer; the change list seeks only when its newer side is on screen. */
function openComparison(data,inPlace){
  let host=$('#changes-host');if(!host){host=document.createElement('div');host.id='changes-host';$('#main .document-shell').append(host);}
  mountChangesPanel(host,{data,participant:state.prefs.participant,seek:inPlace?seekChange:()=>toast('Open '+data.title.split(' → ').pop()+' to see this change in place.')});
}
/** Changes against your receipt, another reader's, or the newer version. */
async function openChanges(kind,against){
  const doc=state.doc;if(!doc)return;
  let data=kind==='mine'?state.changes:null;
  if(!data||!data.hunks){
    const query=kind==='successor'?'&successor=1':kind==='against'?'&against='+param(against):'';
    try{data=await api('api/changes?path='+param(doc.path)+'&participant='+param(state.prefs.participant)+query);}catch(error){report(error);return;}
    if(state.doc!==doc)return;
  }
  if(kind==='successor'&&state.editions?.newer)data={...data,title:compareLabel(state.editions)};
  if(data.status==='unavailable'){notify(data.reason||'That edition isn’t in the vault history.','error');return;}
  if(data.status!=='changed'||data.prose_changed===false){notify(data.status==='changed'?'The text reads the same; only metadata or line wrapping changed.':'No differences to show.');return;}
  let host=$('#changes-host');if(!host){host=document.createElement('div');host.id='changes-host';$('#main .document-shell').append(host);}
  mountChangesPanel(host,{data,participant:state.prefs.participant,seek:seekChange,caughtUp:kind==='mine'&&state.changes?.status==='changed'?caughtUp:undefined});
}
function changesShortcut(){
  if(!state.doc){toast('Open a document to compare editions.');return;}
  if(state.doc.historical){versions.open();return;}
  if(state.changes?.status==='changed'&&state.changes.prose_changed!==false)openChanges('mine');
  else if(state.editions?.newer)openChanges('successor');
  else if(state.changes?.others?.length)openChanges('against',state.changes.others[0].participant);
  else toast(state.changes?.status==='unavailable'?'The edition you read isn’t in the vault history.':'Nothing changed since this edition was read.');
}
function seekChange(start,end){
  const blocks=[...$('#article').querySelectorAll('[data-source-start]')].filter(el=>!el.closest('.document-embed,[data-reader-decoration]'));
  const hit=blocks.filter(el=>+el.dataset.sourceStart<=start&&start<+el.dataset.sourceEnd).sort((a,b)=>(+a.dataset.sourceEnd-a.dataset.sourceStart)-(+b.dataset.sourceEnd-b.dataset.sourceStart))[0]
    ||blocks.filter(el=>+el.dataset.sourceStart>=start)[0]||blocks.at(-1);
  if(!hit)return;
  const range=document.createRange();range.selectNode(hit);moveToRange(range);
  hit.classList.remove('change-target');void hit.offsetWidth;hit.classList.add('change-target');setTimeout(()=>hit.classList.remove('change-target'),1800);
}
/** The version chip, historical banner and status twin; Space v or the chip opens the timeline. */
function mountEditions(){
  for(const el of $('#main').querySelectorAll('.version-line,.historical-banner'))wireDocumentLinks(el);
  versions.wire($('#main'));versions.update();
}
function openEditions(){versions.open();}
/** Where an article's prompt cards (RW-44) may run: never in the static demo, a past edition or an inbox preview. */
function promptContext(doc){
  const blocked=needsReader('jobs')?NEEDS_READER:doc.historical?'This is a past edition. Open the current article to run its prompt.'
    :doc.preview?'Inbox arrivals can’t run prompts until they are filed.':null;
  // Set up repository and Open in Reader Admin go to the admin shell's routes (RW-45), from a pane too.
  return {path:doc.path,sha256:doc.sha256,blocked,onAdmin:hash=>navigate(adminPathFromHash(hash)||adminPath())};
}
/** Render Markdown into a container. An embedded fragment passes `range` (UTF-16 [start, end) of `raw`, the
 *  embedded file), so its blocks carry that file's source offsets; `chain` and `children` come from embeds.mjs. */
async function renderMarkdown(container,raw,path,depth,{defer=false,range=null,chain=[],children=null,prompts=null}={}) {
  const source=range?{text:raw.slice(range[0],range[1]),offset:range[0]}:bodyOf(raw);
  if(depth===0)embeds.reset();
  // `![[…]]` and `[[…]]` are markdown-it inline rules (embeds.mjs): code keeps them literally, and an
  // embed's placeholder never grants a source coordinate to the embedded document's blocks.
  // Only the article itself (`prompts` given) turns prompt blocks into cards; embeds, chat and scratch keep plain code.
  const env={raw:source.text,full:raw,offset:source.offset,embeds:true,...mathOptions(raw),...(prompts?{prompts:{}}:{})};
  if(/file:/i.test(source.text)&&/^library\/.+\.(md|markdown)$/i.test(path)){
    try{
      const bytes=new TextEncoder().encode(raw),hash=await crypto.subtle.digest('SHA-256',bytes);
      const sha=[...new Uint8Array(hash)].map(n=>n.toString(16).padStart(2,'0')).join('');
      env.portableLinks=await portableEnvironment(md,source.text,await api('api/portable-links?path='+param(path)+'&sha256='+sha),{mathDollar:env.mathDollar});
    }catch(error){console.warn('Local link repairs unavailable',error);}
  }
  const rendered=md.render(source.text,env);
  const clean=DOMPurify.sanitize(rendered,{USE_PROFILES:{html:true},FORBID_TAGS:['style','form','input','button','textarea','select','iframe'],FORBID_ATTR:['style','srcset']});
  const template=document.createElement('template');template.innerHTML=clean;
  const images=[],isGuide=!!guideDocument(path);
  for(const image of template.content.querySelectorAll('img')){
    const src=image.getAttribute('src') || '';
    if(/^(?:https?:|data:|\/\/)/i.test(src)){image.removeAttribute('src');image.alt=(image.alt || 'External image')+' (not loaded)';continue;}
    if(isGuide){
      if(/^\.\.\/images\/guide\/[a-z0-9-]+\.png$/.test(src))image.src='assets/controls/guide/'+src.split('/').pop();
      else image.removeAttribute('src');
      continue;
    }
    images.push(image);
  }
  // Markdown percent-encodes a destination (`my%20pic.png`); an embed's image target is written as is.
  const located=await resolveMany(path,images.map(image=>image.hasAttribute('data-embed-image')?image.getAttribute('src'):decode(image.getAttribute('src') || '')));
  images.forEach((image,index)=>{const resolved=located[index];if(resolved?.path)image.src='api/file?path='+param(resolved.path)+(resolved.fragment?'#'+resolved.fragment:'');else{image.removeAttribute('src');image.alt=(image.alt || 'Image')+' (unavailable)';}});
  clearControlsWithin(container);container.replaceChildren(template.content);slugHeadings(container);
  if(prompts&&env.prompts.blocks?.length)mountPromptCards(promptMounts(container,env.prompts),prompts);
  prepareDiagrams(container);
  // Embeds: one /api/embeds request resolves the first few and their nested embeds; the rest load as you read.
  if(!isGuide)await embeds.mount(container,path,{depth,chain,children});
  container.querySelectorAll('img').forEach(image=>image.addEventListener('load',imageLoaded));
  mountCodeBlocks(container);mountCallouts(container,()=>{refreshScroll();positionPins();});
  // A deferred render leaves diagrams and math to drawLate() after first paint; drawing many waits on the
  // renderer, and KaTeX typesets in idle slices. So do embeds mounted before the document is shown.
  if(defer||container.closest('.resume-pending'))return;
  await drawDiagrams(container);
  await drawMath(container);
}
/** Typeset a shown document's math, then draw its diagrams (its own and its embeds'), after first paint,
 *  keeping the reader's place: formulas near it go first, and the first block in view stays put while
 *  heights change, unless the reader moves. */
async function drawLate(article,id){
  const math=!!article.querySelector('.reader-math[data-tex]:not([data-state])'),diagrams=!!article.querySelector('.reader-diagram-canvas[data-state=loading]');
  if(!math&&!diagrams)return;
  let place=readingPlace(),moved=false;const stop=()=>{moved=true;};
  const keep=()=>{
    if(id!==state.routeId||moved||!place?.block.isConnected)return;
    if(reading?.geometry()){reading.reflow();let range=place.range;if(!range){range=document.createRange();range.selectNodeContents(place.block);}reading.reveal(range,false);}
    // A jump Reader made (a bookmark, a heading) is held by placeKeeper, as is the first block in view with smooth
    // scrolling, which has no scroll anchoring.
    else if(!state.smoother&&!placeKeeper.holding()){const shift=place.block.getBoundingClientRect().top-place.top;if(Math.abs(shift)>1)scrollTo(0,scrollY+shift);}
  };
  const events=['wheel','keydown','pointerdown','touchstart'];events.forEach(type=>addEventListener(type,stop,{capture:true,passive:true}));
  // A jump Reader makes becomes the place to keep in two-page mode (columns have no scroll anchoring); in
  // continuous reading it ends the keeping, as the browser's scroll anchoring holds the new place.
  const jumped=target=>{if(!reading?.geometry()||!target){stop();return;}
    const range=target instanceof Range?target:document.createRange();if(!(target instanceof Range))range.selectNode(target);
    const node=range.startContainer,block=(node instanceof Element?node:node.parentElement)?.closest('[data-source-start]')||(target instanceof Element?target:null);
    if(block)place={block,range,top:0};else stop();};
  lateMoved=jumped;
  try{
    // Between slices at most every 100 ms: each re-seek lays out the whole article again.
    let last=0;const slice=()=>{const now=performance.now();if(now-last<100)return;last=now;keep();positionPins();};
    if(math){await drawMath(article,{first:nearReader(),onSlice:slice});if(id!==state.routeId)return;mathLanded();keep();}
    if(diagrams){
      await drawDiagrams(article);
      for(const content of article.querySelectorAll('.embedded-content'))await drawDiagrams(content);
      keep();
    }
  }finally{events.forEach(type=>removeEventListener(type,stop,{capture:true}));if(lateMoved===jumped)lateMoved=null;}
}
/** Set while drawLate() keeps the reader's place, for jumps Reader makes: a heading link, a passage, find or a thread. */
let lateMoved=null;
/** Whether an element is on or next to what the reader sees: one window around it, or one spread around it. */
function nearReader(){
  const box=reading?.geometry()?.viewport.getBoundingClientRect();
  return box?el=>{const r=el.getBoundingClientRect();return r.right>box.left-box.width&&r.left<box.right+box.width;}:el=>{const r=el.getBoundingClientRect();return r.bottom>-innerHeight&&r.top<innerHeight*2;};
}
/** Typeset formulas replace their TeX text, so anchors painted over it are drawn again from the new text. */
function mathLanded(){
  if(state.ranges.length||state.threads.length||state.embedThreads?.size)paintAnnotations();
  if(!state.pdf&&$('#find-bar')&&state.findQuery){const index=state.findIndex;updateFind().then(()=>{if(index>0&&state.find.length){state.findIndex=Math.min(index,state.find.length-1);showFind(false);}});}
}
/** The first source block in view, and its offset from the top of the window. */
function readingPlace(){
  const blocks=[...($('#article')?.querySelectorAll('[data-source-start]')||[])].filter(el=>!el.closest('.document-embed,[data-reader-decoration]')),geometry=reading?.geometry();
  if(geometry){const box=geometry.viewport.getBoundingClientRect();const block=blocks.find(el=>{const r=el.getClientRects()[0];return r&&r.width>0&&r.right>box.left+2&&r.left<box.right-2;});return block?{block,top:0}:null;}
  const block=blocks.find(el=>el.getBoundingClientRect().bottom>0);return block?{block,top:block.getBoundingClientRect().top}:null;
}
// Math placeholders from math.mjs are typeset by the lazy KaTeX chunk; its CSS and fonts load with it.
let mathModule=null;
async function drawMath(container,{first,onSlice}={}){
  if(!container.querySelector('.reader-math[data-tex]:not([data-state])'))return;
  try{
    if(!document.querySelector('link[data-katex]')){const link=document.createElement('link');link.rel='stylesheet';link.href='assets/controls/katex/katex.css';link.dataset.katex='';const loaded=new Promise((resolve,reject)=>{link.onload=resolve;link.onerror=()=>reject(new Error('KaTeX styles did not load'));});document.head.append(link);await loaded;}
    mathModule??=await import('./controls/math.js');mathModule.installMathCopy();
  }catch(error){console.error(error);document.querySelector('link[data-katex]')?.remove();notify('Formulas couldn’t load; showing their TeX instead.','error');return;}
  const {skipped}=await mathModule.renderMath(container,{first,onSlice,onRender:()=>{refreshScroll();positionPins();}});
  if(skipped)notify(`Showing the first ${mathModule.MATH_LIMIT.toLocaleString('en-US')} formulas.`);
}
// Mermaid fences become figures: a decoration canvas for the drawing (the lazy Pele chunk
// fills it) and a "Diagram source" disclosure that keeps the fence's text for find and annotations.
function prepareDiagrams(container){
  for(const pre of container.querySelectorAll('pre:has(> code.language-mermaid)')){
    if(pre.closest('.reader-diagram'))continue;
    const source=pre.textContent,figure=document.createElement('figure'),canvas=document.createElement('div'),details=document.createElement('details'),summary=document.createElement('summary');
    figure.className='reader-diagram';canvas.className='reader-diagram-canvas';canvas.dataset.readerDecoration='';canvas.dataset.state='loading';canvas.diagramSource=source;
    canvas.style.setProperty('--diagram-estimate',Math.min(420,64+source.split('\n').length*22)+'px');
    details.className='reader-diagram-source';summary.textContent='Diagram source';summary.dataset.readerDecoration='';
    pre.replaceWith(figure);details.append(summary,pre);figure.append(canvas,details);
  }
}
let diagramsModule=null;
async function drawDiagrams(container){
  if(!container.querySelector('.reader-diagram-canvas[data-state=loading]'))return;
  try{diagramsModule??=await import('./controls/diagrams.js');}
  catch(error){console.error(error);for(const canvas of container.querySelectorAll('.reader-diagram-canvas[data-state=loading]')){canvas.dataset.state='error';canvas.textContent='Couldn’t draw this diagram: the diagram renderer did not load.';canvas.closest('figure').querySelector('details').open=true;}notify('Diagrams couldn’t load; showing their source instead.','error');return;}
  await diagramsModule.mountDiagrams(container,{onRender:()=>{refreshScroll();positionPins();}});
}
function openDiagram(canvas){
  const svg=canvas.querySelector(':scope > svg');if(!svg)return;
  const copy=svg.cloneNode(true),width=+svg.getAttribute('width')||svg.getBoundingClientRect().width,height=+svg.getAttribute('height')||svg.getBoundingClientRect().height;
  copy.removeAttribute('aria-hidden');copy.setAttribute('role','img');copy.setAttribute('aria-label',canvas.getAttribute('aria-label')||'Diagram');
  state.smoother?.paused(true);
  // The dialog's box, less its padding and the zoom bar.
  const room=()=>({width:Math.min(innerWidth*.96,1400)-64,height:innerHeight*.85-120});let stopZoom=()=>{};
  openShellDialog({id:'diagram-dialog',title:'Diagram',closeLabel:'Close diagram',className:'sm:max-w-none',
    bodyId:'diagram-body',bodyClassName:'bg-background p-3',fill:body=>{stopZoom=mountDiagramZoom(body,copy,width,height,room);},focusBody:true,onClosed:()=>{stopZoom();dialogClosed();}});
}
/** After an app dialog has closed: reading resumes, and a split view takes the focus back. */
function dialogClosed(){
  state.smoother?.paused(false);if(split?.active()&&!modalOpen()){split.refocus();return;}
  // Nothing to return to (a new split pane opens on the picker): the document takes the keys, not the void.
  requestAnimationFrame(()=>{if(!modalOpen()&&(!document.activeElement||document.activeElement===document.body))$('#main')?.focus({preventScroll:true});});
}
document.addEventListener('click',event=>{const canvas=event.target.closest?.('#main .reader-diagram-canvas[data-state=ready]');if(canvas&&getSelection()?.isCollapsed!==false)openDiagram(canvas);});
document.addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.defaultPrevented&&event.target.matches?.('.reader-diagram-canvas[data-state=ready]')){event.preventDefault();openDiagram(event.target);}},true);
/** Resolve many links from one document in batched requests; failed targets map to null. */
async function resolveMany(path,targets){
  const unique=[...new Set(targets)],found=new Map(),batches=[];let size=0;
  // At most 64 targets (the server limit) and about 12 KB of query per request.
  for(const target of unique){const length=param(target).length+8;if(!batches.length||batches.at(-1).length>=64||size+length>12000){batches.push([]);size=0;}batches.at(-1).push(target);size+=length;}
  // Two batches at a time stays well inside the server's request limit.
  for(let i=0;i<batches.length;i+=2)await Promise.all(batches.slice(i,i+2).map(async batch=>{
    try{const {results}=await api('api/resolve-batch?from='+param(path)+batch.map(target=>'&target='+param(target)).join(''));batch.forEach((target,index)=>found.set(target,results[index]?.path?results[index]:null));}
    catch{batch.forEach(target=>found.set(target,null));}
  }));
  return targets.map(target=>found.get(target)??null);
}
// Many images finish loading together; reflow once per frame instead of once per image.
function imageLoaded(){if(imageLoaded.frame)return;imageLoaded.frame=requestAnimationFrame(()=>{imageLoaded.frame=0;refreshScroll();positionPins();});}
/** Bring a heading (by id or slug) to the top of the reading view; an unknown id is ignored. */
function showHeading(root,id){
  const target=id&&findFragment(root,id);if(!target)return false;lateMoved?.(target);
  const range=document.createRange();range.selectNode(target);
  if(!reading?.reveal(range,false))scrollToPosition(shown()+target.getBoundingClientRect().top-24,false,target);
  return true;
}
function wireArticleLinks(root,path){
  root.querySelectorAll('a:not([data-reader-download])').forEach(link=>link.addEventListener('click',async event=>{
    // Each document wires its own links (an embed's resolve from the embedded file); embed headers open their source.
    if(scopeOf(link)!==scopeOf(root)||link.closest('[data-embed-open]'))return;
    // The header is prepended into the article, but its links (Source) are UI, not document links.
    if(link.closest('.document-meta'))return;
    const href=link.getAttribute('href');if(!href)return;
    if(href.startsWith('#')){event.preventDefault();const heading=decode(href.slice(1));if(showHeading(root,heading)&&root.id==='article'){
      const selection=editionRoute(location.hash,path);
      const hash=routeHash(path,null,heading)+(selection?'&debate='+selection.slug+'&item='+selection.index+(selection.full?'&full='+selection.full:''):'');
      history.replaceState(history.state,'',hash);
      if(selection)state.visits[state.cursor]=hash;
    }return;}
    if(/^(https?:|mailto:)/i.test(href)){link.target='_blank';link.rel='noopener noreferrer';return;}
    event.preventDefault();
    try{const resolved=await api('api/resolve?from='+param(path)+'&target='+param(decodeURI(href)));
      // Shift-click opens the target in the other pane, splitting the window first if needed.
      if(event.shiftKey)openInSplit('#read='+param(resolved.path)+(resolved.fragment?'&h='+param(resolved.fragment):''));else navigate(resolved.path,{fragment:resolved.fragment});}catch(error){report(error);}
  }));
}

// Reading log: one /api/readers request per path and edition per session, in parallel
// with the discussion; it never delays the article. The line reserves its height first.
const readingLogs=new Map();
function readingLogKey(doc){return doc.path+'\n'+doc.sha256+'\n'+state.prefs.participant;}
function refreshReadingLog(){
  if(!state.doc)return;
  readingLogs.delete(readingLogKey(state.doc));loadReadingLog(state.doc,state.routeId);
}
function loadReadingLog(doc,id){
  const key=readingLogKey(doc);
  if(!readingLogs.has(key))readingLogs.set(key,api('api/readers?path='+param(doc.path)+'&participant='+param(state.prefs.participant)).catch(error=>{readingLogs.delete(key);throw error;}));
  readingLogs.get(key).then(data=>paintReadingLog(data,id),error=>{
    if(id!==state.routeId)return;const slot=$('#main .reading-log');if(slot){renderReadingLog(slot,null,readingLogActions);slot.dataset.ready='error';}
    console.warn(error);notify('Reading log unavailable: '+(error.message||error));
  });
}
function youReadNow(doc,id){
  const key=readingLogKey(doc),pending=readingLogs.get(key);if(!pending)return;
  const updated=pending.then(data=>withYou(data));readingLogs.set(key,updated);updated.then(data=>paintReadingLog(data,id),()=>{});
}
const readingLogActions={
  threads:participant=>openThreadList(participant),
  open:(path,split)=>{if(split&&path.startsWith('library/')){openInSplit('#read='+param(path));return;}navigate(path);},
  layout:()=>{refreshScroll();positionPins();},
};
function paintReadingLog(data,id){
  const slot=$('#main .reading-log');if(id!==state.routeId||!slot||state.doc?.path!==data.path)return;
  renderReadingLog(slot,readingLogModel(data),readingLogActions);slot.dataset.ready='true';state.writingRecords=data.writing||[];
  refreshScroll();positionPins();
}

async function showNextReads(path,id){
  if(state.prefs.nextReads===false)return;
  const [data,queued]=await Promise.all([api('api/next?path='+param(path)+'&participant='+param(state.prefs.participant)).catch(()=>null),queue.peek()]);
  const items=data?.items||[];
  if(id!==state.routeId||state.doc?.path!==path||!items.length&&!queued||$('#main .next-reads'))return;
  const aside=document.createElement('aside');aside.className='next-reads';aside.dataset.readerDecoration='';aside.dataset.endOrder='2';
  if(items.length)aside.setAttribute('aria-labelledby','next-reads-title');else aside.setAttribute('aria-label','Next in your queue');
  const byline=w=>[w.authors?.join(' · '),w.date?formatDate(w.date):''].filter(Boolean).join(' · ')||'Unspecified author';
  // When the queue has something, it leads: the next track before the recommendations.
  const read=(path,w,reasons)=>({path,href:'#read='+param(path),title:w.title,unread:!w.read,byline:byline(w),reasons});
  renderNextReads(aside,{queued:queued?{...read(queued.path,queued,[]),label:'Next in your queue →'}:null,items:items.map(w=>read(w.primary,w,w.reasons))});
  wireDocumentLinks(aside);
  aside.querySelectorAll('[data-queue-add]').forEach(button=>button.onclick=event=>{event.preventDefault();queue.add(button.dataset.queueAdd);});
  if(!reading?.placeAtEnd(aside))return;
  positionPins();
}
function placeQuizControl(){
  if(!state.doc||!['.md','.markdown','.txt'].includes(state.doc.kind)||$('#article-quiz'))return;
  const aside=document.createElement('aside');aside.className='article-learning';aside.dataset.readerDecoration='';aside.dataset.endOrder='3';
  const button=document.createElement('button');button.id='article-quiz';button.type='button';button.dataset.button='outline sm';
  button.textContent='Test yourself';button.title='Take an article quiz · Space x';button.onclick=()=>quiz.open();aside.append(button);
  if(needsReader()){button.disabled=true;button.title=NEEDS_READER;button.dataset.needsReader='';}
  const writing=document.createElement('button');writing.id='article-writing-prompt';writing.type='button';writing.dataset.button='outline sm';writing.textContent='Write about this';writing.title='A question from a voice · Space a';writing.onclick=()=>writingPrompts.open();if(needsReader()){writing.disabled=true;writing.title=NEEDS_READER;}aside.append(writing);
  reading.placeAtEnd(aside);
}
function showQuizEvidence(anchor){
  const range=learningEvidenceRange(anchor);
  if(!range){toast('This passage could not be mapped safely to the current article. Open the original to inspect it.');return;}
  if(window.Highlight&&CSS.highlights)CSS.highlights.set('reader-quiz',new Highlight(range));
  moveToRange(range);
}
function learningEvidenceRange(anchor){
  const doc=state.doc;if(!doc||!anchor||doc.sha256!==anchor.source_sha256)return null;
  let range=null;
  if(doc.kind==='.txt'){
    const node=$('#article pre')?.firstChild;if(node?.nodeType===Node.TEXT_NODE){
      range=document.createRange();range.setStart(node,rawCodePoints(doc.text,0,anchor.start).length);range.setEnd(node,rawCodePoints(doc.text,0,anchor.end).length);
    }
  }else{
    const root=sourceBlock(anchor.start,anchor.end),dom=domProjection(root),projected=projection(doc),quote=visibleQuote(projected,anchor.start,anchor.end);
    const hits=occurrences(dom.text,quote);let hit=hits.length===1?hits[0]:null;
    if(!hit&&quote){
      const from=Number(root.dataset.sourceStart||0),to=Number(root.dataset.sourceEnd||Number.MAX_SAFE_INTEGER);
      const sources=occurrences(projected.text,quote).map(m=>({start:projected.starts[m.start],end:projected.ends[m.end-1]})).filter(m=>m.start>=from&&m.end<=to);
      const matches=sources.map((m,i)=>({m,i})).filter(({m})=>m.start>=anchor.start&&m.end<=anchor.end);
      if(matches.length===1&&sources.length===hits.length)hit=hits[matches[0].i];
    }
    if(hit)range=dom.range(hit.start,hit.end);
  }
  return range;
}
/** Visible text of root, for anchoring (its own text: embedded documents excluded) or for find (`embeds`: included).
 *  Exclusions count only inside root, so an embedded fragment projects its own text. */
function domProjection(root,{embeds=false,original=false}={}) {
  const skip=embeds?'.annotation-pin,[data-reader-decoration],script,style':'.annotation-pin,.document-embed,[data-reader-decoration],script,style';
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{acceptNode(node){const hit=node.parentElement?.closest(skip);return hit&&root.contains(hit)?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT;}});
  const nodes=[],bases=[];let raw='',node;
  while((node=walker.nextNode())){nodes.push(node);bases.push(raw.length);raw+=original?originalText(node):node.data;}
  const {text,starts,ends}=projectText(raw);
  // The text node holding raw UTF-16 unit i (text nodes are never empty here: an empty one adds no unit).
  const holder=i=>{let lo=0,hi=nodes.length-1;while(lo<hi){const mid=(lo+hi+1)>>1;if(bases[mid]<=i)lo=mid;else hi=mid-1;}return lo;};
  const start=j=>{const k=holder(starts[j]);return [nodes[k],starts[j]-bases[k]];};
  const end=j=>{const k=holder(ends[j]-1);return [nodes[k],ends[j]-bases[k]];};
  return {text,range(from,to){if(!(from>=0&&from<text.length&&to>=1&&to<=text.length))return null;const range=document.createRange();range.setStart(...start(from));range.setEnd(...end(to-1));return range;},
    // Projected index of the first character at or after a range's start, for telling repeated quotes apart.
    // Projected points are in document order, so the first one at or after it is found by binary search.
    indexOf(range){let lo=0,hi=text.length;while(lo<hi){const mid=(lo+hi)>>1;if(range.comparePoint(...start(mid))>=0)hi=mid;else lo=mid+1;}return lo;}};
}
/** Find's projection of the article (with or without embeds), kept until the article's visible text changes:
 *  a render, an edition, embeds mounting, typeset math, drawn diagrams or highlighted code all mutate it.
 *  Pins come and go without touching the text, so they keep it. Typing in find then only searches (#35). */
const findCache={root:null,observer:null,doms:new Map()};
function articleProjection(root,{embeds=false}={}){
  if(findCache.root!==root){
    findCache.observer?.disconnect();findCache.doms.clear();findCache.root=root;
    findCache.observer=new MutationObserver(records=>{if(records.some(textChange))findCache.doms.clear();});
    findCache.observer.observe(root,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['data-reader-decoration']});
  }else if(findCache.observer.takeRecords().some(textChange))findCache.doms.clear();
  if(!findCache.doms.has(embeds))findCache.doms.set(embeds,domProjection(root,{embeds}));
  return findCache.doms.get(embeds);
}
const isPin=node=>node.nodeType===1&&node.classList.contains('annotation-pin');
/** Whether a mutation can change a projection: anything but a pin or a decoration changing inside itself, or
 *  pins alone being added or removed. Projected-out classes (pins, embeds) are set when elements are made. */
function textChange(record){
  if(record.type==='attributes')return true;
  const el=record.target.nodeType===1?record.target:record.target.parentElement;
  if(el?.closest('.annotation-pin,[data-reader-decoration]'))return false;
  return record.type!=='childList'||![...record.addedNodes,...record.removedNodes].every(isPin);
}
// The source projection costs O(n) per document; build it only when a thread or selection needs it.
// The open document's, or an embedded document's (embeds.doc(path)).
let projected=new WeakMap();
function projection(doc=state.doc){if(!doc||doc.text===null)return null;if(!projected.has(doc))projected.set(doc,projectSource(doc.text));return projected.get(doc);}
/** The smallest source block of one document (the open one, or the embedded fragment `scope`) holding [start, end). */
function sourceBlock(start,end,scope=null) {
  const root=scope||$('#article');
  const blocks=[...root.querySelectorAll('[data-source-start]')].filter(el=>scopeOf(el)===scope && +el.dataset.sourceStart<=start && +el.dataset.sourceEnd>=end);
  return blocks.sort((a,b)=>(+a.dataset.sourceEnd-a.dataset.sourceStart)-(+b.dataset.sourceEnd-b.dataset.sourceStart))[0] || root;
}
/** Threads of the open document and of every document embedded in it (each thread once). */
function allThreads(){const seen=new Set(),all=[];for(const thread of [...state.threads,...[...(state.embedThreads||new Map()).values()].flatMap(v=>v.threads)])if(!seen.has(thread.id)){seen.add(thread.id);all.push(thread);}return all;}
/** Margins of the embedded documents shown on the page (at most 24 files, four requests at a time). */
async function loadEmbedDiscussions(){
  const doc=state.doc,article=$('#article');if(!doc||!article)return;
  const paths=[...new Set(embeds.scopes(article).map(el=>el.dataset.sourcePath))].filter(path=>path!==doc.path).slice(0,24),found=new Map();
  for(let i=0;i<paths.length;i+=4)await Promise.all(paths.slice(i,i+4).map(async path=>{try{const data=await api('api/discussion?path='+param(path)+'&participant='+param(state.prefs.participant));found.set(path,{threads:data.threads,attention:data.attention.items});}catch{/* An embed's margins are optional. */}}));
  if(state.doc!==doc)return;
  state.embedThreads=found;state.attention=[...(state.hostAttention||[]),...[...found.values()].flatMap(v=>v.attention)];
}
async function loadDiscussion(){
  if(!state.doc || !['.md','.markdown'].includes(state.doc.kind))return;
  const path=state.doc.path;
  const [data]=await Promise.all([api('api/discussion?path='+param(path)+'&participant='+param(state.prefs.participant)),loadEmbedDiscussions()]);
  if(state.doc?.path!==path)return;
  state.threads=data.threads;state.hostAttention=data.attention.items;state.attention=[...data.attention.items,...[...(state.embedThreads||new Map()).values()].flatMap(v=>v.attention)];paintAnnotations();
}
function paintAnnotations(){
  const article=$('#article');if(!article)return;
  article.querySelectorAll('.annotation-pin').forEach(el=>el.remove());state.ranges=[];
  const groups={'reader-own':[],'reader-other':[],'reader-warning':[]};
  // The open document's threads, then each embedded fragment's threads that fall inside it (a thread is pinned once).
  const bounds=state.doc?.debateOffsets;
  const visibleThreads=bounds?state.threads.filter(({location})=>location?.start>=bounds[0]&&location.end<=bounds[1]):state.threads;
  const targets=visibleThreads.map(thread=>({thread,scope:null,doc:state.doc})),pinned=new Set();
  for(const scope of embeds.scopes(article)){
    const path=scope.dataset.sourcePath,doc=path===state.doc?.path?state.doc:embeds.doc(path),from=+scope.dataset.embedStart,to=+scope.dataset.embedEnd;
    const threads=path===state.doc?.path?state.threads:state.embedThreads?.get(path)?.threads||[];
    for(const thread of threads)if(doc&&thread.location&&thread.location.start>=from&&thread.location.end<=to)targets.push({thread,scope,doc});
  }
  for(const {thread,scope,doc} of targets){
    if(!['exact','relocated'].includes(thread.location?.status)||pinned.has(thread.id))continue;
    const start=thread.location.start,end=thread.location.end,root=sourceBlock(start,end,scope),dom=domProjection(root,{original:true});
    let quote=visibleQuote(projection(doc),start,end);let hits=occurrences(dom.text,quote);
    if(hits.length!==1){quote=normalize(thread.anchor.quote);hits=occurrences(dom.text,quote);}
    if(hits.length!==1)continue;
    const range=dom.range(hits[0].start,hits[0].end);if(!range)continue;
    const key=thread.kind==='warning'?'reader-warning':thread.owner===state.prefs.participant?'reader-own':'reader-other';
    groups[key].push(range);state.ranges.push({thread,range});pinned.add(thread.id);
    const pin=document.createElement('button');pin.className='annotation-pin'+(thread.kind==='warning'?' warning':'')+(threadUnread(thread.id)?' unread':'');
    pin.textContent=thread.kind==='warning'?'!':String(thread.comments.length || '·');pin.title=`${thread.owner} · ${plural(thread.comments.length,'comment')}`;pin.setAttribute('aria-label',`Open ${thread.owner}’s ${thread.kind==='warning'?'warning':'highlight'} thread`);pin.dataset.thread=thread.id;
    pin.onclick=()=>openThread(thread.id);article.append(pin);
  }
  if(window.Highlight && CSS.highlights)for(const [name,ranges] of Object.entries(groups))CSS.highlights.set(name,new Highlight(...ranges));
  positionPins();reading?.pips();
}
/** Two-page pins sit in the gutter right of their column (or the outer margin), stacked per column, never over the text. */
function spreadPinPlacer(article){
  const viewport=article.closest('.book-viewport')?.getBoundingClientRect(),style=getComputedStyle(article);if(!viewport)return null;
  const gap=parseFloat(style.columnGap)||40,columns=parseInt(style.columnCount)||1,width=(viewport.width-gap*(columns-1))/columns,stacks=[];
  return (rect,pin)=>{
    const column=Math.max(0,Math.min(columns-1,Math.floor((rect.left-viewport.left+gap/2)/(width+gap)))),right=viewport.left+column*(width+gap)+width;
    const size=pin.offsetWidth||28,room=column<columns-1?gap:pageWidth()-right,top=Math.max((stacks[column]??-Infinity)+size+3,rect.top+rect.height/2);stacks[column]=top;
    return {left:Math.min(pageWidth()-size-2,right+Math.max(2,(room-size)/2)),top};
  };
}
function positionPins(){
  const article=$('#article');if(!article)return;const box=article.getBoundingClientRect();let previous=-30;const place=reading?.hasBook()?spreadPinPlacer(article):null;
  // Two-page pins belong to the spread showing their highlight: the book viewport's box, not the window, which in a
  // wide window also spans the margin where the next spread's first column waits.
  const spread=reading?.hasBook()?article.closest('.book-viewport')?.getBoundingClientRect():null;
  // Pins stack down each margin, so place them in reading order (threads arrive in id order).
  const placed=[];
  for(const {thread,range} of state.ranges){const rects=[...range.getClientRects()];const rect=spread?rects.find(r=>r.width>0&&r.right>spread.left+1&&r.left<spread.right-1):reading?.hasBook()?null:rects.at(-1);const pin=article.querySelector(`[data-thread="${CSS.escape(thread.id)}"]`);if(!pin)continue;pin.hidden=!rect;if(rect)placed.push({pin,rect});}
  for(const piece of state.writingRecords||[]){const range=learningEvidenceRange(piece.evidence||piece.prompt?.evidence);if(!range)continue;let pin=article.querySelector(`[data-writing-pin="${CSS.escape(piece.path)}"]`);if(!pin){pin=document.createElement('button');pin.className='annotation-pin writing-pin';pin.dataset.readerDecoration='';pin.dataset.writingPin=piece.path;pin.type='button';pin.textContent='✎';pin.title='Your writing: '+piece.title;pin.setAttribute('aria-label',pin.title);pin.onclick=()=>navigate(piece.path);article.append(pin);}const rects=[...range.getClientRects()],rect=spread?rects.find(r=>r.width>0&&r.right>spread.left+1&&r.left<spread.right-1):reading?.hasBook()?null:rects.at(-1);pin.hidden=!rect;if(rect)placed.push({pin,rect});}
  placed.sort((a,b)=>a.rect.top-b.rect.top||a.rect.left-b.rect.left);
  for(const {pin,rect} of placed){if(place){const at=place(rect,pin);pin.style.left=at.left+'px';pin.style.top=at.top+'px';}else if(reading?.hasBook()){pin.style.left=Math.min(pageWidth()-25,rect.right+9)+'px';pin.style.top=rect.bottom-5+'px';}else{pin.style.removeProperty('left');const top=Math.max(previous+27,rect.bottom-box.top-5);pin.style.top=top+'px';previous=top;}}
}
function threadUnread(id){return state.attention.find(i=>i.key==='thread:'+id)?.read!==true;}
function seenLabel(key){const item=state.attention.find(i=>i.key===key);return item?.seen_by?.length?'Seen by '+item.seen_by.map(r=>r.participant).join(', '):'Not yet seen by another reader';}
// Chat bodies use the same markdown-it and DOMPurify pipeline as documents, without source coordinates.
function chatMarkdown(text){
  const clean=DOMPurify.sanitize(md.render(text,{}),{USE_PROFILES:{html:true},FORBID_TAGS:['style','form','input','button','textarea','select','iframe','img','video','audio'],FORBID_ATTR:['style','srcset']});
  const template=document.createElement('template');template.innerHTML=clean;
  for(const link of template.content.querySelectorAll('a[href]')){const href=link.getAttribute('href');
    if(/^(https?:|mailto:)/i.test(href)){link.target='_blank';link.rel='noopener noreferrer';}
    else if(href.startsWith('library/'))link.setAttribute('href','#read='+param(decodeURI(href)));
    else if(!href.startsWith('#'))link.removeAttribute('href');}
  decorateCodeBlocks(template.content,{wrap:true,lineNumbers:false});
  return template.innerHTML;
}
function toggleChat(){
  if(chatOpen()){closeChat();if(split?.active())split.refocus();else focusMain();return;}
  if(split?.active()){const doc=split.focused()?.doc;
    if(!doc?.path||!doc.path.startsWith('library/')||doc.historical||doc.preview){toast('Open a filed, current document in this pane to chat about it.');return;}
    closeContext();openChat(doc.path,doc.title||doc.path,state.prefs.participant);return;}
  if(!state.doc){toast('Open a document to chat about it.');return;}
  if(state.doc.guide){toast('The Reader Guide is read-only.');return;}
  if(state.doc.preview){toast('Inbox arrivals are previews; chat about a document once it is filed.');return;}
  if(state.doc.historical){toast('Chats are about the current file; open it to chat about this document.');return;}
  closeContext();openChat(state.doc.path,String(state.doc.metadata?.title||state.doc.title),state.prefs.participant);
}
/** Focus moves into the margin panel when it opens and returns to whatever opened it when it closes. */
function enterThreadPanel(target){
  const active=document.activeElement;if(!$('#thread-panel')?.contains(active))state.threadOpener=active&&active!==document.body?active:null;
  (target || $('#thread-title')).focus({preventScroll:true});
}
/** The margin panel is in the document only while open; a reply being written survives a close that keeps its thread. */
function threadPanel(){return $('#thread-panel')||showPanel('thread-panel',{onClose:leaveThreadPanel,onQuiz:()=>quiz.open(),onChat:toggleChat,quizBlocked:needsReader()?NEEDS_READER:null,onBodyKeys:threadKeys});}
function closeThreadPanel(){const draft=$('#reply-body')?.value;state.replyDraft=draft?{id:state.activeThread,text:draft}:null;hidePanel('thread-panel');}
// The thread list moves like the other panels: j / k or arrows between threads, Enter opens one.
function threadKeys(event){
  const items=[...$('#thread-body').querySelectorAll('.thread-list-item')],index=items.indexOf(document.activeElement);
  if(index<0||event.ctrlKey||event.metaKey||event.altKey||!['j','k','ArrowDown','ArrowUp'].includes(event.key))return;
  event.preventDefault();items[(index+(['j','ArrowDown'].includes(event.key)?1:-1)+items.length)%items.length].focus();
}
function leaveThreadPanel(){
  const opener=state.threadOpener;state.threadOpener=null;hidePanel('thread-panel');state.activeThread=null;
  (opener?.isConnected&&!opener.closest('[hidden],dialog:not([open])')?opener:$('#main')).focus({preventScroll:true});
}
function openThreadList(participant=null){
  if(state.doc?.guide){toast('The Reader Guide is read-only.');return;}
  queue?.close(false);
  if(!state.doc){toast('Open a document to read its margins.');return;}
  if(!['.md','.markdown'].includes(state.doc.kind)){toast('Passage threads currently support Markdown documents.');return;}
  if(typeof participant!=='string')participant=null;
  const every=allThreads(),threads=participant?every.filter(t=>t.owner===participant||t.comments.some(c=>c.author===participant)):every;
  state.activeThread=null;threadPanel();$('#thread-title').textContent=participant?'In the margins · '+participant:'In the margins';
  $('#thread-body').innerHTML=threads.length?threads.map(t=>`<button class="thread-list-item" data-open-thread="${esc(t.id)}"><small>${esc(t.owner)}${t.kind==='warning'?' · warning':''}${threadUnread(t.id)?' · unread':''}${t.document_path&&t.document_path!==state.doc.path?' · in '+esc(embeds.doc(t.document_path)?.title||t.document_path.split('/').pop()):''}</small><blockquote>“${esc(plainQuote(t.anchor.quote).slice(0,220))}”</blockquote><small>${plural(t.comments.length,'comment')}${t.resolved?' · resolved':''}</small></button>`).join(''):'<p class="empty-note">No notes in these margins yet.<br>Select a passage to begin.</p>';
  $('#thread-body').querySelectorAll('[data-open-thread]').forEach(el=>el.onclick=()=>openThread(el.dataset.openThread));
  enterThreadPanel($('#thread-body .thread-list-item'));
}
function renderThread(thread){
  const kept=state.replyDraft?.id===thread.id?state.replyDraft.text:'';state.replyDraft=null;const draft=state.activeThread===thread.id?$('#reply-body')?.value || kept:'';const wasWriting=document.activeElement?.id==='reply-body';
  $('#thread-title').textContent=thread.kind==='warning'?'A word of caution':'In the margins';
  $('#thread-body').innerHTML=`<blockquote class="thread-quote${thread.kind==='warning'?' warning':''}">${esc(plainQuote(thread.anchor.quote))}</blockquote><div class="thread-status">${esc(thread.owner)} · ${formatDate(thread.created_at)}${thread.resolved?' · resolved':''}<br>${esc(seenLabel('thread:'+thread.id))}</div>${!['exact','relocated'].includes(thread.location?.status)?'<p class="orphan-note">This passage has moved or is ambiguous. The original quote is preserved; no inline location is guessed.</p>':''}<div class="comments">${thread.comments.map(c=>`<div class="comment${c.reply_to?' reply':''}"><div class="comment-header"><span class="comment-author">${esc(c.author)}</span><span class="comment-time">${formatDate(c.created_at)}</span></div><p>${esc(c.body)}</p><div class="comment-footer"><span>${esc(seenLabel('comment:'+thread.id+':'+c.id))}</span><button type="button" data-button="ghost xs" data-reply="${esc(c.id)}">Reply</button></div></div>`).join('') || '<p class="quiet">A passage worth returning to.</p>'}</div><form id="thread-reply" class="thread-reply"><div id="reply-context" class="reply-context" hidden></div><label class="sr-only" for="reply-body">Reply to this thread</label><textarea id="reply-body" maxlength="16000" placeholder="Continue the thought…" required></textarea><button type="submit" data-button="default" class="form-submit">Add reply</button></form>`;
  $('#reply-body').value=draft;if(wasWriting)$('#reply-body').focus();
  $('#thread-body').querySelectorAll('[data-reply]').forEach(el=>el.onclick=()=>{state.replyTo=el.dataset.reply;const parent=thread.comments.find(c=>c.id===state.replyTo);$('#reply-context').hidden=false;$('#reply-context').textContent='Replying to '+parent.author;$('#reply-body').focus();});
  $('#thread-reply').onsubmit=async event=>{event.preventDefault();const body=$('#reply-body').value;const replyKey=JSON.stringify([thread.id,state.prefs.participant,body,state.replyTo]);state.replyRequests ||= {};state.replyRequests[replyKey] ||= crypto.randomUUID();const button=$('#thread-reply button');button.disabled=true;try{await api('api/annotations',{operation:'reply',thread_id:thread.id,author:state.prefs.participant,body,reply_to:state.replyTo,request_id:state.replyRequests[replyKey]});state.replyTo=null;$('#reply-body').value='';await openThread(thread.id);toast('Your reply is in the margins.');}catch(error){button.disabled=false;report(error);}};
}
async function openThread(id){
  try {
    await loadDiscussion();const thread=allThreads().find(t=>t.id===id);if(!thread)throw new Error('This thread is not in the open document.');
    const first=state.activeThread!==id||!$('#thread-panel');
    queue?.close(false);threadPanel();if(state.activeThread!==id){state.replyTo=null;$('#thread-body').replaceChildren();}state.activeThread=id;renderThread(thread);
    if(first)enterThreadPanel();
    const items=state.attention.filter(i=>i.thread_id===id).map(({key,version})=>({key,version}));
    if(items.length)await api('api/seen',{participant:state.prefs.participant,items});
    await loadDiscussion();const fresh=allThreads().find(t=>t.id===id);if(state.activeThread===id&&fresh)renderThread(fresh);
  }catch(error){report(error);}
}
/** Which repeat of the quote the range starts at, counted within the block's visible text. */
function quoteOccurrence(block,range,quote){
  const dom=domProjection(block,{original:true}),at=dom.indexOf(range),needle=normalize(quote);let count=0,before=0,index=0;
  while(needle&&(index=dom.text.indexOf(needle,index))>=0){count++;if(index<at)before++;index++;}
  return {occurrence:before,count};
}
/** Map the page selection (or VISUAL's range and text) to source coordinates in state.selected. */
function captureSelection(given=null){
  const article=$('#article'),selection=getSelection();if(!article||state.doc?.guide||state.doc?.historical||!state.doc?.text)return;
  if(!given&&(!selection?.rangeCount||selection.isCollapsed))return;
  const range=given?.range||selection.getRangeAt(0);
  const parent=range.commonAncestorContainer.nodeType===1?range.commonAncestorContainer:range.commonAncestorContainer.parentElement;
  if(!article.contains(parent)||parent.closest('.annotation-pin,[data-reader-decoration]'))return;
  // A selection inside an embedded fragment annotates the embedded file, at its own offsets; embed chrome never.
  const scope=scopeOf(parent),embed=parent.closest('.document-embed');
  if(embed&&(!scope||!embed.contains(scope)))return;
  const doc=scope?embeds.doc(scope.dataset.sourcePath):state.doc;if(!doc?.text)return;
  const quote=originalSelection(range,given?.quote??selection.toString());if(!quote.trim())return;
  const found=parent.closest('[data-source-start]'),block=found&&scopeOf(found)===scope?found:null;
  try {
    const bounds=block?{start:+block.dataset.sourceStart,end:+block.dataset.sourceEnd,...quoteOccurrence(block,range,quote)}:scope?{start:+scope.dataset.embedStart,end:+scope.dataset.embedEnd}:null;
    const coords=sourceRangeForQuote(doc.text,quote,bounds,projection(doc));
    state.selected={...coords,path:doc.path,sha256:doc.sha256,quote:rawCodePoints(doc.text,coords.start,coords.end),requests:{}};
    state.lastQuote={quote:plainQuote(state.selected.quote),path:doc.path,title:String(doc.metadata?.title||doc.title||doc.path)};  // :cite in the scratch pad
    const rect=[...range.getClientRects()].at(-1) || range.getBoundingClientRect(),tools=$('#selection-tools')||showPanel('selection-tools',{onAnnotate:annotate,onSpeak:()=>{hidePanel('selection-tools');speech.send('selection');}});
    tools.style.left=Math.max(130,Math.min(pageWidth()-130,rect.right))+'px';tools.style.top=Math.max(60,rect.top-10)+'px';
    // Touch browsers draw their own selection menu above the passage, so the toolbar goes below it there.
    if(matchMedia('(pointer: coarse)').matches)tools.style.top=Math.min(innerHeight-20,range.getBoundingClientRect().bottom+tools.offsetHeight+28)+'px';
  }catch(error){state.selected=null;hidePanel('selection-tools');if(!error.offline&&captureSelection.failed!==quote)toast(error.message);captureSelection.failed=quote;}
}
async function createAnnotation(kind,comment=''){
  if(tutor?.isOpen()&&kind==='highlight'&&!comment){hidePanel('selection-tools');getSelection()?.removeAllRanges();toast('Practice highlight recorded (nothing saved to your vault).');return;}
  const selected=state.selected;if(!selected||selected.path!==state.doc?.path&&!embeds.doc(selected.path))throw new Error('Select the passage again.');
  const key=JSON.stringify([kind,comment]);selected.requests[key] ||= crypto.randomUUID();
  const thread=await api('api/annotations',{operation:'create',path:selected.path,start:selected.start,end:selected.end,owner:state.prefs.participant,comment,expected_sha256:selected.sha256,request_id:selected.requests[key],kind});
  annotationDialog?.close();hidePanel('selection-tools');getSelection()?.removeAllRanges();await loadDiscussion();if(comment || kind==='warning')await openThread(thread.id);else toast('Passage highlighted.');
}

function updateExplorer(){
  if(!state.data)return;
  renderFileExplorer({articles:[...state.data.works],current:state.doc?.path||null,folder:state.pickerFolder||null,
    onOpen:path=>navigate(path),onClose:closePicker,onSearch:()=>{closePicker();openSearch();},onQueue:path=>queue.add(path),
    onClearFolder:()=>{state.pickerFolder=null;updateExplorer();}});
}
function closePicker(){
  hidePanel('picker');delete document.documentElement.dataset.explorerOpen;
  $('#summon').setAttribute('aria-expanded','false');dispatchEvent(new Event('resize'));refreshScroll();focusMain();reading?.updateStatus();
}
function openPicker(source='all',folder=null){
  state.pickerFolder=folder;updateExplorer();document.documentElement.dataset.explorerOpen='';
  $('#summon').setAttribute('aria-expanded','true');dispatchEvent(new Event('resize'));refreshScroll();$('#file-results')?.focus({preventScroll:true});reading?.updateStatus();
}
function togglePicker(){if($('#picker'))closePicker();else openPicker();}

function clearFind(){state.pdf?.cancelFind();state.find=[];state.findMore=false;state.findIndex=-1;CSS.highlights?.delete('reader-find');CSS.highlights?.delete('reader-current');state.findQuery='';setFindCount('0 / 0');const input=$('#find-query');if(input)input.value='';state.fromSearch=null;searchChip();}
/** Find's query and count live here: the bar is in the document only while open, and they outlast it. */
function setFindCount(text){state.findCount=text;const count=$('#find-count');if(count)count.textContent=text;}
function searchChip(){
  setStatus({search:state.fromSearch?{query:state.fromSearch.query,at:state.findIndex,total:state.find.length}:null});
}
/** Open-at-passage: reveal the indexed line (or PDF page) in either layout, then highlight the query's words with find. */
async function revealPassage(at){
  const anchor=reading.revealLine(at.line,at.page);lateMoved?.(anchor);
  const terms=[...new Set(at.terms)].filter(Boolean).sort((a,b)=>b.length-a.length);
  if(!terms.length)return;
  if(state.pdf){
    state.findQuery=terms[0];const input=$('#find-query');if(input)input.value=terms[0];await updateFind();
    const index=state.find.findIndex(hit=>hit.page>=(at.page||1));state.findIndex=index>=0?index:state.find.length?0:-1;
  }else{
    const root=$('#article');if(!root)return;const dom=articleProjection(root);
    const pattern=new RegExp('(?<![\\p{L}\\p{N}_])(?:'+terms.map(t=>t.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|')+')(?![\\p{L}\\p{N}_])','giu');
    state.find=[];for(const match of dom.text.matchAll(pattern)){const range=dom.range(match.index,match.index+match[0].length);if(range)state.find.push(range);if(state.find.length>=2000)break;}
    if(window.Highlight&&CSS.highlights)CSS.highlights.set('reader-find',new Highlight(...state.find));
    const index=anchor?state.find.findIndex(range=>range.compareBoundaryPoints(Range.START_TO_START,anchor)>=0):0;
    state.findIndex=index>=0?index:state.find.length?0:-1;
  }
  state.fromSearch={query:at.query||terms.join(' ')};
  if(state.find.length){if(window.Highlight&&CSS.highlights&&!state.pdf)CSS.highlights.set('reader-current',new Highlight(state.find[state.findIndex]));setFindCount(`${state.findIndex+1} / ${state.find.length}`);if(state.pdf)await showFind();}
  searchChip();
}
function openFind(){
  if(!state.doc){openPicker();return;}
  if(!$('#find-bar')){
    showPanel('find-bar',{});const input=$('#find-query');input.value=state.findQuery;$('#find-count').textContent=state.findCount;
    input.oninput=()=>{state.findQuery=input.value;updateFind();};
    input.onkeydown=event=>{if(event.key==='Enter'){event.preventDefault();showFind();hidePanel('find-bar');focusMain();}};
    $('#find-next').onclick=()=>nextFind();$('#find-prev').onclick=()=>nextFind(-1);$('#find-close').onclick=()=>{hidePanel('find-bar');focusMain();};
  }
  $('#find-query').focus();$('#find-query').select();
}
async function updateFind(){
  const query=state.findQuery;
  if(state.pdf){const controller=state.pdf;setFindCount('Searching PDF…');try{const result=await controller.find(query);if(!result||state.pdf!==controller||state.findQuery!==query)return;state.find=result.hits;state.findMore=!result.complete;state.findIndex=state.find.length?0:-1;showFind(false);if(!result.complete)toast(`PDF search stopped after ${result.examined} of ${plural(controller.count,'page')}; showing partial results.`);}catch(error){report(error);}return;}
  // Find covers embedded documents too (those loaded so far); anchoring uses each document's own text.
  const root=$('#article');if(!root)return;const dom=articleProjection(root,{embeds:true});
  const hits=occurrences(dom.text,query);state.findMore=!!hits.limited;
  state.find=hits.map(({start,end})=>dom.range(start,end)).filter(Boolean);state.findIndex=state.find.length?0:-1;
  if(window.Highlight&&CSS.highlights)CSS.highlights.set('reader-find',new Highlight(...state.find));
  showFind(false);
}
async function showFind(scroll=true){
  setFindCount(`${state.findIndex+1} / ${state.find.length}${state.findMore?'+':''}`);searchChip();
  if(!state.find.length){CSS.highlights?.delete('reader-current');return;}
  if(state.pdf){if(scroll){const controller=state.pdf,hit=state.find[state.findIndex],page=controller.pages[hit.page-1],range=document.createRange();range.selectNode(page);moveToRange(range);await controller.show(hit.page);if(controller!==state.pdf)return;const dom=domProjection(page.querySelector('.textLayer')||page),matches=occurrences(dom.text,state.findQuery),match=matches[hit.occurrence] || matches[0];if(match && window.Highlight&&CSS.highlights)CSS.highlights.set('reader-current',new Highlight(dom.range(match.start,match.end)));}return;}
  const range=state.find[state.findIndex];if(window.Highlight&&CSS.highlights)CSS.highlights.set('reader-current',new Highlight(range));if(scroll)moveToRange(range);
}
function nextFind(delta=1){if(!state.find.length){toast('Use / to find a passage first.');return;}state.findIndex=(state.findIndex+delta+state.find.length)%state.find.length;showFind();}

/** Reader Admin: a dedicated layout in #main with native scrolling (no reading smoother, pagination or reading chrome).
 *  The shell mounts once; moving between its sections updates it in place. The shell focuses each page's heading. */
function renderAdmin(path,inPlace=false){
  // The smoother is parked at the top before it goes: the next one (back in reading) starts from where this one
  // stopped, and a stale glide would throw off the restored reading position.
  state.adminPath=path;if(state.smoother){state.smoother.scrollTo(0,false);state.smoother.kill();state.smoother=null;}
  const route=adminRoute(path);
  if(inPlace&&$('#reader-admin')){setAdminRoute(route);reading?.updateStatus();return;}
  controls.update({prefs:{...state.prefs},participants:state.data?.participants||[]});
  clearControlsWithin($('#main'));window.scrollTo(0,0);mountAdmin($('#main'),route,{library});reading?.updateStatus();
  prose.status(true).then(status=>controls.update({prose:status}));
}
/** Open an admin section ('' is Overview). Already there: back to its top, heading focused, without a new history entry. */
async function openAdmin(section='',...params){
  const path=adminPath(section,...params);
  if(state.view==='admin'&&state.adminPath===path&&$('#admin-title')){closeContext();window.scrollTo(0,0);$('#admin-title').focus({preventScroll:true});return;}
  await navigate(path);
}
/** Space p, :settings and a bare :set: the Settings page, at its top. */
function openSettings(){return openAdmin(SETTINGS);}
const LIBRARY_RETURN='reader.admin.return.v1';
/** The view Back to Library returns to; kept for the tab's session so a reload inside Admin still knows it. */
function rememberLibrary(hash){
  if(adminPathFromHash(hash))return;  // Already in Admin (a reload, or history moving between its pages): keep the target.
  state.adminReturn=libraryReturn(hash);try{sessionStorage.setItem(LIBRARY_RETURN,state.adminReturn);}catch{}
}
function libraryTarget(){if(typeof state.adminReturn==='string')return state.adminReturn;try{return libraryReturn(sessionStorage.getItem(LIBRARY_RETURN)||'');}catch{return '';}}
/** Back to Library: the document Admin was opened from, restored from its saved bookmark, or the split layout whole. */
function backToLibrary(){
  history.pushState({reader:true},'',location.pathname+location.search+libraryTarget());
  followLocation();
}
function setThemeEditorOpen(open){
  if(open&&!state.themeEditorOpen)state.themeEditorOpener=document.activeElement;
  state.themeEditorOpen=open;controls.update({themeEditorOpen:open});state.smoother?.paused(open);reading?.updateStatus();
}
/** The sheet calls this once its close has finished and it has unmounted (it moves no focus itself), so nothing races the
    return: focus goes back to where the editor was opened from, or the page (#124). */
function themeEditorClosed(){
  const opener=state.themeEditorOpener;state.themeEditorOpener=null;if(state.themeEditorOpen)return;
  (opener?.isConnected&&opener!==document.body&&!opener.closest('#theme-editor')?opener:$('#main')).focus({preventScroll:true});reading?.updateStatus();
}
function useTheme(theme){state.prefs.theme=theme;document.documentElement.dataset.theme=theme;savePrefs();controls.update({theme,prefs:{...state.prefs}});reading?.updateStatus();}
function themesChanged(themes,fonts){
  themeCache=applyThemes(themes,fonts);try{localStorage.setItem('reader.themes.v2',JSON.stringify(themeCache));}catch{}
  controls.update({customThemes:themes,fonts});
  if(!knownTheme(state.prefs.theme))useTheme(state.prefs.theme.endsWith('-dark')?'ink':'paper');
}
async function loadThemes(){try{const list=await api('api/themes');themesChanged(list.themes,list.fonts);}catch(error){report(error);}}
function previewFont(href){if(!/^\/fonts\/[a-z0-9-]+\/font\.css$/.test(href)||document.querySelector(`link[data-theme-font][href="${href}"]`))return;const link=document.createElement('link');link.rel='stylesheet';link.href=href;link.dataset.themeFont='';document.head.append(link);}
async function applyPreferences(prefs){
  await reading?.leave();if(prefs.proseColors!==state.prefs.proseColors)state.proseStyles?.clear();state.prefs={...state.prefs,...prefs};savePrefs();document.documentElement.dataset.theme=state.prefs.theme;applyArticleWidth();
  await loadLibrary();
  if(state.view==='admin'){controls.update({theme:state.prefs.theme,prefs:{...state.prefs},participants:state.data?.participants||[]});notify('Preferences saved.','success');}
  else if(state.view==='debate')await navigate(routeFromHash(),{record:false});
  else if(state.doc)await navigate(state.doc.path,{record:false});else if(state.view==='section')await navigate(SECTION+state.sectionLabel,{record:false});else await renderHome(state.issuePath);reading?.updateStatus();
}
/** Highlight at once, or open the comment / warning dialog for the captured selection. */
function annotate(kind){
  if(kind==='highlight'){createAnnotation('highlight').catch(report);return;}
  // A comment is a highlight with a body; a warning keeps its kind.
  state.smoother?.paused(true);
  annotationDialog=openAnnotationDialog({kind:kind==='warning'?'warning':'comment',quote:plainQuote(state.selected?.quote || ''),onClosed:()=>{annotationDialog=null;dialogClosed();},
    submit:text=>createAnnotation(kind==='warning'?'warning':'highlight',text).catch(report)});
}
let annotationDialog=null;
$('#summon').onclick=togglePicker;
let mouseSelecting=false,selectionTimer;
document.addEventListener('pointerdown',event=>{if(event.pointerType==='mouse')mouseSelecting=true;},true);
document.addEventListener('mouseup',event=>{mouseSelecting=false;if(!event.target.closest('#selection-tools,dialog,#thread-panel'))setTimeout(captureSelection,0);});
document.addEventListener('touchend',event=>{if(!event.target.closest('#selection-tools,dialog,#thread-panel')){clearTimeout(selectionTimer);selectionTimer=setTimeout(captureSelection,350);}},{passive:true});
// Touch handles and keyboard selection never send mouseup, so a settled selection also shows the toolbar.
document.addEventListener('selectionchange',()=>{
  // VISUAL mirrors its selection into the page; its own keys act on it, without the toolbar.
  if(state.visual)return;
  clearTimeout(selectionTimer);if(getSelection()?.isCollapsed){hidePanel('selection-tools');captureSelection.failed=null;return;}
  selectionTimer=setTimeout(()=>{if(!mouseSelecting&&!modalOpen())captureSelection();},450);
});
let hoverFrame;
document.addEventListener('mousemove',event=>{
  document.body.classList.toggle('reveal-controls',event.clientX>pageWidth()-75&&event.clientX<pageWidth()&&event.clientY>innerHeight-80);
  if(hoverFrame)return;
  hoverFrame=requestAnimationFrame(()=>{hoverFrame=null;const spread=reading?.geometry()?.viewport.getBoundingClientRect(),inside=!spread||event.clientX>=spread.left&&event.clientX<=spread.right&&event.clientY>=spread.top&&event.clientY<=spread.bottom;const hit=inside&&state.ranges.find(({range})=>[...range.getClientRects()].some(r=>event.clientX>=r.left&&event.clientX<=r.right&&event.clientY>=r.top&&event.clientY<=r.bottom));const tip=floatingTip('passage-tooltip');if(hit){tip.textContent=`${hit.thread.owner} · ${plural(hit.thread.comments.length,'comment')}`;tip.style.left=Math.max(10,Math.min(innerWidth-260,event.clientX+12))+'px';tip.style.top=event.clientY+20+'px';tip.classList.add('visible');}else tip.classList.remove('visible');});
});
// Keyboard ------------------------------------------------------------------------------------------
// Every page key is a row in the keymap table (keys.mjs); the help dialog and the leader hints are generated from it.
// A feature adds keys with keys.map({mode, keys, when, run, help, hint, group}) and commands with keys.command({...}).
const typing=event=>state.themeEditorOpen||!!event.target.closest?.('input,textarea,select,[contenteditable="true"],dialog,[role=dialog],[role=listbox]:not([data-queue-list]),[data-slot=select-trigger],[data-slot=select-content],[data-slot=popover-content],[data-slot=dropdown-menu-content],[role=switch],[data-slot=pagination]:not([data-explorer-pagination])');
const nestedEscapes=new WeakSet();
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&document.querySelector('[data-slot="select-content"][data-open],[data-slot="popover-content"][data-open],[data-slot="dropdown-menu-content"][data-open]'))nestedEscapes.add(event);},true);
function pageEscape(event){
  if(nestedEscapes.has(event))return;
  // React Sheets (What changed, chat) handle their own Escape; the panel Sheets (panel-sheet.tsx) leave it to the app.
  if(event.target.closest?.('.cm-editor'))return;  // Vim's Escape stays in the scratch editor; Escape in normal mode leaves it.
  if(state.themeEditorOpen||event.target.closest('[data-slot=popover-content],[data-slot=select-content],[data-slot=sheet-content]:not([data-panel-sheet])')||modalOpen())return;
  event.preventDefault();
  if($('#picker')){closePicker();return;}
  if($('#thread-panel')?.contains(document.activeElement)){leaveThreadPanel();return;}
  if(panels.isOpen()&&panels.contains(document.activeElement)){panels.close();return;}
  if(state.view==='search'){if(!search.escape())goBack();return;}
  if(state.fromSearch&&!$('#find-bar')){clearFind();return;}
  closeContext();if(split?.active())split.refocus();else focusMain();
}
function syncChips(){
  const qf=quickfix?.get();setStatus({quickfix:qf?.items.length?`QF ${qf.index>=0?qf.index+1:'–'}/${qf.items.length}`:''});
}
keys=createKeys({drawHelp:renderHelpKeys,showLine:showCommandLine,guard:typing,escape:pageEscape,notify,suggestions:renderCommandSuggestions,changed(){
  const pending=keys?.pending();state.leader=pending?.keys[0]==='<Space>'?(pending.keys[1]===','?',':true):null;state.windowKey=pending?.keys[0]==='<C-w>';
  setStatus(keys?.feedback()||{});
  syncChips();reading?.updateStatus();
}});
const article=()=>$('#article');
const inDoc=()=>!!state.doc&&!!article();
const homepage=()=>state.view==='issue'&&!state.doc;
const theme=()=>{closeContext();setThemeEditorOpen(true);};
const quickTheme=()=>{const trigger=$('#quick-theme');trigger?.focus({preventScroll:true});trigger?.click();};
const scrollBy=(lines,count)=>scrollToPosition(scrollY+lines*Math.max(1,count||1));
/** The current place for marks and the jump list: the first block in view of the current edition. */
function position(){
  const mark=reading?.capture();if(!mark||!state.doc)return null;
  return {path:mark.path,sha256:mark.source_sha256,offset:mark.source_offset,page:mark.pdf_page,fraction:mark.block_fraction,progress:mark.progress};
}
function restorePlace(spot){
  const size=el=>+el.dataset.sourceEnd-el.dataset.sourceStart;
  const blocks=spot.page?[...document.querySelectorAll(`#article [data-pdf-page="${spot.page}"]`)]:spot.offset!=null?[...[...document.querySelectorAll(`#article [data-source-start="${spot.offset}"]`)].filter(el=>!el.closest('.document-embed')).sort((a,b)=>size(a)-size(b)),...[...document.querySelectorAll(`#article [data-place-start="${spot.offset}"]`)].filter(el=>!el.parentElement.closest('.document-embed'))]:[];
  const target=spot.block||blocks[0];if(!target){reading.seek(spot.progress??0,false);return;}
  const range=document.createRange();range.selectNode(target);
  if(!reading.reveal(range,false)){const r=target.getBoundingClientRect();scrollToPosition(shown()+r.top+r.height*(spot.fraction||0)-innerHeight*.22,false,target,spot.fraction||0);}
  reading.update();
}
async function goTo(spot){
  if(!spot)return;
  if(state.doc?.path!==spot.path){await navigate(spot.path,{jump:false});if(state.doc?.path!==spot.path)return;}
  restorePlace(spot);
}
/** Open a list location: a search passage (line and terms) or a source range (a register). */
async function openAt(item){
  jumps.record();
  if(item.at){if(state.doc?.path===item.path&&!state.doc.historical){clearFind();await revealPassage(item.at);}else await navigate(item.path,{at:item.at,jump:false});return;}
  if(state.doc?.path!==item.path){await navigate(item.path,{jump:false});if(state.doc?.path!==item.path)return;}
  if(item.sha256&&item.sha256!==state.doc.sha256){toast('This edition changed since then; showing the start of the document.');return;}
  if(item.start!=null)seekChange(item.start,item.end??item.start);
}
const namedBookmarks=installNamedBookmarks({unavailable:()=>needsReader('namedBookmarks')?NEEDS_READER:null,state,api,reading:()=>reading,panels:()=>panels,restorePlace,navigate,toast,report});
({registers,quickfix,marks,jumps,lists:panels}=installLists({namedBookmarks,showPanel,hidePanel,state,api,notify,openAt,position,goTo,param,onChange:()=>{syncChips();reading?.updateStatus();}}));
const focusedLink=()=>{const a=document.activeElement;return a?.matches?.('a[href]')&&article()?.contains(a)?a:null;};
const linkActions={
  preview:a=>links.preview(a),
  follow:a=>a.click(),
  /** gx: a web link in a new tab; a library link opens its document in a new Reader tab. */
  async external(a){
    const href=a.getAttribute('href')||'';
    if(/^(https?:|mailto:)/i.test(href)){window.open(href,'_blank','noopener,noreferrer');return;}
    if(href.startsWith('#')){a.click();return;}
    try{const from=a.closest('[data-source-path]')?.dataset.sourcePath||state.doc.path,resolved=await api('api/resolve?from='+param(from)+'&target='+param(decode(href)));
      window.open(location.pathname+'#read='+param(resolved.path)+(resolved.fragment?'&h='+param(resolved.fragment):''),'_blank','noopener');}catch(error){report(error);}
  },
};
function onLink(run){const a=focusedLink();if(!a){toast('Move to a link with ]l or Tab first.');return;}run(a);}
visual=installVisual({hideTools:()=>hidePanel('selection-tools'),state,keys,reading:{geometry:()=>reading.geometry(),reveal:(range,animate)=>reading.reveal(range,animate)},scrollToPosition,notify,captureSelection,createAnnotation,annotate,speak:()=>speech.send('selection'),registers,quickfix,links:linkActions,jumps,report});
/** Elements in document order around the reading place: the next one after it, or the last one before it. */
function stepThrough(list,delta,current,count=1){
  if(!list.length)return null;let index=current?list.indexOf(current):-1;
  if(index<0){const place=readingPlace()?.block;if(!place)return delta>0?list[0]:null;
    const after=list.findIndex(el=>{const p=place.compareDocumentPosition(el);return p&Node.DOCUMENT_POSITION_FOLLOWING||p&Node.DOCUMENT_POSITION_CONTAINED_BY||el===place;});
    index=delta>0?(after<0?list.length:after)-1:(after<0?list.length:after);}
  return list[index+delta*Math.max(1,count)]??null;
}
const rangeOf=el=>{const range=document.createRange();range.selectNode(el);return range;};
function flashBlock(el){el.classList.remove('change-target');void el.offsetWidth;el.classList.add('change-target');setTimeout(()=>el.classList.remove('change-target'),1800);}
/** ]c [c ]x [x: margin threads in reading order; the pin takes focus, so Enter opens the thread. */
function stepThread(delta,{count,unread=false}={}){
  if(!state.ranges.length){toast('No margin threads in this document.');return;}
  const ordered=[...state.ranges].sort((a,b)=>a.range.compareBoundaryPoints(Range.START_TO_START,b.range)).filter(entry=>!unread||threadUnread(entry.thread.id));
  if(!ordered.length){toast('No unread margin threads here.');return;}
  const marker=entry=>{const pin=article().querySelector(`[data-thread="${CSS.escape(entry.thread.id)}"]`);return pin;};
  const anchors=ordered.map(entry=>{const node=entry.range.startContainer;return node.nodeType===1?node:node.parentElement;});
  const current=ordered.findIndex(entry=>entry.thread.id===state.threadCursor);
  let next;if(current>=0)next=ordered[current+delta*Math.max(1,count||1)];else{const el=stepThrough(anchors,delta,null,count);next=el?ordered[anchors.indexOf(el)]:null;}
  if(!next){toast(delta>0?'No more margin threads after this one.':'No margin threads before this one.');return;}
  jumps.record();state.threadCursor=next.thread.id;moveToRange(next.range);visual.flash(next.range);
  requestAnimationFrame(()=>requestAnimationFrame(()=>{positionPins();const pin=marker(next);if(pin&&!pin.hidden)pin.focus({preventScroll:true});}));
}
/** ]f [f figures (images, diagrams, tables); ]l [l links written in the document. */
const figures=()=>[...article().querySelectorAll('figure,img,table')].filter(el=>!el.closest('.document-embed,[data-reader-decoration]')&&!el.parentElement.closest('figure'));
const docLinks=()=>[...article().querySelectorAll('a[href]')].filter(a=>!a.closest('[data-reader-decoration],.annotation-pin,.embed-note')&&a.getAttribute('href'));
function stepFigure(delta,{count}){
  const list=figures();if(!list.length){toast('No figures, images or tables in this document.');return;}
  const current=state.figureCursor?.isConnected&&list.includes(state.figureCursor)?state.figureCursor:null;
  const next=stepThrough(list,delta,current,count);if(!next){toast(delta>0?'No more figures after this one.':'No figures before this one.');return;}
  jumps.record();state.figureCursor=next;moveToRange(rangeOf(next));flashBlock(next);
  const focusable=next.matches('[tabindex]')?next:next.querySelector('[tabindex]');focusable?.focus({preventScroll:true});
}
function stepLink(delta,{count}){
  const list=docLinks();if(!list.length){toast('No links in this document.');return;}
  const next=stepThrough(list,delta,focusedLink(),count);if(!next){toast(delta>0?'No more links after this one.':'No links before this one.');return;}
  next.focus({preventScroll:true});const range=document.createRange();range.selectNodeContents(next);moveToRange(range);
}
function seekEdge(end){jumps.record();if(reading.hasBook()){reading.seek(end?1:0);return;}scrollToPosition(end?document.documentElement.scrollHeight:0);placeKeeper.edge(end,motion());}
const R='Reading',L='Leader: Space or comma',H='Homepage',S='Search page',M='Marks and jumps',Q='Lists',P='In panels',W='Split view: Ctrl w or Space W',X='Scratch pad';
keys.group('<Space>,','more');
keys.prefix('<C-w>',{label:'WINDOW'});
keys.order([R,'Selecting (v, V)',M,Q,L,W,X,H,S,P]);
/** In a split pane, the shell owns the queue, chat and help: the pane forwards those keys. */
/** The raw bytes of the open current document or inbox preview, in a new tab; a historical view has no raw route. */
/** Copy the file's exact bytes as text. The ClipboardItem takes a promise so Safari keeps the click's activation across the fetch. */
async function copySource(doc){
  const text=()=>fetch(doc.file_url).then(r=>{if(!r.ok)throw new Error('The source file could not be read ('+r.status+').');return r.text();});
  try{
    if(window.ClipboardItem&&navigator.clipboard?.write)await navigator.clipboard.write([new ClipboardItem({'text/plain':text().then(t=>new Blob([t],{type:'text/plain'}))})]);
    else await navigator.clipboard.writeText(await text());
    toast('Copied the raw source.');
  }catch(error){report(error);}
}
const openSource=()=>{const doc=state.doc;if(!doc?.file_url||doc.historical){toast(doc?.historical?'The raw source is the current file; open it first.':'Open a document to see its raw source.');return;}window.open(doc.file_url,'_blank','noopener,noreferrer');};
const inShell=(key,run)=>()=>{if(pane){pane.post({type:'window-key',key,shell:true});return;}run();};
keys.map(
  // Global: works even while writing.
  {mode:['normal','visual'],keys:'<F10>',global:true,run(){keys.clear();if(visual.active())visual.exit();if(!state.themeEditorOpen)closeContext();setThemeEditorOpen(!state.themeEditorOpen);}},
  // Leader, in the order the status line lists it.
  {keys:'<Space>/',run:()=>openSearch(),hint:'search',group:L,help:'Search every passage: exact words or meaning'},
  {keys:'<Space>,e',run:togglePicker,hint:'files',group:L},
  {keys:'<Space>e',run:togglePicker,hint:'files',group:L,display:'Space e / Space , e',help:'Toggle the File Explorer column'},
  {keys:'<Space>h',run:()=>navigate(null),hint:'home',group:L,help:'Return to your homepage'},
  {keys:'<Space>r',run:inShell('r',()=>queue.toggle()),hint:'queue',group:L,help:'Reading queue: Up next and History (`Tab` switches)'},
  {keys:'<Space>n',run:inShell('n',()=>queue.next()),hint:'next',group:L,help:'Open the next document in your queue'},
  {keys:'<Space>t',run:()=>openThreadList(),hint:'threads',group:L,help:'Open passage discussions'},
  {keys:'<Space>T',run:quickTheme,hint:'themes',group:L,display:'Space Shift+T',help:'Switch themes from the footer; changes apply and save immediately'},
  {keys:'<Space>c',run:()=>prose.press(),hint:'colors',group:L,help:'Prose colors: Off, Subtle, Clear, Vivid, in turn, for this document'},
  {keys:'<Space>x',run:()=>quiz.open(),hint:'quiz',group:L,help:'Test yourself on this article; every question links to its evidence'},
  {keys:'<Space>a',run:()=>writingPrompts.open(),hint:'write about',group:L,help:'A voice asks a question; answer in Scratch'},
  {keys:'<Space>m',run:inShell('m',()=>toggleChat()),hint:'chat',group:L,help:'Chat with the voices about this document; `@` chooses who answers, `r` on a focused voice message replies to it, `Ctrl r` `a` pastes register a'},
  {keys:'<Space>o',run:()=>outline.toggle(),hint:'outline',group:L,help:'Show or hide the document outline'},
  {keys:'<Space>s',run:()=>speech.openMenu(),hint:'speak',group:L,help:'Send to AI-TTS: the whole article, from here, or the selection'},
  {keys:'<Space>u',run:()=>openSource(),hint:'source',group:L,help:'Open the raw source file in a new tab (also the Source link under the title)'},
  {keys:'<Space>p',run:()=>openSettings(),hint:'settings',group:L,help:'Settings, in Reader Admin (the footer’s Backstage and `:backstage` open its Overview)'},
  {keys:'<Space>v',run:()=>openEditions(),hint:'versions',group:L,help:'Versions: every edition and its history. In the timeline, `j` `k` move, `Enter` opens, `c` on two versions compares them'},
  {keys:'<Space>d',run:()=>changesShortcut(),hint:'changes',group:L,help:'What changed since you read it, or against the newer version'},
  {keys:'<Space>g',run:()=>toggleArt(),hint:'art',group:L,help:'Article art: show or hide the open article’s art (or Generate art when it has none)'},
  {keys:'<Space>G',run:()=>focusShownArt(),group:L,help:'Focus on the art full screen, with Regenerate this (Esc returns)'},
  {keys:'<Space>z',run:()=>{closeContext();reading.toggleZen();},group:L,help:'Hide or reveal the reading chrome'},
  {keys:'<Space>w',run:()=>navigate(SCRATCH+'='+crypto.randomUUID()),hint:'scratch',group:L,help:'Scratch pad: a new Markdown buffer with Vim keys and a live preview (see Scratch pad below)'},
  {keys:'<Space>W',run:()=>{keys.feed('<C-w>');},hint:'window',group:L,display:'Space W',help:'The window prefix, as `Ctrl w` (for browsers that keep Ctrl W)'},
  {keys:'<Space>?',run:inShell('?',()=>openHelp()),group:L,help:'This map of keys'},
  {keys:'<Space>,t',run:theme,hint:'theme editor',group:L,display:'Space , t / F10',help:'Open or close the Theme Editor'},
  // A selection made with the mouse or the shift keys: show its toolbar.
  {keys:'a',when:event=>!event?.target.closest?.('a,button,summary')&&getSelection()?.isCollapsed===false&&!!article()?.contains(getSelection().anchorNode),run(){captureSelection();$('#selection-tools button')?.focus({preventScroll:true});},group:R,display:'a / Enter',help:'With a passage selected, show the Highlight / Comment / Warn toolbar'},
  {keys:'<CR>',when:event=>!event?.target.closest?.('a,button,summary')&&getSelection()?.isCollapsed===false&&!!article()?.contains(getSelection().anchorNode),run(){captureSelection();$('#selection-tools button')?.focus({preventScroll:true});}},
  // Paging, before the per-view keys so they work everywhere.
  ...['<C-d>','<C-u>','<C-f>','<C-b>'].map(key=>({keys:key,run(){const down=key==='<C-d>'||key==='<C-f>',half=key==='<C-d>'||key==='<C-u>';if(reading.hasBook())reading.turn(down?1:-1);else scrollToPosition(scrollY+innerHeight*(down?1:-1)*(half?.5:.9));},
    ...(key==='<C-d>'?{group:R,display:'Ctrl d / Ctrl u',help:'Half a page down / up (a spread in two-page reading)'}:key==='<C-f>'?{group:R,display:'Ctrl f / Ctrl b',help:'A page down / up'}:{})})),
  // The search page's own keys come first while it is shown.
  ...['j','k','<Down>','<Up>','J','K','<CR>','o','q','/'].map(key=>({keys:key,when:()=>state.view==='search',run:({event})=>search.key(event),
    ...(key==='j'?{group:S,display:'j k / J K',help:'On Search: next / previous passage, or work; `Enter` opens it, `o` in a new tab, `q` queues it, `/` returns to the query'}:{})})),
  // The homepage issue.
  {keys:'j',when:homepage,run:({count})=>movePiece(Math.max(1,count)),group:H,display:'j k',help:'Move between the issue’s pieces'},
  {keys:'k',when:homepage,run:({count})=>movePiece(-Math.max(1,count))},
  {keys:'gc',when:()=>state.view==='issue',run(){const cover=$('[data-cover]');if(cover){cover.focus({preventScroll:true});scrollToPosition(0);}},group:H,display:'g c',help:'Go to the cover story'},
  {keys:']',when:homepage,run:()=>stepIssue(1),group:H,display:'[ / ]',help:'Previous / next issue'},
  {keys:'[',when:homepage,run:()=>stepIssue(-1)},
  // Reading.
  ...['j','k','h','l'].map(key=>({keys:key,hint:['j','l'].includes(key)?'Next spread':'Previous spread',when:()=>reading.hasBook(),run:({count})=>{for(let i=0;i<Math.max(1,count);i++)reading.turn(['j','l'].includes(key)?1:-1);}})),
  {keys:'j',hint:'Scroll down',run:({count})=>scrollBy(85,count),group:R,display:'j k',help:'Scroll down / up; turn spreads in two-page mode; counts work (`5j`)'},
  {keys:'k',hint:'Scroll up',run:({count})=>scrollBy(-85,count)},
  {keys:'gg',hint:'Go to top',run:()=>seekEdge(false),group:R,display:'g g / G',help:'Beginning / end'},
  {keys:'G',hint:'Go to end',run:()=>seekEdge(true)},
  {keys:']]',when:()=>!homepage(),run:({count})=>{jumps.record();for(let i=0;i<Math.max(1,count);i++)outline.jump(1);},group:R,display:'] ] / [ [',help:'Next heading / start of this or the previous section'},
  {keys:'[[',hint:"Previous heading",when:()=>!homepage(),run:({count})=>{jumps.record();for(let i=0;i<Math.max(1,count);i++)outline.jump(-1);}},
  {keys:']c',hint:"Next margin thread",when:inDoc,run:c=>stepThread(1,c),group:R,display:'] c / [ c',help:'Next / previous margin thread; `Enter` on its mark opens it'},
  {keys:'[c',hint:"Previous margin thread",when:inDoc,run:c=>stepThread(-1,c)},
  {keys:']x',hint:"Next unread thread",when:inDoc,run:c=>stepThread(1,{...c,unread:true}),group:R,display:'] x / [ x',help:'Next / previous unread margin thread'},
  {keys:'[x',hint:"Previous unread thread",when:inDoc,run:c=>stepThread(-1,{...c,unread:true})},
  {keys:']f',hint:"Next figure",when:inDoc,run:c=>stepFigure(1,c),group:R,display:'] f / [ f',help:'Next / previous figure, image or table'},
  {keys:'[f',hint:"Previous figure",when:inDoc,run:c=>stepFigure(-1,c)},
  {keys:']l',hint:"Next link",when:inDoc,run:c=>stepLink(1,c),group:R,display:'] l / [ l',help:'Next / previous link in the document; its preview opens'},
  {keys:'[l',hint:"Previous link",when:inDoc,run:c=>stepLink(-1,c)},
  {keys:'K',when:inDoc,run:()=>onLink(linkActions.preview),group:R,display:'K / g f / g x',help:'On a focused link: show its preview / follow it / open it in a new tab'},
  {keys:'gf',hint:'Follow link',when:inDoc,run:()=>onLink(linkActions.follow)},
  {keys:'gx',hint:'Open link in new tab',when:inDoc,run:()=>onLink(linkActions.external)},
  {keys:'gd',when:inDoc,run:()=>visual.firstUse(),group:R,display:'g d',help:'First use of the term you found with `/` (in VISUAL, of the word under the cursor)'},
  {keys:'%',when:inDoc,run:({count})=>{if(count){jumps.record();reading.seek(Math.min(100,count)/100);}else visual.footnote();},group:R,display:'% / 50 %',help:'Footnote reference ↔ its note; with a count, that percent of the document'},
  {keys:'zz',when:inDoc,run:()=>visual.align('middle'),group:R,display:'z z / z t / z b',help:'Put the current place (find match, jump or cursor) in the middle / at the top / at the bottom of the window'},
  {keys:'zt',hint:"Align at top",when:inDoc,run:()=>visual.align('top')},
  {keys:'zb',hint:"Align at bottom",when:inDoc,run:()=>visual.align('bottom')},
  {keys:'/',run:()=>openFind(),group:R,help:'Find inside the open document'},
  {keys:'n',run:({count})=>{jumps.record();nextFind(Math.max(1,count));},group:R,display:'n / N',help:'Next / previous occurrence, including a search’s matches'},
  {keys:'N',hint:"Previous match",run:({count})=>{jumps.record();nextFind(-Math.max(1,count));}},
  {keys:'q',run({event}){const offered=event?.target.closest?.('[data-path]');if(offered?.dataset.path?.startsWith('library/'))queue.add(offered.dataset.path);else toast('Press q on a document in a list, or on a Read next item, to queue it.');},group:R,help:'Add the focused document (Read next, files, home lists) to your queue'},
  {keys:'h',hint:"Back in reading history",when:()=>state.cursor>0,run:()=>goBack(),group:R,display:'h l',help:'Reading history; previous / next spread in two-page mode'},
  {keys:'l',hint:"Forward in reading history",when:()=>state.cursor<state.visits.length-1,run(){followVisit(state.visits[++state.cursor]);}},
  {keys:'?',run:inShell('?',()=>openHelp()),group:R,help:'This map of keys'},
  {keys:':',run:()=>keys.openLine(),group:R,help:'Type a command in the status line (see Command line below)'},
  // Marks, jumps and lists.
  {keys:'B',run:()=>namedBookmarks.add(),group:M,help:'Bookmark this block'},
  {keys:'m{a-z}',run:({args})=>marks.set(args[0]),group:M,display:'m a–z',help:'Mark your place in this edition'},
  {keys:"'{mark}",run:({args})=>marks.jump(args[0]),group:M,display:"' a–z / ' '",help:'Return to a mark; `\'` `\'` returns to where you were before the last jump'},
  {keys:'<C-o>',run:({count})=>jumps.back(count),group:M,display:'Ctrl o / Ctrl i',help:'Back / forward through the places you jumped from, across documents'},
  {keys:'<C-i>',hint:"Next jump",run:({count})=>jumps.forward(count)},
  {keys:']q',when:()=>quickfix.active(),run:({count})=>quickfix.step(1,count),group:Q,display:'] q / [ q',help:'Next / previous location in the list (:grep, more like this)'},
  {keys:'[q',hint:"Previous location",when:()=>quickfix.active(),run:({count})=>quickfix.step(-1,count)},
  // Keys that panels and pages handle themselves, listed here so the help is complete.
  {keys:'',group:R,display:'Escape',help:'Return your attention to the page; in VISUAL or the command line, one step back toward NORMAL'},
  {keys:'',group:P,display:'Tab Enter',help:'On a diagram: open it full size'},
  {keys:'',group:P,display:'← → / ↑ ↓ / Enter',help:'On a focused article shape (`g c` then `Tab` on the homepage, or after `Space g`): passages / related works / open'},
  {keys:'',group:P,display:'j k',help:'In Files, the queue, versions, margins, lists and the Activity transcript: next / previous item; `Enter` opens it'},
  {keys:'',group:P,display:'h l / q',help:'In Files: close / open folders; queue the focused document'},
  {keys:'',group:P,display:'J K / x / p',help:'In the queue: reorder, remove, pin'},
  {keys:'',group:P,display:'Ctrl r a',help:'In a reply, comment or chat box, or the scratch pad in insert mode: paste register a (or `"`) as a quoted citation'},
  // Split view (RW-32): Ctrl-w, or Space W, then one key. A pane forwards them to the shell, which owns the layout.
  ...[['v','side by side','Split the window side by side / stacked (up to four panes); the new pane opens the file picker, `Esc` keeps the document','v / s'],['s','stacked'],
    ['w','next','Next / previous pane','w / W'],['W'],['h','left','The pane to the left, below, above, right','h / j / k / l'],['j','below'],['k','above'],['l','right'],
    ['x','swap','Swap with the next pane / equal sizes','x / ='],['=','equal'],['o','only','Keep only this pane / close it','o / q'],['q','close'],
    ['f','link','Open the focused link in the other pane (or Shift-click a link)','f']].flatMap(([key,hint,help,display])=>{
      return [{keys:'<C-w>'+key,run:()=>windowCommand(key),hint,group:W,...(help?{help,display:display.split(' / ').map(part=>'Ctrl w '+part).join(' / ')}:{})}];
    }),
  // The scratch pad's editor handles its own keys (CodeMirror Vim); listed here so the help is complete.
  {keys:'',group:X,display:'i / Esc Esc',help:'Insert; `Esc` back to normal, a second `Esc` leaves the editor'},
  {keys:'',group:X,display:':w / :write vault',help:'Keep the draft on this device / save it to the vault as your own writing'},
  {keys:'',group:X,display:':preview / :drafts',help:'Side by side, Source or Preview layout / the Drafts panel'},
  {keys:'',group:X,display:':cite / Ctrl r a',help:'Quote your last selection / register a (in insert mode) as a cited block'},
  {keys:'',group:X,display:':enew / :e scratch',help:'A new buffer / the latest draft (`:e scratch=<id>` a given one); these also work from the page command line'},
);
// Ctrl-r {register} in a writing box pastes the citation; the queue panel's keys come before the table.
let pasteInto=null;
keys.intercept(event=>queue?.handleKey(event));
// After Ctrl-w, Ctrl held for the second key works too (Ctrl-w Ctrl-v, Ctrl-w Ctrl-w), as in Vim.
keys.intercept(event=>{
  if(keys.pending().keys[0]!=='<C-w>'||!event.ctrlKey||event.metaKey||event.altKey||!/^[a-z]$/.test(event.key))return false;
  event.preventDefault();keys.feed(event.key,event);return true;
});
// While split, the shell keeps only the leader, ?, : and Ctrl keys; any other key returns focus to the focused pane.
keys.intercept(event=>{
  if(!split?.active()||event.ctrlKey||event.metaKey||event.altKey||typing(event)||keys.mode()!=='normal'||keys.pending().keys.length)return false;
  if([' ',',','?',':','Escape','F10','Shift','Control','Alt','Meta','CapsLock'].includes(event.key))return false;
  if($('#picker')||$('#queue-panel')||chatOpen()||modalOpen())return false;
  event.preventDefault();split.refocus();return true;
});
keys.intercept(event=>{
  if(['Shift','Control','Alt','Meta','CapsLock'].includes(event.key))return false;
  if(pasteInto){const target=pasteInto;pasteInto=null;setStatus({pending:''});
    if(event.target===target&&/^[a-z"]$/.test(event.key)&&!event.ctrlKey&&!event.metaKey){event.preventDefault();registers.paste(event.key,target);return true;}
    if(event.key==='Escape'){event.preventDefault();return true;}return false;}
  if(event.ctrlKey&&!event.metaKey&&!event.altKey&&event.key==='r'&&event.target.matches?.('textarea')){event.preventDefault();keys.clear();pasteInto=event.target;setStatus({pending:'Ctrl r'});return true;}
  return false;
});
// Reader Admin is a page of controls: Space on a focused button, checkbox, switch, tab or select activates it, as it
// does anywhere on the web, instead of starting the leader (links, headings and the page still take Space p).
const ADMIN_CONTROL='button,summary,[role=button],[role=checkbox],[role=radio],[role=switch],[role=tab],[role=combobox],[role=menuitem],[role=option]';
keys.intercept(event=>event.key===' '&&state.view==='admin'&&!keys.pending().keys.length&&!event.ctrlKey&&!event.metaKey&&!event.altKey&&!!event.target.closest?.('#reader-admin')&&!!event.target.closest?.(ADMIN_CONTROL));
document.addEventListener('keydown',event=>keys.handle(event));
// Read-only introspection of the table (tests, extensions): every mapped sequence and command.
Object.defineProperty(window,'readerKeymap',{value:Object.freeze({listed:()=>keys.listed(),commands:()=>keys.commands()})});
// Commands for the `:` line. Each maps to an existing action; features add theirs with keys.command().
const prefixed=(list,typed)=>list.filter(item=>item.startsWith(typed));
const JOBS={search:'search',keywords:'search-keyword',browse:'browse',catalog:'catalog',links:'links'};
const SPEAK={article:'article',here:'from',from:'from',selection:'selection'};
/** A document route for a fuzzy name, as :open finds it; null (with a toast) when nothing matches. */
async function fuzzyRoute(text){
  const draft=SCRATCH_ROUTE.exec(text);if(draft)return draft[1]?'#scratch='+draft[1].toLowerCase():'#scratch';
  const known=state.data?.works.find(w=>w.primary===text);if(known)return '#read='+param(known.primary);
  const {results}=await api('api/search?q='+param(text)+'&mode=fuzzy&participant='+param(state.prefs.participant));
  if(!results?.length){toast(`No document matches “${text}”.`);return null;}
  return '#read='+param(results[0].path||results[0].primary);
}
const SCRATCH_ROUTE=/^scratch(?:=([0-9a-f-]{36}))?$/i;
async function openFuzzy(text){
  if(!text){openPicker('all');return;}
  // :e scratch opens the latest scratch draft; :e scratch=<id> a given one.
  const draft=SCRATCH_ROUTE.exec(text);if(draft){navigate(draft[1]?SCRATCH+'='+draft[1].toLowerCase():SCRATCH);return;}
  const known=state.data?.works.find(w=>w.primary===text);if(known){navigate(known.primary);return;}
  const {results}=await api('api/search?q='+param(text)+'&mode=fuzzy&participant='+param(state.prefs.participant));
  if(!results?.length){toast(`No document matches “${text}”.`);return;}
  navigate(results[0].path||results[0].primary);
}
/** Tab completion for a document name (:open, :vsplit). */
async function completeDocument(typed){if(!typed.trim())return (state.data?.recent||[]).slice(0,12).map(w=>({value:w.primary,label:w.title}));try{const {results}=await api('api/search?q='+param(typed)+'&mode=fuzzy&participant='+param(state.prefs.participant));return results.slice(0,12).map(w=>({value:w.path||w.primary,label:w.title}));}catch{return [];}}
keys.command({name:'open',aliases:['e','edit'],args:'<document>',help:'Open a document by fuzzy title, author or path (`:e scratch` the scratch pad); without a name, the stacks',
  complete:completeDocument,
  run:openFuzzy});
keys.command({name:'shape',help:'Data view: show or hide the open article’s shape (its passages through meaning-space)',run:()=>toggleShape()});
keys.command({name:'art',help:'Show or hide the open article’s art, as `Space g`',run:()=>toggleArt()});
keys.command({name:'art-focus',help:'Focus on the art full screen (Esc returns), as `Space G`',run:()=>focusShownArt()});
keys.command({name:'generate-art',help:'Commission new art for the open article (a background job; the current art is kept)',run:()=>{if(state.doc&&TEXTUAL.test(state.doc.path)&&!state.doc.preview)commissionArt(state.doc.path);else toast('Open a Markdown or text article to make art for it.');}});
keys.command({name:'write-about',help:'Ask for a writing prompt about this article',run:()=>writingPrompts.open()});
keys.command({name:'quiz',help:'Take a source-anchored quiz on this article',run:()=>quiz.open()});
keys.command({name:'enew',help:'A new scratch pad buffer',run:()=>navigate(SCRATCH+'='+crypto.randomUUID())});
const SPLIT_DIRS={vsplit:['row','v'],split:['col','s']};
for(const [name,[dir,key]] of Object.entries(SPLIT_DIRS))keys.command({name,aliases:name==='vsplit'?['vs','vsp']:['sp'],args:'[document]',
  help:name==='vsplit'?'Split the window side by side; with a document, open it in the new pane':'Split the window stacked; with a document, open it in the new pane',
  complete:completeDocument,
  async run(text){
    if(!text){windowCommand(key);return;}
    const route=await fuzzyRoute(text);if(!route)return;
    if(pane){pane.post({type:'window-key',key,route});return;}
    if(split.active())split.split(dir,{route,picker:false});else split.start(dir,cleanRoute(location.hash),{route}).catch(report);
  }});
const SCROLLBIND={scrollbind:true,scb:true,noscrollbind:false,noscb:false,'scrollbind!':'toggle','scb!':'toggle','invscrollbind':'toggle'};
keys.command({name:'set',args:'[scrollbind|noscrollbind]',help:'`:set scrollbind` scrolls the focused pane with its neighbor, `:set noscrollbind` stops; without an option, Settings',
  complete:typed=>prefixed(['scrollbind','noscrollbind','scrollbind!'],typed),
  run(text){
    if(!text){openSettings();return;}
    if(!(text in SCROLLBIND)){toast(`Unknown option: ${text}. Try :set scrollbind or :set noscrollbind.`);return;}
    const value=SCROLLBIND[text],key=value==='toggle'?'scrollbind!':value?'scrollbind':'noscrollbind';
    if(pane){pane.post({type:'window-key',key});return;}
    if(!split.active()){toast('There is one pane. :vsplit or Ctrl-w v splits the window.');return;}
    split.command(key);
  }});
keys.command({name:'theme',aliases:['colorscheme'],args:'<id>',help:'Switch the theme, for example `:theme paper`',
  complete:typed=>prefixed([...new Set([...THEMES,...themeCache.ids])].sort(),typed),
  run(id){if(!id){toast('The theme is '+state.prefs.theme+'.');return;}if(!knownTheme(id)){const near=keysClosest(id,[...THEMES,...themeCache.ids]);toast(`No theme called ${id}.`+(near?` Did you mean ${near}?`:''));return;}useTheme(id);}});
keys.command({name:'themes',help:'Open the quick theme picker',run:quickTheme});
keys.command({name:'layout',args:'scroll|spread',help:'Continuous or two-page reading',complete:typed=>prefixed(['scroll','spread'],typed),
  run(mode){if(!['scroll','spread'].includes(mode)){toast('Use :layout scroll or :layout spread.');return;}if(state.prefs.layout!==mode)reading.swapLayout();}});
keys.command({name:'speak',args:'[article|here|selection]',help:'Send to AI-TTS: the whole article, from here, or the selection; without a scope, the menu',complete:typed=>prefixed(['article','here','selection'],typed),
  run(scope){if(!scope){speech.openMenu();return;}if(!SPEAK[scope]){toast('Use :speak article, here or selection.');return;}if(SPEAK[scope]==='selection'&&visual.active()){visual.speak();return;}speech.send(SPEAK[scope]);}});
keys.command({name:'rebuild',args:'search|keywords|browse|catalog|links',help:'Rebuild an index, as in Reader Admin › Indexes',complete:typed=>prefixed(Object.keys(JOBS),typed),
  run(kind){if(!JOBS[kind]){toast('Rebuild what? search, keywords, browse, catalog or links.');return;}startJob(JOBS[kind]);}});
keys.command({name:'check',help:'Check whether the indexes are fresh',run:()=>startJob('check')});
keys.command({name:'changes',aliases:['diff'],help:'What changed since you read it, or against the newer version',run:()=>changesShortcut()});
keys.command({name:'versions',aliases:['editions','edition'],help:'Every edition of this document and its history',run:()=>openEditions()});
keys.command({name:'outline',aliases:['toc'],help:'Show or hide the document outline',run:()=>outline.toggle()});
keys.command({name:'chat',help:'Chat with the voices about this document',run:()=>{if(!chatOpen())toggleChat();}});
keys.command({name:'threads',aliases:['margins'],help:'This document’s margin threads',run:()=>openThreadList()});
keys.command({name:'queue',help:'Your reading queue',run:()=>queue.toggle()});
keys.command({name:'next',help:'The next document in your queue',run:()=>queue.next()});
keys.command({name:'home',help:'Your homepage',run:()=>navigate(null)});
keys.command({name:'files',aliases:['ls'],help:'Open the File Explorer column',run:()=>openPicker('all')});
keys.command({name:'search',args:'[words]',help:'Search every passage; with words, search for them',run(text){if(!text){openSearch();return;}location.hash='#search='+param(new URLSearchParams({q:text.slice(0,1000)}).toString());}});
keys.command({name:'backstage',aliases:['admin'],help:'Reader Admin: its Overview of running work, the inbox and index health',run:()=>openAdmin()});
keys.command({name:'settings',help:'Settings, in Reader Admin',run:()=>openSettings()});
keys.command({name:'zen',help:'Hide or reveal the reading chrome',run:()=>{closeContext();reading.toggleZen();}});
keys.command({name:'colors',help:'Next prose color strength for this document',run:()=>prose.press()});
keys.command({name:'find',args:'<words>',help:'Find inside the open document',run:async text=>{if(!state.doc){toast('Open a document to find in it.');return;}if(!text){openFind();return;}state.findQuery=text;const input=$('#find-query');if(input)input.value=text;await updateFind();if(state.find.length){jumps.record();showFind();}else toast(`“${text}” is not in this document.`);}});
keys.command({name:'nohlsearch',aliases:['noh'],help:'Clear the find highlights',run:()=>clearFind()});
keys.command({name:'grep',args:'<words>',help:'Passages across the library with these words, as a location list (`]q` steps through it)',run:text=>quickfix.grep(text||visual.text())});
keys.command({name:'copen',aliases:['cw','cwindow','clist'],help:'Show the location list',run:()=>panels.open('quickfix')});
keys.command({name:'cclose',help:'Hide the location list',run:()=>panels.close()});
keys.command({name:'cnext',aliases:['cn'],help:'Next location',run:()=>quickfix.step(1)});
keys.command({name:'cprev',aliases:['cp','cprevious'],help:'Previous location',run:()=>quickfix.step(-1)});
keys.command({name:'cclear',help:'Empty the location list',run:()=>quickfix.clear()});
keys.command({name:'bookmark',args:'[label]',help:'Bookmark this block',run:label=>namedBookmarks.add(label)});
keys.command({name:'bookmarkdoc',args:'[label]',help:'Bookmark the whole document',run:label=>namedBookmarks.add(label,true)});
keys.command({name:'bookmarks',help:'Open, rename or delete a bookmark here',run:()=>namedBookmarks.show()});
keys.command({name:'marks',help:'Your marks, in this document first',run:()=>panels.open('marks')});
keys.command({name:'registers',aliases:['reg','display','di'],help:'What you have yanked, with citations',run:()=>panels.open('registers')});
keys.command({name:'guide',help:'Open the built-in Reader Guide',run:()=>navigate(':guide/index.md')});
keys.command({name:'help',aliases:['h'],args:'[command]',help:'This map; `:help grep` jumps to a command',complete:typed=>prefixed(keys.commands(),typed),run:topic=>openHelp(topic)});
const tutor=createTutor({keys,openHelp,hasDoc:()=>!!state.doc});
keys.command({name:'tutor',help:'Open the interactive keyboard lesson',run:()=>tutor.open()});
// The key map's surroundings; keys.renderHelp() writes the generated lists into #help-keys.
const HELP_INTRO='Space is your leader. Comma works too. <kbd>v</kbd> selects from the keyboard and <kbd>:</kbd> takes a command. No commands run while you’re writing.';
const HELP_NOTE='Hover over or Tab to a library link to preview it; Escape closes the preview. Each article ends with the documents that link to it. Select a passage to highlight, comment, or leave a warning. Click a passage’s margin mark or a pip on the progress rail to open its thread. The footer switches between continuous and two-page reading. On narrow screens, pages appear one at a time. Your place is saved automatically for this participant and edition. PDF text can be selected and searched; passage annotations currently support Markdown.';
function openHelp(topic=''){
  state.smoother?.paused(true);
  openShellDialog({id:'help',title:'A small map.',closeLabel:'Close keyboard help',className:'w-[min(570px,calc(100vw-2rem))] max-w-none p-6 sm:max-w-none',
    bodyId:'help-body',bodyClassName:'flex flex-col gap-3 pr-1',onClosed:dialogClosed,
    fill:body=>{body.innerHTML=`<p class="text-[13px] leading-snug text-muted-foreground">${HELP_INTRO}</p><a data-button="link sm" href="${guideHome}">Reader Guide</a><div id="help-keys" class="help-keys"></div><p class="quiet">${HELP_NOTE}</p>`;body.querySelector('a[href="'+guideHome+'"]').onclick=e=>{e.preventDefault();navigate(':guide/index.md');};keys.renderHelp();}});
  const row=topic&&$(`#help [data-command="${CSS.escape(topic.replace(/^:/,''))}"]`);
  if(row){row.scrollIntoView({block:'center'});row.classList.add('help-target');setTimeout(()=>row.classList.remove('help-target'),1800);}
}
window.addEventListener('popstate',followLocation);
/** Show what the URL now names (Back, Forward, a typed URL, a #read= link, or Back to Library's new entry). */
function followLocation(){
  // Back into a split layout restores it; Back out of one leaves the split for the earlier single view.
  if(!EMBEDDED&&location.hash.startsWith('#split=')){if(!split.active()){state.view='split';suspendShell().then(()=>split.restore(location.hash));}return;}
  const path=routeFromHash();
  // Forward (or a typed URL) into Admin: remember the view being left (a split layout whole), as navigating there would.
  if(isAdminPath(path)&&state.view!=='admin')rememberLibrary(split?.active()?split.hash():visitHash(state.visits[state.cursor]??null));
  if(split?.active())split.dismiss();
  // Legacy #backstage (and #admin/overview) is shown as the Overview it opens.
  if(isAdminPath(path)&&!EMBEDDED&&location.hash!==adminHash(path))history.replaceState(history.state,'',location.pathname+location.search+adminHash(path));
  // Back, Forward, a typed URL or a #read= link: keep the h / l visit list in step with where the browser went.
  const visit=visitKey(path);
  if(state.visits[state.cursor-1]===visit)state.cursor--;else if(state.visits[state.cursor+1]===visit)state.cursor++;
  else if(state.visits[state.cursor]!==visit){state.visits=state.visits.slice(0,state.cursor+1);state.visits.push(visit);state.cursor++;}
  navigate(path,{record:false,at:passageFromHash(),fragment:routeHeading()});
}
/** One window key (Ctrl-w v s w W h j k l x = o q f, and scrollbind from :set): a pane forwards it to the shell. */
function windowCommand(key){
  if(key==='f'){linkInSplit().catch(report);return;}
  if(pane){pane.post({type:'window-key',key});return;}
  if(split.active()){split.command(key);return;}
  if(key==='v'||key==='s'){startSplit(key==='v'?'row':'col');return;}
  if(['w','W','h','j','k','l','x','=','o','q','scrollbind','noscrollbind','scrollbind!'].includes(key))toast('There is one pane. Ctrl-w v or Ctrl-w s splits the window.');
}
function startSplit(dir){split.start(dir,cleanRoute(location.hash),{picker:true}).catch(report);}
/** Open a route in the other pane (Shift-click, Ctrl-w f), splitting the window first when there is one pane. */
function openInSplit(route){if(!route)return;if(pane){pane.post({type:'open-in-split',route});return;}split.openInSplit(route,cleanRoute(location.hash)).catch(report);}
async function linkInSplit(){
  const link=document.activeElement?.closest?.('a[href],[data-path]');
  if(!link){toast('Focus a link (Tab), then Ctrl-w f opens it in the other pane.');return;}
  if(link.dataset.path){openInSplit('#read='+param(link.dataset.path));return;}
  const href=link.getAttribute('href')||'';
  if(/^(https?:|mailto:)/i.test(href)){toast('Ctrl-w f opens library links; this one leaves Reader.');return;}
  if(href.startsWith('#read=')){openInSplit(cleanRoute(href));return;}
  const from=link.closest('.embedded-content')?.dataset.sourcePath||state.doc?.path;if(!from||href.startsWith('#'))return;
  const resolved=await api('api/resolve?from='+param(from)+'&target='+param(decodeURI(href)));
  openInSplit('#read='+param(resolved.path)+(resolved.fragment?'&h='+param(resolved.fragment):''));
}
// Split view glue ----------------------------------------------------------------------------
const SPLIT=Symbol('split');
/** Empty the single-pane view before a split replaces it: save the place, close panels, drop the document. */
async function suspendShell(){
  ++state.routeId;await reading?.leave();closeContext();clearFind();prose?.detach();await state.pdf?.destroy();state.pdf=null;
  state.smoother?.kill();state.smoother=null;state.doc=null;state.view='split';state.ranges=[];
  for(const name of ['reader-own','reader-other','reader-warning'])CSS.highlights?.delete(name);
  outline?.clear();versions?.reset();versions?.update();clearControlsWithin($('#main'));$('#main').replaceChildren();reading?.prepare();
}
/** The last split closed: the shell becomes that pane's document again. */
async function resumeShell(route){
  history.replaceState({reader:true},'',location.pathname+location.search+(route||''));
  const path=route?routeFromHash():null;state.visits=[visitKey(path)];state.cursor=0;state.view=null;
  await navigate(path,{record:false,fragment:routeHeading()});
}
/** A pane opens a route the shell sent (an open-in-split target, or a document from the shell's panels). */
function openRoute(route){
  history.replaceState(history.state,'',location.pathname+location.search+(route||''));
  const path=route?routeFromHash():null;navigate(path,{fragment:routeHeading()});
}
/** A background pane never takes the keyboard by itself (focus() in a frame would move the window's focus into it). */
function focusMain(){if(!pane||pane.focused())$('#main').focus({preventScroll:true});}
/** Focus the page because something finished on its own (a document rendered, a pane gained focus), not because the
 *  reader asked: never take focus from the command line or a field being typed in, which would close or interrupt it
 *  (#111). */
const typingSomewhere=()=>keys?.mode()==='command'||!!document.activeElement?.matches?.('input,textarea,select,[contenteditable="true"]');
function settleFocus(){if(!typingSomewhere())focusMain();}
function paneFocus(focused,move){
  if(focused&&move&&!modalOpen()&&!typingSomewhere()&&!$('#main').contains(document.activeElement))$('#main').focus({preventScroll:true});
  reading?.paneFocus(focused);
}
let lastPaneDoc='',lastPaneStatus='';
function paneStatus(){
  const status={type:'status',mode:getStatus().mode,position:state.doc?Math.round(reading.progress()*100)+'%':getStatus().position,path:state.doc?.path||(state.view==='admin'?state.adminPath:state.view==='search'?SEARCH:state.view==='section'?SECTION+state.sectionLabel:null)};
  const now=JSON.stringify(status);if(now!==lastPaneStatus){lastPaneStatus=now;pane.post(status);}
  const doc=state.doc,ref=doc?(doc.historical?doc.path+'@'+doc.commit:doc.path):null;
  const message={type:'doc',hash:location.hash,ref,path:doc?.path||null,title:doc?String(doc.metadata?.title||doc.title||''):'',preview:!!doc?.preview,historical:!!doc?.historical};
  const key=JSON.stringify(message);if(key!==lastPaneDoc){lastPaneDoc=key;pane.post(message);}
}
/** While split, the one status bar shows the focused pane: its mode, breadcrumb, place and number. */
function paintSplitStatus(){
  if($('#picker')||modalOpen()||$('#queue-panel')||chatOpen())return false;
  const focused=split.focused();if(!focused)return false;
  // The shell's own keymap state (Ctrl-w, the leader, the command line) comes before the pane's mode.
  const owned=keys.status(),mode=owned?.mode||focused.status?.mode||'NORMAL';
  breadcrumbs.update(focused.status?.path??null);
  setStatus({mode,keys:owned?owned.keys:'<kbd>Ctrl-w w</kbd> next pane <kbd>Ctrl-w v</kbd> <kbd>s</kbd> split <kbd>Ctrl-w q</kbd> close',position:focused.status?.position||'',
    split:{label:`${focused.number}/${focused.count}${focused.bound?' ⇅':''}`,title:`Pane ${focused.number} of ${focused.count}${focused.bound?', scrolling with its neighbor':''}`}});
  return true;
}
// Preserve the edition selection even when two tabs point to the same file.
function visitKey(path){
  return path&&location.hash.startsWith('#read=')&&editionRoute(location.hash,path)?location.hash:path;
}
function visitHash(key){return key?.startsWith('#read=')?key:routeHash(key);}
function followVisit(key){
  const hash=visitHash(key);
  if(key?.startsWith('#read=')){
    history.replaceState({reader:true},'',hash);
    navigate(routeFromHash(),{record:false,fragment:routeHeading()});
  }else{
    history.replaceState({reader:true,path:key},'',hash);
    navigate(key,{record:false});
  }
}
function goBack(){
  if(state.cursor>0){followVisit(state.visits[--state.cursor]);}
  else navigate(null);
}
function openSearch(){if(state.view==='search')search.focus();else navigate(SEARCH);}
window.addEventListener('resize',()=>{clearTimeout(positionPins.timer);positionPins.timer=setTimeout(()=>{refreshScroll();positionPins();},120);});
document.fonts.ready.then(()=>{refreshScroll();positionPins();});
reduced.addEventListener('change',resetScroll);
search=installSearch({api,state,navigate,back:goBack,backstage:()=>openAdmin('indexes'),notify,queue:path=>queue.add(path)});
const breadcrumbs=installBreadcrumbs({render:trail=>setStatus({trail})});
controls=installControls({keyboardAccept:index=>keys.acceptCompletion(index),dockSave:slots=>{state.prefs.mobileDock=slots;savePrefs();controls.update({prefs:{...state.prefs}});},proseSet:value=>prose?.set(value),dockTool:tool=>{if(tool==='speak')speech.openMenu();else if(tool==='chat')toggleChat();else if(tool==='search')openSearch();else if(tool==='outline')outline.toggle();else if(tool==='settings')openSettings();},home:()=>navigate(null),quickfix:()=>panels.open('quickfix'),versions:()=>versions.isOpen()?versions.close():versions.open(),layoutSwap:()=>reading.swapLayout(),backstage:()=>openAdmin(),openFolder:folder=>openPicker('all',folder),statusChanged:()=>reading?.updateStatus(),articleWidthPreview:value=>previewArticleWidth(value),articleWidthCommit:()=>commitArticleWidth(),seek:fraction=>reading.seek(fraction),spread:index=>reading.seekSpread(index),thread:id=>{const hit=state.ranges.find(entry=>entry.thread.id===id);if(hit)moveToRange(hit.range);openThread(id);},theme:()=>{state.prefs.theme=oppositeTheme(state.prefs.theme);document.documentElement.dataset.theme=state.prefs.theme;savePrefs();reading.updateStatus();},save:applyPreferences,error:report,outlineToggle:()=>outline.toggle(),outlineOpen:open=>outline.setOpen(open),outlineGo:index=>outline.go(index),themeEditor:setThemeEditorOpen,themeEditorClosed,api,themesChanged,useTheme,previewFont,chatMarkdown,openPath:path=>navigate(path),chatChanged:()=>reading?.updateStatus(),
  open:path=>navigate(path),libraryChanged:async()=>{await loadLibrary();if(!state.doc){if(state.view==='section')renderSectionPage();else if(state.view==='issue')renderHome();}},
  adminHref:(section,...params)=>adminHash(adminPath(section,...params)),adminGo:(section,...params)=>openAdmin(section,...params),backToLibrary,
  markdown:text=>{const template=document.createElement('template');template.innerHTML=DOMPurify.sanitize(window.markdownit({html:false,linkify:true}).render(text),{USE_PROFILES:{html:true}});decorateCodeBlocks(template.content,{wrap:true,lineNumbers:false});return template.innerHTML;}},state.prefs);
installStatusPriority($('#statusline'));
speech=installSpeech({state,api,reading:{capture:()=>reading.capture(),hasBook:()=>reading.hasBook()},notify,track:trackSpeech,openMenu:options=>{state.smoother?.paused(true);return openSpeakMenu({...options,onClosed:()=>{options.onClosed();dialogClosed();}});},companion:promptCompanion});
prose=installProseColors({setStatus,state,api,notify,companion:promptCompanion});
queue=installQueue({state,api,navigate,notify,needsReader,renderPanel:renderQueuePanel,hidePanel,focusMain:()=>focusMain(),onChange:()=>reading?.updateStatus()});
queue.setCloseOthers(()=>{closeThreadPanel();state.activeThread=null;});
reading=installReading({statusOverride:()=>{const on=!!split?.active();if(!on)setStatus({split:null});return on&&paintSplitStatus();},onStatus:()=>{publishArticleWidth();return pane&&paneStatus();},mayCurl:()=>!pane||pane.focused(),scratchStatus:()=>state.view==='scratch'?scratch?.status():null,controls:{...controls,getStatus,setStatus},updateBreadcrumbs:path=>breadcrumbs.update(path),state,api,toast,openAdmin:()=>openAdmin(),openThread,revealRange:moveToRange,scrollToPosition,savePrefs,reloadDocument:()=>navigate(state.doc.path,{record:false}),positionPins,keyStatus:()=>keys.status()});
outline=installOutline({state,reading,$,controls:{...controls,setStatus},scrollToPosition,savePrefs,notify});
links=installLinks({threadPanel,closeThreadPanel,state,api,reading,navigate,openBackstage:()=>openAdmin('indexes'),renderPreview:renderLinkPreview});
scratch=installScratch({openSaveDialog:openScratchSave,state,api,notify,navigate,mountQuestion:mountScratchQuestion,focusMain:()=>$('#main').focus({preventScroll:true}),updateStatus:()=>reading?.updateStatus(),openChat,savedChanged:()=>readingLogs.clear(),registers:()=>registers,
  // A draft has no file yet: its links resolve from the notebook folder it saves into (the server accepts a folder source).
  renderMarkdown:(container,text)=>renderMarkdown(container,text,'library/notebook/',0)});
quiz=installQuiz({api,document:()=>state.doc,participant:()=>state.prefs.participant,mount:mountQuiz,showEvidence:showQuizEvidence,changed:refreshReadingLog,available:()=>needsReader()?NEEDS_READER:null,toast,mode:open=>{if(open)keys.enter('quiz');else{keys.leave('quiz');focusMain();}reading?.updateStatus();}});
keys.defineMode('quiz',{label:()=> 'QUIZ',hints:()=>'<kbd>Tab</kbd> move <kbd>Enter</kbd> choose <kbd>Esc</kbd> return',escape:()=>quiz.close()});
writingPrompts=installWritingPrompts({api,document:()=>state.doc,participant:()=>state.prefs.participant,mount:mountWritingPrompt,write:(prompt,opening)=>scratch.forPrompt(prompt,opening),showEvidence:showQuizEvidence,available:()=>needsReader()?NEEDS_READER:null,toast,mode:open=>{if(open)keys.enter('writing-prompt');else{keys.leave('writing-prompt');focusMain();}reading?.updateStatus();}});
keys.defineMode('writing-prompt',{label:()=> 'WRITE ABOUT',hints:()=>'<kbd>Tab</kbd> move <kbd>Enter</kbd> choose <kbd>Esc</kbd> return',escape:()=>writingPrompts.close()});
versions=installVersions({setStatus,showPanel,hidePanel,state,api,navigate:ref=>navigate(ref),openCompare:openComparison,openSideBySide:(older,newer)=>{if(pane)pane.post({type:'open-in-split',compare:{a:older,b:newer}});else split.compare(older,newer,cleanRoute(location.hash)).catch(report);},notify,param,onChange:()=>reading?.updateStatus(),renderTimeline:renderVersionsTimeline});
if(EMBEDDED)pane=installPane({open:openRoute,save:()=>reading.save(),onFocus:paneFocus,
  reveal:element=>{if(!reading.hasBook())return false;const range=document.createRange();range.selectNodeContents(element);return reading.reveal(range,false);},
  scrollBy:delta=>{if(Math.abs(delta)>=1)scrollToPosition(scrollY+delta,false);},seek:fraction=>reading.seek(fraction,false),docFraction:()=>reading.progress()});
else{
  split=installSplit({notify,api,param,paint:()=>reading?.updateStatus(),suspend:suspendShell,resume:resumeShell,openAdmin:route=>{const path=adminPathFromHash(route);if(path)navigate(path);}});
  split.setShellCommands({'?':()=>openHelp(),m:toggleChat,r:()=>queue.toggle(),n:()=>queue.next()});
}
// Theme and preference changes made in another pane (or the shell) arrive as a storage event.
function prefsFromStorage(){
  let fresh;try{fresh=JSON.parse(localStorage.getItem('reader.preferences.v1')||'{}');}catch{return;}
  if(!fresh||typeof fresh!=='object')return;
  fresh=layoutPreferences(fresh);
  const relayout=typeof fresh.layout==='string'&&fresh.layout!==state.prefs.layout;
  const rewrap=typeof fresh.articleWidth==='string'&&fresh.articleWidth!==state.prefs.articleWidth;
  state.prefs={...state.prefs,...fresh,participant:state.prefs.participant};
  // A width chosen in another tab or window rewraps this one's article around the reader's line.
  if(rewrap){const kept=readingLine.before();applyArticleWidth();readingLine.after(kept);dispatchEvent(new Event('resize'));}
  // A layout change (continuous or two-page) reopens the document in its new layout, at the same place.
  if(relayout&&state.doc&&!state.doc.preview){const doc=state.doc;reading.save().then(()=>{if(state.doc===doc)navigate(doc.historical?doc.path+'@'+doc.commit:doc.path,{record:false});});}
  if(knownTheme(state.prefs.theme)&&document.documentElement.dataset.theme!==state.prefs.theme){document.documentElement.dataset.theme=state.prefs.theme;controls.update({theme:state.prefs.theme,prefs:{...state.prefs}});}
  reading?.updateStatus();
}
window.addEventListener('storage',event=>{if(event.key==='reader.preferences.v1')prefsFromStorage();else if(event.key==='reader.themes.v2')loadThemes();});
window.addEventListener('reader:prefs',prefsFromStorage);
// A docked panel or a new article width rewraps continuous reading: keep the line at the reading line (22% down) in view.
const readingLine={
  before(){
    const article=$('#article');if(!article||reading?.hasBook()||split?.active())return null;
    const list=[...article.children].filter(el=>!el.classList.contains('annotation-pin')),line=innerHeight*.22;
    let lo=0,hi=list.length-1;if(hi<0)return null;
    while(lo<hi){const mid=(lo+hi)>>1;if(list[mid].getBoundingClientRect().bottom>line)hi=mid;else lo=mid+1;}
    const rect=list[lo].getBoundingClientRect();return {el:list[lo],line,fraction:rect.height?Math.max(0,Math.min(1,(line-rect.top)/rect.height)):0};
  },
  after(kept){
    if(!kept?.el.isConnected)return;const rect=kept.el.getBoundingClientRect(),shift=rect.top+rect.height*kept.fraction-kept.line;
    if(Math.abs(shift)>1)scrollToPosition(scrollY+shift,false,kept.el,kept.fraction);
  }};
installDock(readingLine);
// The footer's slider: articles in continuous reading, on a screen that isn't a phone's, with room to widen. It rewraps
// around the reading line as it moves, one layout a frame, and saves when it lets go.
let widthHold=null,widthFrame=0,widthKey='';
function rewrapArticle(){applyArticleWidth();readingLine.after(widthHold);dispatchEvent(new Event('resize'));}
function previewArticleWidth(value){widthHold??=readingLine.before();state.prefs.articleWidth=value;widthFrame||=requestAnimationFrame(()=>{widthFrame=0;rewrapArticle();});}
function commitArticleWidth(){cancelAnimationFrame(widthFrame);widthFrame=0;rewrapArticle();widthHold=null;savePrefs();controls.update({prefs:{...state.prefs}});publishArticleWidth();}
function publishArticleWidth(){
  const article=$('#article'),shell=article?.closest('.document-shell'),main=$('#main');
  const eligible=!!shell&&typeof state.doc?.text==='string'&&state.doc.kind!=='.pdf'&&!document.body.classList.contains('two-page')&&Math.min(screen.width,screen.height)>=600;
  const key=[eligible,state.doc?.path,main.clientWidth,state.prefs.theme,state.prefs.articleWidth].join('|');
  if(key===widthKey)return;widthKey=key;
  if(!eligible){controls.update({articleWidth:{shown:false,standard:0,max:0}});return;}
  const style=getComputedStyle(shell),room=main.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight);
  // Longhands: the computed font shorthand is empty when the article sets any font feature.
  const face=getComputedStyle(article),probe=document.createElement('span');probe.className='invisible absolute w-[65ch]';Object.assign(probe.style,{fontFamily:face.fontFamily,fontSize:face.fontSize,fontWeight:face.fontWeight,fontStyle:face.fontStyle,fontStretch:face.fontStretch});document.body.append(probe);
  const standard=probe.getBoundingClientRect().width;probe.remove();
  controls.update({articleWidth:{shown:room>640,standard,max:480+Math.floor((room-480)/10)*10}});
}
new ResizeObserver(publishArticleWidth).observe($('#main'));
document.fonts?.ready.then(()=>{widthKey='';publishArticleWidth();});
mountSkeleton($('#main'),'library');
loadThemes();
try{await loadLibrary();
  if(!EMBEDDED&&location.hash.startsWith('#split=')){state.view='split';reading.prepare();await suspendShell();if(split.restore(location.hash))throw SPLIT;history.replaceState(null,'',location.pathname+location.search);}
  if(EMBEDDED&&new URLSearchParams(location.search).has('picker')){const url=new URL(location.href);url.searchParams.delete('picker');history.replaceState(null,'',url);state.pickerAfterBoot=true;}
  let path=routeFromHash();
  // A pane never shows Admin (an old layout may name #backstage); a direct Admin load shows its canonical address.
  if(isAdminPath(path)){if(EMBEDDED){history.replaceState(null,'',location.pathname+location.search);path=null;}else history.replaceState(history.state,'',location.pathname+location.search+adminHash(path));}
  if(path){state.visits=[visitKey(path)];const heading=routeHeading();if(location.hash.startsWith('#read=')&&!editionRoute(location.hash,path))history.replaceState(history.state,'',location.pathname+location.search+routeHash(path,passageFromHash(),heading));await navigate(path,{record:false,at:passageFromHash(),fragment:heading});}else {state.view='issue';reading.prepare();await renderHome();}
  if(state.pickerAfterBoot){state.pickerAfterBoot=false;openPicker();}}
catch(error){if(error!==SPLIT){clearControlsWithin($('#main'));$('#main').innerHTML='<div class="loading-state"><span class="brand-mark">r.</span><h2>The stacks couldn’t open.</h2><p id="load-error"></p></div>';$('#load-error').textContent=error.message;}}
