/* Admin › Indexes: freshness of each rebuildable index, on-demand rebuilds, this server's recent runs and the edition-link
   diagnostics. Design sheet: docs/admin-design/indexes.md. Unreadable maintenance status is shown as unavailable, never
   as a set of empty cards. */
import {useEffect, useState, type ReactNode} from 'react';
import {DatabaseIcon, RefreshCwIcon} from 'lucide-react';
import {Button} from '@/components/ui/button';
import {ButtonGroup} from '@/components/ui/button-group';
import {Spinner} from '@/components/ui/spinner';
import {Table, TableBody, TableCell, TableHead, TableHeader, TableRow} from '@/components/ui/table';
import {StatusBadge, type Tone} from '@/theme/atoms/status-badge';
import {Elapsed, RelativeTime, when} from '@/theme/atoms/time';
import {FactList} from '@/theme/molecules/fact-list';
import {Notice} from '@/theme/molecules/notice';
import {RunRow} from '@/theme/molecules/run-row';
import {EmptyState, LoadingState, Unavailable} from '@/theme/molecules/states';
import {Toolbar} from '@/theme/molecules/toolbar';
import {RunList} from '@/theme/organisms/run-list';
import {StatusCard} from '@/theme/organisms/status-card';
import {Card, CardContent, CardDescription, CardHeader, CardTitle} from '@/components/ui/card';
import {AdminDocHelp as IndexDocHelp} from '../documentation';
import {Tooltip, TooltipContent, TooltipTrigger} from '@/components/ui/tooltip';
import {IndexCharts} from './index-charts';
import {INDEXES, INDEX_OF, STATES, jobOutcome, type Job, type MaintenanceStatus} from '../../backstage';
import {localOnly, needsReader} from '../../static-demo';

type EditionStats={stats:{files:number;families:number;unresolved:number;build_ms?:number;partial:boolean;header_bytes:number};unresolved:{path:string;field:string;value:string}[]};
/** Edition links: families found and the references that could not be resolved (never guessed or repaired). */
export function EditionLinks({api}:{api:(path:string)=>Promise<any>}){
  const [data,setData]=useState<EditionStats|null>(null),[error,setError]=useState<string|null>(null);
  useEffect(()=>{let live=true;api('api/editions/diagnostics').then(d=>{if(live)setData(d);},e=>{if(live)setError(e instanceof Error?e.message:String(e));});return ()=>{live=false;};},[api]);
  return <StatusCard id="edition-links" title={<>Edition links<IndexDocHelp title="Edition links" section="edition-link-diagnostics"/></>} data-state={data?(data.stats.unresolved?'unresolved':'current'):error?'error':'loading'}
    badge={<StatusBadge tone={error?'error':!data?'neutral':data.stats.unresolved?'attention':'ok'} busy={!data&&!error}>{error?'Error':!data?'Loading…':data.stats.unresolved?`${data.stats.unresolved} unresolved`:'All resolved'}</StatusBadge>}>
    {error?<Unavailable what="Edition links" error={error}/>:!data?<LoadingState/>:<>
      <FactList facts={[{label:'Families',value:data.stats.families},{label:'Markdown files',value:data.stats.files},
        {label:'Index built in',value:data.stats.build_ms!==undefined?`${Math.round(data.stats.build_ms)} ms`:null},{label:'Coverage',value:data.stats.partial?'Partial (limits reached)':null}]}/>
      {data.unresolved.length?<Table data-unresolved="">
        <TableHeader><TableRow><TableHead>File</TableHead><TableHead>Field</TableHead><TableHead>Value</TableHead></TableRow></TableHeader>
        <TableBody>{data.unresolved.map(u=><TableRow key={u.path+u.field}><TableCell className="font-mono text-xs whitespace-normal [overflow-wrap:anywhere]">{u.path}</TableCell><TableCell>{u.field}</TableCell><TableCell className="whitespace-normal [overflow-wrap:anywhere]">{u.value}</TableCell></TableRow>)}</TableBody>
      </Table>:null}</>}
  </StatusCard>;
}

