# DEV-11 逐组件打印编号离线验证

日期：2026-10-20。范围：BUG-20261020-002 的编号角色子问题。

结果：OFFLINE_PASS，26 项测试通过。仅证明本报告列明的辅助函数与原生公开渲染行为；BUG-20261020-002 保持 OPEN，实际学生卷视觉验收尚未完成。本次证据保存未调用模型、未写数据库、未重启运行服务。

## 改变及边界

`services/reference_layout/native_numbering_roles.py` 根据声明的结构 owner、其 number_label 与精确源文本前缀，编译 main/composite/subquestion 有限编号角色。元数据仅包含角色、owner、编号身份和前缀，不含源题正文。源标签不匹配时返回 None，由语义 profile 编译调用方拒绝不成立的声明；owner 家族关系由该调用方验证。

`services/reference_layout/native_render.py` 可接收按源 selector 键控的 numbering_roles；编号不再局限 prompt/0。渲染重新核对源前缀，保留源编号，并要求生成正文不含冲突编号。同号冗余前缀可兼容去重；不同号码、主子编号冲突、嵌套标签及仅含编号而无正文均拒绝。未传编号角色时继续使用原有兼容路径。此报告不证明调用方已接通最新 profile。

## 验证

执行命令：

```bash
.venv/bin/python -m unittest -v tests.test_native_numbering_roles tests.test_native_printed_labels tests.test_native_public_renderer tests.test_native_group_projection
```

原始结果：[tests.log](tests.log)，26 tests / OK。

- 新测试验证 prompt/1 等后续组件保留独立主编号，跨角色冲突不能通过任意删正文解决。
- 负向测试验证 owner 不存在、编号元数据夹带源正文、角色/身份不符、源前缀变化、未映射角色和嵌套编号均失败。
- 算式 `1.2＋3`、引号中的编号及正文内部编号保留。
- 兼容回归覆盖父子题、选项标签、生成别名、源/公开 atom 覆盖、重复 selector 拒绝、私有载荷拒绝、教师答案排除、材料组合并和组件双射。

## 未测及过期证据

未进行当前服务的真实生成、实际候选修订、Word/PDF 转换或逐页视觉验收，也未进行浏览器操作。旧学生卷中的缺失编号与重复编号仍是失败复现证据；本次单元测试不使其自动通过，不证明材料顺序、表格语义、题目正确性或 90% 版式目标。后续须由主任务结合冻结 profile、作者要求、候选校验和实际新产物完成验收。

## 后续集成回归：源编号前导空白

补充发现 profile 编译对源文本先 strip，再冻结编号前缀；渲染使用原始源文本进行精确匹配，因此带前导空白的源编号被误判为 SOURCE_CHANGED。最小修复仅在编号编译/检查中使用原始源部件，容量、评级与答题空白检查仍使用 strip 后文本。

新增 `tests/test_native_numbering_source_whitespace.py` 经实际 DOCX 编译 profile 再渲染，验证主/子编号的前导空格、全角空格和编号后空白保持一致，同时容量仍按原有规则计算。[whitespace-before.log](whitespace-before.log) 保存修复前 `NATIVE_NUMBERING_SOURCE_CHANGED` 失败复现；[whitespace-after.log](whitespace-after.log) 保存修复后编号、语义 v2、答题空白与布尔集成共 18 项测试通过。未调用模型或修改运行态，此离线修复不改变上述真实产物验收边界。
