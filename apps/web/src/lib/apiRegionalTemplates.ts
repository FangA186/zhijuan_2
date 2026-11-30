import { ApiExamFiles } from './apiExamFiles';
import type {
  RegionCatalog, TemplateCandidate, TemplateConfirmation, TemplateCurrentSelection, TemplateRecord,
  TemplateSearchJob, TemplateSearchPayload, TemplateUploadPayload,
} from '../types/regionalTemplate';
import type { TemplateAnswerBlock, TemplateAssetDetail, TemplateDocument, TemplateParseJob, TemplateUnclassifiedAnswer, TemplateUploadAccepted } from '../types/templateDocument';

type TemplateWireRecord = {
  source_title?: string | null; source_url?: string | null;
  review_items?: (string | { code?: string; message?: string; blocking?: boolean })[];
  structure: { title?: string; sections?: Record<string, any>[]; total_score_x100?: number | null; [key: string]: unknown };
  [key: string]: unknown;
};

function normalizeTemplate<T extends TemplateRecord>(record: T): T {
  const raw = record as unknown as TemplateWireRecord;
  const sections = (raw.structure.sections || []).map(section => ({
    ...section, id: section.section_id || section.id, section_id: section.section_id || section.id,
    count: section.count ?? 0, score_each_x100: section.score_each_x100 ?? section.item_scores_x100?.[0] ?? 0,
    item_scores_x100: section.item_scores_x100 ?? [], total_score_x100: section.total_score_x100 ?? undefined,
    topics: section.topics || [],
  }));
  const fixable = new Set(['SECTION_COUNT_UNKNOWN', 'SECTION_SCORES_UNKNOWN', 'TOTAL_SCORE_CONFLICT',
    'QUESTION_COUNT_COVERAGE_CONFLICT', 'QUESTION_SCORE_COVERAGE_CONFLICT', 'MATERIAL_SUBSLOTS_UNKNOWN']);
  const blocking = (raw.review_items || []).filter(item => typeof item !== 'string' && item.blocking && !fixable.has(item.code || ''))
    .map(item => typeof item === 'string' ? item : `${item.code || '待核对'}：${item.message || ''}`);
  return { ...record, source: { title: raw.source_title, url: raw.source_url },
    blocking_review_items: blocking,
    review_items: (raw.review_items || []).map(item => typeof item === 'string' ? item : `${item.code || '待核对'}：${item.message || ''}`),
    structure: { ...raw.structure, total_score_x100: raw.structure.total_score_x100 ?? undefined,
      sections },
  } as T;
}

function normalizeJob(job: TemplateSearchJob): TemplateSearchJob {
  return { ...job, candidates: job.candidates.map(item => normalizeTemplate(item as TemplateCandidate)) };
}

export class ApiRegionalTemplates extends ApiExamFiles {
  public async getRegions(): Promise<RegionCatalog> {
    return this.responseJson<RegionCatalog>(await fetch(`${this.baseUrl}/exams/regions`));
  }

