# 答题卡解耦、初稿即编辑与暂停候选恢复（2026-11-18）

依据 `PLAN (4).md` 实施。

## 实现

1. **作答方式不再影响命题**
   - `services/draft_first/worker.py`：命题模型输入剔除 `paper_delivery`；移除难度/作答位置复核环节（不再调用 `paper_reviewer` 做难度分类，不再因单题难度或作答位置重写整卷）。
   - `services/draft_first/repository_jobs.py`：入库不再要求 difficulty evidence / response evidence，不再设置 `answerability_review`；`complete_generation` 只做结构校验后发布。
   - `skills/draft-author/SKILL.md`：三种交付方式按同一套题面与作答位置要求出题；作答方式/答题卡只影响排版导出。
   - 参考卷仍通过 `reference_contract` 约束题型、题量与主要版式；教师参考答案流程未改。
2. **初稿完成即编辑**
   - 结构检查保留：`generation_validation.check_generation`（PaperContent 校验、配图引用、参考契约、风格配额、听力稿）。
   - 难度比例仍作为命题要求：`difficulty_plan` 继续进入作者输入，按题位换算；难度判断意见改由「分值与检查」的既有 review 按 node_ids 定位。
   - 模板机械检查 `template_quality.check_template_output` 增加作答空间有效性拦截（只有名称没有书写行），允许空白默认渲染，避免影响正常定稿。
3. **暂停候选恢复**
   - 新增 `services/draft_first/recovery.py` 与 `POST /v1/workbench/sessions/{sid}/recover-paused-draft`：
     校验任务属于当前会话、已暂停、当前 `draft_setup.generation_job_id` 与 setup/来源 epoch 未变化；用当前入库条件复核候选稿；创建新内容版本并发布为可编辑初稿；保留任务 PAUSED 与 `recovered_content_revision`。
     幂等：同一任务重复恢复返回原版本；会话已有内容或任务已更新则 409。
     恢复后清空工作台当前任务指针（暂停记录仍保留在 generation_jobs），页面回到正常“初稿编辑”，不再显示“任务未完成”。

## 验证

- 单元/回归：`tests/test_draft_*.py` 193 通过、52 子测试（1 项既有 `test_draft_exact_fonts` 失败）；含新增/改写用例：
  - 三种作答方式下作者请求载荷完全一致且不含 `paper_delivery`；
  - 初次返回合法初稿只调用一次 `draft_author` 并直接发布，不再调用复核；
  - 结构非法仍按既有次数修复，重复失败 PAUSED，不无限重写。
- 恢复实测（会话 `2e357637-4118-5615-88a9-f0777268d4d4`，任务 `efd8fdc8-...`）：
  - `POST recover-paused-draft` → 200，revision=1、status=EDITABLE_DRAFT、50 nodes/25 questions；
  - 重复恢复 → 200 且 `already_recovered=true`，未新增第二份初稿；
  - 恢复更旧的暂停任务 `26ca0564-...` → 409（会话已有更新内容）；
  - 过期 `target_version` → 409；
  - 恢复后工作台 task 为空、draft_first.status=EDITABLE_DRAFT，页面头部不再显示“任务未完成”；
  - 恢复过程未调用模型（仅校验、入库、状态发布）。
- 桌面浏览器（Playwright 1440×1000，Chrome for Testing）：
  - 打开会话后进入「初稿编辑」，显示“内容 v1 · 25 道题”，可见第 4 题“观察营要为几处景物制作‘名片’…”与标题；
  - `pageerror=0`；进入编辑期间无非 GET 的 `/v1` 请求（未意外发起模型调用）；
  - 截图 `draft-editing.png`、结果 `browser-result.json`（本轮生成）。
- 200 行门禁通过；API/worker 已重载，`/readyz` READY。

## 未测试与边界

- 未用三个“专用会话”在页面逐一保存三种作答方式；作者输入一致性由单测直接比较载荷验证，页面级三会话对比未执行。
- 未触发新的真实出题（费用原因）；难度意见在「分值与检查」中的页面展示沿用既有 review 流程，本轮未新做页面实测。
- 未执行定稿、导出与整卷审核；打开可编辑初稿不等于整卷审核通过。
- 本轮定向回归中 workbench/template 部分既有失败（依赖/环境漂移）与 `test_draft_exact_fonts` 既有失败仍在，未删除断言或放宽规则。
