import { ApiDraftPaper } from './apiDraftPaper';
import type { BatchManifestResponse, SaveBatchManifestBody } from '../types/batchManifest';
import type {
  BatchComparison, BatchDeliveryOverview, BatchRun, BatchZipSelection, GroupedHistoryResponse,
} from '../types/batchRun';
import type { PaperListDraft, PaperListGroup, PaperListGroupPayload, PaperListResponse } from '../types/paperList';

export class ApiBatchManifest extends ApiDraftPaper {
  private async batchJson<T>(path: string, method = 'GET', body?: unknown, key?: string): Promise<T> {
    const response = await fetch(this.workbenchUrl(path), {
      method,
      headers: {
        ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...(key ? { 'Idempotency-Key': key } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
      signal: AbortSignal.timeout(20000),
    });
    return this.responseJson<T>(response);
  }

  public getBatchManifest(id: string) {
    return this.batchJson<BatchManifestResponse>(`sessions/${encodeURIComponent(id)}/batch-manifest`);
  }

  public saveBatchManifest(id: string, body: SaveBatchManifestBody, key: string) {
    return this.batchJson<BatchManifestResponse>(`sessions/${encodeURIComponent(id)}/batch-manifest`, 'PUT', body, key);
  }

  public clearBatchManifest(id: string, targetVersion: number, expectedManifestRevision: number, key: string) {
    const q = `target_version=${targetVersion}&expected_manifest_revision=${expectedManifestRevision}`;
    return this.batchJson<BatchManifestResponse>(`sessions/${encodeURIComponent(id)}/batch-manifest?${q}`, 'DELETE', undefined, key);
  }

  public listSessionBatchRuns(id: string) {
    return this.batchJson<{ items: BatchRun[] }>(`sessions/${encodeURIComponent(id)}/batch-runs`);
  }

  public startBatchRun(id: string, body: {
    target_version: number; expected_manifest_revision: number; budget_tokens_limit: number;
    authorize_model: boolean; confirmation_nonce?: string; reopen?: boolean;
  }, key: string) {
    return this.batchJson<BatchRun>(`sessions/${encodeURIComponent(id)}/batch-runs`, 'POST', body, key);
  }

  public getBatchRun(runId: string) {
    return this.batchJson<BatchRun>(`batch-runs/${encodeURIComponent(runId)}`);
  }

  public cancelBatchRun(runId: string, key: string) {
    return this.batchJson<BatchRun>(`batch-runs/${encodeURIComponent(runId)}/cancel`, 'POST', {}, key);
  }

  public retryBatchItem(runId: string, itemId: string, authorizeModel: boolean, extraBudgetTokens: number, key: string) {
    return this.batchJson<BatchRun>(
      `batch-runs/${encodeURIComponent(runId)}/items/${encodeURIComponent(itemId)}/retry`,
      'POST',
      { authorize_model: authorizeModel, extra_budget_tokens: extraBudgetTokens },
      key,
    );
  }

  public getGroupedHistory() {
    return this.batchJson<GroupedHistoryResponse>('batch-history');
  }

  public listBatchComparisons(runId: string) {
    return this.batchJson<{ items: BatchComparison[] }>(`batch-runs/${encodeURIComponent(runId)}/comparisons`);
  }

  public runBatchComparison(runId: string, stage: 'draft' | 'scoring') {
    return this.batchJson<BatchComparison>(`batch-runs/${encodeURIComponent(runId)}/comparisons`, 'POST', { stage });
  }

  public getBatchDelivery(runId: string) {
    return this.batchJson<BatchDeliveryOverview>(`batch-runs/${encodeURIComponent(runId)}/delivery`);
  }

  public async downloadBatchZip(runId: string, audience: 'student' | 'teacher', items: BatchZipSelection[]) {
    const endpoint = audience === 'student' ? 'student-zip' : 'teacher-zip';
    const response = await fetch(this.workbenchUrl(`batch-runs/${encodeURIComponent(runId)}/exports/${endpoint}`), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ items }),
      signal: AbortSignal.timeout(30000),
    });
    if (!response.ok) {
      let msg = `导出失败（HTTP ${response.status}）`;
      try {
        const err = await response.json();
        msg = err?.detail || err?.message || msg;
      } catch { /* ignore */ }
      throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
    }
    const cd = response.headers.get('Content-Disposition') || '';
    const match = cd.match(/filename\*=UTF-8''([^;]+)/i);
    const filename = match ? decodeURIComponent(match[1]) : `${audience}_bundle_${runId}.zip`;
    return { blob: await response.blob(), filename };
  }

  public getPaperList(id: string) {
    return this.batchJson<PaperListResponse>(`sessions/${encodeURIComponent(id)}/paper-list`);
  }

  public addPaperListGroup(id: string, body: PaperListGroupPayload, key: string) {
    return this.batchJson<{ group: PaperListGroup; paper_list: PaperListResponse }>(
      `sessions/${encodeURIComponent(id)}/paper-list/groups`, 'POST', body, key,
    );
  }

  public bulkAddPaperListGroups(id: string, groups: PaperListGroupPayload[], key: string) {
    return this.batchJson<{ added_groups: PaperListGroup[]; paper_list: PaperListResponse }>(
      `sessions/${encodeURIComponent(id)}/paper-list/groups/bulk`, 'POST', { groups }, key,
    );
  }

  public updatePaperListGroup(id: string, groupId: string, body: PaperListGroupPayload, key: string) {
    return this.batchJson<{ group: PaperListGroup; paper_list: PaperListResponse }>(
      `sessions/${encodeURIComponent(id)}/paper-list/groups/${encodeURIComponent(groupId)}`, 'PUT', body, key,
    );
  }

  public deletePaperListGroup(id: string, groupId: string) {
    return this.batchJson<{ removed_group: PaperListGroup; paper_list: PaperListResponse }>(
      `sessions/${encodeURIComponent(id)}/paper-list/groups/${encodeURIComponent(groupId)}`, 'DELETE',
    );
  }

  public savePaperListDraft(id: string, draft: PaperListDraft | null) {
    return this.batchJson<{ draft_form: PaperListDraft | null; paper_list: PaperListResponse }>(
      `sessions/${encodeURIComponent(id)}/paper-list/draft`, 'PUT', { draft },
    );
  }
}
