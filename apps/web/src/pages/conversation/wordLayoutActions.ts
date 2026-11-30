import { api } from '../../lib/api';
import type { DraftPaper } from '../../types/draftPaper';
import type { WorkbenchSnapshot } from '../../types/conversation';

type RunFn = (signature: string, action: (key: string) => Promise<DraftPaper>) => Promise<boolean> | false;

export function createWordLayoutActions(
  snapshot: WorkbenchSnapshot | null,
  paper: DraftPaper | null,
  run: RunFn,
) {
  const editWordLayout = (mode: 'teacher_edit' | 'auto_review', instruction = '') =>
    snapshot && paper?.content && run(
      'word-layout:' + snapshot.version + ':' + mode + ':' + instruction.trim(),
      key => api.editWordLayout(snapshot.session_id, snapshot.version, paper.content!.revision, mode, instruction.trim(), key),
    );
  const resetWordLayout = () =>
    snapshot && run(
      'word-layout-reset:' + snapshot.version,
      key => api.resetWordLayout(snapshot.session_id, snapshot.version, key),
    );
  const recognizeWordTemplateSlots = async () => {
    if (!snapshot || !paper?.content) return null;
    return api.recognizeWordTemplateSlots(snapshot.session_id, paper.content.revision);
  };
  return { editWordLayout, resetWordLayout, recognizeWordTemplateSlots };
}
