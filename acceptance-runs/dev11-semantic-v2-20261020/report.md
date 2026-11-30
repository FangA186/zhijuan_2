# DEV-11 semantic-v2 离线回归证据

日期：2026-10-20。范围：BUG-20261020-002 的语义绑定开发与受信约束离线回归。
结果：OFFLINE_PASS。不是实际试卷视觉验收，不声明达到90%版式目标，不关闭BUG。

## 改变与约束

- 保留v1历史绑定与冻结快照；v2独立建模结构声明的材料所有者，复合题标题投影到首个子题，逐组件保留源编号角色。
- 语义重绑必须提供旧native record；原件哈希、学生分节、段落动作、答题空白归属、文本原子数、非材料题区绑定不变。图片按源段落和relationship ID保留原类别及形状。
- 表格坐标、跨列、文本容量由受信OOXML编译得到；模型不能自报几何或容量。共享材料必须先于依赖题。
- 作者只接收有限角色、坐标、容量和编号，不接收原卷正文。评级格只允许星级/勾选符号；源纯占位符必须为response_blank，不能填答案文字。
- 容量、评级、编号及留空违规反馈包含local_id、component_path、reason、actual_length、limit；无源正文或答案。
- 保留每个公开原子并验证形状闭包与投影双射；复合父题标题与首子题分配不同prompt索引。

## 命令与结果

```bash
.venv/bin/python -m unittest tests.test_native_semantic_response_blanks tests.test_native_semantics_v2 tests.test_student_generation tests.test_native_group_projection tests.test_native_printed_labels tests.test_student_author_normalization tests.test_native_metadata tests.test_native_template_workflow -q
.venv/bin/python tools/check_code_lines.py
```

实际输出见[offline-tests.log](offline-tests.log)与[code-lines.log](code-lines.log)：47 tests，OK；0 maintained files exceed 200 lines。
首次开发验证已通过；本次为取得落盘原始日志再运行同一组纯离线测试，无模型、数据库写入或其他外部副作用。

新增测试覆盖：材料/复合题所有者分离、作者输入无源正文、物理表格角色约束、材料顺序拒绝、角色重复、编号归属、v1快照兼容、v2冻结篡改拒绝、源动作/原子删除拒绝、投影形状双射、精确诊断路径、真实离线学生作者bad→repair→good反馈、纯占位符必须留空、源正文不可伪装留空、生成答案文字拒绝。

## 边界与未测

本报告未执行真实模型生成、渲染、浏览器操作或视觉审核；不代替最终Word/PDF逐页检查。文本容量和有限角色只能证明确定性约束，表格条目完整性、材料与问题的教学合理性仍需真实产物语义审核。真实网页、任务、文件登记、桌面/窄屏及90%版式验收由主线程另记。BUG-20261020-002保持OPEN。

## 后续渲染调用集成检查

`native_generated.py`现将冻结profile的numbering_roles及semantic_components传入原生渲染。v2布尔选项仅合成到有唯一叶题编号证明的question_stem/table_cell组件，复合标题不作为落点；缺失、归属错误或歧义失败，不忽略额外公开原子。无profile时沿用v1行为。

新增`tests.test_native_semantic_boolean_integration`使用真实DOCX及实际原生填充过程，模拟PDF转换与机械门禁仅为了离线隔离外部工具；证实13/17主标题、（1）子题、两个确切布尔选项均可见，额外公开内容被拒绝。这不是实际PDF转换或视觉验收。

```bash
.venv/bin/python -m unittest tests.test_native_semantic_boolean_integration tests.test_native_boolean_presentation tests.test_native_semantic_response_blanks tests.test_native_semantics_v2 tests.test_student_generation tests.test_native_group_projection tests.test_native_printed_labels tests.test_student_author_normalization tests.test_native_metadata tests.test_native_template_workflow -q
```

实际输出：[offline-tests-render-integration.log](offline-tests-render-integration.log)：54 tests，OK；行数门禁仍0超限。
