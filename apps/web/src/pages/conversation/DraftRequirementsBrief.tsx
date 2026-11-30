import { useState, type ReactNode } from 'react';
import { ArrowRight, Pencil, Sparkles } from 'lucide-react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { GuidanceFields as Values } from './guidanceFacts';
import { difficultyDistribution, difficultyLabel, difficultySummary, validateDifficultyFields } from './difficultyLevels';
import { DurationChoices } from './DurationChoices';
import { DraftBriefEditor, type BriefField } from './DraftBriefEditor';
export function DraftRequirementsBrief({snapshot, values, update, policy, onPolicy, requirements, onRequirements, uncertain,
  disabled, blocked, busy, error, onGenerate, onTextbook, sources, messages, composer, setup}: {
  snapshot:WorkbenchSnapshot;values:Values;update:(key:keyof Values,value:string)=>void;policy:string;onPolicy:(value:string)=>void;
  requirements:string;onRequirements:(value:string)=>void;uncertain:boolean;disabled:boolean;blocked:string[];busy:boolean;error:string;
  onGenerate:()=>void;onTextbook:()=>void;sources:ReactNode;messages:ReactNode;composer:ReactNode;setup?:ReactNode;
}) {
  const [edit,setEdit]=useState<BriefField|null>(null);
  const selection=snapshot.curriculum_selection;
  const purpose=({formal:'正式考试',practice:'练习',review:'复习',diagnosis:'诊断'} as Record<string,string>)[values.purpose];
  const summary=snapshot.guidance?.template_summary;
  const hasSupplementaryPdf = snapshot.files.some(file => file.kind === 'original' &&
    file.source_purpose === 'supplementary' && file.media_type === 'application/pdf');
  const layoutOnly=policy==='layout_only';
  return <div className="requirements-workspace">
    <section className="requirements-conversation" aria-label="教材与命题对话">
      <header><h2>命题要求</h2></header>
      {sources}<div className="requirements-messages">{messages}</div>
      {snapshot.mineru_outline && <section className="my-4 rounded-lg border border-zinc-200 p-3">
        <h3>参考模板已读取</h3><p>{snapshot.mineru_outline.headings.join(' · ')}</p>
        <p>AI 将结合补充资料、命题要求、教材范围和考试时长安排题型与题量，你也可以补充偏好。</p>
        <button type="button" className="draft-secondary mt-2" disabled={disabled} aria-pressed={layoutOnly}
          onClick={()=>{if(layoutOnly)setEdit('requirements');else onPolicy('layout_only')}}>{layoutOnly ? '补充题型与题量（可选）' : '沿用此版式，由 AI 安排'}</button>
      </section>}
      {snapshot.structure && <div className="requirements-understanding"><Sparkles size={23}/><div>
        <h3>材料已读取，请核对考试设置。</h3><p>{layoutOnly?'空白模板只保留版式，题量按你的命题要求生成。':'参考卷将用于题型与题量；文件用途由你确认。'}</p>
        <div className="requirements-purpose"><span>模板用途</span><button type="button" disabled={disabled} aria-pressed={layoutOnly} onClick={()=>onPolicy('layout_only')}>仅参考版式</button>
          <button type="button" disabled={disabled} aria-pressed={!layoutOnly} onClick={()=>onPolicy('strict')}>参考题型与题量</button></div>
        {uncertain && !layoutOnly && <div className="requirements-uncertain"><p>原卷有缺题或跳号，请确认题量处理方式：</p>
          <button type="button" disabled={disabled} aria-pressed={policy==='declared_slots'} onClick={()=>onPolicy('declared_slots')}>按标注题数补齐</button>
          <button type="button" disabled={disabled} aria-pressed={policy==='known_only'} onClick={()=>onPolicy('known_only')}>仅用已识别题目</button>
        </div>}
      </div></div>}
      {!!snapshot.structure?.unresolved?.length && <details className="mb-3 rounded-lg border border-zinc-200 p-3 text-sm">
        <summary className="cursor-pointer">参考卷已读取 · {snapshot.structure.unresolved.length} 项待核对</summary>
        <p className="mt-2">空白模板可选择“仅参考版式”，在下方“新卷题量与分组”填写各部分的题型和数量。</p>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {snapshot.structure.unresolved.map((item,i)=><li key={i}>{item.reason}</li>)}
        </ul>
      </details>}
      <div className="requirements-composer">{composer}</div>
    </section>
    <aside className="requirements-brief" aria-label="本次出卷简报"><h2>考试设置</h2><p className="brief-caption">点击文字即可调整；确认后才会生成初稿。</p>
      <button type="button" className="brief-title" aria-label="修改试卷标题" disabled={disabled} onClick={()=>setEdit('title')}>{values.title||'为这份试卷起个名字'}<Pencil size={17}/></button>
      <div className="brief-chips"><button type="button" disabled={disabled} onClick={()=>setEdit('region')} aria-label="修改目标地区">{values.region.replace(/^(.+?市)\1$/, '$1')||'选择地区'}</button>
        <button type="button" disabled={disabled} onClick={()=>setEdit('duration_minutes')} aria-label="修改考试时长">{values.duration_minutes?`${values.duration_minutes}分钟`:'设置时长'}</button>
        <button type="button" disabled={disabled} onClick={()=>setEdit('purpose')} aria-label="修改考试用途">{purpose||'选择用途'}</button>
        <button type="button" disabled={disabled} onClick={()=>setEdit('difficulty_level')} aria-label="修改试卷难度">{difficultyLabel(values.difficulty_level)}</button></div>
      {(values.difficulty_level !== 'custom' || validateDifficultyFields(values).valid) && <p className="text-xs text-zinc-600">
        按题数 · {difficultySummary(difficultyDistribution(values))}
      </p>}
      <DurationChoices facts={snapshot.guidance?.duration_sources} value={values.duration_minutes}
        disabled={disabled} onSelect={value => update('duration_minutes', value)} />
      <section><h3>教材与范围</h3>{selection?.textbooks.length ? selection.textbooks.map(book=><div key={book.material_id} className="brief-book"><p>{book.title}</p><small>已选 {book.node_ids.length} 个目录项</small></div>):<p>{values.scope||'还未选择教材与范围'}</p>}
        <button type="button" className="brief-link" onClick={onTextbook}>查看与修改范围</button></section>
      <section><h3>{layoutOnly?'新卷题量与分组':'参考卷结构'}</h3>
        {layoutOnly ? <><p>{requirements||'AI 将结合已上传资料、教材范围和考试时长安排题型与题量。'}</p><button type="button" className="brief-link" disabled={disabled} onClick={()=>setEdit('requirements')}>补充题量偏好（可选）</button></>
          : snapshot.mineru_outline ? <p>请确认是否沿用模板版式。</p> : summary ? <><p>{summary.section_count ?? '待确认'} 个大题 · {summary.question_count ?? '待确认'} 个小题</p><small>这是参考卷的识别结果，不代表新卷已经生成。</small></> : <p>发送材料后，在这里核对识别结果。</p>}
      </section>

      {setup}
      <div className="brief-generate">{blocked.length>0 && <p role="status">还需完成：{blocked.join('、')}</p>}
        {error && <p role="alert" className="draft-error">{error}</p>}
        <button type="button" className="draft-primary" disabled={disabled || blocked.length>0} onClick={onGenerate}>{busy?'任务处理中…':'确认要求，生成初稿'}<ArrowRight size={18}/></button>
        <small>{snapshot.draft_first?.content_revision?'将创建新版本，原初稿与历史记录保留。':hasSupplementaryPdf ? '补充 PDF 的文字由程序提取。每个含图页会调用一次 AI 读图，再生成初稿。' : '将调用AI生成，完成后可逐题修改。'}</small></div>
    </aside><DraftBriefEditor field={edit} values={values} update={update} requirements={requirements} onRequirements={onRequirements} disabled={disabled} onClose={()=>setEdit(null)}/>
  </div>;
}
