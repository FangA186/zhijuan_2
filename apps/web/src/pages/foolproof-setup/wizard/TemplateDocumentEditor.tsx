import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from '../../../lib/api';
import type { TemplateRecord } from '../../../types/regionalTemplate';
import type { RegionSelection, TemplateCurriculum } from '../../../types/regionalTemplate';
import type { TemplatePurpose } from '../../../types/regionalTemplate';
import type { TemplateParseJob } from '../../../types/templateDocument';
import { scoreAudit } from '../../../lib/templateDocumentOperations';
import { templateParseStage, templateParseProgress } from '../../../lib/templateParseDisplay';
import { TemplateEditorHeader } from './TemplateEditorHeader';
import { TemplateEditorBody } from './TemplateEditorBody';
import { TemplateParseProgress } from './TemplateParseProgress';
import { useTemplateDraft } from './useTemplateDraft';

interface Props {
  templateId: string; parseJobId?: string; canUse: boolean; targetRegion: RegionSelection | null; curriculum: TemplateCurriculum; purpose: TemplatePurpose; onClose: () => void;
  onParsed: () => void;
  onConfirmed: (result: { confirmation_id: string; template_version: number; structure_version: number; target_region: { province_code: string; city_code: string; data_version: string }; source_completeness_acknowledged: boolean; acknowledge_region_difference: boolean }) => void | Promise<void>;
}