  public async uploadTemplate(files: File[], payload: TemplateUploadPayload, idempotencyKey: string = crypto.randomUUID()): Promise<TemplateUploadAccepted> {
    const encoded = await Promise.all(files.map(file => new Promise<{ filename: string; content_base64: string }>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve({ filename: file.name, content_base64: String(reader.result).split(',')[1] || '' });
      reader.onerror = () => reject(new Error(`读取文件失败：${file.name}`));
      reader.readAsDataURL(file);
    })));
    const res = await fetch(`${this.baseUrl}/exams/templates/upload`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey },
      body: JSON.stringify({ ...payload, files: encoded }),
    });
    return this.responseJson<TemplateUploadAccepted>(res);
  }

  public async previewTemplateFile(file: File): Promise<Blob> {
    const encoded = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
      reader.onerror = () => reject(new Error('读取参考卷失败'));
      reader.readAsDataURL(file);
    });
    const res = await fetch(`${this.baseUrl}/exams/templates/preview-file`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ files: [{ filename: file.name, content_base64: encoded }] }),
    });
    if (!res.ok) await this.responseJson(res);
    return res.blob();
  }

  public async getTemplateParseJob(id: string): Promise<TemplateParseJob> {
    return this.responseJson<TemplateParseJob>(await fetch(`${this.baseUrl}/exams/template-parse/jobs/${encodeURIComponent(id)}`));
  }

  public async reconcileTemplateParseJob(id: string): Promise<TemplateParseJob> {
    return this.responseJson<TemplateParseJob>(await fetch(`${this.baseUrl}/exams/template-parse/jobs/${encodeURIComponent(id)}/reconcile`, { method: 'POST' }));
  }

  public async getLatestTemplateParseJob(templateId: string): Promise<TemplateParseJob | null> {
    try {
      return await this.responseJson<TemplateParseJob>(await fetch(`${this.baseUrl}/exams/templates/${encodeURIComponent(templateId)}/template-parse/jobs/latest`));
    } catch (error) {
      if (typeof error === 'object' && error !== null && 'status' in error && Number(error.status) === 404) return null;
      throw error;
    }
  }

  public async cancelTemplateParseJob(id: string): Promise<TemplateParseJob> {
    return this.responseJson<TemplateParseJob>(await fetch(`${this.baseUrl}/exams/template-parse/jobs/${encodeURIComponent(id)}/cancel`, { method: 'POST' }));
  }

  public async adoptTemplateParseProposal(id: string, etag: string, draftVersion: number): Promise<{ draft_version: number }> {
    return this.responseJson<{ draft_version: number }>(await fetch(`${this.baseUrl}/exams/template-parse/jobs/${encodeURIComponent(id)}/adopt`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'If-Match': etag }, body: JSON.stringify({ draft_version: draftVersion }),
    }));
  }

  public async reparseTemplate(id: string, baseDraftVersion: number, idempotencyKey: string = crypto.randomUUID()): Promise<TemplateUploadAccepted> {
    return this.responseJson<TemplateUploadAccepted>(await fetch(`${this.baseUrl}/exams/templates/${encodeURIComponent(id)}/reparse`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey },
      body: JSON.stringify({ base_draft_version: baseDraftVersion }),
    }));
  }

  public async getTemplateDraft(id: string): Promise<{ document: TemplateDocument; etag: string; draft_version: number; asset_urls: Record<string, string>; asset_details: Record<string, TemplateAssetDetail> }> {
    const res = await fetch(`${this.baseUrl}/exams/template-documents/${encodeURIComponent(id)}/draft`);
    const body = await this.responseJson<{ document: TemplateDocument; draft_version: number; asset_urls?: Record<string, string>; asset_details?: Record<string, TemplateAssetDetail> }>(res);
    const etag = res.headers.get('ETag');
    if (!etag) throw new Error('服务器未返回草稿版本，请稍后重试');
    return { ...body, etag, asset_urls: body.asset_urls || {}, asset_details: body.asset_details || {} };
  }

  public async saveTemplateDraft(id: string, document: TemplateDocument, etag: string, draftVersion: number): Promise<{ document: TemplateDocument; draft_version: number; etag: string }> {
    const res = await fetch(`${this.baseUrl}/exams/template-documents/${encodeURIComponent(id)}/draft`, {
      method: 'PUT', headers: { 'Content-Type': 'application/json', 'If-Match': etag },
      body: JSON.stringify({ draft_version: draftVersion, document }),
    });
    const body = await this.responseJson<{ document: TemplateDocument; draft_version: number }>(res);
    const nextEtag = res.headers.get('ETag');
    if (!nextEtag) throw new Error('服务器未返回新草稿版本；本地修改已保留，请读取服务器草稿后重试');
    return { ...body, etag: nextEtag };
  }

  public async getTemplateAnswers(id: string, draftVersion: number): Promise<{ draft_version: number; answers: TemplateAnswerBlock[]; unclassified: TemplateUnclassifiedAnswer[] }> {
    return this.responseJson(await fetch(`${this.baseUrl}/exams/templates/${encodeURIComponent(id)}/answers?draft_version=${draftVersion}`));
  }

  public async confirmTemplateDocument(id: string, draftVersion: number, etag: string, acknowledgements: {
    target_region: TemplateUploadPayload['target_region']; acknowledge_region_difference: boolean; source_completeness_acknowledged: boolean;
  }): Promise<{
    confirmation_id: string; template_version: number; structure_version: number; structure_projection: Record<string, unknown>;
  }> {
    const res = await fetch(`${this.baseUrl}/exams/templates/${encodeURIComponent(id)}/confirm`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'If-Match': etag },
      body: JSON.stringify({ draft_version: draftVersion, ...acknowledgements }),
    });
    return this.responseJson(res);
  }

  public async getTemplate(id: string, version?: number): Promise<TemplateRecord> {
    const query = version === undefined ? '' : `?version=${version}`;
    return normalizeTemplate(await this.responseJson<TemplateRecord>(await fetch(`${this.baseUrl}/exams/templates/${encodeURIComponent(id)}${query}`)));
  }

  public async getCurrentTemplateSelection(): Promise<TemplateCurrentSelection | null> {
    try {
      return await this.responseJson<TemplateCurrentSelection>(await fetch(`${this.baseUrl}/exams/templates/current-selection`));
    } catch (error) {
      if (typeof error === 'object' && error !== null && 'status' in error && error.status === 404) return null;
      throw error;
    }
  }

  public async startTemplateSearch(payload: TemplateSearchPayload, key: string): Promise<TemplateSearchJob> {
    const res = await fetch(`${this.baseUrl}/exams/template-search/jobs`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify(payload),
    });
    return normalizeJob(await this.responseJson<TemplateSearchJob>(res));
  }

  public async getTemplateSearchJob(id: string): Promise<TemplateSearchJob> {
    return normalizeJob(await this.responseJson<TemplateSearchJob>(await fetch(`${this.baseUrl}/exams/template-search/jobs/${encodeURIComponent(id)}`)));
  }

  public async cancelTemplateSearch(id: string): Promise<TemplateSearchJob> {
    const res = await fetch(`${this.baseUrl}/exams/template-search/jobs/${encodeURIComponent(id)}/cancel`, { method: 'POST' });
    return normalizeJob(await this.responseJson<TemplateSearchJob>(res));
  }

  public async confirmTemplate(id: string, payload: {
    template_version: number; structure_version: number;
    target_region: TemplateUploadPayload['target_region']; corrections: Record<string, unknown>;
    source_completeness_acknowledged: boolean; acknowledge_region_difference: boolean;
  }): Promise<TemplateConfirmation> {
    const res = await fetch(`${this.baseUrl}/exams/templates/${encodeURIComponent(id)}/confirm`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
    });
    return this.responseJson<TemplateConfirmation>(res);
  }

  public templateAssetUrl(templateId: string, assetId: string, download = false): string {
    return `${this.baseUrl}/exams/templates/${encodeURIComponent(templateId)}/assets/${encodeURIComponent(assetId)}?download=${download ? '1' : '0'}`;
  }

  public templatePageUrl(templateId: string, assetId: string, page: number): string {
    return `${this.baseUrl}/exams/templates/${encodeURIComponent(templateId)}/assets/${encodeURIComponent(assetId)}/pages/${page}`;
  }

  public resolveTemplateUrl(url: string): string {
    return new URL(url, new URL(this.baseUrl, window.location.origin)).toString();
  }
}
