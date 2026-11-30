import React, { useEffect, useState } from 'react';
import { api } from '../../../lib/api';
import type { ExamSection } from '../../../types/spec';
import type { TemplateCandidate, TemplateRecord, TemplateSection, TemplateSlotKind } from '../../../types/regionalTemplate';
import { MaterialSlotsEditor } from './MaterialSlotsEditor';

interface Props {
  template: TemplateRecord; candidate?: TemplateCandidate; sourceLabel: string;
  onConfirm: (corrections: Record<string, unknown>, acknowledgeRegionDifference: boolean) => Promise<void>;
  confirming: boolean; canUse: boolean; confirmed: boolean;
  confirmedRegionAcknowledged?: boolean; confirmedSourceAcknowledged?: boolean;
}

const sectionScore = (section: ExamSection) => section.item_scores_x100?.length
  ? section.item_scores_x100.reduce((sum, value) => sum + value, 0)
  : section.count * section.score_each_x100;

const MATCH_LABELS: Record<string, string> = { subject: '学科', textbook_grade: '年级', edition: '教材版本',
  volume: '册次', textbook_generation: '新旧教材', purpose: '考试用途', province: '省份', city: '城市',
  school_year: '学年', source_region: '原卷地区' };
const matchText = (keys: string[] = []) => keys.map(key => MATCH_LABELS[key] || key).join('、');

