# 变更影响

DEV-29，main HEAD5dca92db；直接修改ExamSettingsView.tsx、DraftGuidanceCard.tsx及根AGENTS。
用户明确删除参考卷用途选择，并已明确按原卷结构换题；仅当前考试设置的新材料缺省采用strict，保留已有已保存/明确用途。后端契约和原未知结构/缺题检查不放宽。
回归与真实浏览器拦截提交验证见report.md。未实际保存测试设置、未生成试卷；历史产物不变。回滚代码不得未经用户要求恢复已拒绝的选项。
