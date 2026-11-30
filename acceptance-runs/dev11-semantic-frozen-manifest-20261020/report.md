# DEV-11 冻结学生分界输入缺失修复

2026-10-20，关联BUG-20261020-002。本轮先执行bug_memory检索；仅本地开发/离线测试/只读重建请求，无模型调用、重启、数据库写入或提交。根任务统一维护Bug/Notion/交接闭环。

## 原因与修复

真实job `c1d10855-498f-42ce-80ca-f7eab9339259` / run `run_b6fb3634fb36485abc373ed6602e947e` 已返回模型结果，但输入未提供可信student_section_id，Skill却要求保持该值。模型输出null，冻结值为xml-p141，因此严格SOURCE_CHANGED拒绝符合预期。原结果和严格守卫均保留。

`semantic_rebind_input`新增frozen_manifest，**仅**source_sha256/student_section_id两个受信字段，从原record.manifest直接深拷贝；明确null保留；缺任一字段在读源之前失败，不推断边界。现有runtime正常传递此字段，无额外运行时旁路。Skill要求响应两个字段严格照传，禁止从几何/原文/排除绑定推断，也禁止把已给sectionID改null。

另加required_component_role_count，由冻结previous_bindings中非context文本原子和图片计数产生；Skill要求最终bindings中非context selectors/images与component_roles精确集合相等、无重复且长度等于该冻结数量，特别检查长材料/表格尾段，不得删原子满足数量。未改变schema、source/action/形状/编号/角色/答案边界等任何可信采纳规则。

## 只读与诊断证据

通过现有_runtime._request离线重建真实job请求，frozen_manifest已携带源SHA `d3e3244fac7e176dd271c5ed00c840d4d7121a1cd293a6758f6cd3dc8298c5e6` 和xml-p141。没有发出请求。

仅对原proposal的**内存诊断副本**补expected分界（不保存变造proposal、不采用、不写DB）后，下一严格错误是NATIVE_SEMANTIC_ROLES_INCOMPLETE：最终bindings要求134个非context roles，实际131，缺mg2/prompt/40、41、42，没有额外selector。因此本轮补齐冻结计数提示与输出前集合自检；这不证明下一次真实模型必然成功，也未制造通过结果。

## 验证与未做

`ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_semantic_frozen_manifest tests.test_semantic_rebind_flow tests.test_native_semantics_v2 -v`：19项PASS，无跳过；tests.log。新增测试覆盖xml-p141、明确null在compiler输入和runtime请求都保留，仅两个公开元数据字段、exclude答案/教师图片不泄漏、缺元数据failclosed且原record不变。

没有实际新模型采纳、重新出卷、页面/Word/PDF验收；浏览器未验证。原真实提案仍保留在dev11-real-v2-continuation-20261020/attempt1-proposal.json。

## 尾段与完整覆盖提示复核

source-role-audit.json只记录源长度/坐标/角色及selector元数据。p105/106/107位于table0 row10 column1/2/3，实际part长度11/2/2，均非RESPONSE_MARKS；106/107源确定为rating，105只有null label_owner确定，未猜补其语义role。原真实模型现有roles与全部可信forced角色逐项匹配，无额外确定性差异。当前源forced提示为label_only85、diagram6、rating18，response_blank=0：本源没有可触发response_blank完整匹配的独立公开part，不能因模型没有该role而要求伪造空白atom。

新增required_component_role_parts有128个源part/图片条目，required_role_count合计134（单源part可映射多个atom），包含遗漏的三个尾段，且不暴露生成target映射。Skill明确短glyph也不能当作无内容略去。

发现inventory中9个manifest外段落均为零文字空段（含合并表格占位）；原输入误将其视为普通可提示段落。现在统一标记unmapped、仅留几何控制、剔私有文字/图片，不产生forced hint，Skill明确仅previous_bindings中的paragraph ID允许输出。未增/删真实manifest anchor，未放宽source guard。新增测试同时覆盖未映射private sentinel剔除。最终定向22项PASS，无跳过；本轮未继续猜补未确定的p105 role以制造完整通过提案。
