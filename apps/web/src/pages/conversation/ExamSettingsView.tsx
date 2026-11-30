import type { ReactNode } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { GuidanceFields as Values } from './guidanceFacts';
import { GuidanceFields } from './GuidanceFields';
import { DurationChoices } from './DurationChoices';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { usePaperListContext } from './PaperListContext';

export function ExamSettingsView({snapshot,values,update,policy,onPolicy,requirements,onRequirements,stylePreference,onStylePreference,uncertain,disabled,blocked,error,setup,batchToggle,batchSection,onSave,onBack}:{
 deliveryMode?:string; snapshot:WorkbenchSnapshot;values:Values;update:(k:keyof Values,v:string)=>void;policy:string;onPolicy:(v:string)=>void;
 requirements:string;onRequirements:(v:string)=>void;stylePreference:string;onStylePreference:(v:string)=>void;uncertain:boolean;disabled:boolean;blocked:string[];error:string;setup:ReactNode;batchToggle?:ReactNode;batchSection?:ReactNode;onSave:()=>void;onBack:()=>void;
}) {
 const plist = usePaperListContext();
 const booksLabel = snapshot.curriculum_selection?.textbooks.map(b => b.title).join(' · ')
  || (plist?.totalPapers ? `试卷清单 ${plist.groups.length} 组 · 共 ${plist.totalPapers} 张` : '教材尚未选择');
 return <div className="six-stage"><header className="six-heading"><h2>考试设置</h2></header>
  <div className="six-context-strip"><span>{booksLabel}{values.total_score && ` · 总分 ${values.total_score} 分`}</span><button onClick={onBack}>查看已提交要求</button></div>
  <fieldset disabled={disabled} className="six-settings-grid"><section><div className="batch-section-head"><h3>基本信息</h3>{batchToggle}</div><GuidanceFields values={values} update={update} hideScope={!!snapshot.curriculum_selection} draft/>
    {!snapshot.material_understanding && <DurationChoices facts={snapshot.guidance?.duration_sources} value={values.duration_minutes} disabled={disabled} onSelect={v=>update('duration_minutes',v)}/>}
    <div className="six-reference-policy">
      {uncertain&&policy!=='layout_only'&&<label>原卷缺题处理<WorkbenchSelect ariaLabel="原卷缺题处理" value={policy} disabled={disabled}
        options={[{ value: 'strict', label: '请选择' }, { value: 'declared_slots', label: '按标注题数补齐' }, { value: 'known_only', label: '仅用已识别题目' }]}
        onChange={onPolicy} /></label>}
      {policy==='layout_only'&&<label>题量与分组要求（可选）<textarea aria-label="题量与分组要求" rows={2} maxLength={6000} value={requirements} onChange={e=>onRequirements(e.target.value)} placeholder="未指定时，AI结合教材、要求与时长安排"/></label>}
    </div></section>
    <section>{setup}
      <div className="six-style-pref-field">
        <h3>出题偏好<span className="wb-optional"> · 可选</span></h3>
        <textarea aria-label="出题偏好" rows={4} maxLength={3000} value={stylePreference}
          onChange={e=>onStylePreference(e.target.value)}
          placeholder="希望偏情景一点，但不要每道题都套情景（选填）"/>
      </div>
    </section>
    {batchSection && <div className="batch-full-span">{batchSection}</div>}
  </fieldset>
  {error&&<p role="alert" className="draft-error">{error}</p>}
  <footer className="six-footer"><button onClick={onBack}>← 上一步</button>
    <button className="six-primary" title={blocked.length ? blocked.join('、') : undefined} disabled={disabled||blocked.length>0} onClick={onSave}>保存并继续 →</button></footer>
 </div>;
}
