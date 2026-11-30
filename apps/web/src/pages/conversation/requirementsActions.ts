import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { UserRole } from '../../types/workbench';
type Mutate = (kind: string, signature: string, operation: (key: string) => Promise<WorkbenchSnapshot>) => Promise<boolean>;
export function requirementsActions(snapshot: WorkbenchSnapshot | null, role: UserRole, mutate: Mutate) {
  const recover = (mode: 'resume' | 'reconcile') => {
    const result = snapshot?.requirements_interpretation;
    if (!snapshot || !result || role !== 'teacher') return Promise.resolve(false);
    return mutate('requirements-' + mode, JSON.stringify([snapshot.session_id, result.job_id, snapshot.version]),
      () => api.recoverRequirements(snapshot.session_id, snapshot.version, result.job_id, mode));
  };
  return {
    saveCurriculumSelection: (items: import('../../types/curriculumSelection').TextbookScopeRequest[]) => snapshot && role === 'teacher'
      ? mutate('curriculum-selection', JSON.stringify([snapshot.session_id, snapshot.version, items]),
        key => api.saveCurriculumSelection(snapshot.session_id, snapshot.version, items, key)) : Promise.resolve(false),
    reconcileRequirements: () => recover('reconcile'),
    resumeRequirements: () => recover('resume'),
    understandPreparation: (version = snapshot?.version) => snapshot && role === 'teacher'
      ? mutate('preparation-understanding', JSON.stringify([snapshot.session_id, version, snapshot.material_understanding?.id]),
        key => api.understandPreparation(snapshot.session_id, version ?? snapshot.version, key)) : Promise.resolve(false),
    manualContinuePreparation: (version = snapshot?.version, ignoredFileIds: string[] = []) => snapshot && role === 'teacher'
      ? mutate('preparation-manual', JSON.stringify([snapshot.session_id, version, ignoredFileIds]),
        key => api.manualContinuePreparation(snapshot.session_id, version ?? snapshot.version, key, ignoredFileIds)) : Promise.resolve(false),
    reconcileReconciling: () => snapshot && role === 'teacher'
      ? mutate('reconcile-task', JSON.stringify([snapshot.session_id, snapshot.task?.id, snapshot.version]),
        () => api.reconcileWorkbenchSession(snapshot.session_id)) : Promise.resolve(false),
    archiveReconciling: () => snapshot && role === 'teacher'
      ? mutate('archive-reconciling', JSON.stringify([snapshot.session_id, snapshot.task?.id, snapshot.version]),
        key => api.archiveReconcilingTask(snapshot.session_id, snapshot.version, key)) : Promise.resolve(false),
    reviewPlanningRepair: () => snapshot?.workflow?.plan_id && role === 'teacher'
      ? mutate('planning-repair-review', JSON.stringify([snapshot.session_id, snapshot.version]),
        key => api.reviewPlanningRepair(snapshot.session_id, snapshot.version, snapshot.workflow!.plan_id!, key)) : Promise.resolve(false),
    interpretRequirements: (values: Record<string, unknown>) => snapshot && role === 'teacher'
      ? mutate('interpret-requirements', JSON.stringify([snapshot.session_id, snapshot.version, values]),
        key => api.interpretRequirements(snapshot.session_id, snapshot.version, values, key)) : Promise.resolve(false),
    confirmRequirements: (values: Record<string, unknown>, ack: boolean) => {
      const result = snapshot?.requirements_interpretation;
      if (!snapshot || !result?.proposal_hash || role !== 'teacher') return Promise.resolve(false);
      return mutate('confirm-requirements', JSON.stringify([snapshot.session_id, result.job_id, values]),
        key => api.confirmRequirements(snapshot.session_id, snapshot.version, result.job_id, result.proposal_hash!, values, ack, key));
    },
  };
}
