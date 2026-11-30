# DEV-11 工作流学生卷模式接入（离线）

2026-10-17：新明确生成请求冻结 student_only；既有缺字段任务按 full 兼容。规格包含模式，因此现有 canonical_spec plan_hash 与 spec_revision 绑定模式；任务持久化顶层模式并对 spec/plan 快照校验。规划重放、生成重放和恢复均拒绝跨模式；执行/对账中的会话不重复提交。

页面显示真实已完成/总题数，未获进度时仅标“处理中”；移除虚构 23 题、阶段百分比和未计费/已结算断言。对账不提供重试按钮。学生模式明确“试卷草稿，答案未生成；盲解核验未执行”。

验证：`python -m unittest tests.test_student_workflow_mode tests.test_generation_workflow_helpers tests.test_generation_reconcile_safety tests.test_generation_accept` 27 项通过；`apps/web npm run build` 通过。新增5项覆盖旧mode兼容、快照冲突、跨模式重放拒绝、对账禁止重新提交、未知mode拒绝。

未执行：真实浏览器、数据库写入、Hermes计费调用、真实Word/PDF生成。原生自动语义绑定仍由集成主任务处理；未伪造LOCKED或学生文件。当前证据仅OFFLINE_PASS，不表示APP-E2E或产品验收通过。

扩展验证：snapshot_projection / resume_snapshot / session_generation_boundary 共11项，10通过，1失败：`test_current_session_generation_commands_remain_connected` 在现有 commands.py 的 freeze_layout_snapshot 因夹具无LOCKED参考版式而拒绝；本轮未修改该门禁，不计入通过范围。

## 追加状态合同与浏览器证据

最终rule_checks保持三态PASS/FAIL/REVIEW；独立execution_status=NOT_RUN表示未执行。前端统一聚合将未知/未执行降为REVIEW，并在质检/编辑证据明确“未执行”；学生草稿与未知检查不能借历史裁决发布。5项前端规则/质检/汇总测试通过；8项发布与LOCKED命令/版本测试通过。此前session_generation_boundary失败已定位为测试会话没有session_id/版式锁快照且断言仍用旧accept_job参数；补入经assert_lockable验证几何与binding_hash/源hash冻结的合成LOCKED夹具，保持真实freeze门禁，测试通过。未掌握这轮前工作区原态，不声称已证明“修前就失败”。

Chrome真实浏览器隔离交互：现有127.0.0.1:3002 Vite，教师展示组件，临时独立入口student-check-harness.html（源码存本目录，验证后移出web）。无API、模型、数据库。点击“模拟结果待对账”后无重试按钮、未知费用未宣称结算；点击“模拟学生文件完成”后显示学生卷草稿、答案未生成、答案核验未执行、确认准入禁用。刷新回到合成初始generating态（此harness不持久化，不代表服务端恢复测试）。控制台error/warn为空。截图browser-reconciling.png、browser-completed.png。未做390专项，无网络业务请求，所有task/validation为显式fixture；这只验证实际组件可见状态与按钮，不是网页真实Hermes成卷APP-E2E。

## 自动原生接入核心

私有解析输入新增真实OOXML inventory（xml-pN、inline部分、rId与private文字），解析角色返回native_binding_proposal；保存前服务端验证source hash、每段覆盖、selector白名单/唯一/逐题覆盖，剥离proposal后才保存answer-free结构。manifest与独立system_validation原子放入session.state.native_template，不进入spec或作者；系统身份DRAFT_ONLY_READY只证明机械源容器绑定，可进入学生草稿生成，语义/答案边界仍REVIEW，publication_approved=false。

入场冻结source_sha256/structure_digest/manifest_digest/renderer_version/source_validation_digest；恢复与render重建manifest核验源bytes。旧full及无native历史任务保持LOCKED路径。新结构保存清除旧native记录；Hermes completion仅在验证旧record且稳定question->slot身份不变后重新compile新version，旧validation不复制。作者仅获得component_path/type/inline容量政策（无原文、答案、XML锚点）；safe要求参与蓝图快照和plan_hash。渲染alias仅按模板slot身份匹配实际public题，不按题序猜。

针对状态、入场、结构、恢复、发布、completion：58项Python测试通过，check_code_lines零超限。此段为生产代码接线离线证据；自动解析语义、Hermes真实用量、网页实际Word/PDF结果仍待主任务验证。native renderer报告REVIEW/accepted=false不表示正式版式验收。

## 材料组与图形源证据补强

question_slots现直接调用production project_structure/_leaves获得真实slot/group id，新增实际共享阅读材料+两子题DOCX正例，parent alias指向单独材料组public.prompt，子题独立别名与requirements。原图新增asset_semantics（pinyin/dialogue/mind_map、无原字结构shape），每image selector必须有且仅有一份metadata，semantic_digest冻结进job snapshot；未知kind不默认dialogue。

结构parser示例layout全null；私有source_segments保留paragraph_id/asset_ref。native_parser_images用xml-pN+原image ordinal严格关联现有OCR与图asset_ref，提供原zip内图真实像素尺寸、可信既有OCR文字；缺失/歧义给具体错误，不新建视觉provider。原生sectPr给真实twips/columns，不猜坐标。新增3个实际嵌图DOCX的OCR关联正/负测试。parser侧不足OCR须unresolved；此处不宣称OCR文字足够验证所有图语义。
