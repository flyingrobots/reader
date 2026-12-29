/* Admin › Models. Model preferences never change registry permissions or start inference. */
import {useEffect, useState} from 'react';
import {Button} from './components/ui/button';
import {Field, FieldDescription, FieldGroup, FieldLabel} from './components/ui/field';
import {Input} from './components/ui/input';
import {Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue} from './components/ui/select';
import {Tabs, TabsContent, TabsList, TabsTrigger} from './components/ui/tabs';
import {Notice} from './theme/molecules/notice';
import {LoadingState} from './theme/molecules/states';
import {StatusCard} from './theme/organisms/status-card';
import type {FilingConfig} from './model-order';
import type {LocalModelStatus} from './local-model';
import {LLMCheckCard} from './llm-check';

type Slots = Record<string, string>;
type Models = Record<string, Slots>;
type Task = {name:string; group:string; title:string; slots:Slots};
type View = {tasks:Task[]; models:Models; defaults:Slots; order:string[]};
type Api = (path:string, payload?:unknown)=>Promise<unknown>;

function record(value:unknown):value is Record<string,unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}
function strings(value:unknown):value is Slots {
  return record(value) && Object.values(value).every(item=>typeof item==='string');
}
function isTask(value:unknown):value is Task {
  return record(value) && typeof value.name==='string' && typeof value.group==='string' &&
    typeof value.title==='string' && strings(value.slots);
}
function parse(value:unknown):View {
  if (!record(value) || !Array.isArray(value.tasks) || !value.tasks.length || !value.tasks.every(isTask) ||
      !strings(value.defaults) || !Array.isArray(value.order) || !value.order.every(item=>typeof item==='string') ||
      !record(value.models) || !Object.values(value.models).every(strings)) {
    throw new Error('Reader returned incomplete task settings.');
  }
  const models:Models = {};
  for (const [name, slots] of Object.entries(value.models)) if (strings(slots)) models[name] = slots;
  return {tasks:value.tasks, defaults:value.defaults, order:value.order, models};
}

function changed(models:Models, name:string, key:string, value:string):Models {
  const result = {...models};
  const slots = {...result[name]};
  if (value) slots[key] = value;
  else delete slots[key];
  if (Object.keys(slots).length) result[name] = slots;
  else delete result[name];
  return result;
}

const errorMessage = (e:unknown)=>e instanceof Error ? e.message : 'Could not load or save the task settings.';

