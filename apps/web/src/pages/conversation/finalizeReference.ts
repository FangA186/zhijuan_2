import type { WorkbenchSnapshot } from '../../types/conversation';
import type { DraftPaper } from '../../types/draftPaper';

/** Use the reference frozen with this paper, including deferred material preparation. */
export function finalizeReference(snapshot: WorkbenchSnapshot | null, paper: DraftPaper | null) {
  const outline = paper?.spec.content_outline as { reference_template_id?: string } | undefined;
  const id = outline?.reference_template_id || snapshot?.structure?.template_id || snapshot?.mineru_outline?.template_id;
  if (!snapshot || !id) return undefined;
  return [...snapshot.files].reverse().find(file =>
    file.kind === 'original' && file.source_purpose !== 'supplementary' && file.template_id === id);
}
