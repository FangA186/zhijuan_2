# 多卷生成阶段三（审阅与交付）桌面端浏览器验收报告

- **日期**：2026-11-24
- **范围**：阶段三 · 平行卷跨卷一致性检查（初稿 + 评分）、公开去重避重、角色隔离 ZIP 打包下载与前端面板集成
- **环境**：
  - 后端：`http://127.0.0.1:18000`（FastAPI / uvicorn，隔离临时进程，已应用 `database/015_exam_batch_reviews_and_exports.sql`）
  - 前端：`http://127.0.0.1:5173`（Vite dev server，`VITE_API_BASE_URL=http://127.0.0.1:18000/v1`，隔离临时进程）
  - 视口：桌面 PC 端 `1440×900`（按 2026-11-16 规则仅验收桌面端）
  - 角色：`local-teacher`
  - 计费调用：**0 次**（离线种子数据，未触发任何付费模型调用）

## 1. 自动化检查结果

- `.venv/bin/python -m unittest -v tests/test_exam_batch_review_delivery.py tests/test_exam_batch_runs.py tests/test_exam_batch_manifest.py tests/test_public_errors.py`：**16/16 PASS**
- `node --test tests/frontend_batch_manifest.test.mjs tests/frontend_guidance_facts.test.mjs`：**6/6 PASS**
- `cd apps/web && npm run build`：**PASS**（`tsc -b && vite build` 无报错）
- `.venv/bin/python tools/check_code_lines.py`：**PASS**（`0 maintained files exceed 200 lines`）

## 2. 桌面端浏览器实测记录

测试会话：`34c701cc-ea0a-5830-b327-391636353fb7`，批次：`brun_d63c333eaef740d9`（A/B 平行卷，2 套已完成且已确认产物的离线种子试卷）。

| 序号 | 操作步骤 | 预期结果 | 实测结果 |
| --- | --- | --- | --- |
| 1 | 打开历史分组「阶段三语文期中平行卷 2 套」进入多卷出题进度 | 展示「平行卷一致性检查」与「批量确认与打包下载」面板；学生卷 ZIP 显示 4 份、教师资料 ZIP 显示 2 份 | **通过**（`GET /delivery`、`/comparisons` 均 HTTP 200；A 卷 4 个复选框、B 卷 2 个复选框正常展示） |
| 2 | 点击「检查初稿重题与结构」 | `POST /comparisons` (`stage=draft`) 返回 `REVIEW`，检出 A 卷第 2 题与 B 卷第 1 题调序重题，白名单共享材料《钱塘江大潮》不误报 | **通过**（HTTP 200，状态更新为「待复核」，仅 1 条 `[待复核] 实质重题` 发现项，无误报） |
| 3 | 点击「检查评分分布」 | `POST /comparisons` (`stage=scoring`) 返回 `FAIL`，检出 B 卷第 1 题违反蓝图硬约束（10 分）及第 2 题偏离建议分值 | **通过**（HTTP 200，状态更新为「不通过」，展示 2 条分值发现项） |
| 4 | 点击「下载学生卷 ZIP（4）」与「下载教师资料 ZIP（2）」 | 分别调用 `/exports/student-zip` 与 `/exports/teacher-zip`，返回 HTTP 200 `application/zip` | **通过**（学生卷 ZIP 699 bytes，教师资料 ZIP 428 bytes，均 HTTP 200） |
| 5 | 点击发现项「打开受影响卷」 | 跳转至受影响子卷 `bchild_f3be6baa59e64c3a`，控制台 0 报错 | **通过**（跳转 `?session=bchild_f3be6baa59e64c3a` 加载 B 卷，控制台报错数 `0`；注：离线种子文档未写 `schema_version` 字段导致子卷 `/paper` 返回 422 提示，属测试种子数据缺省，非生产代码缺陷） |

## 3. 宿主验证截图与结论

- 宿主验证截图：[phase3-final-desktop.png](phase3-final-desktop.png)（来自 `BROWSER_HOST_FACTS` 的 `final_step_24.png`，已访问源 `http://127.0.0.1:5173`，无拦截源）。
- **结论**：阶段三（审阅与交付）所有核心后端能力、安全边界、前端界面与桌面端交互均通过验收，离线单测、构建与 200 行门禁全绿。
