# 多卷生成 · 阶段一（清单与考试设置）验收报告

- **日期**：2026-11-24
- **范围**：桌面 PC 端（1440×900，按项目规则不执行窄屏/手机/平板布局测试），全链路零付费模型调用
- **环境**：
  - 数据库：本机隔离开发库 `127.0.0.1:55432 / zhijuan_local`（仅应用 `database/013_exam_batch_manifests.sql` 建表）
  - 后端：`uvicorn services.api.main:app --host 127.0.0.1 --port 18000`
  - 前端：`VITE_API_BASE_URL=http://127.0.0.1:18000/v1 npm run dev -- --host 127.0.0.1 --port 5173`
  - 测试会话：`c3eaa3c8-809c-518a-80c3-dc33b920af67`（教材：`小学语文·书法练习指导苏少版六年级下册`，含 4 个顶级单元）

## 1. 桌面 PC 浏览器验收记录（`http://127.0.0.1:5173`）

### 初次测试发现并修复的缺陷
- **现象**：无参考文件模式下保存设置并整页刷新回到「考试设置」时，原本选择的「目标地区（上海市 / 上海市）」被重置为空，导致「保存并继续 →」禁用。
- **根因**：`setup_projection` 仅返回 `values.region` 字典而未附带 `region_label`；无参考文件时 `snapshot.guidance` 为 `null`，导致前端 `guidanceFacts` 读到 `known.region_label === undefined`。
- **修复**：在 `services/draft_first/setup_state.py` 的 `setup_projection` 为字典形式 `region` 补算 `region_label`，在 `apps/web/src/pages/conversation/guidanceFacts.ts` 与 `DraftGuidanceCard.tsx` 优先回填 `setup.region_label`。

### 复测结果（全部场景通过，零控制台报错，零 4xx/5xx 请求）

| 场景 | 角色 | 操作步骤与观察结果 | 结论 |
| --- | --- | --- | --- |
| 1 · 分单元 4 卷与刷新恢复 | 教师 | 在「考试设置」点「生成多套」→ 选「分单元出卷」（默认勾选 4 个单元）→ 第 3 行「调整」填入单卷要求「侧重阅读」、单卷总分 `80` → 点击「保存并继续 →」（`PUT /batch-manifest` 返回 `200`）→ 跳转「开始出题 · 多卷清单」，主按钮显示「生成 4 套试卷（阶段二接入）」且 `disabled=true` → 整页刷新后点「← 修改设置」返回：4 行顺序、范围、「侧重阅读 · 80 分」及「目标地区（上海市 / 上海市）」完整保留，底部「保存并继续 →」可用 | PASS |
| 2 · 公共总分继承与恢复继承 | 教师 | 不重选目标地区，将「公共总分」改为 `120` → 打开第 3 行「调整」→ 点「单卷总分」旁「恢复继承」（输入框清空、占位符显示 `继承 120`，「侧重阅读」保留）→ 保存并整页刷新返回核对：第 1/2/4 行继承公共设置、第 3 行仅保留「侧重阅读」（无 80 分覆盖）、「目标地区」与「公共总分 120」完整保留 | PASS |
| 3 · 退回单卷保留公共设置 | 教师 | 在「考试设置」直接点击「返回单卷」（`DELETE /batch-manifest` 返回 `200`）→ 多卷区收起，「生成多套」恢复；原有卷名、目标地区（上海市 / 上海市）、时长 90、用途练习、难度中等、作答方式及总分 120 分均保留；直接点击「保存并继续 →」（`POST /preparation/settings` 返回 `200`）顺利进入单卷「开始出题」页（主按钮「开始出题 →」可用） | PASS |
| 4 · 只读/禁用边界 | 组件单测 | 当前 `useWorkbenchRole.ts` 已移除顶栏实时角色切换入口（工作台固定为教师视图）；只读/禁用态通过 `tests/frontend_batch_manifest.test.mjs` 对 `BatchManifestSection` 传入 `disabled=true` 验证所有编辑与操作按钮均处于禁用状态，后端跨教师隔离通过 `tests/test_exam_batch_manifest.py` 验证不同 `owner_id` 对 `GET`/`PUT`/`DELETE` 全部返回 `403` | PASS（组件与接口级验证） |

- **宿主核验截图证据**：`acceptance-runs/2026-11-24-multi-paper-phase1/final_step_43.png`（对应场景 3 退回单卷并保存后进入单卷「开始出题」页的桌面截图）。

## 2. 自动化测试与静态门禁

- `.venv/bin/python -m unittest -v tests/test_exam_batch_manifest.py tests/test_draft_difficulty.py tests/test_six_step_setup.py tests/test_session_display_names.py tests/test_public_errors.py`：全部通过
- `.venv/bin/python -m pytest -v tests/test_material_understanding_runtime.py`：10/10 通过
- `node --test tests/frontend_batch_manifest.test.mjs tests/frontend_guidance_facts.test.mjs`：5/5 通过
- `cd apps/web && npm run build`：`tsc -b && vite build` 零错误通过
- `.venv/bin/python tools/check_code_lines.py`：`0 maintained files exceed 200 lines`