const ACTIVE = new Set(['QUEUED', 'RUNNING', 'RECONCILING']);
export const TemplateDocumentEditor: React.FC<Props> = ({ templateId, parseJobId, canUse, targetRegion, curriculum, purpose, onClose, onParsed, onConfirmed }) => {
  const draft = useTemplateDraft(templateId);
  const [job, setJob] = useState<TemplateParseJob | null>(null); const [record, setRecord] = useState<TemplateRecord | null>(null);
  const [message, setMessage] = useState(''); const [confirming, setConfirming] = useState(false);
  const [adopting, setAdopting] = useState(false);
  const [reconciling, setReconciling] = useState(false);
  const [composing, setComposing] = useState(false); const composingRef = useRef(false);
  const jobRef = useRef<TemplateParseJob | null>(null); const completedJobRef = useRef('');
  const onParsedRef = useRef(onParsed); onParsedRef.current = onParsed;
  const loadingRef = useRef(draft.loading); loadingRef.current = draft.loading;
  const conflictRef = useRef(draft.conflict); conflictRef.current = draft.conflict;
  const [sourceAck, setSourceAck] = useState(false); const [regionAck, setRegionAck] = useState(false);
  const [previewReady, setPreviewReady] = useState(false);
  const [selected, setSelected] = useState<Set<string>>(new Set()); const [showOutline, setShowOutline] = useState(false); const [showOriginal, setShowOriginal] = useState(false);
  const [anchor, setAnchor] = useState<{ asset_id: string | null; page: number | null } | null>(null);
  const parseActive = Boolean(parseJobId && (!job || ACTIVE.has(job.status)));
  const composition = (value: boolean) => { composingRef.current = value; setComposing(value); };
  const applyJobSnapshot = (next: TemplateParseJob) => {
    const current = jobRef.current;
    if (current?.job_id === next.job_id && (next.version < current.version ||
      next.version === current.version && !ACTIVE.has(current.status) && ACTIVE.has(next.status))) return false;
    jobRef.current = next; setJob(next); return true;
  };
  const applyJobOutcome = async (status: TemplateParseJob) => {
    if (status.status === 'COMPLETED') {
      const key = `${status.job_id}:${status.version}:${status.output_draft_version}:${status.proposal_available}`;
      if (completedJobRef.current === key || loadingRef.current) return;
      completedJobRef.current = key;
      if (status.proposal_available) { setMessage('解析已完成，但结果晚于当前草稿。它不会自动覆盖编辑；如需替换当前草稿，请主动确认采用。'); return; }
      if (status.result_discarded) { setMessage('解析结果与当前草稿版本不匹配，已隔离；当前编辑内容保留。'); return; }
      if (status.output_draft_version == null) { setMessage('解析已完成，但未返回可用草稿版本；当前编辑内容保留。'); return; }
      if (!conflictRef.current) await draft.load();
      try { setRecord(await api.getTemplate(templateId)); } catch { setMessage(current => current || '原件信息读取失败，无法确认完整性。'); }
      onParsedRef.current();
    } else if (status.status === 'FAILED') setMessage(`解析失败：${status.error || status.error_code || '请保留原件后重新发起解析'}`);
    else if (status.status === 'CANCELLED') setMessage('解析已取消；原件和当前草稿保留。');
  };

  useEffect(() => {
    if (parseJobId) return;
    api.getTemplate(templateId).then(setRecord).catch(error => setMessage(`原件信息读取失败：${error instanceof Error ? error.message : '未知错误'}`));
  }, [parseJobId, templateId]);

  useEffect(() => {
    if (!parseJobId) return;
    let alive = true; let timer = 0;
    const poll = async () => {
      if (!alive) return;
      try {
        const status = await api.getTemplateParseJob(parseJobId);
        if (!alive) return;
        if (status.status === 'COMPLETED' && loadingRef.current) { applyJobSnapshot(status); timer = window.setTimeout(poll, 300); return; }
        if (!applyJobSnapshot(status)) {
          if (alive && jobRef.current && ACTIVE.has(jobRef.current.status)) timer = window.setTimeout(poll, 1200);
          return;
        }
        if (ACTIVE.has(status.status)) { timer = window.setTimeout(poll, 1200); return; }
        await applyJobOutcome(status);
      } catch (error) {
        if (alive) { setMessage(`读取解析任务失败：${error instanceof Error ? error.message : '任务状态未知'}`); timer = window.setTimeout(poll, 2000); }
      }
    };
    void poll();
    return () => { alive = false; window.clearTimeout(timer); };
  }, [draft.load, parseJobId, templateId]);

  useEffect(() => {
    if (job?.status === 'COMPLETED' && !draft.loading) void applyJobOutcome(job);
  }, [draft.load, draft.loading, job, templateId]);

  useEffect(() => {
    if (!record) return;
    const regionDifferent = Boolean(record.source_region && (record.source_region.province_code !== record.target_region.province_code || record.source_region.city_code !== record.target_region.city_code));
    if (!regionDifferent) setRegionAck(true);
  }, [record]);

  useEffect(() => {
    if (!draft.document || draft.loading || draft.saving || parseActive || composing || draft.saved || draft.conflict) return;
    const timer = window.setTimeout(() => { if (!composingRef.current) void draft.save(); }, 1000);
    return () => window.clearTimeout(timer);
  }, [composing, draft.conflict, draft.document, draft.loading, draft.save, draft.saved, draft.saving, parseActive]);

  useEffect(() => {
    const keydown = (event: KeyboardEvent) => {
      if (composingRef.current || event.isComposing) return;
      const mod = event.metaKey || event.ctrlKey;
      if (mod && event.key.toLowerCase() === 'z') { event.preventDefault(); event.shiftKey ? draft.redo() : draft.undo(); }
      else if (mod && event.key.toLowerCase() === 's') { event.preventDefault(); void draft.save(); }
    };
    window.addEventListener('keydown', keydown);
    return () => window.removeEventListener('keydown', keydown);
  }, [draft.redo, draft.save, draft.undo]);

  const document = draft.document;
  const scores = document ? scoreAudit(document) : null;
  const scoreMatches = Boolean(scores?.matches);
  const regionDifference = Boolean(record?.source_region && (record.source_region.province_code !== record.target_region.province_code || record.source_region.city_code !== record.target_region.city_code));
  const contextMatches = Boolean(record && targetRegion && record.target_region.province_code === targetRegion.province_code && record.target_region.city_code === targetRegion.city_code && record.target_region.data_version === targetRegion.data_version &&
    record.curriculum.textbook_id === curriculum.textbook_id && record.curriculum.subject === curriculum.subject && record.curriculum.grade === curriculum.grade && record.curriculum.volume === curriculum.volume && record.purpose === purpose);
  const coverageResolved = Boolean(document && document.unresolved.length === 0 && document.source_handling.every(item => item.disposition !== 'unclassified' && (item.disposition !== 'excluded' || item.teacher_acknowledged)));
  const canConfirm = Boolean(document && record && canUse && contextMatches && scoreMatches && coverageResolved && previewReady && sourceAck && (!regionDifference || regionAck) && draft.saved && !draft.conflict && !confirming && !parseActive && !composing);
  const saveNow = () => {
    if (composingRef.current) { setMessage('中文输入法仍在组合输入，请结束输入后再保存。'); return; }
    void draft.save();
  };
  const confirm = async () => {
    if (composingRef.current) { setMessage('中文输入法仍在组合输入，请结束输入后再确认。'); return; }
    if (!document || !record || !canConfirm) return;
    setConfirming(true); setMessage('');
    try {
      const saved = await draft.save();
      if (!saved) throw new Error('草稿保存失败或发生版本冲突；本地修改已保留。');
      const result = await api.confirmTemplateDocument(templateId, saved.draftVersion, saved.etag, {
        target_region: record.target_region, source_completeness_acknowledged: sourceAck, acknowledge_region_difference: regionAck,
      });
      await onConfirmed({ ...result, target_region: record.target_region, source_completeness_acknowledged: sourceAck, acknowledge_region_difference: regionAck });
    } catch (error) { setMessage(`确认失败：${error instanceof Error ? error.message : '状态未知，请读取最新草稿版本'}`); }
    finally { setConfirming(false); }
  };
  const cancelParse = async () => {
    if (!job?.job_id) return;
    try { applyJobSnapshot(await api.cancelTemplateParseJob(job.job_id)); }
    catch (error) { setMessage(`取消请求失败：${error instanceof Error ? error.message : '状态未知'}`); }
  };
  const reconcileParse = async () => {
    const current = jobRef.current;
    if (current?.status !== 'RECONCILING' || reconciling) return;
    setReconciling(true); setMessage('');
    try {
      const result = await api.reconcileTemplateParseJob(current.job_id);
      if (applyJobSnapshot(result)) {
        if (result.status === 'RECONCILING') setMessage('解析状态仍在核对；系统只读取原调用结果，不会重新提交模型请求。');
        else await applyJobOutcome(result);
      }
    } catch (error) {
      setMessage(`核对解析状态失败：${error instanceof Error ? error.message : '结果仍未知'}。不会自动重新解析，请稍后再次核对。`);
    } finally { setReconciling(false); }
  };
  const adoptProposal = async () => {
    if (!job?.job_id || !job.proposal_available || adopting) return;
    if (composingRef.current) { setMessage('中文输入法仍在组合输入，请结束输入后再采用解析结果。'); return; }
    if (!window.confirm('采用迟到的 AI 解析会以解析结果替换当前教师草稿。系统会先保存当前草稿；确认继续？')) return;
    setAdopting(true); setMessage('');
    try {
      const saved = await draft.save();
      if (!saved) throw new Error('当前草稿保存失败或版本冲突；本地修改仍保留。');
      await api.adoptTemplateParseProposal(job.job_id, saved.etag, saved.draftVersion);
      await draft.load();
      applyJobSnapshot(await api.getTemplateParseJob(job.job_id));
      setMessage('迟到的解析结果已采用并保存为新草稿版本。');
    } catch (error) { setMessage(`采用解析结果失败：${error instanceof Error ? error.message : '状态未知，请读取草稿版本'}`); }
    finally { setAdopting(false); }
  };
  const saveStatus = draft.conflict ? '版本冲突 · 本地保留' : draft.saving ? '正在保存…' : draft.saved ? `已保存 · v${draft.draftVersion}` : composing ? '输入法组合中…' : '有未保存修改';

  return createPortal(<div className="fixed inset-0 z-[100] m-0 flex h-[100dvh] min-h-0 flex-col overflow-hidden bg-white" aria-label="参考卷编辑工作区">
    <TemplateEditorHeader status={job && ACTIVE.has(job.status) ? templateParseStage(job.stage || job.status) : saveStatus} canUndo={draft.canUndo} canRedo={draft.canRedo} canConfirm={canConfirm} onBack={onClose} onSave={saveNow}
      outlineExpanded={showOutline} originalExpanded={showOriginal} onUndo={draft.undo} onRedo={draft.redo} onConfirm={() => void confirm()} onOutline={() => setShowOutline(value => !value)} onOriginal={() => setShowOriginal(value => !value)} />
    {(message || draft.error || draft.conflict) && <div className={`border-b px-4 py-2 text-xs ${draft.conflict ? 'bg-rose-50 text-rose-800' : 'bg-amber-50 text-amber-900'}`} role={draft.conflict ? 'alert' : 'status'}>
      {draft.conflict ? '草稿版本冲突。本地修改保持在此页面和本机副本中，没有覆盖服务器版本。' : message || draft.error}
      {job?.proposal_available && <button type="button" disabled={adopting || draft.conflict} onClick={() => void adoptProposal()} className="ml-3 rounded border border-amber-500 px-2 py-1 font-semibold disabled:opacity-40">以解析结果替换当前草稿</button>}
      {draft.conflict && <span className="ml-2"><button type="button" onClick={() => { draft.setConflict(false); void draft.load(); }} className="underline">重新载入服务器草稿</button> · 可在当前页面复制或恢复本机副本</span>}
    </div>}
    {job && !ACTIVE.has(job.status) && <p role="status" className="border-b bg-slate-50 px-4 py-2 text-xs text-slate-600">{templateParseStage(job.status)} · 总用时：{templateParseProgress(job).seconds === null ? '待确认' : templateParseProgress(job).elapsed}</p>}
    {draft.restoreAvailable && <div className="border-b bg-indigo-50 px-4 py-2 text-xs text-indigo-900">发现未保存的本机副本。<button type="button" onClick={draft.restore} className="ml-2 font-bold underline">恢复本地修改</button></div>}
    <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
    {draft.loading ? <div role="status" className="flex min-h-full items-center justify-center p-8 text-sm text-slate-600">正在读取试卷草稿…</div>
      : parseActive ? <TemplateParseProgress job={job} reconciling={reconciling} onCancel={() => void cancelParse()} onReconcile={() => void reconcileParse()} />
      : document && <div inert={adopting} className={adopting ? 'opacity-60' : undefined}><TemplateEditorBody document={document} draftVersion={draft.draftVersion} record={record} assetUrls={draft.assetUrls} assetDetails={draft.assetDetails} selected={selected} onSelected={setSelected} onChange={draft.change} onLocate={(assetId, page) => { setAnchor({ asset_id: assetId, page }); setShowOriginal(true); }} onComposition={composition}
        showOutline={showOutline} showOriginal={showOriginal} anchor={anchor} sourceAck={sourceAck} regionAck={regionAck} onSourceAck={setSourceAck} onRegionAck={setRegionAck} onPreviewReady={setPreviewReady} /></div>}
    </div>
  </div>, window.document.body);
};
