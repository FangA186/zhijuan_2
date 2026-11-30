import { ApiWorkbench } from './apiWorkbench';
import type { DraftPaper } from '../types/draftPaper';

export class ApiDraftPaper extends ApiWorkbench {
  private async draftRequest(path: string, method = 'GET', body?: unknown, key?: string, timeoutMs = 20000): Promise<DraftPaper> {
    const response = await fetch(this.workbenchUrl(path), {
      method, headers: { ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...(key ? { 'Idempotency-Key': key } : {}) },
      ...(body ? { body: JSON.stringify(body) } : {}), signal: AbortSignal.timeout(timeoutMs),
    });
    return this.responseJson<DraftPaper>(response);
  }
  public requestListeningAudio(id: string, version: number, generationJobId: string, payload: {
    rate_profile: string;
    voices: Record<string, string>;
    narration: Record<string, unknown>;
    rates?: Record<string, string>;
    include_trial_dialog?: boolean;
    item_first_repeat?: boolean;
    read_counts?: Record<string, number>;
    item_texts?: Record<string, Array<{ read_count?: number; turns?: Array<{ speaker: string; text: string }> }>>;
  }, key: string) {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/listening-audio`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, generation_job_id: generationJobId, ...payload }),
    }, 30000);
  }
  private session(id: string, suffix: string) {
    return `sessions/${encodeURIComponent(id)}/${suffix}`;
  }
  public rebuildDraftLayout(id: string, version: number, jobId: string, key: string, allowContentRebind = false,
    outputFormat?: 'word' | 'word_pdf', unscored?: boolean) {
    return this.draftRequest(this.session(id, `layout-jobs/${jobId}/rebuild`), 'POST',
      {target_version: version, allow_content_rebind: allowContentRebind, authorize_model: false,
        ...(outputFormat ? {output_format: outputFormat} : {}), ...(unscored === undefined ? {} : {scoring_not_applicable: unscored})}, key);
  }
  public selectStandardLayout(id: string, version: number, key: string) {
    return this.draftRequest(this.session(id, 'standard-layout'), 'POST', {target_version: version}, key);
  }
  public prepareDraftLayout(id: string, version: number, key: string, outputFormat: 'word' | 'word_pdf' = 'word_pdf', unscored = false) {
    return this.draftRequest(this.session(id, 'layout-jobs'), 'POST',
      {target_version: version, authorize_model: false, output_format: outputFormat, scoring_not_applicable: unscored}, key);
  }
  public continueDraftLayoutReview(id: string, version: number, jobId: string,
    contentRevision: number, candidateSha256: string, key: string) {
    return this.draftRequest(this.session(id, `layout-jobs/${jobId}/continue-review`), 'POST',
      { target_version: version, content_revision: contentRevision, candidate_sha256: candidateSha256, authorize_model: true }, key);
  }
  public adoptDraftLayout(id: string, version: number, jobId: string, key: string) {
    return this.draftRequest(this.session(id, `layout-jobs/${jobId}/adopt`), 'POST', {target_version: version}, key);
  }
  public async uploadAnswerTemplate(id:string, version:number, file:File|null, key:string) {
    let content_base64:string|null=null;
    if(file) content_base64=await new Promise<string>((resolve,reject)=>{
      const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]||'');
      reader.onerror=()=>reject(new Error('答题卡读取失败，请重新选择文件'));reader.readAsDataURL(file);
    });
    return this.draftRequest(this.session(id,'answer-sheet-template'),'POST',
      {target_version:version,filename:file?.name||null,content_base64},key);
  }
  public saveDraftSetup(id:string,version:number,values:Record<string,unknown>,key:string) {
    return this.draftRequest(this.session(id,'preparation/settings'),'POST',{target_version:version,values},key);
  }
  public adviseDraftStyles(id:string,version:number,setupId:string,prompt:string,key:string,currentStyles?:unknown) {
    return this.draftRequest(this.session(id,'preparation/style-advice'),'POST',{target_version:version,setup_id:setupId,prompt,authorize_model:true,...(currentStyles?{current_styles:currentStyles}:{})},key);
  }
  public chooseDraftStyles(id:string,version:number,setupId:string,adviceId:string|null,styles:unknown,unrestricted:boolean,key:string) {
    return this.draftRequest(this.session(id,'preparation/style-choice'),'POST',{target_version:version,setup_id:setupId,advice_job_id:adviceId,styles,unrestricted},key);
  }
  public startPreparedDraft(id:string,version:number,setupId:string,key:string) {
    return this.draftRequest(this.session(id,'preparation/generate'),'POST',{target_version:version,setup_id:setupId,authorize_model:true},key);
  }
  public savePaperHeader(id: string, version: number, mode: 'source' | 'custom' | 'blank',
    name: string | null, key: string) {
    return this.draftRequest(this.session(id, 'paper-header'), 'POST',
      {target_version: version, mode, ...(name ? {name} : {})}, key);
  }
  public getDraftPaper(id: string) { return this.draftRequest(this.session(id, 'paper')); }
  public draftWordPreviewUrl(id: string, revision: number) {
    return this.workbenchUrl(this.session(id, `draft-word-preview?content_revision=${revision}`));
  }
  public async recognizeWordTemplateSlots(id: string, contentRevision: number) {
    const response = await fetch(this.workbenchUrl(this.session(id, 'draft-word-preview/recognize-slots')), {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content_revision: contentRevision, authorize_model: true }),
      signal: AbortSignal.timeout(90000),
    });
    return this.responseJson<{ ok: boolean; cached: boolean; heading_count: number; question_count: number }>(response);
  }
  public acceptPartialDraft(id: string, version: number, contentRevision: number, key: string) {
    return this.draftRequest(this.session(id, 'draft-accept-partial'), 'POST',
      { target_version: version, content_revision: contentRevision }, key);
  }
  public editWordLayout(id: string, version: number, contentRevision: number,
    mode: 'teacher_edit' | 'auto_review', instruction: string, key: string) {
    return this.draftRequest(this.session(id, 'layout-ai-edit'), 'POST',
      { target_version: version, content_revision: contentRevision, mode, instruction, authorize_model: true }, key, 180000);
  }
  public resetWordLayout(id: string, version: number, key: string) {
    return this.draftRequest(this.session(id, 'layout-ai-reset'), 'POST', { target_version: version }, key);
  }
  public enableDraft(id: string, version: number, key: string) {
    return this.draftRequest(this.session(id, 'draft-mode'), 'POST', { target_version: version }, key);
  }
  public generateDraft(id: string, version: number, values: Record<string, unknown>, key: string) {
    return this.draftRequest(this.session(id, 'draft-jobs'), 'POST',
      { target_version: version, values, authorize_model: true }, key);
  }
  public draftOperation(id: string, version: number, request: {
    operation_id: string; base_content_revision: number; base_scoring_revision: number;
    target_node_ids: string[]; intent: 'ASK' | 'MODIFY' | 'SCORING'; instruction: string; referenced_file_ids?: string[];
  }) {
    const path = request.intent === 'SCORING' ? 'scoring-proposals' : 'paper-operations';
    return this.draftRequest(this.session(id, path), 'POST',
      { ...request, target_version: version, authorize_model: true }, request.operation_id);
  }
  public applyDraftProposal(id: string, version: number, operationId: string,
    intent: 'MODIFY' | 'SCORING', key: string, scoreOverrides?: Record<string, number>) {
    const path = intent === 'SCORING' ? `scoring-proposals/${operationId}/apply` : `edit-proposals/${operationId}/apply`;
    return this.draftRequest(this.session(id, path), 'POST',
      { target_version: version, ...(scoreOverrides && { score_overrides: scoreOverrides }) }, key);
  }
  public reviseAppliedScores(id: string, version: number, contentRevision: number, scoringRevision: number,
    scoreOverrides: Record<string, number>, key: string) {
    return this.draftRequest(this.session(id, `scoring-revisions/${scoringRevision}/apply`), 'POST',
      { target_version: version, base_content_revision: contentRevision, score_overrides: scoreOverrides }, key);
  }
  public restoreDraft(id: string, version: number, revision: number, key: string) {
    return this.draftRequest(this.session(id, `paper-revisions/${revision}/restore`), 'POST',
      { target_version: version }, key);
  }
  public reviewDraft(id: string, version: number, content: number, scoring: number, key: string) {
    return this.draftRequest(this.session(id, 'review-jobs'), 'POST',
      { target_version: version, base_content_revision: content, base_scoring_revision: scoring,
        authorize_model: true }, key);
  }
  public confirmDraft(id: string, version: number, request: {
    content_revision: number; base_scoring_revision: number; scoring_not_applicable: boolean;
    dispositions: { review_id?: string; issue_id?: string; kind?: string; action?: string; reason: string }[];
  }, key: string) {
    return this.draftRequest(this.session(id, 'customer-confirmations'), 'POST',
      { ...request, target_version: version }, key);
  }
  public buildDraftArtifacts(id: string, version: number, kinds: string[], confirmationId: string | null,
    authorizeModel: boolean, key: string, pdfLayout = false) {
    return this.draftRequest(this.session(id, 'artifact-jobs'), 'POST',
      { target_version: version, confirmation_id: confirmationId, kinds, authorize_model: authorizeModel, ...(pdfLayout ? {reference_pdf_layout:true} : {}) }, key);
  }
}
