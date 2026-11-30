import type { TemplateStructureV1, WorkbenchFile, WorkbenchSnapshot } from '../../types/conversation';

type FileContext = Pick<WorkbenchSnapshot, 'session_id' | 'exam_id' | 'workflow'>;
export function belongsToSession(file: WorkbenchFile, context?: FileContext | null): boolean {
  return !context || ((!file.session_id || file.session_id === context.session_id) &&
    (!file.exam_id || file.exam_id === context.exam_id));
}

export function matchesStructure(file: WorkbenchFile, structure: TemplateStructureV1 | null | undefined): boolean {
  return Boolean(file.source_purpose !== 'supplementary' && structure && file.template_id === structure.template_id &&
    (file.kind === 'original' || file.version === structure.version));
}

export function preferredFile(files: WorkbenchFile[], structure: TemplateStructureV1 | null | undefined, context?: FileContext | null): WorkbenchFile | undefined {
  // The snapshot lists files in persisted chronological order.
  const available = [...files].reverse().filter(file => belongsToSession(file, context));
  const primary = available.filter(file => file.source_purpose !== 'supplementary');
  const latest = primary.length ? primary : available;
  const current = latest.filter(file => file.kind === 'generated'
    ? !context?.workflow?.generation_job_id || file.job_id === context.workflow.generation_job_id
    : matchesStructure(file, structure));
  return current.find(file => file.audience === 'student' && file.media_type === 'application/pdf') ||
    current.find(file => file.media_type === 'application/pdf') || current[0] ||
    latest.find(file => file.media_type === 'application/pdf') || latest[0];
}

export function fileLabel(file: WorkbenchFile, structure: TemplateStructureV1 | null | undefined, context?: FileContext | null): string {
  if (file.kind === 'generated') {
    const job = context?.workflow?.generation_job_id;
    const label = job && file.job_id && file.job_id !== job ? '本会话历史试卷' : '本会话试卷';
    return `${file.name} · ${label}${file.version === null ? '' : ` · v${file.version}`} · 文件 ${file.id.slice(0, 8)}`;
  }
  if (file.source_purpose === 'supplementary') return `${file.name} · 补充资料 · 文件 ${file.id.slice(0, 8)}`;
  const template = matchesStructure(file, structure) ? '当前模板' : file.template_id ? structure ? '历史模板' : '模板' : '模板来源待确认';
  const version = file.version === null ? '' : ` · v${file.version}`;
  return `${file.name} · ${template} ${file.template_id?.slice(0, 8) || file.id.slice(0, 8)}${version} · 文件 ${file.id.slice(0, 8)}`;
}

export function previewSource(file: WorkbenchFile): string | null | undefined {
  return file.preview_url || (['application/pdf', 'image/png', 'image/jpeg'].includes(file.media_type) ? file.download_url : null);
}
