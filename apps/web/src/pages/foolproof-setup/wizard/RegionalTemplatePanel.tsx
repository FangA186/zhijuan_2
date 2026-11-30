import React, { useEffect, useRef, useState } from 'react';
import { api } from '../../../lib/api';
import type { ExamSpec } from '../../../types/spec';
import type { ConfirmedTemplateRef, RegionCatalog, TemplateRecord } from '../../../types/regionalTemplate';
import type { TemplateParseJob, TemplateUploadAccepted } from '../../../types/templateDocument';
import type { FoolproofSetupModel } from '../FoolproofSetupModel';
import { RegionPair } from './RegionSelectors';
import { TemplateUploadPanel } from './TemplateUploadPanel';
import { TemplateDocumentEditor } from './TemplateDocumentEditor';
import { TemplateRecordSummary } from './TemplateRecordSummary';
import { confirmedTemplateSpec, sameTemplateCurriculum } from './confirmedTemplateSpec';
import { currentRegion, readRegion, REGION_KEY, sameRegion, SOURCE_KEY, UPLOAD_KEY } from './regionalTemplateHelpers';
import { useTemplateSelectionRecovery } from './useTemplateSelectionRecovery';

export const RegionalTemplatePanel: React.FC<{ model: FoolproofSetupModel }> = ({ model }) => {
  const { spec } = model;
  const specRef = useRef(spec); specRef.current = spec;
  const [catalog, setCatalog] = useState<RegionCatalog | null>(null);
  const [catalogError, setCatalogError] = useState('');
  const [region, setRegion] = useState(() => readRegion(spec));
  const [record, setRecord] = useState<TemplateRecord | null>(null);
  const [latestParseJob, setLatestParseJob] = useState<TemplateParseJob | null>(null);
  const [editor, setEditor] = useState<{ templateId: string; parseJobId?: string } | null>(null);
  const [hasDraft, setHasDraft] = useState<boolean | null>(null);
  const [reparsing, setReparsing] = useState(false);
  const [reparseUnknown, setReparseUnknown] = useState(false);
  const reparseAttempt = useRef<{ templateId: string; baseVersion: number; key: string } | null>(null);
  const [message, setMessage] = useState('');
  const regionRef = useRef(region); regionRef.current = region;
  const target = currentRegion(region);
  const curriculum = {
    textbook_id: spec.material_id || undefined,
    subject: spec.subject_label || spec.subject_code,
    grade: spec.grade_label,
    volume: spec.module || undefined,
  };

  useTemplateSelectionRecovery({ model, specRef, regionRef, setCatalog, setCatalogError, setRegion, setRecord, setLatestParseJob, setEditor, setMessage });

  const updateRegion = (province_code: string, city_code: string) => {
    const next = { province_code, city_code, data_version: catalog?.data_version || region.data_version };
    setRegion(next); localStorage.setItem(REGION_KEY, JSON.stringify(next));
    model.setSpec(prev => prev ? { ...prev, region: next, confirmed_template: null } : prev);
    model.setTemplateApplied(null); model.setPreview(null); setMessage('');
  };

  const onParseStarted = (job: TemplateUploadAccepted) => {
    let storageFailed = false;
    try { localStorage.setItem(UPLOAD_KEY, job.template_id); } catch { storageFailed = true; }
    setRecord(null); setLatestParseJob(null); setEditor({ templateId: job.template_id, parseJobId: job.parse_job_id });
    setMessage(storageFailed ? '原件已保存，但本地恢复标记无法写入；请保持页面打开。' : '原件已保存，正在进行异步解析。'); model.setPreview(null);
    model.setSpec(prev => prev ? { ...prev, confirmed_template: null } : prev); model.setTemplateApplied(null);
  };

  const activeRecord = record;

  const commitConfirmedSpec = (next: ExamSpec, name: string) => {
    let storageFailed = false;
    try {
      localStorage.setItem(REGION_KEY, JSON.stringify(next.region));
      localStorage.setItem(SOURCE_KEY, 'uploaded');
    } catch { storageFailed = true; }
    model.setSpec(next); model.setTemplateApplied({ source: 'uploaded', name }); model.setPreview(null);
    setMessage(storageFailed
      ? '确认记录已在服务端保存；浏览器草稿无法写入，请保持页面打开并在完成考查范围后继续保存规格。'
      : '模板已确认；完成考查范围后，规格会在规划前一起保存。');
  };

  const startReparse = async () => {
    if (!activeRecord || reparsing) return;
    setReparsing(true); setMessage('');
    try {
      if (!reparseAttempt.current || reparseAttempt.current.templateId !== activeRecord.template_id) {
        let baseVersion = 0;
        try { baseVersion = (await api.getTemplateDraft(activeRecord.template_id)).draft_version; }
        catch (error) {
          const status = typeof error === 'object' && error !== null && 'status' in error ? Number(error.status) : 0;
          if (status !== 404) throw error;
        }
        reparseAttempt.current = { templateId: activeRecord.template_id, baseVersion, key: crypto.randomUUID() };
      }
      const attempt = reparseAttempt.current;
      const job = await api.reparseTemplate(attempt.templateId, attempt.baseVersion, attempt.key);
      reparseAttempt.current = null; setReparseUnknown(false);
      setEditor({ templateId: activeRecord.template_id, parseJobId: job.parse_job_id });
      void api.getLatestTemplateParseJob(activeRecord.template_id).then(setLatestParseJob).catch(() => {});
    } catch (error) {
      const known = typeof error === 'object' && error !== null && 'status' in error;
      if (known) { reparseAttempt.current = null; setReparseUnknown(false); }
      else setReparseUnknown(true);
      setMessage(`AI重新解析${known ? '未能启动' : '结果未知'}：${error instanceof Error ? error.message : '状态未知'}`);
    }
    finally { setReparsing(false); }
  };

  const acceptConfirmed = async (result: { confirmation_id: string; template_version: number; structure_version: number; target_region: NonNullable<typeof target>; source_completeness_acknowledged: boolean; acknowledge_region_difference: boolean }) => {
    if (!target || !sameRegion(regionRef.current, target)) { setMessage('确认已提交，但当前地区已改变；请重新读取模板确认状态。'); return; }
    try {
      const saved = await api.getTemplate(editor?.templateId || '', result.template_version);
      if (saved.source_kind !== 'upload' || !saved.complete || !sameRegion(saved.target_region, target) || !sameTemplateCurriculum(specRef.current, saved)) { setMessage('模板已确认，但当前配置已改变；请重新核对。'); return; }
      const reference: ConfirmedTemplateRef = { template_id: saved.template_id, template_version: result.template_version, structure_version: result.structure_version,
        confirmation_id: result.confirmation_id, target_region: result.target_region, acknowledge_region_difference: result.acknowledge_region_difference,
        source_completeness_acknowledged: result.source_completeness_acknowledged };
      setRecord(saved); setEditor(null);
      commitConfirmedSpec(confirmedTemplateSpec(specRef.current, saved, reference), saved.structure.title || saved.file_refs[0]?.filename || saved.template_id);
    } catch (error) { setMessage(`读取已确认模板失败：${error instanceof Error ? error.message : '状态未知'}`); }
  };

  const isSelectedTarget = (template: TemplateRecord) => !!target && sameRegion(template.target_region, target);
  const isCurrentCurriculum = (template: TemplateRecord) =>
    template.curriculum.textbook_id === curriculum.textbook_id && template.curriculum.subject === curriculum.subject &&
    template.curriculum.grade === curriculum.grade && template.curriculum.volume === curriculum.volume && template.purpose === spec.purpose;
  const confirmed = (template: TemplateRecord) => spec.confirmed_template?.template_id === template.template_id &&
    spec.confirmed_template.template_version === template.template_version && spec.confirmed_template.structure_version === template.structure_version;
  const restoreJobId = latestParseJob && (['QUEUED', 'RUNNING', 'RECONCILING', 'FAILED'].includes(latestParseJob.status) || latestParseJob.proposal_available)
    ? latestParseJob.job_id : undefined;
  const closeEditor = () => {
    const current = editor; setEditor(null);
    const refresh = () => {
      if (!current) return;
      void api.getTemplate(current.templateId).then(async saved => {
        setRecord(saved); setLatestParseJob(await api.getLatestTemplateParseJob(current.templateId));
      }).catch(() => {});
    };
    if (current?.parseJobId) void api.cancelTemplateParseJob(current.parseJobId).then(job => {
      if (job.status === 'COMPLETED' && job.output_draft_version != null) { model.setSpec(prev => prev ? { ...prev, confirmed_template: null } : prev); model.setTemplateApplied(null); }
      refresh();
    }).catch(refresh);
    else if (current) refresh();
  };
  useEffect(() => {
    if (!activeRecord) { setHasDraft(null); return; }
    api.getTemplateDraft(activeRecord.template_id).then(() => setHasDraft(true)).catch(error => {
      const status = typeof error === 'object' && error !== null && 'status' in error ? Number(error.status) : 0;
      setHasDraft(status === 404 ? false : null);
    });
  }, [activeRecord?.template_id, activeRecord?.template_version]);

  return (
    <div className="space-y-5 border-b border-slate-200 pb-5">
      <div><h2 className="text-lg font-bold text-slate-900">地区模板与考查范围</h2><p className="mt-1 text-xs text-slate-600">参考卷为必填：先选原卷文件与目标省市，再上传、核对结构并主动确认。已确认且适用的上传卷可继续使用。</p></div>
      <TemplateUploadPanel spec={spec} target={target} catalog={catalog} onParseStarted={onParseStarted} />
      <RegionPair label="本次目标地区（必填）" catalog={catalog} province={region.province_code} city={region.city_code}
        onProvince={value => updateRegion(value, '')} onCity={value => updateRegion(region.province_code, value)} />
      {catalogError && <p role="alert" className="text-xs text-rose-700">省市目录不可用：{catalogError}。地区未知时不能上传或确认。</p>}
      {activeRecord && <TemplateRecordSummary template={activeRecord} latestParseJob={latestParseJob} confirmed={confirmed(activeRecord)} canUse={activeRecord.source_kind === 'upload' && isSelectedTarget(activeRecord) && isCurrentCurriculum(activeRecord)} hasDraft={hasDraft} busy={reparsing} unknown={reparseUnknown}
        onOpen={() => setEditor({ templateId: activeRecord.template_id, parseJobId: restoreJobId })} onReparse={() => void startReparse()} />}
      {activeRecord && !isSelectedTarget(activeRecord) && <p role="alert" className="text-xs text-rose-700">模板目标地区与当前地区不同，不能确认为本次模板；请在当前地区重新上传参考卷。</p>}
      {activeRecord && !isCurrentCurriculum(activeRecord) && <p role="alert" className="text-xs text-rose-700">模板教材、学科、年级、册次或用途与当前配置不一致，不能确认。</p>}
      {message && <p role="status" className="break-words text-xs text-slate-700">{message}</p>}
      {spec.confirmed_template && <p role="status" className="text-xs font-semibold text-emerald-800">已主动确认模板 {spec.confirmed_template.template_id}（版本 {spec.confirmed_template.template_version}）。当前使用已确认的上传参考卷。</p>}
      {editor && <TemplateDocumentEditor templateId={editor.templateId} parseJobId={editor.parseJobId} canUse={Boolean(target && (!record || isSelectedTarget(record) && isCurrentCurriculum(record)))} targetRegion={target} curriculum={curriculum} purpose={spec.purpose}
        onClose={closeEditor}
        onParsed={() => { model.setSpec(prev => prev ? { ...prev, confirmed_template: null } : prev); model.setTemplateApplied(null); model.setPreview(null); setMessage('解析完成；模板现在是未确认草稿，请核对内容、原件和待核对项后重新确认。'); }}
        onConfirmed={acceptConfirmed} />}
    </div>
  );
};
