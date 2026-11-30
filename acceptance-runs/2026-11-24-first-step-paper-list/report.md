# 第一步多卷试卷清单（Paper List）桌面端浏览器验收报告

- **日期**：2026-11-24
- **范围**：`docs/plans/2026-11-24-first-step-paper-list.md` 全流程落地（DB 迁移 `016`、后端 Paper List 接口与 `mixed_groups` 分组隔离、第一步前端入口/清单抽屉/按年级批量添加、第二步与第三步衔接）
- **环境**：
  - 后端：`http://127.0.0.1:18000`（FastAPI / uvicorn，已应用 `database/016_exam_paper_list_groups.sql`）
  - 前端：`http://127.0.0.1:5173`（Vite dev server，`VITE_API_BASE_URL=http://127.0.0.1:18000/v1`）
  - 视口：桌面 PC 端 `1440×900`（按 2026-11-16 规则仅验收桌面端）
  - 角色：`local-teacher`
  - 计费调用：**0 次**（未触发任何付费 AI 模型调用）

## 1. 自动化检查结果

- `.venv/bin/python -m unittest -v tests/test_exam_paper_list.py tests/test_exam_batch_manifest.py tests/test_exam_batch_runs.py tests/test_exam_batch_review_delivery.py tests/test_public_errors.py`：**18/18 PASS**
- `node --test tests/frontend_paper_list.test.mjs tests/frontend_batch_manifest.test.mjs tests/frontend_guidance_facts.test.mjs`：**8/8 PASS**
- `cd apps/web && npm run build`：**PASS**（`tsc -b && vite build` 无报错）
- `.venv/bin/python tools/check_code_lines.py`：**PASS**（`0 maintained files exceed 200 lines`）

## 2. 桌面端浏览器实测记录

测试会话：`3d2d543e-b471-5737-8b43-9d0e61ce7d46`（用例 1–3）与 `70d89816-257d-5076-922e-d6fa1c4284f1`（用例 4）。

| 用例 | 操作与检查点 | 实测结果 |
| --- | --- | --- |
| 1. 首次进入仅出一张 | 默认选中「单张试卷」，顶栏「试卷清单 0」，保留原教材/参考库竖版叠卡，教材卡片右上提供「按年级添加」 | **PASS**（控制台 0 报错） |
| 2. 八年级三张平行卷 | 切至「平行卷」调为 3 张，选苏科版八年级上册 2 章、填要求后点「+ 加入清单（3 张）」；角标 0→3、主表单自动重置为空白态；直接点「下一步 →」进入第二步显示「第 1 卷 / 第 2 卷 / 第 3 卷」 | **PASS**（全 HTTP 200，0 付费模型调用） |
| 3. 混合多组 + 编辑 + 草稿 | 抽屉铅笔回填八年级平行卷，顶部展示「正在修改」与「保存修改」，改为 2 张并保存（留在本页并重置空白，角标更新为 2）；再加七年级苏科版单张（抽屉显示「2 组 · 共 3 张」）；主表单填入「半填草稿文本」后通过抽屉「去考试设置」进入第二步（3 卷齐备），返回第一步草稿自动恢复且角标保持 3；从第二步点击顶栏「试卷清单 3」亦可正常滑出抽屉并跳转回第一步修改保存 | **PASS**（两轮复测全 HTTP 200，0 控制台报错） |
| 4. 按年级批量添加与刷新恢复 | 点击「按年级添加」筛选小学数学上册，歧义年级行通过行内下拉补选，一年级至六年级共加入 6 组（6 张，角标变 6）；将一年级改设为 3 张平行卷保存后更新为「6 组 · 共 8 张」；`page.reload()` 整页刷新后数量与各组配置完整恢复 | **PASS**（控制台 0 报错） |

## 3. 宿主验证截图与结论

- 宿主验证截图（来自 `BROWSER_HOST_FACTS`）：
  - [step1-batch-refresh.png](step1-batch-refresh.png)（对应 `final_step_63.png`，展示刷新恢复后「6 组 · 共 8 张」清单抽屉）
  - [step1-after-edit.png](step1-after-edit.png)（对应 `final_step_88.png`，展示复测修完后从第二步编辑并「保存修改」留在第一步重置表单与提示）
- 已访问源：`http://127.0.0.1:5173`，无拦截源，未触发任何付费模型调用。
- **结论**：第一步多卷清单、购物车抽屉、按年级批量添加、`mixed_groups` 隔离及后续设置衔接全部验收通过。
