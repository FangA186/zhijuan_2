import { useEffect } from 'react';
import type { Dispatch, MutableRefObject, SetStateAction } from 'react';
import { api } from '../../../lib/api';
import type { ExamSpec } from '../../../types/spec';
import type { RegionCatalog, TemplateRecord } from '../../../types/regionalTemplate';
import type { TemplateParseJob } from '../../../types/templateDocument';
import type { FoolproofSetupModel } from '../FoolproofSetupModel';
import { confirmedTemplateSpec, sameTemplateCurriculum } from './confirmedTemplateSpec';
import { currentRegion, readRegion, REGION_KEY, sameRegion, UPLOAD_KEY } from './regionalTemplateHelpers';

const ACTIVE = new Set(['QUEUED', 'RUNNING', 'RECONCILING']);
const restoresProgress = (job: TemplateParseJob | null) => !!job && (ACTIVE.has(job.status) || job.proposal_available === true);

interface Props {
  model: FoolproofSetupModel; specRef: MutableRefObject<ExamSpec>; regionRef: MutableRefObject<ReturnType<typeof readRegion>>;
  setCatalog: (value: RegionCatalog) => void; setCatalogError: (value: string) => void; setRegion: Dispatch<SetStateAction<ReturnType<typeof readRegion>>>;
  setRecord: (value: TemplateRecord | null) => void; setLatestParseJob: (value: TemplateParseJob | null) => void;
  setEditor: (value: { templateId: string; parseJobId?: string } | null) => void; setMessage: (value: string) => void;
}

export function useTemplateSelectionRecovery(props: Props) {
  useEffect(() => {
    let alive = true;
    const loadLatestJob = async (templateId: string) => {
      let job: TemplateParseJob | null = null;
      try { job = await api.getLatestTemplateParseJob(templateId); }
      catch (error) { if (alive) props.setMessage(`读取原卷最近解析状态失败：${error instanceof Error ? error.message : '状态未知'}`); }
      if (alive) {
        props.setLatestParseJob(job);
        if (restoresProgress(job)) props.setEditor({ templateId, parseJobId: job!.job_id });
      }
      return job;
    };
    const loadUpload = async (templateId: string) => {
      const saved = await api.getTemplate(templateId);
      if (saved.source_kind !== 'upload') return null;
      if (alive) { props.setRecord(saved); await loadLatestJob(templateId); }
      return saved;
    };
    api.getRegions().then(data => {
      if (!alive) return;
      props.setCatalog(data); props.setCatalogError('');
      props.setRegion(current => {
        const province = data.provinces.find(item => item.code === current.province_code);
        const cityExists = province?.cities.some(item => item.code === current.city_code);
        const next = { ...current, city_code: cityExists ? current.city_code : '', data_version: data.data_version };
        localStorage.setItem(REGION_KEY, JSON.stringify(next));
        if (!sameRegion(current, next)) props.model.setSpec(prev => prev ? { ...prev, region: next, confirmed_template: null } : prev);
        return next;
      });
    }).catch(error => { if (alive) props.setCatalogError(error instanceof Error ? error.message : '读取省市目录失败'); });

    void api.getCurrentTemplateSelection().then(async selection => {
      const localId = localStorage.getItem(UPLOAD_KEY);
      if (localId && selection?.template_id !== localId) {
        const local = await loadUpload(localId);
        if (local) {
          props.model.setSpec(prev => prev ? { ...prev, region: props.regionRef.current, confirmed_template: null } : prev);
          props.model.setTemplateApplied(null); props.model.setPreview(null);
          if (selection && selection.template_id !== localId) {
            if (alive) props.setMessage('恢复了最近上传的未确认原卷；较早的服务端模板选择未覆盖本地上传。');
          }
          return;
        }
        if (alive) props.setMessage('最近上传的原卷记录无法恢复；为避免旧确认覆盖该上传，未自动切换到其他模板。');
        return;
      }
      if (!selection) return;
      const hasLocalRegion = localStorage.getItem(REGION_KEY) !== null;
      const current = currentRegion(props.regionRef.current);
      const selectedRegion = !current && !hasLocalRegion ? selection.target_region : current;
      if (!current && !hasLocalRegion && alive) {
        props.setRegion(selection.target_region);
        localStorage.setItem(REGION_KEY, JSON.stringify(selection.target_region));
      }
      const curriculumMatches = sameTemplateCurriculum(props.specRef.current, selection);
      if (!selectedRegion || !sameRegion(selectedRegion, selection.target_region) || !curriculumMatches) {
        if (alive) {
          props.setMessage('已确认模板与当前教材、册次、用途或地区不一致；请重新核对并确认后再继续。');
          props.model.setSpec(prev => prev ? { ...prev, region: props.regionRef.current, confirmed_template: null } : prev);
          props.model.setTemplateApplied(null);
          const local = localId ? await loadUpload(localId) : await loadUpload(selection.template_id);
          if (!local && localId) props.setMessage('最近上传的原卷记录无法恢复；旧模板选择保持未确认。');
        }
        return;
      }
      const saved = await api.getTemplate(selection.template_id, selection.template_version);
      if (!alive || !sameRegion(props.regionRef.current, selection.target_region) || !sameTemplateCurriculum(props.specRef.current, selection)) return;
      if (saved.source_kind !== 'upload' || !saved.complete) {
        props.model.setSpec(prev => prev ? { ...prev, confirmed_template: null } : prev); props.model.setTemplateApplied(null);
        props.setMessage('历史模板不是有效的上传参考卷；请上传完整原卷并确认后继续。'); return;
      }
      const latestJob = await loadLatestJob(saved.template_id);
      if (!alive) return;
      props.model.setSpec(prev => prev ? confirmedTemplateSpec(prev, saved, selection) : prev);
      props.model.setPreview(null); props.setRecord(saved);
      props.model.setTemplateApplied({ source: 'uploaded', name: saved.structure.title || saved.file_refs[0]?.filename || saved.template_id });
      if (latestJob?.status === 'FAILED' && !localId) props.setMessage(latestJob.error || '最近一次原卷解析失败；可查看已保存草稿或主动重新解析。');
    }).catch(error => { if (alive) props.setMessage(`读取模板恢复状态失败：${error instanceof Error ? error.message : '状态未知'}`); });

    if (!currentRegion(props.regionRef.current)) props.model.setSpec(prev => prev ? { ...prev, region: props.regionRef.current } : prev);
    return () => { alive = false; };
  }, []);
}
