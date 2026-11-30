import { ApiRegionalTemplates } from './apiRegionalTemplates';
import type { TextbookScopeRequest } from '../types/curriculumSelection';
import type { WorkbenchSnapshot } from '../types/conversation';

export class ApiCurriculumSelection extends ApiRegionalTemplates {
  public async saveCurriculumSelection(id: string, version: number, textbooks: TextbookScopeRequest[], key: string): Promise<WorkbenchSnapshot> {
    const response = await fetch(`${this.baseUrl}/workbench/sessions/${encodeURIComponent(id)}/curriculum-selection`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, textbooks }), signal: AbortSignal.timeout(15000),
    });
    return this.responseJson<WorkbenchSnapshot>(response);
  }
}