type LegacyIndex={format:number;bytes:number;removable:boolean};
/** The retired format 1 index, which Reader no longer reads. Removal is explicit. */
function Legacy({legacy,busy,onRemove}:{legacy:LegacyIndex;busy:boolean;onRemove:()=>void}){
  const mb=Math.max(1,Math.round(legacy.bytes/1e6)).toLocaleString();
  return <Notice data-legacy="retired" title="Old search index" action={<Button data-job="remove-legacy-search" variant="outline" size="xs" disabled={busy} {...localOnly()}
      title="Deletes .reader/search.sqlite3 only. Refused while an index run or another process is using it." onClick={onRemove}>Remove</Button>}>
    Format {legacy.format}, no longer read: {mb} MB.
  </Notice>;
}

const runState=(job:Job)=>job.state;
function RunMeta({job}:{job:Job}){
  return job.state==='running'?<>Started <RelativeTime value={job.started_at}/>{job.progress?<> · {job.progress}</>:null}</>:<><RelativeTime value={job.finished_at}/> · {job.elapsed_seconds} s</>;
}
/** This server's maintenance jobs since it started (the inventory Overview links to). */
export function RecentRuns({status,error}:{status:MaintenanceStatus|null;error:string|null}){
  const running=status?.running,jobs=status?[...(running?[running]:[]),...status.jobs].slice(0,10):[];
  return <StatusCard id="recent-runs" title={<>Recent runs<IndexDocHelp title="Recent runs" section="maintenance-jobs-and-recent-runs"/></>}>
    {jobs.length?<RunList label="Recent runs" runs={jobs} keyOf={job=>job.id+job.state} render={job=><RunRow state={runState(job)} data-job-state={job.state} title={job.label} meta={<RunMeta job={job}/>} outcome={job.state!=='running'?jobOutcome(job):null}/>}/>
      :status?<EmptyState icon={DatabaseIcon} title="No runs yet" description="Rebuilds and checks started here or elsewhere appear as they run."/>
      :error?<Unavailable what="Recent runs" error={error}/>:<LoadingState/>}
  </StatusCard>;
}

function IndexStatus({indexKey,label,tone,active,needsBuild,disabled,onStart}:{indexKey:string;label:string;tone:Tone;active:boolean;needsBuild:boolean;disabled:boolean;onStart:(kind:string)=>void}){
  const index=INDEXES.find(row=>row.key===indexKey)!,action=index.actions[0];
  return !active&&needsBuild&&action?<Tooltip><TooltipTrigger render={<Button variant="outline" size="sm" data-rebuild-status={indexKey} disabled={disabled} {...localOnly()} aria-label={`${action.label}: ${index.title}`} onClick={()=>onStart(action.kind)}/>}><RefreshCwIcon data-icon="inline-start" aria-hidden/>{label}</TooltipTrigger>
    <TooltipContent>{action.label} updates {index.title.toLowerCase()}. {indexKey==='search'?'Includes embeddings and reuses cached results.':'Source documents stay unchanged.'}</TooltipContent></Tooltip>:<StatusBadge tone={tone} busy={active}>{active?'Rebuilding…':label}</StatusBadge>;
}

