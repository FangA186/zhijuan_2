import type { TemplateStructureV1 } from '../../types/conversation';

const fields: Record<string, string> = {
  'header.title': '试卷标题', 'header.total_score_x100': '试卷总分',
  'header.duration_minutes': '考试时长', 'header.student_fields': '学生信息栏',
  'header.source_region': '原卷地区', 'layout.paper_size': '纸张尺寸',
  'layout.columns': '分栏数量', 'layout.font_size_pt': '字号',
  number_label: '题号', kind: '题型', score_x100: '分值', source_pages: '来源页码',
  'answer_space.lines': '答题区行数', 'answer_space.height_mm': '答题区高度',
};
export function unresolvedLabel(field: string): string {
  if (fields[field]) return fields[field];
  const path = field.replace(/^\//, '').replaceAll('/', '.');
  if (fields[path]) return fields[path];
  const questionPath = path.match(/^sections\[(\d+)\]\.(?:questions\[(\d+)\]\.)?(.+)$/);
  if (!questionPath) return field;
  const [, section, question, property] = questionPath;
  const label = property === 'title' ? '大题标题' : fields[property];
  return label ? `第${Number(section) + 1}大题${question === undefined ? '' : ` · 第${Number(question) + 1}题`} · ${label}` : field;
}

export function ConversationStructureSummary({ structure, taskComplete }: {
  structure: TemplateStructureV1; taskComplete: boolean;
}) {
  const paper = structure.layout.paper_size?.trim() || '纸张待确认';
  const columns = structure.layout.columns === null ? '分栏待确认' : `${structure.layout.columns} 栏`;
  return <details className="mt-3 rounded-xl border border-slate-200 text-xs text-slate-600">
    <summary className="cursor-pointer px-3 py-2 font-medium">
      结构摘要 · {structure.sections.length} 个大题 · {structure.unresolved.length} 项待确认
    </summary>
    <div className="max-h-56 space-y-2 overflow-y-auto border-t px-3 py-2">
      <p className="break-words">已保存结构 · 模板 {structure.template_id.slice(0, 8)} · v{structure.version}</p>
      {!taskComplete && <p className="text-amber-700">当前任务尚未更新此结构；以下为已保存版本。</p>}
      <p>{paper} · {columns}</p>
      {structure.sections.map(section => <p key={section.id} className="break-words">{section.title || '大题标题待确认'} · {section.questions.length} 题 · {section.score_x100 === null ? '分值待确认' : `${section.score_x100 / 100} 分`}</p>)}
      {structure.unresolved.map((item, index) => <div key={`${item.field}:${index}`} className="break-words rounded-lg bg-amber-50 p-2 text-amber-800">
        <p className="font-medium">待确认：{unresolvedLabel(item.field)}</p>
        <p>请对照原卷核对该项；尚未替你设定或确认。</p>
        <p className="mt-1">原始说明：{item.reason}</p>
      </div>)}
    </div>
  </details>;
}
