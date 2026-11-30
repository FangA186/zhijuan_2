import { WorkbenchDialog } from './WorkbenchDialog';
import { DifficultyField } from './DifficultyField';
import { validateDifficultyFields } from './difficultyLevels';
import { X } from 'lucide-react';
import { ConversationRegionField } from './ConversationRegionField';
import type { GuidanceFields as Values } from './guidanceFacts';
export type BriefField = 'title'|'region'|'duration_minutes'|'purpose'|'scope'|'requirements'|'difficulty_level';
export function DraftBriefEditor({ field, values, update, requirements, onRequirements, disabled, onClose }: {
  field: BriefField|null; values: Values; update: (key: keyof Values,value: string)=>void;
  requirements: string; onRequirements: (value:string)=>void; disabled:boolean; onClose:()=>void;
}) {
  if (!field) return null;
  const names={title:'试卷标题',region:'目标地区',duration_minutes:'考试时长',purpose:'考试用途',scope:'考查范围',requirements:'新卷题量与分组要求',difficulty_level:'试卷难度'};
  return <WorkbenchDialog close={onClose} className="draft-tool-dialog brief-edit-dialog" title={field?names[field]:'编辑简报'}>
    <div className="draft-dialog-heading"><h2>{field?names[field]:''}</h2><button type="button" aria-label="关闭简报编辑" data-dismiss><X size={20}/></button></div>
    <fieldset disabled={disabled}>
      {field==='region' && <ConversationRegionField value={values.region} onChange={v=>update('region',v)}/>}
      {field==='purpose' && <div className="brief-choice-list">{[['formal','正式考试'],['diagnosis','诊断'],['practice','练习'],['review','复习']].map(([v,label])=><button key={v} type="button" aria-pressed={values.purpose===v} onClick={()=>update('purpose',v)}>{label}</button>)}</div>}
      {field==='difficulty_level' && <DifficultyField values={values} update={update} disabled={disabled}/>}
      {field==='requirements' && <><p className="mb-3 text-sm text-zinc-600">保留此前原话；发生题量冲突时，以这里本次确认的要求为准。</p><textarea aria-label="新卷题量与分组要求" rows={6} maxLength={6000} value={requirements} onChange={e=>onRequirements(e.target.value)}/></>}
      {field && ['title','duration_minutes','scope'].includes(field) && <label className="brief-field-label">{names[field]}<input autoFocus aria-label={names[field]} type={field==='duration_minutes'?'number':'text'} min={1} max={1440} maxLength={field==='title'?100:undefined} value={values[field as keyof Values]} onChange={e=>update(field as keyof Values,e.target.value)}/></label>}
    </fieldset><button type="button" className="draft-primary mt-5" disabled={field==='difficulty_level' && values.difficulty_level==='custom' && !validateDifficultyFields(values).valid} data-dismiss>完成</button>
  </WorkbenchDialog>;
}
