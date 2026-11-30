import { ApiPreparation } from './apiPreparation';
import type { ConversationUploadPurposeSelection, ConversationFileReferences, WorkbenchMessagePayload, WorkbenchSessionSummary, WorkbenchSnapshot } from '../types/conversation';
import type { LayoutCorrectionSubmission } from '../types/conversation';

export class ApiWorkbench extends ApiPreparation {
  public recoverRequirements(id: string, version: number, jobId: string, mode: 'resume' | 'reconcile'): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/requirements/${mode}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target_version: version, job_id: jobId, authorize_model: mode === 'resume' }),
    });
  }
  public reviewPlanningRepair(id: string, version: number, planId: string, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/planning-repair/review`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, planning_job_id: planId }),
    });
  }
  public interpretRequirements(id: string, version: number, values: Record<string, unknown>, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/requirements/interpret`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, values, authorize_model: true }),
    });
  }
  public confirmRequirements(id: string, version: number, jobId: string, hash: string, values: Record<string, unknown>, ack: boolean, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/requirements/confirm`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, job_id: jobId, proposal_hash: hash, values,
        acknowledge_source_completeness: ack, authorize_generation: true }),
    });
  }
  public saveDraftRequirements(id:string,version:number,text:string,refs:string[],key:string):Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/preparation/requirements`,{
      method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key},body:JSON.stringify({target_version:version,text,referenced_file_ids:refs})});
  }
  public renameWorkbenchSession(id: string, version: number, title: string): Promise<{title: string}> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/title`, {
      method: 'PUT', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({target_version: version, title}),
    });
  }
  public getWorkbenchSessions(): Promise<{ items: WorkbenchSessionSummary[] }> {
    return this.workbenchRequest('sessions');
  }
  public getWorkbenchSession(id = 'current'): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}`);
  }
  public startNativeBinding(id: string, version: number, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest('sessions/' + encodeURIComponent(id) + '/native-binding', {
      method: 'POST', headers: { 'If-Match': String(version), 'Idempotency-Key': key, 'Content-Type': 'application/json' },
      body: JSON.stringify({ authorize_model: true }),
    });
  }
  public reconcileNativeBinding(id: string, jobId: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest('sessions/' + encodeURIComponent(id) + '/native-binding/' + encodeURIComponent(jobId) + '?reconcile=true');
  }
  public resumeGenerationFromPlan(id: string, version: number, planId: string, planHash: string,
    mode: 'native' | 'reference', key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest('sessions/' + encodeURIComponent(id) + '/resume-generation-from-plan', {
      method: 'POST', headers: { 'If-Match': String(version), 'Idempotency-Key': key, 'Content-Type': 'application/json' },
      body: JSON.stringify({ plan_job_id: planId, plan_hash: planHash, layout_mode: mode, authorize_generation: true }),
    });
  }
  public rebindWorkbenchSemantics(id: string, version: number, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/semantic-rebind`, {
      method: 'POST', headers: { 'If-Match': String(version), 'Idempotency-Key': key },
    });
  }
  public retryWorkbenchSemantics(id: string, version: number, previousJobId: string, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/semantic-rebind-retry`, {
      method: 'POST', headers: { 'If-Match': String(version), 'Idempotency-Key': key, 'Content-Type': 'application/json' },
      body: JSON.stringify({ previous_job_id: previousJobId, authorize_new_call: true }),
    });
  }
  public retryFailedWorkbenchGeneration(id: string, version: number, jobId: string, key: string, abandon = false): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/retry-failed-generation`, {
      method: 'POST', headers: { 'If-Match': String(version), 'Idempotency-Key': key, 'Content-Type': 'application/json' },
      body: JSON.stringify({ generation_job_id: jobId, authorize_new_call: true,
        ...(abandon ? { abandon_unknown_result: true } : {}) }),
    });
  }
  public retryWorkbenchCompletion(id: string, version: number, jobId: string, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/retry-completion`, {
      method: 'POST', headers: { 'If-Match': String(version), 'Idempotency-Key': key, 'Content-Type': 'application/json' },
      body: JSON.stringify({ previous_job_id: jobId, authorize_new_call: true }),
    });
  }
  public retryNativeFiles(id: string, version: number, jobId: string, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/retry-native-files`, {
      method: 'POST', headers: { 'If-Match': String(version), 'Idempotency-Key': key, 'Content-Type': 'application/json' },
      body: JSON.stringify({ generation_job_id: jobId }),
    });
  }
  public repairNativeGeneratedShape(id: string, version: number, jobId: string, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/repair-native-generated-shape`, {
      method: 'POST', headers: { 'If-Match': String(version), 'Idempotency-Key': key, 'Content-Type': 'application/json' },
      body: JSON.stringify({ generation_job_id: jobId, authorize_new_call: true }),
    });
  }
  public repairWorkbenchStructure(id: string, version: number, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/structure-repair`, {
      method: 'POST', headers: { 'If-Match': String(version), 'Idempotency-Key': key },
    });
  }
  public bindWorkbenchNativeMetadata(id: string, version: number, source_sha256: string, manifest_digest: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/native-metadata-binding`, {
      method: 'POST', headers: { 'If-Match': String(version), 'Content-Type': 'application/json' },
      body: JSON.stringify({ source_sha256, manifest_digest }),
    });
  }
  public createWorkbenchSession(key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest('sessions', { method: 'POST', headers: { 'Idempotency-Key': key } });
  }
  public sendWorkbenchMessage(id: string, payload: WorkbenchMessagePayload): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/messages`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': payload.message_id },
      body: JSON.stringify(payload),
    });
  }
  public async uploadWorkbenchFiles(id: string, files: File[], version: number, key: string, text = '', refs: ConversationFileReferences = {}, purpose: ConversationUploadPurposeSelection = {}): Promise<WorkbenchSnapshot> {
    const payload = await Promise.all(files.map(file => new Promise<{ filename: string; content_base64: string }>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve({ filename: file.name, content_base64: String(reader.result).split(',')[1] || '' });
      reader.onerror = () => reject(new Error(`读取附件失败：${file.name}`));
      reader.readAsDataURL(file);
    })));
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/uploads`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, files: payload, ...(text ? { text } : {}),
        ...(refs.referenced_file_ids?.length ? { referenced_file_ids: refs.referenced_file_ids } : {}),
        ...(purpose.structure_upload_indexes !== undefined ? { structure_upload_indexes: purpose.structure_upload_indexes } : {}),
        ...(refs.referenced_upload_indexes?.length ? { referenced_upload_indexes: refs.referenced_upload_indexes } : {}) }),
    });
  }
  public async uploadSupplementaryWorkbenchFiles(id: string, files: File[], version: number, key: string, text = ''): Promise<WorkbenchSnapshot> {
    const payload = await Promise.all(files.map(file => new Promise<{ filename: string; content_base64: string }>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve({ filename: file.name, content_base64: String(reader.result).split(',')[1] || '' });
      reader.onerror = () => reject(new Error(`读取附件失败：${file.name}`));
      reader.readAsDataURL(file);
    })));
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/supplementary-uploads`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, files: payload, ...(text ? { text } : {}) }),
    });
  }
  public retryWorkbenchUpload(id: string, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/retry-upload`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: JSON.stringify({}),
    });
  }
  public undoWorkbenchCommand(id: string, commandId: string, version: number, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/undo`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ command_id: commandId, target_version: version }),
    });
  }
  public submitWorkbenchGuidance(id: string, version: number, values: Record<string, unknown>, key: string, confirm = true, ackSource = false): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/guidance`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, values, confirm_and_continue: confirm, acknowledge_source_completeness: ackSource }),
    });
  }
  public prepareReferenceLayout(id: string, templateId: string, version: number, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/reference-layout/prepare`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, template_id: templateId }),
    });
  }
  public lockReferenceLayout(id: string, version: number, layout: NonNullable<WorkbenchSnapshot['reference_layout']>, bindings: NonNullable<WorkbenchSnapshot['reference_layout']>['question_bindings'], headers: NonNullable<WorkbenchSnapshot['reference_layout']>['header_bindings'], materials: NonNullable<WorkbenchSnapshot['reference_layout']>['material_group_bindings'], key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/reference-layout/lock`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, source_sha256: layout.source_sha256,
        version: layout.version, layout_hash: layout.layout_hash, question_bindings: bindings,
        header_bindings: headers, material_group_bindings: materials }),
    });
  }
  public renderReferenceLayout(id: string, version: number, layout: NonNullable<WorkbenchSnapshot['reference_layout']>, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/reference-layout/render`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, source_sha256: layout.source_sha256,
        version: layout.version, layout_hash: layout.layout_hash }),
    }, 120000);
  }
  public updateReferenceLayoutCandidate(id: string, version: number, layout: NonNullable<WorkbenchSnapshot['reference_layout']>, pages: LayoutCorrectionSubmission[], key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/reference-layout/candidate`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, source_sha256: layout.source_sha256,
        version: layout.version, layout_hash: layout.layout_hash, pages }),
    });
  }
  public adaptReferenceLayoutOverflow(id: string, version: number, layout: NonNullable<WorkbenchSnapshot['reference_layout']>, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/reference-layout/adapt-overflow`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, source_sha256: layout.source_sha256,
        layout_hash: layout.layout_hash }),
    });
  }
}

