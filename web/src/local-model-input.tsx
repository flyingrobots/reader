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
  status:LocalModelStatus|null;
  onChange:(value:string)=>void;
};

export function LocalModelInput({id,value,placeholder,disabled,includeProvider,status,onChange}:Props) {
  const [open,setOpen] = useState(false);
  const models = new Set(status?.server.available.filter(m=>m.type==='llm').map(m=>m.key));
  for (const row of status?.server.loaded || []) {
    if (row.type!=='embedding') models.add(row.id);
  }
  if (includeProvider && status?.provider.model) models.add(status.provider.model);
  for (const row of status?.server.available || []) {
    if (row.type==='embedding') models.delete(row.key);
  }
  // A saved or manually entered ID must never filter out its replacements.
  return <Autocomplete.Root items={[...models]} mode="none" openOnInputClick disabled={disabled}
    open={open} onOpenChange={(next,event)=>{
      if (event.reason==='input-change') event.cancel();
      else setOpen(next);
    }}
    value={value} onValueChange={(next,event)=>{
      if (event.reason==='escape-key') return event.cancel();
      if (event.reason==='input-change') setOpen(false);
      onChange(next);
    }}>
    <ComboboxInput id={id} placeholder={placeholder} spellCheck={false} autoComplete="off" disabled={disabled}/>
    <ComboboxContent>
      <ComboboxEmpty>No text models listed. Type a model ID.</ComboboxEmpty>
      <ComboboxList>{(model:string)=><ComboboxItem value={model} key={model}>
        <span className="wrap-anywhere">{model}</span>
      </ComboboxItem>}</ComboboxList>
    </ComboboxContent>
  </Autocomplete.Root>;
}
