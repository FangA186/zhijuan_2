const typeLabelMap: Record<string, string> = {
  single_choice: '单项选择题', multiple_choice: '选择题', fill_in: '填空题',
  short_response: '简答题', short_answer: '简答题', true_false: '判断题',
  judgment: '判断题', judgment_with_reason: '判断说明题', table_completion: '表格填空题',
  material_analysis: '材料分析题', composite: '综合探究题', composition: '书面表达/习作',
  writing: '写作题', word_choice: '词语选择题', sentence_editing: '语病修改题',
  sentence_transformation: '句式变换题', sentence_imitation: '仿写句子题', matching: '连线题',
  image_description: '看图描述题', situational_analysis: '情境辨析题',
  choice: '选择题', pinyin_word_fill: '拼音填空题', poetry_completion: '诗句填空题',
  copy_from_passage: '按课文内容填空', diagram_completion: '看图完成图表',
  multi_part: '复合小题', sentence_completion: '完成句子', true_false_set: '判断题组',
  checkbox_judgment_set: '勾选判断题组', dictation: '听写题', reading_comprehension: '阅读理解',
};

const reasonMap: Array<[RegExp, string]> = [
  [/no total score is shown/i, '原卷中未找到卷面总分，请对照原件补充或确认。'],
  [/section score values are not shown/i, '原卷未标注该大题的分值，请对照原件补充。'],
  [/question and subquestion score values are not shown/i, '原卷未标注该题及小问的分值，请对照原件补充。'],
  [/not shown/i, '原卷中未找到该项信息，请对照原件补充确认。'],
];

export const toLabel = (t: string) => typeLabelMap[t] || t;

export const translateReason = (reason: string): string => {
  for (const [pattern, chinese] of reasonMap) {
    if (pattern.test(reason)) return chinese;
  }
  return reason;
};

export function blockerLabel(reason: string): string {
  const match = reason.match(/^s(\d+)-q(\d+)(?:-(\d+))?\.(kind|score_x100)：/);
  if (!match) return reason;
  const [, section, question, child, field] = match;
  return `第${section}大题 · 第${question}题${child ? `第${child}小问` : ''}：${field === 'kind' ? '题型' : '分值'}尚未核实，请对照原卷确认。`;
}

export function inferSubjectFromTitle(title?: string): string | null {
  if (!title) return null;
  if (title.includes('语文')) return '语文';
  if (title.includes('数学')) return '数学';
  if (title.includes('英语')) return '英语';
  if (title.includes('道德与法治') || title.includes('政治')) return '道德与法治';
  if (title.includes('物理')) return '物理';
  if (title.includes('化学')) return '化学';
  if (title.includes('历史')) return '历史';
  if (title.includes('地理')) return '地理';
  if (title.includes('生物')) return '生物';
  return null;
}
