import {useState} from 'react';
import {Autocomplete} from '@base-ui/react/autocomplete';
import {ComboboxContent, ComboboxEmpty, ComboboxInput, ComboboxItem, ComboboxList} from './components/ui/combobox';
import type {LocalModelStatus} from './local-model';

type Props = {
  id:string;
  value:string;
  placeholder:string;
  disabled?:boolean;
  includeProvider?:boolean;
  pendingEndpoint?:boolean;
  status:LocalModelStatus|null;
  onChange:(value:string)=>void;
};

export function isEmbeddingType(type?:string|null):boolean {
  return type==='embedding'||type==='embeddings';
}

function textModels(status:LocalModelStatus|null,includeProvider:boolean):string[] {
  if (!status) return [];
  const models = new Set<string>();
  const embeddings = new Set<string>();
  const shortNames = new Set<string>();
  const key = (id:string)=>status.server.lms ? id.toLowerCase() : id;
  const basename = (id:string)=>id.slice(id.lastIndexOf('/')+1);
  const add = (id:string,type?:string|null)=>{
    // Mirror local_model.model_id for suggestions only. Save still validates manual input.
    if (!/^[A-Za-z0-9/][A-Za-z0-9._@:/+-]{0,199}$/.test(id) || id.includes('..')) return;
    if (isEmbeddingType(type)) {
      embeddings.add(key(id));
      shortNames.add(basename(key(id)));
      return;
    }
    // Match model_chain.local_model_name when discovery returns only IDs.
    if (type==='llm' || !/embed|bge|minilm|e5-/i.test(id)) models.add(id);
  };
  for (const row of status.server.available) add(row.key,row.type);
  for (const row of status.server.loaded) add(row.id,row.type);
  if (includeProvider && status.provider.model) add(status.provider.model);
  return [...models].filter(id=>{
    const name = key(id);
    if (embeddings.has(name)) return false;
    if (!status.server.lms) return true;
    // LM Studio can omit the publisher on one side. Two qualified IDs must match in full.
    return name.includes('/') ? !embeddings.has(basename(name)) : !shortNames.has(name);
  });
}

export function LocalModelInput({id,value,placeholder,disabled,includeProvider=false,pendingEndpoint,status,onChange}:Props) {
  const [open,setOpen] = useState(false);
  const models = pendingEndpoint ? [] : textModels(status,includeProvider);
  // A saved or manually entered ID must never filter out its replacements.
  return <Autocomplete.Root items={models} mode="none" openOnInputClick disabled={disabled}
    open={open} onOpenChange={(next,event)=>{
      if (event.reason==='input-change') event.cancel();
      else setOpen(next);
    }}
    value={value} onValueChange={(next,event)=>{
      if (event.reason==='escape-key') return event.cancel();
      if (event.reason==='input-change') setOpen(false);
      onChange(next);
    }}>
    <ComboboxInput triggerLabel="Show text models" id={id} placeholder={placeholder} spellCheck={false} autoComplete="off" disabled={disabled}/>
    <ComboboxContent>
      <ComboboxEmpty>{pendingEndpoint?'Save the provider to see its text models.':'No text models listed. Type a model ID.'}</ComboboxEmpty>
      <ComboboxList>{(model:string)=><ComboboxItem value={model} key={model}>
        <span className="wrap-anywhere">{model}</span>
      </ComboboxItem>}</ComboboxList>
    </ComboboxContent>
  </Autocomplete.Root>;
}
