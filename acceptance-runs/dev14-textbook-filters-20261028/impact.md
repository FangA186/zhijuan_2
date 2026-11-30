# 影响记录

DEV-14；在现有可见教材范围、完整目录加载及滚动增量渲染上增加客户端多词匹配和按学段年级筛选，按实际数据标注“未标年级”，不推断年级。继续要求教师明确选择教材，选择后决定教材ID、学科和册次；筛选不修改已选教材。没有变更后台、权限、数据库、模型或其他用户填写值。

直接文件：InlineTextbookSelector.tsx、textbookFilters.ts、frontend_textbook_filters.test.mjs。回归与未验证项见 report.md。搜索不提供同义词、拼写纠错或语义推断。
