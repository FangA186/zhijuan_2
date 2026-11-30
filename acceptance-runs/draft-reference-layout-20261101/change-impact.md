# 变更影响记录

任务 ID / 功能 ID：FEAT-REFERENCE-LAYOUT（Draft-first 恢复原卷主要版式，P0/P1）
实际分支、HEAD、未提交修改：`main`，工作区含大量既有未提交修改；本轮仅新增/修改下述文件，未提交、未推送、未触达生产数据库。
本次要改变的用户行为：初稿在存在原生 Word 参考卷时，冻结并展示真实版式（横向、页边距、原生分栏、表格结构、字体替代清单）；版式信息为空时明确 `NOT_DETERMINED/PARTIAL`，不再伪装成已识别 A4 单栏；学生/答题卡 Word 按 profile 应用真实纸张/方向/页边距/原生分栏。
本次明确不改变的行为：不重命整份卷、不改评分/内容/确认的既有版本语义；无参考卷或 PDF/图片参考卷的标准排版行为保留（显示为 `STANDARD_SELECTED` 并记录原因）；不触发模型调用、不执行生产迁移、不写真实文件产物。

## 实际影响
- 直接修改的模块与文件：
  - `services/draft_first/layout_profile.py`（新增，确定性抽取 + 冻结偏好构造 + `layout_version/layout_fingerprint`）
  - `services/draft_first/input.py`（新增 `_reference_docx`，`prepare_draft_input` 改用 `build_layout_preferences`）
  - `services/draft_first/docx_helpers.py`（新增 `_apply_layout_profile`，`new_document` 读取 profile）
  - `services/draft_first/repository_confirmation.py`（`layout_version` 绑定实际布局哈希）
  - `services/draft_first/repository_artifacts.py`（文件任务冻结 `layout` 指纹）
  - `contracts/draft-spec-v1.schema.json`、`contracts/draft-layout-v1.schema.json`、`contracts/draft-layout-binding-v1.schema.json`
  - `database/011_draft_layout.sql`（登记未执行）
  - `apps/web/src/lib/draftLayout.ts`、`apps/web/src/pages/conversation/DraftPaperStage.tsx`
  - `tests/test_draft_layout_profile.py`、`tests/frontend_draft_layout.test.mjs`（新增）
- 调用方、共享 schema、依赖和依赖方：`workbench_draft_routes.generate_draft` → `prepare_draft_input`（签名不变）；`render_student/render_teacher/artifact_worker` → `new_document`（签名不变，向后兼容仅含 `paper_size/columns` 的旧 spec）。
- 新增/删除/重命名路径：无；新增 `layout_preferences.layout_profile/layout_status/reference_notes` 字段（可选，向前兼容）。
- 数据迁移、兼容、模型/Skill/工具权限、成本影响：无 DB 迁移、无模型调用、无新计费；`_reference_docx` 只读模板源包与文件存储。
- 应保持的回归行为及编号：标准 A4/A3 单栏/双栏渲染不变（`test_standard_preferences_preserve_existing_behaviour`）；学生/答题卡/教师渲染、评分与确认不变（`test_draft_render.py` 等 42 例 + 15 子测试）。

## 验证计划与执行结果
| 组/用例 | 为什么要跑 | 实际命令/版本 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| `test_draft_layout_profile.py` | 版式抽取/冻结/渲染接线直接行为 | `.venv/bin/python -m pytest tests/test_draft_layout_profile.py -q` | PASS（6） | 本目录 |
| `test_draft_render.py` | `new_document` 向后兼容 | 同上（含于回归组） | PASS（4） | 本目录 |
| `test_reference_layout_extract.py` | 复用 `extract_reference_layout` 未破坏 | 同上 | PASS（4；1 项既有 fixture 报错属历史文件） | 本目录 |
| `test_draft_*`（9 文件） | 评分/确认/答题树/表格回归 | `.venv/bin/python -m pytest tests/test_draft_{render,scoring,unscored_confirmation,teacher_coverage,pagination_fields,answer_tree,text_tables,option_labels,content}.py -q` | PASS（42 + 15 子） | 本目录 |
| 真实参考卷转换+抽取 | L01/L02 事实基线 | 隔离转换 + `extract_layout_profile` | 横向/2 栏/16 表/4 文本框识别；空几何不冒充已识别 | `source-conversion-baseline.json`、`reference-layout-profile.json` |
| 200 行门禁 | 单文件物理行限制 | `.venv/bin/python tools/check_code_lines.py` | PASS（0 超限） | 本目录 |

## 决策与恢复
批准变更记录：沿用 `docs/decisions/2026-10-29-major-layout-fidelity.md` 与 `docs/decisions/2026-10-30-draft-first-workflow.md`（其第 31 行"可靠原版式映射后续"正是本工单的开放项）；实现边界见 `docs/plans/2026-11-01-draft-reference-layout-handoff.md`。
失败后的恢复步骤/不可逆影响：`new_document` 与 `prepare_draft_input` 均向后兼容旧数据；删除 `layout_profile`/新增字段不影响旧 spec 渲染。无不可逆影响。
尚未确认的风险和下一动作：
- 真实横向自定义纸张（375×260mm）与 WPS 的逐页对照未做（P5 待授权）；本阶段不声称版式复刻完成。
- P2 AI 语义绑定（题组区域、评分字段、作答区映射）需后续模型调用授权，不能以本确定性层冒充"原版式链路完成"。
- `Arial Unicode MS` 需固定替代版本，本阶段只登记 "needs_substitution"，未查实际字体目录。