export function TaskModels({api,status,checkOnly=false,filing}:{
  api:Api; status:LocalModelStatus|null; checkOnly?:boolean; filing?:FilingConfig;
}) {
  const [view,setView] = useState<View|null>(null);
  const [draft,setDraft] = useState<Models>({});
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [saved,setSaved] = useState(false);
  const [selection,setSelection] = useState<Record<string,string>>({});
  const [version,reload] = useState(0);
  useEffect(()=>{
    let active = true;
    api('api/task-models').then(parse).then(data=>{
      if (active) {setView(data);setDraft(data.models);setError('');}
    }).catch((e:unknown)=>{if (active) setError(errorMessage(e));});
    return ()=>{active=false;};
  },[version]);
  const retry = <Button type="button" variant="outline" size="sm" disabled={busy} onClick={()=>reload(n=>n+1)}>Reload saved settings</Button>;
  const failure = error ? <Notice role="alert" title="Task models" tone="error">{error} {retry}</Notice> : null;
  if (!view) return failure || <LoadingState>Loading task models…</LoadingState>;
  const groups = [...new Set(view.tasks.map(t=>t.group))];
  const dirty = JSON.stringify(draft)!==JSON.stringify(view.models);
  const provider = status?.provider;
  const sanity = provider && {...provider,model:view.models.sanity?.local || provider.model};
  const save = async()=>{
    setBusy(true);setSaved(false);
    try {
      const result = parse(await api('api/task-models',{models:draft,previous:view.models}));
      setView(result);setDraft(result.models);setError('');setSaved(true);
    } catch (e:unknown) {setError(errorMessage(e));}
    finally {setBusy(false);}
  };
  const edit = (task:string,key:string,value:string)=>{
    setDraft(previous=>changed(previous,task,key,value));setSaved(false);
  };
  const localIds = new Set(status?.server.available.filter(m=>m.type==='llm').map(m=>m.key));
  for (const row of status?.server.loaded || []) localIds.add(row.id);
  if (provider?.model) localIds.add(provider.model);
  const defaults:Record<string,string|undefined> = filing?{local:filing.local.model,claude:filing.claude?.model}:view.defaults;
  const order = filing?.order || view.order;
  const check = sanity && <LLMCheckCard key={sanity.base_url+'|'+sanity.model} api={api} provider={sanity}/>;
  if (checkOnly) return check;
  return <>
    <StatusCard id="task-models" data-lm="task-models" title="Models by task"
      description="Choose a model for each step. Leave a field blank to inherit its default. Saving keeps access permissions unchanged. No job starts."
      footer={<>
        <Button id="task-model-save" type="button" size="sm" disabled={busy||!dirty} onClick={save}>{busy?'Saving…':'Save task models'}</Button>
        <Button type="button" size="sm" variant="outline" disabled={busy||!dirty} onClick={()=>{setDraft(view.models);setError('');setSaved(false);}}>Cancel</Button>
        <span role="status" className="text-sm text-muted-foreground">{dirty?'Unsaved changes':saved?'Saved':''}</span>
      </>}>
      {failure}
      <datalist id="task-local-models">{[...localIds].map(id=><option value={id} key={id}/>)}</datalist>
      <Tabs orientation="vertical" defaultValue={groups[0]} className="flex-col gap-4 md:flex-row">
        <TabsList aria-label="Model tasks" className="w-full items-stretch md:w-44">
          {groups.map(group=><TabsTrigger key={group} value={group} className="justify-start">{group}</TabsTrigger>)}
        </TabsList>
        {groups.map(group=>{
          const tasks = view.tasks.filter(row=>row.group===group);
          const task = tasks.find(row=>row.name===selection[group]) || tasks[0];
          const models = draft[task.name] || {};
          const choices = tasks.map(t=>({value:t.name,label:t.title+(draft[t.name]?' · Custom':'')}));
          const first = [{value:'',label:'Use filing order'},...Object.entries(task.slots).map(([value,label])=>({value,label}))];
          const inbox = group==='Inbox';
          return <TabsContent key={group} value={group} className="min-w-0">
            <FieldGroup className="gap-4">
              <Field>
                <FieldLabel htmlFor={'model-task-'+task.name}>Task</FieldLabel>
                <Select items={choices} value={task.name} onValueChange={name=>{if(name)setSelection({...selection,[group]:name});}}>
                  <SelectTrigger id={'model-task-'+task.name} className="w-full"><SelectValue/></SelectTrigger>
                  <SelectContent><SelectGroup>{choices.map(c=><SelectItem key={c.value} value={c.value}>{c.label}</SelectItem>)}</SelectGroup></SelectContent>
                </Select>
                <FieldDescription>{inbox?'Only enabled filing providers can run. Private arrivals stay local.':
                  group==='Coding jobs'?'The job selects the agent and keeps its existing permissions.':
                  group==='Diagnostics'?'Applies to the test chat below. Article replies use the Conversation settings.':
                  'Set an ID for the selected voice or producer. Each keeps its own identity and access.'}</FieldDescription>
              </Field>
              {inbox?<Field>
                <FieldLabel htmlFor="task-model-first">First provider to try</FieldLabel>
                <Select items={first} disabled={busy} value={models.first||''} onValueChange={value=>{if(value!==null)edit(task.name,'first',value);}}>
                  <SelectTrigger id="task-model-first" className="w-full"><SelectValue/></SelectTrigger>
                  <SelectContent><SelectGroup>{first.map(c=><SelectItem key={c.value} value={c.value}>{c.label}</SelectItem>)}</SelectGroup></SelectContent>
                </Select>
                {models.first&&!order.includes(models.first)?<FieldDescription>Enable this provider in Filing models for this preference to take effect.</FieldDescription>:null}
              </Field>:null}
              <div className="grid gap-4 lg:grid-cols-2">
                {Object.entries(task.slots).map(([key,label],i)=>{
                  const id = 'task-model-'+task.name+'-'+i;
                  const fallback = inbox?defaults[key]:(key==='local'?provider?.model:'');
                  return <Field key={key} data-model-slot={key}>
                    <FieldLabel htmlFor={id}>{label}</FieldLabel>
                    <Input id={id} value={models[key]||''} list={key==='local'?'task-local-models':undefined}
                      placeholder={fallback || 'Use default'} autoComplete="off" disabled={busy} spellCheck={false}
                      onChange={e=>edit(task.name,key,e.target.value)}/>
                  </Field>;
                })}
              </div>
              <Button type="button" variant="ghost" size="sm" className="self-start" disabled={busy||!draft[task.name]}
                onClick={()=>{const next={...draft};delete next[task.name];setDraft(next);setSaved(false);}}>Reset this task</Button>
            </FieldGroup>
          </TabsContent>;
        })}
      </Tabs>
    </StatusCard>
    {check}
  </>;
}
