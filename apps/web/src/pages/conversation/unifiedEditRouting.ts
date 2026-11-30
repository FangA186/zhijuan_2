/** Classify whether a unified modification instruction is a pure Word visual-layout tweak. */

const CONTENT_MUTATION_RE =
  /换成|替换为|替换成|删除|删掉|移除|去掉.*(?:题|段|项|字|词)|新增|增加|添加|补充|重写|重出|换个|换一道|换一题|换题|改题|改难|改简单|改错|错别字|标点|题干|选项内容|分值|难度|考点|答案|文字|表述|内容|把标题.*(?:改|换|成)|改成(?!.*(?:居中|左对齐|右对齐|两端对齐|一行|两行|单栏|双栏|紧凑|松散|\d+\s*(?:磅|pt|号)))/;

const VISUAL_LAYOUT_RE =
  /居中|左对齐|右对齐|两端对齐|行距|段距|间距|列宽|表宽|边距|页边距|孤行|分页|换栏|折行|换行|收紧|留白|紧凑|松散|版式|排版|对齐|边框|表格宽度|首行缩进|缩进|字号|磅|pt\b|字体|加粗|宋体|黑体|楷体|仿宋/;

export function isPureVisualLayoutRequest(userIntentText: string): boolean {
  const clean = userIntentText.trim();
  if (!clean) return false;
  if (CONTENT_MUTATION_RE.test(clean)) return false;
  return VISUAL_LAYOUT_RE.test(clean);
}
