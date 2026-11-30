# 云南卷单选 + q28 升版准备（只读）

来源：`acceptance-runs/dev21-repair-20261026/yunnan-revision-dryrun.json` 的干跑结论。
本目录把干跑推进到“可直接派发的任务快照”，但仍 **不写库、不派发、不调用模型**（`mutations=0`）。

## 本次新增
- `services/workbench/pdf_component_rebase.py`：把已冻结 PDF 组件绑定重绑到 source-proven 结构版本；仅允许 proof 列出的 multiple→single，目标映射与组件不变。
- `tests/test_pdf_component_rebase.py`：4 用例 + 5 子用例，覆盖越界改分、加题、版本不增、proof 缺失/重复、旧摘要失效。
- `prepare_yunnan_revision_job.py`：读真实会话（`4b2e0aa7-…`）产出结构/模板/计划/绑定/冻结版式/新 job 快照。

## 结果
- 结构 v2→v3，24 个 single_choice；模板 v4→v5；计划 revision 1→2，`plan_hash` 更新。
- 绑定 digest `71edb1…→2328a7…`，`structure_digest` 更新到新结构；冻结版式摘要与组件数不变。
- 28 个计划槽位（24 单选 + 3 简答 + 1 材料组），派发将产生 28 次计费调用。
- 保留既有阻断：q12 配图细节待核对（新旧一致，未隐藏）。
- `corrected_template()` 对既有阻断过严，本次按干跑方式保留 `review_items`；实现 admission 时需显式决定“既有非新增阻断”是否放行。

## 未做
- 未执行升版：缺少原子 admission（归档旧任务→升版→重冻结→存计划→派发）与计费授权；live 会话仍为 v33 / 旧任务 COMPLETED / structure v2。

## 2026-10-27 实际执行（用户已授权计费）

### 做了什么
1. 新增 `POST /v1/workbench/sessions/{id}/source-choice-revision`（原子：归档旧任务→结构 v3→计划 v2→重冻结版式→写入 outbox）与 `POST .../source-choice-slot-retry`（只重生成失败槽，复制其余结果）。
2. 修复执行中发现的两处身份问题：计划快照必须保留完整 upload 模板快照、模板结构必须用 `safe_template_structure`（详见 decision 文档）。
3. 三次尝试：
   - 尝试 A：28 槽在调用前全部 `REFERENCE_UPLOAD_REQUIRED`（快照被替换成瘦确认记录），0 计费；精确回滚到 v33。
   - 尝试 B：28 槽在调用前全部 `KeyError: template_slot_id`，0 计费；精确回滚。
   - 尝试 C：28 槽真实生成，27 槽 REVIEW、1 槽（第 28 题材料组）因组件字符容量超限重试耗尽失败；仅重试该槽后 **28/28 REVIEW**。
4. 计费：31 次作者调用，565,951 tokens（含首次 28 槽与失败槽重试；两次调用前失败为 0）。

### 内容结果
- 24 道选择题全部为 `single_choice`（4 选项），计划 revision 2，`plan_hash=b3f8b8…`。
- 第 28 题按原卷三段任务生成：数据变化与不变依据、区域发展路径、自我发展行动卡（q31.1–q31.3）。
- 全部 28 个槽位校验状态为 REVIEW（非 PASS，也非答案正确）。

### 文件渲染结果：未通过
- 8 页 PDF 可生成，但机械门禁报 14 项，未登记 READY 文件；工作流停在“参考版式渲染未通过”，旧文件保持 STALE。
- 两类问题：
  1. 材料组卡片（第 25 题三张卡、第 27/28 题题头）生成的公开块与冻结组件路径/角色不一致，`component_values` 顺序填充导致文字错位/挤出卡片（c223/c226/c244/c266/c273）。
  2. 若干文本组件按“字符数”合规但 CJK 显示宽度超出源框（c44/c106/c107/c126/c172），容量检查未按显示宽度计算。
- 候选文件（**未验证、不得作为交付**）：`yunnan-revision-candidate-UNVALIDATED.pdf/.docx`，逐页图 `render/pages/`，组件对照 `component-mismatches.json`。
- 修复方向（未做）：材料组按 component_path/role 逐组件生成；容量校验改为显示宽度；随后只需重渲染，不必再调用模型。

### 当前会话状态
- 会话 v37，工作流 `failed/rendering`，任务 `6e70063f… COMPLETED`（28 槽结果保留），旧任务 `366c2bec…` 在 `generation_job_history`，旧文件 STALE。