export const TemplateDetails: React.FC<Props> = ({ template, candidate, sourceLabel, onConfirm, confirming, canUse, confirmed, confirmedRegionAcknowledged, confirmedSourceAcknowledged }) => {
  const [sections, setSections] = useState<TemplateSection[]>(template.structure.sections || []);
  const [scoreInputs, setScoreInputs] = useState((template.structure.sections || []).map(section =>
    (section.item_scores_x100?.length ? section.item_scores_x100 : Array(section.count).fill(section.score_each_x100)).map(score => score / 100).join(', ')));
  const [title, setTitle] = useState(template.structure.title || '');
  const [total, setTotal] = useState(template.structure.total_score_x100 || 0);
  const [duration, setDuration] = useState<number | null>(template.structure.duration_minutes || null);
  const [slotKinds, setSlotKinds] = useState<Record<string, string[]>>(() => Object.fromEntries(
    (template.structure.sections || []).filter(section => section.question_type === 'material_group')
      .map(section => [section.id, section.slots?.map(slot => slot.question_type) || Array(section.count).fill('')]),
  ));
  const [slotGroups, setSlotGroups] = useState<Record<string, string[]>>(() => Object.fromEntries(
    (template.structure.sections || []).filter(section => section.question_type === 'material_group').map(section => {
      const prefix = `mg_${section.id}_`;
      return [section.id, section.slots?.map(slot => slot.material_group_id?.startsWith(prefix) ? slot.material_group_id.slice(prefix.length) : '') || Array(section.count).fill('')];
    }),
  ));
  const [reviewed, setReviewed] = useState(confirmed);
  const [completenessAcknowledged, setCompletenessAcknowledged] = useState(confirmedSourceAcknowledged || false);
  const [regionDifferenceAcknowledged, setRegionDifferenceAcknowledged] = useState(confirmedRegionAcknowledged || false);
  const [fileIndex, setFileIndex] = useState(0);
  const [pdfPage, setPdfPage] = useState(1);
  const [previewResults, setPreviewResults] = useState<Record<string, 'ready' | 'failed'>>({});
  useEffect(() => { if (confirmed) setReviewed(true); }, [confirmed]);
  useEffect(() => setPdfPage(1), [fileIndex, template.template_id]);
  const files = template.file_refs || [];
  const file = files[fileIndex];
  const previewUrl = file?.preview_url ? api.resolveTemplateUrl(file.preview_url) : '';
  const originalUrl = file?.original_url ? api.resolveTemplateUrl(file.original_url) : '';
  const pageCount = template.page_count ?? template.completeness_evidence?.page_count ?? 0;
  const isPdf = file?.media_type === 'application/pdf';
  const pdfPageUrl = isPdf && file && pageCount > 0
    ? api.resolveTemplateUrl(api.templatePageUrl(template.template_id, file.asset_id, pdfPage)) : '';
  const activePreviewUrl = pdfPageUrl || previewUrl;
  const previewState = previewResults[activePreviewUrl] || 'loading';
  const previewFinished = (state: 'ready' | 'failed') => setPreviewResults(current => ({ ...current, [activePreviewUrl]: state }));
  const imagePreview = isPdf || Boolean(file?.media_type.startsWith('image/'));
  const subtotal = sections.reduce((sum, section) => sum + sectionScore(section), 0);
  const updateSection = (index: number, update: Partial<TemplateSection>) => setSections(current => current.map((section, i) => i === index ? { ...section, ...update } : section));
  const kindsFor = (section: TemplateSection) => Array.from({ length: section.count }, (_, index) => slotKinds[section.id]?.[index] || '');
  const groupsFor = (section: TemplateSection) => Array.from({ length: section.count }, (_, index) => slotGroups[section.id]?.[index] || '');
  const updateSlotKind = (section: TemplateSection, index: number, value: TemplateSlotKind | '') => {
    setSlotKinds(current => ({ ...current, [section.id]: kindsFor(section).map((kind, i) => i === index ? value : kind) }));
  };
  const updateSlotGroup = (section: TemplateSection, index: number, value: string) => {
    setSlotGroups(current => ({ ...current, [section.id]: groupsFor(section).map((group, i) => i === index ? value : group) }));
  };
  const updateScores = (index: number, value: string) => {
    setScoreInputs(current => current.map((item, i) => i === index ? value : item));
    const parsed = value.split(/[,，\s]+/).filter(Boolean).map(item => Math.round(Number(item) * 100));
    updateSection(index, { count: parsed.length, item_scores_x100: parsed, score_each_x100: parsed[0] || 0 });
  };
  const evidence = template.completeness_evidence;
  const pageMismatch = evidence?.page_count != null && evidence.declared_page_count != null && evidence.page_count !== evidence.declared_page_count;
  const hasMissingPages = Boolean(evidence?.missing_pages?.length);
  const completenessFail = evidence?.source_complete === false || pageMismatch || hasMissingPages;
  const regionDifference = Boolean(template.source_region && (
    template.source_region.province_code !== template.target_region.province_code ||
    template.source_region.city_code !== template.target_region.city_code));
  const match = candidate?.match || template.match;
  const matchWarnings = [...new Set([...(template.curriculum.match_warnings || []), ...(match?.warnings || [])])];
  const issues = sections.flatMap((section, index) => !section.id || !section.title.trim() || section.count < 1 || (section.item_scores_x100 || []).length !== section.count || (section.item_scores_x100 || []).some(score => !Number.isInteger(score) || score < 1)
    ? [`第 ${index + 1} 大题的原结构 ID、标题、题数或逐题分值尚未核对`] : []);
  sections.forEach((section, index) => {
    if (section.question_type === 'material_group' && kindsFor(section).some(kind => !kind)) issues.push(`第 ${index + 1} 大题的材料子题类型尚未逐题确认`);
    if (section.question_type === 'material_group') {
      const assigned = groupsFor(section);
      const used = [...new Set(assigned.filter(Boolean))].sort((a, b) => Number(a) - Number(b));
      const firstSeen = [...new Set(assigned.filter(Boolean))];
      if (assigned.some(group => !group) || used.some((group, item) => group !== String(item + 1)) || firstSeen.some((group, item) => group !== String(item + 1))) issues.push(`第 ${index + 1} 大题的材料组尚未按出现顺序连续分配`);
    }
  });
  if (!sections.length) issues.push('未识别出完整大题结构');
  if (!title.trim()) issues.push('请核对原卷标题');
  if (total < 1) issues.push('请核对原卷总分');
  if (total > 0 && subtotal !== total) issues.push(`大题合计 ${subtotal / 100} 分，与卷面总分 ${total / 100} 分不符`);
  if (files.some(item => !item.preview_url || !item.original_url)) issues.push('原卷预览或原件访问地址缺失');
  if (files.some(item => item.media_type === 'application/pdf') && pageCount < 1) issues.push('PDF页数未知，无法逐页预览');
  if (template.blocking_review_items?.length) issues.push(...template.blocking_review_items);
  if (completenessFail) issues.push('附件证据显示原卷不完整，不能通过人工勾选绕过');
  if (imagePreview && (previewState !== 'ready' || Object.values(previewResults).includes('failed'))) issues.push(previewState === 'failed' || Object.values(previewResults).includes('failed')
    ? '原卷预览失败，请重新读取或上传可预览原件后确认' : '正在加载原卷预览，请核对后确认');
  const canConfirm = canUse && !confirmed && template.complete && files.length > 0 && issues.length === 0 && completenessAcknowledged &&
    (!regionDifference || regionDifferenceAcknowledged) && (!(template.review_items?.length) || reviewed);

  const corrections = { structure: { title, total_score_x100: total, duration_minutes: duration, sections: sections.map(section => ({
    section_id: section.id, title: section.title, count: section.count, item_scores_x100: section.item_scores_x100 || [],
    ...(section.question_type === 'material_group' ? {
      slots: kindsFor(section).map((question_type, index) => ({
        slot_id: `${section.id}:slot:${index + 1}`, order: index + 1, question_type,
        score_x100: section.item_scores_x100?.[index] || 0,
        material_group_id: groupsFor(section)[index] ? `mg_${section.id}_${groupsFor(section)[index]}` : null,
      })),
    } : {}),
  })) } };

  return (
    <div className="space-y-4 rounded-2xl border border-indigo-200 bg-indigo-50/40 p-4" aria-label="模板原件与结构核对">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div><h3 className="font-bold text-sm text-slate-900">{title || files[0]?.filename || '参考试卷'}</h3><p className="text-xs text-slate-600">{sourceLabel}</p></div>
        {originalUrl ? <a className="text-xs underline text-indigo-700" href={originalUrl} target="_blank" rel="noreferrer">打开原件</a> : <span className="text-xs text-rose-700">原件地址缺失</span>}
      </div>
      {match && <div className="grid gap-2 sm:grid-cols-2 text-xs">
        <p className="rounded-lg bg-white p-2 text-emerald-800">已核实匹配：{matchText(match.matched) || '无'}</p>
        <p className="rounded-lg bg-amber-50 p-2 text-amber-900">明确差异：{matchText(match.mismatched) || '未检出明确差异'}</p>
        <p className="rounded-lg bg-slate-100 p-2 text-slate-700 sm:col-span-2">尚未核实：{matchText(match.unknown) || '无'}。未核实项不表示匹配，请对照原卷确认适用性。</p>
      </div>}
      <p className="text-xs text-slate-600">教材目录：{template.curriculum.textbook_title || template.curriculum.subject} · {template.curriculum.grade} · {template.curriculum.volume || '册次未知'}；年级匹配：{template.curriculum.grade_match === 'exact' ? '目录精确匹配' : '教师选择，未由目录精确核验'}。</p>
      {!!matchWarnings.length && <ul className="list-disc rounded-lg bg-amber-50 p-2 pl-6 text-xs text-amber-900">{matchWarnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>}
      {candidate?.source?.url ? <a className="text-xs text-indigo-700 underline" href={candidate.source.url} target="_blank" rel="noreferrer">来源：{candidate.source.title || candidate.source.url}</a>
        : candidate?.source?.title && <p className="text-xs text-slate-600">来源：{candidate.source.title}</p>}
      {files.length > 1 && <div className="flex flex-wrap gap-1">{files.map((item, index) => <button key={item.asset_id} type="button" onClick={() => setFileIndex(index)} className={`rounded-md border px-2 py-1 text-xs ${index === fileIndex ? 'border-indigo-600 bg-white text-indigo-700' : 'border-slate-300 bg-white text-slate-600'}`}>{index + 1}. {item.filename}</button>)}</div>}
      {isPdf && pdfPageUrl && <div className="space-y-2">
        <div className="flex items-center justify-between text-xs"><span>{file.filename} · 第 {pdfPage} / {pageCount} 页</span><div className="flex gap-2">
          <button type="button" disabled={pdfPage <= 1} onClick={() => setPdfPage(page => page - 1)} className="rounded border px-2 py-1 disabled:opacity-40">上一页</button>
          <button type="button" disabled={pdfPage >= pageCount} onClick={() => setPdfPage(page => page + 1)} className="rounded border px-2 py-1 disabled:opacity-40">下一页</button>
        </div></div>
        <img key={pdfPageUrl} src={pdfPageUrl} onLoad={() => previewFinished('ready')} onError={() => previewFinished('failed')} alt={`原卷第 ${pdfPage} 页`} className="max-h-[32rem] w-full rounded-lg border border-slate-300 bg-white object-contain" />
      </div>}
      {!isPdf && file?.media_type.startsWith('image/') && previewUrl && <img key={previewUrl} src={previewUrl} onLoad={() => previewFinished('ready')} onError={() => previewFinished('failed')} alt={`原卷预览：${file.filename}`} className="max-h-[32rem] w-full rounded-lg border border-slate-300 bg-white object-contain" />}
      {!isPdf && !file?.media_type.startsWith('image/') && <p className="rounded-lg bg-slate-100 p-2 text-xs text-slate-700">Word原件请使用“打开原件”下载核对；页面解析结构不能替代原文件。</p>}
      <div className={`rounded-lg p-2 text-xs ${completenessFail ? 'bg-rose-50 text-rose-800' : 'bg-slate-100 text-slate-700'}`}>
        <p>服务端附件核对：页数 {evidence?.page_count ?? '未知'} / 原卷声明 {evidence?.declared_page_count ?? '未知'}；文本覆盖 {evidence?.page_text_coverage ?? '未知'}；缺页 {evidence?.missing_pages?.join('、') || '未报告'}。</p>
        <label className="mt-2 flex items-start gap-2"><input type="checkbox" checked={completenessAcknowledged} disabled={confirmed || completenessFail} onChange={event => setCompletenessAcknowledged(event.target.checked)} /><span>我已逐页核对预览原卷页数与完整性</span></label>
      </div>
      {template.structure.sections.some(section => /听力|listening/i.test(section.title)) && <p role="status" className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900">模板含听力栏目，但本次上传接口未提供听力音频；版面结构不代表已有可用听力素材。</p>}
      {regionDifference && <div role="status" className="rounded-lg bg-amber-100 p-2 text-xs font-semibold text-amber-900">
        <p>{template.source_region?.province_code === template.target_region.province_code ? '这是同省其他城市的参考卷。' : '原卷来源地区与本次目标地区不同。'}确认后会保留原卷来源地区。</p>
        <label className="mt-2 flex items-start gap-2"><input type="checkbox" checked={regionDifferenceAcknowledged} disabled={confirmed} onChange={event => setRegionDifferenceAcknowledged(event.target.checked)} /><span>我已理解地区差异，仍选择此模板作为本次参考</span></label>
      </div>}
      {!template.source_region && <p className="text-xs text-amber-800">原卷来源地区未知；本次目标地区不会被标成原卷地区。</p>}
      {!template.complete && <p role="alert" className="text-xs font-semibold text-rose-700">原件或结构不完整，不能确认为本次模板。</p>}
      {!!template.review_items?.length && <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950"><b>待核对项</b><ul className="mt-1 list-disc pl-5">{template.review_items.map((item, index) => <li key={index}>{item}</li>)}</ul><label className="mt-2 flex items-start gap-2"><input type="checkbox" checked={reviewed} onChange={event => setReviewed(event.target.checked)} /><span>我已对照原卷核对上述待核对项</span></label></div>}
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        <label className="text-xs">模板标题<input disabled={confirmed} value={title} onChange={event => setTitle(event.target.value)} className="mt-1 w-full rounded border px-2 py-1.5 disabled:bg-slate-100" /></label>
        <label className="text-xs">卷面总分<input disabled={confirmed} type="number" min="1" value={total / 100 || ''} onChange={event => setTotal(Math.round(Number(event.target.value) * 100))} className="mt-1 w-full rounded border px-2 py-1.5 disabled:bg-slate-100" /></label>
        <label className="text-xs">时长（分钟）<input disabled={confirmed} type="number" min="1" value={duration || ''} onChange={event => setDuration(Number(event.target.value) || null)} className="mt-1 w-full rounded border px-2 py-1.5 disabled:bg-slate-100" /></label>
      </div>
      <div className="space-y-2">{sections.map((section, index) => <div key={section.id || index} className="grid grid-cols-1 gap-2 rounded-lg border bg-white p-2 sm:grid-cols-[minmax(0,1fr)_5rem_6rem]">
        <label className="text-[11px]">大题 {index + 1}<input disabled={confirmed} value={section.title} onChange={event => updateSection(index, { title: event.target.value })} className="mt-1 w-full rounded border px-2 py-1.5 text-xs disabled:bg-slate-100" /></label>
        <label className="text-[11px]">题数<input readOnly value={section.count} className="mt-1 w-full rounded border bg-slate-50 px-2 py-1.5 text-xs" /></label>
        <label className="text-[11px] sm:col-span-3">逐题分值（逗号分隔）<input disabled={confirmed} value={scoreInputs[index] || ''} onChange={event => updateScores(index, event.target.value)} className="mt-1 w-full rounded border px-2 py-1.5 text-xs disabled:bg-slate-100" placeholder="例如：4, 4, 6" /></label>
        {section.question_type === 'material_group' && <MaterialSlotsEditor sectionId={section.id} count={section.count} scores={section.item_scores_x100 || []} values={kindsFor(section)} groupNumbers={groupsFor(section)} disabled={confirmed} onTypeChange={(slotIndex, kind) => updateSlotKind(section, slotIndex, kind)} onGroupChange={(slotIndex, group) => updateSlotGroup(section, slotIndex, group)} />}
        {issues.some(issue => issue.includes(`第 ${index + 1} 大题`)) && <span className="text-xs text-rose-700">标题、题数、分值需为有效值</span>}
      </div>)}</div>
      {issues.length > 0 && <p role="alert" className="text-xs text-rose-700">{issues.join('；')}</p>}
      <button type="button" onClick={() => void onConfirm(corrections, regionDifferenceAcknowledged)} disabled={!canConfirm || confirming || confirmed} className="w-full rounded-xl bg-indigo-700 px-4 py-2.5 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-40">{confirmed ? '此模板已确认' : confirming ? '正在提交模板确认…' : '确认此模板用于本次试卷'}</button>
    </div>
  );
};
