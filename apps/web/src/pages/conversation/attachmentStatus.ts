import type { WorkbenchFile, WorkbenchSnapshot } from '../../types/conversation';
import { matchesStructure } from './conversationFileSelection';

export function attachmentStatus(file: WorkbenchFile, snapshot: WorkbenchSnapshot | null): string {
  if (file.status === 'FAILED') return '文件处理失败';
  if (file.kind === 'original') {
    if (file.source_purpose === 'supplementary') return file.status === 'READY' ? '补充资料已保存' : '补充资料保存中';
    const status = file.structure_status || (matchesStructure(file, snapshot?.structure) ? 'READY' : 'RECEIVED');
    return { RECEIVED: '原卷已接收 · 等待结构提取', PARSING: '结构提取中',
      RECONCILING: '结构解析结果待核对', FAILED: '结构提取失败', READY: '结构已提取 · 待确认出卷条件' }[status];
  }
  return file.status === 'READY' ? '文件已就绪' : '文件生成中';
}
