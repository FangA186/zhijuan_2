# 影响记录

DEV-25/FEAT-DRAFT-FIRST、FEAT-REFERENCE-LAYOUT；main/5dca92db未提交现场。
范围：原位Word题号英文标点+1个半角空格、子号ASCII括号；用户本轮明确要求。render_student仅在原位Word标记开启时应用，不改其它输出路径或题干正文。renderer版本递增，旧预览需非模型重建。无schema/数据库/模型/Skill/权限改变。
直接修改render_student.py、word_inplace/render.py、compile.py及编号测试；保持原件哈希/节点覆盖/旧答案/作答空间检查。验证63+8子测试、构建/行数、PC实际下载刷新及43个编号精确检查；页图间距核对通过，但选项表格/页码转换缺陷仍OPEN。
恢复：可恢复本轮代码；历史任务/原件/内容不覆盖。图片能力仅诊断，不计完成。