export function IndexesPage({status,error,onStart,editions}:{status:MaintenanceStatus|null;error:string|null;onStart:(kind:string)=>void;editions?:ReactNode}){
  const [selected,setSelected]=useState('search');
  const running=status?.running,busy=!!running||!!status?.checking,local=needsReader();
  const unavailable=!status&&!!error,checking=!!status?.checking||running?.kind==='check';
  const measured=INDEXES.filter(index=>status?.checks[index.key]),current=measured.filter(index=>['current','ok'].includes(status!.checks[index.key].state));
  const attention=measured.filter(index=>!['current','ok','unconfigured'].includes(status!.checks[index.key].state));
  const lastCheck=status?.jobs.find(job=>job.kind==='check');
  const index=INDEXES.find(index=>index.key===selected)!,check=status?.checks[selected];
  const facts=check?[{label:'Last attempt',value:when(check.attempted_at)},{label:'Checked',value:when(check.checked_at)},...index.facts.map(([label,value])=>({label,value:value(check) as ReactNode}))].filter(f=>f.value!==null&&f.value!==undefined):[];
  return <section className="flex min-w-0 flex-col gap-5" id="backstage-indexes" aria-label="Indexes" data-state={unavailable?'unavailable':status?'ready':'loading'}>
    <Toolbar media={checking?<Spinner aria-hidden/>:null} status={checking?<span role="status">{running?.progress||'Checking freshness'}{running?<> · <Elapsed since={running.started_at}/></>:null}</span>:unavailable?'Index status is unavailable':lastCheck?.finished_at?'Last full check '+when(lastCheck.finished_at):local?'Checks need Reader on your computer':'Run a full check to measure all indexes'}>
      <Button id="maintenance-check" variant="outline" size="sm" disabled={busy||unavailable} {...localOnly()} onClick={()=>onStart('check')}>Run full check</Button><IndexDocHelp title="Freshness checks" section="freshness-checks"/><IndexDocHelp title="Index update policy" section="update-policy-and-schedules"/>
    </Toolbar>
    {unavailable?<Unavailable id="indexes-unavailable" what="Index status" error={error!}/>:null}
    {status&&error?<Notice id="indexes-stale" role="status" title="The last status refresh failed">{error}. Showing the last status Reader received.</Notice>:null}
    {measured.some(row=>status?.checks[row.key]?.checked_at)?<p className="text-sm text-muted-foreground" data-saved-measurements="">Showing saved measurements. Sources may have changed since each index was checked. Refresh an index to update it, or run a full check to measure drift.</p>:null}
    {busy?<Notice data-index-busy="" title={running?.kind==='check'?'A full freshness audit is running':running?running.label+' is running':'The rebuild finished; verification is running'}>
      {running?.progress||'Waiting for the next status update.'}<IndexDocHelp title="Maintenance jobs" section="maintenance-jobs-and-recent-runs"/>
    </Notice>:null}
    <div className="grid gap-4 sm:grid-cols-3" data-index-summary="">
      <Card size="sm"><CardHeader><CardDescription>Current<IndexDocHelp title="Current checks" section="status-and-action-semantics"/></CardDescription><CardTitle className="tabular-nums">{measured.length?`${current.length} / ${INDEXES.length}`:'—'}</CardTitle></CardHeader></Card>
      <Card size="sm"><CardHeader><CardDescription>Needs attention<IndexDocHelp title="Needs attention" section="status-and-action-semantics"/></CardDescription><CardTitle className="tabular-nums">{measured.length?attention.length:'—'}</CardTitle></CardHeader></Card>
      <Card size="sm"><CardHeader><CardDescription>Latest full check<IndexDocHelp title="Check timing" section="freshness-checks"/></CardDescription><CardTitle className="tabular-nums">{lastCheck?.elapsed_seconds!==null&&lastCheck?.elapsed_seconds!==undefined?`${lastCheck.elapsed_seconds} s`:'—'}</CardTitle></CardHeader></Card>
    </div>
    {['stale','partial','missing'].includes(status?.checks.search?.state||'')?<Notice title="Search needs an update" action={<Button size="sm" disabled={busy||unavailable} {...localOnly()} data-index-primary-action="search" onClick={()=>onStart('search')}><RefreshCwIcon data-icon="inline-start" aria-hidden/>Rebuild search</Button>}>{status?.checks.search?.message||'Update search to include current library content.'}</Notice>:null}
    <IndexCharts status={status} selected={selected} onSelect={setSelected}/>
    <Card data-index-fleet="" className="min-w-0">
      <CardHeader><CardTitle>Index health<IndexDocHelp title="Index states" section="status-and-action-semantics"/></CardTitle></CardHeader>
      <CardContent><Table>
        <TableHeader><TableRow><TableHead>Index</TableHead><TableHead>State</TableHead><TableHead>Actions</TableHead></TableRow></TableHeader>
        <TableBody>{INDEXES.map(row=>{
          const result=status?.checks?.[row.key],active=!!running&&INDEX_OF[running.kind]===row.key;
          const state:{label:string;tone:Tone}=active?{label:'Rebuilding…',tone:'active'}:result?STATES[result.state]||{label:result.state,tone:'neutral'}:{label:unavailable?'Unavailable':local?'Not checked':'Not measured',tone:unavailable?'error':'neutral'};
          return <TableRow key={row.key} data-index={row.key} data-state={active?'running':result?.state||(unavailable?'unavailable':'unknown')} data-selected={row.key===selected||undefined}>
            <TableCell><Button variant="ghost" size="sm" aria-pressed={selected===row.key} className="justify-start" onClick={()=>setSelected(row.key)}>{row.title}</Button><IndexDocHelp title={row.title} section={({search:'search-index',browse:'browse-indexes',catalog:'catalog-sql-mirror',links:'link-graph',limits:'capacity-limits'} as Record<string,string>)[row.key]}/></TableCell>
            <TableCell><IndexStatus indexKey={row.key} label={state.label} tone={state.tone} active={active} needsBuild={!active&&['stale','partial','missing'].includes(result?.state||'')} disabled={busy||unavailable} onStart={onStart}/></TableCell>
            <TableCell><ButtonGroup className="flex-wrap">{row.actions.map(action=><Button key={action.kind} data-job={action.kind} variant="outline" size="sm" disabled={busy||unavailable} {...localOnly()} onClick={()=>onStart(action.kind)}>{action.label}</Button>)}</ButtonGroup></TableCell>
          </TableRow>;
        })}</TableBody>
      </Table></CardContent>
    </Card>
    <StatusCard id="index-inspector" title={index.title} data-inspected-index={selected}
      badge={check?<IndexStatus indexKey={selected} label={(STATES[check.state]||{label:check.state}).label} tone={(STATES[check.state]||{tone:'neutral' as Tone}).tone} active={!!running&&INDEX_OF[running.kind]===selected} needsBuild={['stale','partial','missing'].includes(check.state)} disabled={busy||unavailable} onStart={onStart}/>:undefined}>
      {check?.message?<p className="text-sm [overflow-wrap:anywhere]" data-check-message="">{check.message}</p>:<p className="text-sm text-muted-foreground">No measurements yet. Run a full check, or update this index directly. Check results appear as each stage finishes.</p>}
      {facts.length?<Table><TableHeader><TableRow><TableHead>Measurement</TableHead><TableHead>Value</TableHead></TableRow></TableHeader><TableBody>{facts.map(fact=><TableRow key={fact.label} data-fact={fact.label.toLowerCase()}><TableCell>{fact.label}<IndexDocHelp title={fact.label} section={['Built','Checked','Last attempt'].includes(fact.label)?'checked-versus-built':fact.label==='Text without embeddings'?'embedding-coverage':fact.label==='Embedding cache'?'embedding-model-and-privacy':fact.label==='Passages'?'search-storage-and-schema':'dashboard-measurements'}/></TableCell><TableCell data-fact-value="" className="tabular-nums">{fact.value}</TableCell></TableRow>)}</TableBody></Table>:null}
      {selected==='search'&&check?.legacy?<Legacy legacy={check.legacy as LegacyIndex} busy={busy} onRemove={()=>onStart('remove-legacy-search')}/>:null}
    </StatusCard>
    <div className="grid min-w-0 items-start gap-4 xl:grid-cols-2"><RecentRuns status={status} error={error}/>{editions}</div>
  </section>;
}
