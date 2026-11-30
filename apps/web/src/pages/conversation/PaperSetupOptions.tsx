import { useState } from 'react';
import { UploadCloud } from 'lucide-react';
import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { PAPER_DELIVERY_LABELS, QUESTION_STYLES, hasSeparateAnswerSheet, type PaperDelivery, type QuestionStyle } from '../../types/paperSetup';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import type { PaperSetup } from './usePaperSetup';
import type { useDraftPaper } from './useDraftPaper';
import './paperSetupOptions.css';
export function PaperSetupOptions({setup:s,snapshot,draft,disabled,showStyles=true,onEditReference}:{onEditReference?:()=>void;setup:PaperSetup;snapshot:WorkbenchSnapshot;draft:ReturnType<typeof useDraftPaper>;disabled:boolean;showStyles?:boolean}) {
  const [uploadError,setUploadError]=useState('');
  const english=String(snapshot.spec?.subject_label||'').includes('英语');
  const listening=english && ((snapshot.structure?.sections||[]).some(section=>section.title.includes('听力'))
    || (snapshot.spec?.sections||[]).some(section=>section.title.includes('听力')));
  const template=snapshot.answer_sheet_template;
  const showTemplate = hasSeparateAnswerSheet(s.delivery.mode || undefined);
  const change=(style:QuestionStyle,percent:number)=>s.setStyles({...s.styles,items:s.styles.items.map(i=>i.style===style?{...i,percent}:i)});
  return <div className="paper-setup-options">
    <section aria-label="作答设置"><h3>作答设置</h3>
      <label>作答方式<WorkbenchSelect ariaLabel="作答方式" disabled={disabled} value={s.delivery.mode}
        options={[{ value: '', label: '请选择' }, ...Object.entries(PAPER_DELIVERY_LABELS).map(([mode, label]) => ({ value: mode, label }))]}
        onChange={value => {
          setUploadError('');
          s.setDelivery({ ...s.delivery, mode: value as PaperDelivery['mode'], combined_reference_id: null });
        }} /></label>
      {s.delivery.mode==='combined'?<div className="paper-setup-hint">
        <button type="button" disabled={disabled} onClick={()=>onEditReference ? onEditReference() : document.getElementById('reference-source-heading')?.scrollIntoView({block:'center'})}>前往上传参考卷</button>
        {s.reference&&<label className="paper-setup-check"><input type="checkbox" disabled={disabled} checked={s.delivery.combined_reference_id===s.reference.id}
          onChange={e=>s.setDelivery({...s.delivery,combined_reference_id:e.target.checked?s.reference!.id:null})}/>确认“{s.reference.name}”是题卡合一参考卷</label>}</div>
      :showTemplate && <><label className="paper-setup-upload"><UploadCloud size={17}/>答题卡模板<span className="wb-optional">可选</span><input type="file" aria-label="上传答题卡模板" accept=".doc,.docx,.pdf,.png,.jpg,.jpeg" disabled={disabled} onChange={async e=>{
        const file=e.target.files?.[0];e.target.value='';if(!file)return;setUploadError('');
        if(file.size>50*1024*1024){setUploadError('文件超过50MB，请精简后上传');return;}
        try{await draft.uploadAnswerTemplate(file);}catch(error){setUploadError(error instanceof Error?error.message:'上传失败，请重试');}
      }}/></label>
      {template&&<div className="paper-setup-file"><a href={api.resolveTemplateUrl(template.download_url)} target="_blank" rel="noreferrer">{template.name}</a>
        <button type="button" disabled={disabled} onClick={()=>void draft.uploadAnswerTemplate(null)}>移除模板</button></div>}
      </>}
      {showTemplate&&uploadError&&<p role="alert">{uploadError}</p>}
    </section>
    {listening && <section aria-label="听力朗读设置"><h3>听力设置</h3>
      <p>朗读遍数随试卷保存；语速与提示旁白在生成听力音频时选择。</p>
      {([['sentence_read_count','听句子'],['dialogue_read_count','听对话'],['passage_read_count','听短文']] as const).map(([key,label])=>
        <label key={key}>{label}读几遍<WorkbenchSelect ariaLabel={`${label}读几遍`} disabled={disabled}
          value={String(s.listeningConfig[key] ?? (key==='sentence_read_count'?1:2))}
          options={[1, 2, 3].map(n => ({ value: String(n), label: `${n}遍` }))}
          onChange={value => s.setListeningConfig({ ...s.listeningConfig, [key]: Number(value) })} /></label>)}
    </section>}
    {showStyles && <section aria-label="题目风格占比"><h3>题目风格（可选）</h3><p>占比按可独立作答的小题数计算，组合题按小题计数。</p>
      {Object.entries(QUESTION_STYLES).map(([key,label])=>{const style=key as QuestionStyle,item=s.styles.items.find(i=>i.style===style);return <div className="paper-style-row" key={style}>
        <label className="paper-setup-check"><input type="checkbox" disabled={disabled} checked={!!item} onChange={e=>s.setStyles({...s.styles,items:e.target.checked?[...s.styles.items,{style,percent:30}]:s.styles.items.filter(i=>i.style!==style)})}/>{label}</label>
        {item&&<div className="paper-style-slider"><input aria-label={label+'占比'} type="range" min="1" max="100" step="1" value={item.percent} disabled={disabled} onChange={e=>change(style,Number(e.target.value))}/>
          <label><input aria-label={label+'百分比'} type="number" min="1" max="100" value={item.percent} disabled={disabled} onChange={e=>change(style,Math.max(1,Math.min(100,Math.round(Number(e.target.value)||1))))}/>%</label></div>}
      </div>;})}
      <p role="status">{s.styles.mode==='exclusive'?`已分配 ${s.total}%，其余 ${Math.max(0,100-s.total)}% 不限定风格。`:'各风格独立计算，同一道题可能同时计入多个风格。'}</p>
      <small>题数不能为小数，生成时换算为最接近的整题数量。生成后展示目标与标记题数，风格质量仍需核对。</small>
    </section>}
  </div>;
}
