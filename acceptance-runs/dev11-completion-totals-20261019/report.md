# DEV-11 模板补齐汇总分值

范围为从已完成模型输出应用缺失题型/分值，状态 OFFLINE_PASS + 实际已完成输出只读验证，不是最终学生卷验收。

修前只读复现：作业410356bf-e7fc-4230-b962-9102da5c0b79已存completion_proposal，26行score_x100合计10000，教师确认总分10000，但原header与四个section总分均null。apply_completion报ValueError：模板总分无效。未读取或记录模型私有推理或答案。

根因：原函数只补叶子题，未将已完整分值向父题、大题和卷头汇总，且保留已解决的精确分值unknown注记，阻塞公开投影。

修复：仅派生原为null的父题/大题/卷头总分；保留原已知值，继续走validate_structure和safe_template_structure。worker显式传入request.args.changes.total_score_x100作为硬约束，合计不符失败、不重分、不采用默认分值。只移除本次确定补全的精确分值注记；已知值人工复核注记、版式与时长注记保留。

20项定向测试PASS；覆盖缺失聚合、嵌套父题、教师总分冲突、已知父题/大题/卷头冲突、原结构不变和已知值注记保留、原补齐约束与deadline/UNKNOWN路径。200行门禁PASS。

修后实际已存输出只读验证：header10000，section总分1600/1000/1000/6400；叶子ID及顺序相同；project_structure无blocking issues；native recompile_structure通过。剩余注记为时长、学生信息、纸型、分栏、字号和答题空间。未写数据库或启动新模型；主任务负责既有完成结果的正常服务应用及后续浏览器/文件验收。

不变量：仍使用整数score_x100，模型不得改已知题型/分值/题数，未替换任何原文、材料、图片或答案字段，既有安全校验未放宽，未扩大到发布/预算/历史未知调用。
