import type { WorkbenchFile } from '../../types/conversation';
import type { FileMentionOption } from './fileMentionTypes';

export function pendingFileKeys() {
  const keys = new WeakMap<File, string>(); let sequence = 0;
  return (file: File) => {
    if (!keys.has(file)) keys.set(file, `pending:${++sequence}`);
    return keys.get(file)!;
  };
}
export function mentionOptions(sessionId: string, examId: string, files: File[], uploaded: WorkbenchFile[],
  keyForFile: (file: File) => string): FileMentionOption[] {
  const pending: FileMentionOption[] = files.map(file => ({ key: keyForFile(file), name: file.name,
    mediaType: file.type, group: 'pending', pendingFile: file }));
  const ready: FileMentionOption[] = uploaded.filter(file => file.kind === 'original' && file.status === 'READY' &&
    (!file.session_id || file.session_id === sessionId) && (!file.exam_id || file.exam_id === examId))
    .map(file => ({ key: `uploaded:${sessionId}:${file.id}`, name: file.name,
      mediaType: file.media_type, group: 'uploaded', uploadedId: file.id }));
  return [...pending, ...ready];
}
export function filterMentions(options: FileMentionOption[], query: string) {
  const needle = query.trim().toLocaleLowerCase();
  return options.filter(option => option.name.toLocaleLowerCase().includes(needle));
}
export function fileType(name: string, mediaType = '') {
  if (/\.pdf$/i.test(name) || mediaType === 'application/pdf') return 'pdf';
  if (/\.(docx|doc)$/i.test(name) || /word/.test(mediaType)) return 'word';
  if (/\.(png|jpe?g|gif|webp)$/i.test(name) || mediaType.startsWith('image/')) return 'image';
  return 'file';
}
export const FILE_ICONS = {
  pdf: { label: 'PDF', color: '#dc2626' }, word: { label: 'W', color: '#2563eb' },
  image: { label: 'IMG', color: '#7c3aed' }, file: { label: 'FILE', color: '#52525b' },
};
export const FILE_ICON_PATH = 'M3 1h9l5 5v15H3z M12 1v5h5';
