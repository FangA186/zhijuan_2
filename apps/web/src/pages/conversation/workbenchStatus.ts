import type { WorkbenchSnapshot } from '../../types/conversation';

export type PanelKey = 'requirements' | 'files' | 'actions' | 'status' | 'debug';
export type StatusTone = 'idle' | 'active' | 'warning' | 'success';
export type StatusActionKind = 'panel' | 'retry-completion' | 'retry-structure' | 'retry-generation' | 'reload';

export interface StatusAction {
  label: string;
  kind: StatusActionKind;
  panel?: PanelKey;
}

export interface WorkbenchStatus {
  title: string;
  detail: string;
  tone: StatusTone;
  action?: StatusAction;
  missing: string[];
  blockers: string[];
}

const record: Record<string, string> = {
  queued: '已排队', running: '正在处理', planning: '正在规划', generating: '正在逐题生成',
  rendering: '正在排版成卷', reconciling: '结果待核对', completed: '已完成',
  specification: '确认出卷要求', template_confirmation: '核对模板',
};

const panel = (label: string, key: PanelKey): StatusAction => ({ label, kind: 'panel', panel: key });

/** One source of truth for the single workbench status card. */
export function workbenchStatus(snapshot: WorkbenchSnapshot | null): WorkbenchStatus {
  if (!snapshot) {
    return { title: '正在读取工作台状态', detail: '读取完成后这里会显示当前步骤与可执行操作。', tone: 'idle', missing: [], blockers: [] };
  }
  const task = snapshot.task;
  const guidance = snapshot.guidance;
  const missing = guidance?.missing_fields || [];
  const blockers = (guidance?.blocking_reasons || []).slice(0, 6);
  const status = (title: string, detail: string, tone: StatusTone, action?: StatusAction): WorkbenchStatus =>
    ({ title, detail, tone, action, missing, blockers });
  if (snapshot.workflow_mode === 'draft_first_v1') {
    const active = ['QUEUED', 'RUNNING'].includes(task?.status || '');
    const labels: Record<string,string> = { queued: task?.kind === 'template_parse' ? '材料等待处理' : '任务已排队', preprocessing: '正在读取参考卷', parsing: '正在解析参考卷', requirements: '正在整理要求', draft_generation: '正在生成初稿', ask: '正在回答问题', modify: '正在准备修改方案', scoring: '正在整理评分方案', artifacts: '正在生成文件', review: '正在检查初稿' };
    const warning = ['PAUSED','FAILED','RECONCILING','CANCELLED','PARTIAL_FAILED'].includes(task?.status || '');
    return { title: warning ? (task?.status === 'RECONCILING' ? '结果待核对' : '任务未完成') : active ? labels[task?.stage || ''] || '正在处理初稿' : snapshot.draft_first?.confirmation_id ? '客户已确认当前版本' : (snapshot.draft_first?.content_revision || 0) > 0 ? '初稿可编辑' : '确认基本信息',
      detail: warning ? snapshot.draft_first?.error || task?.error || '请查看任务状态，原版本保留。' : active ? '任务正在处理，无需重复发送。' : '初稿阶段不要求确定分值。',
      tone: warning ? 'warning' : active ? 'active' : 'idle', missing: [], blockers: [] };
  }
  if (task?.status === 'PAUSED') {
    return status('任务已暂停', task.error || '请查看处理记录，确认下一步后继续。',
      'warning', panel('查看处理状态', 'actions'));
  }
  if (task?.stage === 'requirements' && ['QUEUED', 'RUNNING'].includes(task.status)) {
    return status(task.status === 'QUEUED' ? '需求理解排队中' : '正在理解要求 · 尚未出题', '正在整理材料与要求，完成后由你确认，再开始出题。', 'active');
  }
  if (task?.status === 'FAILED') {
    if (snapshot.completion_retry?.eligible) {
      return status('题型与分值补齐未完成', '沿用已确认要求与原卷结构一键重新补齐，不需要重新填写表单。',
        'warning', { label: '重新补齐题型与分值', kind: 'retry-completion' });
    }
    if (snapshot.structure_repair?.eligible) {
      return status('原卷结构解析未完成', '可基于已完成的原卷结果修复局部绑定，不会重跑整份解析。',
        'warning', { label: '修复结构绑定', kind: 'retry-structure' });
    }
    return status('本次任务未完成', task.error || guidance?.status_label || '打开操作面板查看可执行操作。',
      'warning', panel('查看可执行操作', 'actions'));
  }
  if (task?.status === 'PARTIAL_FAILED') {
    return status('部分题目未完成', '已完成题目和蓝图已保留；确认后可只重试失败题。', 'warning',
      snapshot.generation_retry?.eligible
        ? { label: '重试失败题', kind: 'retry-generation' } : panel('查看可执行操作', 'actions'));
  }
  if (task?.status === 'RECONCILING') {
    return status('结果待核对', '上游结果尚未确认，系统不会自动重发；请先只读核对当前状态。',
      'warning', { label: '核对当前状态', kind: 'reload' });
  }
  const running = ['QUEUED', 'RUNNING'].includes(task?.status || '');
  const working = ['planning', 'generating', 'rendering'].includes(snapshot.workflow?.stage || '');
  if (running || working) {
    const stage = task?.status === 'QUEUED' ? 'queued' : (snapshot.workflow?.stage || task?.stage || 'running');
    return status(record[stage] || '任务处理中',
      task?.feedback?.message || snapshot.workflow?.summary || guidance?.status_label || '进度会实时更新，无需重复提交。',
      'active');
  }
  if (snapshot.workflow?.stage === 'failed') {
    return status('出卷未完成', snapshot.workflow.failure_reason || snapshot.workflow.summary
      || '本次出卷未完成；请查看失败原因后可重试或只重建文件。', 'warning', panel('查看可执行操作', 'actions'));
  }
  if (snapshot.workflow?.stage === 'blocked') {
    return status('出卷被阻塞', snapshot.workflow.summary || '请先处理版式、原件或模板条件。', 'warning',
      panel('查看文件与版式', 'files'));
  }
  const generated = snapshot.files.some(file => file.kind === 'generated' && file.status === 'READY');
  if (['completed', 'rendering'].includes(snapshot.workflow?.stage || '') || generated) {
    return status('成卷文件已生成，等待核对', '预览、下载与版式重建集中在“文件与版式”面板；检查与审批另行记录。',
      'success', panel('查看文件与版式', 'files'));
  }
  if (guidance?.stage === 'ready_for_input') {
    return status('完善并确认出卷要求', missing.length > 0
      ? `还需确认 ${missing.length} 项：${missing.slice(0, 4).join('、')}。`
      : '确认教材、范围、分值与时长后开始生成。', 'idle', panel('完善并确认要求', 'requirements'));
  }
  if (guidance?.stage === 'blocked' || guidance?.stage === 'parsing' || guidance?.stage === 'pending_upload') {
    return status(guidance.status_label, '原卷正在解析或等待补充资料；完成后才能确认要求。',
      guidance.stage === 'parsing' ? 'active' : 'idle', panel('查看文件与版式', 'files'));
  }
  if (guidance?.stage === 'in_progress') {
    return status(guidance.status_label || '要求已确认', '要求已保存，系统将继续规划与生成。',
      'active', panel('查看文件与版式', 'files'));
  }
  return status('等待开始', '上传参考卷，或在对话中说明教材、年级与考查范围。', 'idle',
    panel('完善并确认要求', 'requirements'));
}

/** Latest generated artefacts, newest first, without originals or previews. */
export function statusFiles(snapshot: WorkbenchSnapshot | null) {
  return (snapshot?.files || []).filter(file => file.kind === 'generated' && file.status === 'READY').slice().reverse();
}
