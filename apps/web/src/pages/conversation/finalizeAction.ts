import type { api } from '../../lib/api';
import type { DraftPaper } from '../../types/draftPaper';

type Client = Pick<typeof api, 'adoptDraftLayout' | 'confirmDraft' | 'getWorkbenchSession' | 'getDraftPaper'>;
export type FinalDisposition = { review_id?: string; issue_id?: string; kind?: string; action?: string; reason: string };
/** One UI action, two existing guarded commands. Freeze both requests for lost-response retry. */
export function createFinalizeAction(client: Client, sid: string, version: number, paper: DraftPaper,
  adoptJob: string | null, unscored: boolean, dispositions: FinalDisposition[]) {
  const request = { content_revision: paper.content!.revision, base_scoring_revision: paper.scoring?.revision || 0,
    scoring_not_applicable: unscored, dispositions };
  let confirmVersion: number | null = adoptJob ? null : version;
  return async (key: string) => {
    if (adoptJob && confirmVersion === null) {
      await client.adoptDraftLayout(sid, version, adoptJob, key + ':layout');
      const session = await client.getWorkbenchSession(sid);
      const current = await client.getDraftPaper(sid);
      if (current.content?.revision !== request.content_revision || current.scoring?.revision !== request.base_scoring_revision
        || current.layout?.selected?.source_job_id !== adoptJob || current.layout.selected.stale) {
        throw new Error('试卷或版式已变化，请重新核对后定稿。已完成的采用操作已保存。');
      }
      confirmVersion = session.version;
    }
    return client.confirmDraft(sid, confirmVersion!, request, key + ':confirm');
  };
}
