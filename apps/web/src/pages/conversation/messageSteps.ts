import type { WorkbenchSnapshot } from '../../types/conversation';
import { attachmentStatus } from './attachmentStatus';
import { referenceLayoutStatus } from './ReferenceLayoutCard';
import type { AgentStepItem } from './ConversationAgentSteps';

export function buildMessageSteps(snapshot: WorkbenchSnapshot | null, messageId: string,
  lastAssistantId?: string): AgentStepItem[] {
  if (messageId !== lastAssistantId) return [];
  const steps: AgentStepItem[] = [];
  if (snapshot?.files?.length || snapshot?.structure) {
    const original = [...(snapshot?.files || [])].reverse().find(file => file.kind === 'original'
      && file.source_purpose !== 'supplementary'
      && (!snapshot?.structure || file.template_id === snapshot.structure.template_id));
    const fileName = original?.name || '参考卷文档';
    const layout = snapshot?.reference_layout;
    steps.push({ id: `parse_${messageId}`, type: 'parse', label: `原卷与结构状态：${fileName}`,
      details: snapshot?.structure ? [
        `已保存结构：${snapshot.structure.sections.length} 个大题`,
        layout ? referenceLayoutStatus(layout) : '版式尚未核对，未生成保真模板。',
      ] : original ? attachmentStatus(original, snapshot) : '结构尚未保存。' });
  }
  const events = snapshot?.task?.feedback?.events || [];
  events.forEach((event, index) => {
    const end = events[index + 1]?.at || snapshot?.task?.feedback?.updated_at;
    const seconds = end ? Math.max(0, Math.round((Date.parse(end) - Date.parse(event.at)) / 1000)) : null;
    steps.push({ id: `ev_${messageId}_${index}`, type: 'command', label: event.message,
      details: `阶段 ${event.stage}${seconds === null ? '' : ` · 用时 ${seconds} 秒`}` });
  });
  if (snapshot?.workflow?.stage && snapshot.workflow.stage !== 'specification') {
    steps.push({ id: `wf_${messageId}`, type: 'command', label: `执行整卷生成流：${snapshot.workflow.stage}`,
      details: snapshot.workflow.summary || '根据已确认的试卷配置执行生成流程。' });
  }
  return steps;
}
