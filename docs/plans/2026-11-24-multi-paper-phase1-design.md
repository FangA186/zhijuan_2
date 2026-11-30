# 知卷多卷生成 · 阶段一详细设计（清单与考试设置）

2026-11-24 · 基于 [多卷生成方案](2026-11-23-multi-paper-generation.md) · 适用桌面教师工作台

## 1. 阶段一边界与验收目标

阶段一只解决**多卷清单的构建、校验、持久化与刷新恢复**，确保在不影响单卷主流程的前提下，把数据契约与范围冻结打牢。

- **阶段一交付**
  - 独立持久化清单表（`database/013_exam_batch_manifests.sql`）及 `services/exam_batches/` 领域模块。
  - 支持两种模式：`parallel_ab`（A/B 平行卷）与 `unit_series`（同教材分单元出卷）。
  - 公共设置与逐卷继承/覆盖语义（公共字段修改仅影响仍继承该字段的行；逐卷可恢复继承）。
  - 分单元模式下基于父会话 `curriculum_selection` 权威派生每行独立的 `CurriculumSelection` 目录子集与 `selection_hash`。
  - 行级校验与冲突定位（同名单元、无匹配目录、超出父范围、模板强结构冲突）。
  - 可选高置信多卷意图弱预填（可一键退回单卷，解析异常静默降级，不污染单卷路径）。
  - 桌面端考试设置页多卷展开、清单编辑、刷新恢复与只读角色隔离。
- **阶段一明确不做（留给阶段二/三）**
  - 不创建子会话，不发起批量 AI 出题，不生成前置共享蓝图。
  - 不做跨卷比较与 ZIP 打包。
  - **阶段一全部新增接口零付费模型调用**；当会话处于多卷清单态时，出题页明确阻止误触单卷 `/preparation/generate`。

---

## 2. 数据库表结构设计（`database/013_exam_batch_manifests.sql`）

遵循现有 [009_workbench_sessions.sql](../../database/009_workbench_sessions.sql) 与 [010_draft_first.sql](../../database/010_draft_first.sql) 的迁移约定：阶段一仅创建清单草稿表；批次执行、预算账本与跨卷比较表留到阶段二 `014_exam_batch_runs.sql`，以 `manifest_id + manifest_revision` 衔接，保持阶段一迁移最小、可独立回滚。

```sql
-- Multi-paper phase 1: editable batch manifests bound to a source workbench session.
-- Apply only to an authorized isolated database.
BEGIN;

CREATE TABLE IF NOT EXISTS exam_batch_manifests (
    manifest_id text PRIMARY KEY,
    source_session_id text NOT NULL UNIQUE
        REFERENCES workbench_sessions(session_id) ON DELETE CASCADE,
    owner_id text NOT NULL DEFAULT 'local-teacher',
    mode text NOT NULL CHECK (mode IN ('parallel_ab', 'unit_series')),
    status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'CLEARED')),
    manifest_revision integer NOT NULL DEFAULT 1 CHECK (manifest_revision > 0),
    common_values jsonb NOT NULL CHECK (jsonb_typeof(common_values) = 'object'),
    source_epoch char(64) NOT NULL CHECK (source_epoch ~ '^[0-9a-f]{64}$'),
    source_state jsonb NOT NULL CHECK (jsonb_typeof(source_state) = 'object'),
    curriculum_selection_hash char(64),
    template_ref jsonb,
    prefill_origin jsonb,
    manifest_hash char(64) NOT NULL CHECK (manifest_hash ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS exam_batch_manifests_owner
    ON exam_batch_manifests(owner_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS exam_batch_manifest_rows (
    row_id text PRIMARY KEY,
    manifest_id text NOT NULL
        REFERENCES exam_batch_manifests(manifest_id) ON DELETE CASCADE,
    position integer NOT NULL CHECK (position >= 0),
    title text NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 100),
    variant_label text,
    scope_node_ids jsonb NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(scope_node_ids) = 'array'),
    derived_selection jsonb
        CHECK (derived_selection IS NULL OR jsonb_typeof(derived_selection) = 'object'),
    overrides jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(overrides) = 'object'),
    validation_issues jsonb NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(validation_issues) = 'array'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (manifest_id, position)
);

CREATE INDEX IF NOT EXISTS exam_batch_manifest_rows_manifest
    ON exam_batch_manifest_rows(manifest_id, position);

COMMIT;
```

### 关键约束说明

1. **来源会话 1:1 活跃草稿**：`source_session_id UNIQUE` 保证同一来源会话只有一份当前清单草稿；退回单卷时将 `status` 置为 `CLEARED`（清空行或保留历史修订号继续递增），避免删除行导致修订号回退。
2. **乐观锁与幂等**：
   - `manifest_revision` 每次实质变更严格 `+1`，写入时校验请求携带的 `expected_manifest_revision`（首次创建为 `0`），不匹配返回 `409`。
   - 请求幂等复用既有 `workbench_commands` 表，命令键前缀 `batch-manifest:{sid}:{key}`，同键同指纹重放原结果，同键异指纹返回 `409`。
3. **归属前置（对齐 `FEAT-AUTH` 现状）**：
   - `owner_id` 在表层与仓库层必填，默认本机教师主体 `'local-teacher'`；所有读写接口通过依赖函数 `current_teacher_owner()` 获取当前主体并校验 `manifest.owner_id == current_owner`，不匹配返回 `403`。测试通过覆盖依赖注入不同 `owner_id` 完成跨教师拒绝回归。
4. **材料变化失效口径（与单卷一致）**：
   - `source_epoch` 与 `source_state` 直接复用 [setup_state.py](../../services/draft_first/setup_state.py) 的 `database_epoch` 和 [source_state.py](../../services/requirements/source_state.py) 的 `assert_source_state`。
   - 读取清单时动态计算 `stale`：只要来源会话教材勾选、参考卷、答题卡模板或命题要求变化，`stale=true`，同时保留老师已编辑的行便于调整后重新保存。
5. **与阶段二 `014_exam_batch_runs.sql` 的衔接**：
   - 阶段二新建 `exam_batch_runs(run_id, manifest_id, manifest_revision, confirmation_nonce, ...)`，并以 `(manifest_id, manifest_revision, confirmation_nonce)` 施加数据库唯一约束，即可自然支持“双标签页同修订去重 + 明确另开一批”。

---

## 3. 领域规则：公共继承、目录子集与冲突校验

### 3.1 公共字段与逐卷覆盖矩阵

`common_values` 沿用 [services/draft_first/input.py](../../services/draft_first/input.py) 允许的表单字段白名单（除 `question_styles` 外），与单卷 `draft_setup.values` 保持同构。

| 字段 | 公共设置 | `parallel_ab`（A/B 平行卷） | `unit_series`（分单元出卷） |
| --- | --- | --- | --- |
| `material_id` / 教材版本 / 参考卷 / `paper_delivery` / `listening_config` / `style_preference` / 共享风格比例 | 必填/共享 | 强制继承，不可覆盖 | 强制继承，不可覆盖 |
| `region` | 必填/共享 | 强制继承 | 强制继承 |
| `duration_minutes`、`purpose` | 必填/共享 | 强制继承（保可比性） | 允许逐卷覆盖 |
| `difficulty_level`、`difficulty_distribution` | 必填/共享 | 强制继承（保可比性） | 允许逐卷覆盖 |
| `target_total_score_x100` | 可选/共享 | 强制继承（保可比性） | 允许逐卷覆盖 |
| `scope_node_ids`（目录节点子集） | 共享父选范围 | 强制继承全部父选范围 | **必填且逐行独立**（父选范围子集） |
| `title`（卷名） | 基础卷名 | 必填（默认 `{基础卷名}（A卷）`/`（B卷）`） | 必填（默认 `{单元名}练习卷`） |
| `variant_label` | 无 | `A` / `B`（可扩展至批次上限） | 无 |
| `row_requirements`（单卷附加要求，≤ 1000 字） | 无 | 可选（仅限非结构差异说明） | 可选（如“侧重阅读”） |

**继承与恢复继承语义**：
- `overrides` 是稀疏 JSON 对象，仅存储**明确偏离公共设置**的字段键；未出现在 `overrides` 中的键一律视为继承 `common_values`。
- 难度作为一个原子组处理：覆盖 `difficulty_level` 时同步写入对应 `difficulty_distribution`；恢复继承时同时移除两键。
- 前端与后端读取时统一用 `effective_values = {**common_values, **row.overrides}` 计算有效值，公共设置修改后所有未覆盖该键的行自动生效。

### 3.2 行级目录子集派生（`scope_subset.py`）

分单元模式下，每行提交 `scope_node_ids: list[str]`（教材原始目录节点 ID，对应 `SelectedDirectoryNode.node_id`）。后端保存时执行权威派生：

1. 校验父会话存在有效的 `curriculum_selection` 且 `validate_saved` 通过（[curriculum_selection.py](../../services/workbench/curriculum_selection.py)）。
2. 首版限定单本主教材 `primary = selection['textbooks'][0]`（若父会话勾选了多本教材，首版先按主教材或要求勾选单本，若跨教材节点混合则返回明确行级错误）。
3. 校验该行 `scope_node_ids` 非空、无重复，并调用 [services/curriculum/selection.py](../../services/curriculum/selection.py) 的 `resolve_selection([{'material_id': primary['material_id'], 'node_ids': scope_node_ids, 'catalogue_hash': primary['catalogue_hash']}])` 生成完整的 `derived_selection`。
4. 校验子集闭合：`set(derived_selection['allowed_leaf_ids']) <= set(parent_selection['allowed_leaf_ids'])`。越界时写入行级错误 `OUT_OF_PARENT_SCOPE`，不允许用父范围默默覆盖。
5. 将 `derived_selection`（含 `selected_units`、`catalogue`、`allowed_leaf_ids`、`selection_hash`）持久化到 `exam_batch_manifest_rows.derived_selection`，供阶段二创建子会话时直接冻结使用，避免与父会话 `material_understanding` 指纹冲突。

### 3.3 行级校验与冲突定位（`validation.py`）

后端为每行生成确定性的 `validation_issues: list[RowIssue]`，供前端精准高亮对应行与字段：

```json
{
  "code": "TEMPLATE_CONFLICT",
  "severity": "blocking",
  "field": "target_total_score_x100",
  "message": "所选参考卷模板总分结构固定为 100 分，与本卷 80 分冲突；请调整本卷总分或恢复继承。",
  "candidates": []
}
```

首版校验错误码集合：
- `MISSING_SCOPE`：分单元行未选择任何目录节点。
- `UNMATCHED_UNIT`：预填或提交的单元名称/节点在当前教材目录中无匹配。
- `AMBIGUOUS_UNIT`：预填单元名命中教材中多个同名节点，`candidates` 返回 `[{node_id, title, path_label}]` 请老师点选。
- `OUT_OF_PARENT_SCOPE`：行所选目录节点超出第一步已选教材范围。
- `FORBIDDEN_OVERRIDE`：在 `parallel_ab` 模式下传入了禁止覆盖的可比性字段。
- `INVALID_OVERRIDE_VALUE`：单卷难度分布合计非 100、总分非正整数、时长越界或单卷要求超 1000 字。
- `DUPLICATE_TITLE`：同批内出现完全相同的卷名（清洗后去重提示，防止后续识别混乱）。
- `TEMPLATE_CONFLICT`：参考卷为 `strict` 模式且已知固定总分/结构，而单卷覆盖值与之明确冲突。

**草稿可保存原则**：`PUT /batch-manifest` 允许带 `validation_issues` 保存草稿（防止老师填到一半刷新丢失），但在响应中返回 `ready_for_generation: false` 与汇总 `blocking_issue_count`；所有 `blocking` 问题清零后才允许进入阶段二发起。

### 3.4 可选高置信多卷意图弱预填（`prefill.py`）

遵循“绝不污染单卷路径”的原则：
- 对 [material-understanding-v1.schema.json](../../contracts/material-understanding-v1.schema.json) 做**向后兼容的可选扩展**：在顶层 `properties` 增加可选属性 `multi_paper_suggestion`（不加入 `required`）。
  ```json
  "multi_paper_suggestion": {
    "type": ["object", "null"],
    "additionalProperties": false,
    "required": ["confidence", "mode", "rows"],
    "properties": {
      "confidence": { "enum": ["high", "low"] },
      "mode": { "enum": ["parallel_ab", "unit_series"] },
      "common_requirements": { "type": ["string", "null"], "maxLength": 3000 },
      "rows": {
        "type": "array",
        "minItems": 2,
        "maxItems": 20,
        "items": {
          "type": "object",
          "additionalProperties": false,
          "required": ["title"],
          "properties": {
            "title": { "type": "string", "minLength": 1, "maxLength": 100 },
            "variant_label": { "type": ["string", "null"], "maxLength": 16 },
            "unit_query": { "type": ["string", "null"], "maxLength": 120 },
            "row_requirements": { "type": ["string", "null"], "maxLength": 1000 },
            "target_total_score_x100": { "type": ["integer", "null"], "minimum": 1 }
          }
        }
      }
    }
  }
  ```
- **安全降级**：在 [material_understanding/runtime.py](../../services/material_understanding/runtime.py) 的 `validate()` 中，若 `multi_paper_suggestion` 字段自身出现异常或 `confidence != 'high'`，直接丢弃置为 `null`，不导致整次材料理解失败。
- **预填映射**：`GET /batch-manifest` 在会话尚无已保存清单时，由 `prefill.py` 将高置信建议的 `unit_query` 与当前 `curriculum_selection` 做精确/别名匹配：唯一命中自动填入 `scope_node_ids`，多命中标 `AMBIGUOUS_UNIT` 并附 `candidates`，无命中标 `UNMATCHED_UNIT`。老师在设置页可点击「应用草稿」或一键「按单卷出题」。

---

## 4. 后端模块拆分与 API 契约

严格遵守单文件 ≤ 200 物理行约定，新增独立包与路由：

| 文件 | 预估行数 | 职责 |
| --- | --- | --- |
| `database/013_exam_batch_manifests.sql` | ~55 | 清单主表与行表迁移 |
| `services/exam_batches/__init__.py` | ~10 | 包导出 |
| `services/exam_batches/auth.py` | ~25 | `current_teacher_owner()` 与只读/归属校验钩子（衔接 `local_teacher` 与未来 `FEAT-AUTH`） |
| `services/exam_batches/models.py` | ~110 | Pydantic 请求/响应模型、字段白名单与基础范围校验 |
| `services/exam_batches/scope_subset.py` | ~115 | 行级 `CurriculumSelection` 派生、父子闭合校验与同名单元匹配 |
| `services/exam_batches/validation.py` | ~130 | 继承解析、模式覆盖限制、重名与模板冲突检查 |
| `services/exam_batches/prefill.py` | ~95 | 材料理解高置信多卷建议归一化与安全降级 |
| `services/exam_batches/repository.py` | ~175 | PG 事务读写、乐观锁 `manifest_revision`、幂等命令与 `stale` 计算 |
| `services/api/routes/workbench_batch_routes.py` | ~95 | 3 个 REST 接口，注册进 `services/api/main.py` |

### 4.1 接口列表

路由前缀沿用 `/v1/workbench/sessions`，依赖 `local_teacher` 与 `current_teacher_owner`。

#### 1) 读取多卷清单：`GET /v1/workbench/sessions/{sid}/batch-manifest`

- **权限**：教师与只读视图均可读，仍校验 `owner_id`（不匹配返回 `403`）。
- **响应 `200 OK`**：
  ```json
  {
    "session_id": "sess_xxx",
    "session_version": 12,
    "enabled": true,
    "manifest": {
      "manifest_id": "bm_xxx",
      "owner_id": "local-teacher",
      "mode": "unit_series",
      "manifest_revision": 3,
      "manifest_hash": "a1b2...64hex",
      "stale": false,
      "stale_reason": null,
      "ready_for_generation": true,
      "blocking_issue_count": 0,
      "common_values": {
        "title": "四年级上册语文单元练习",
        "region": { "province_code": "310000", "city_code": "310100", "data_version": "2026" },
        "duration_minutes": 90,
        "purpose": "practice",
        "difficulty_level": "medium",
        "difficulty_distribution": { "basic": 50, "medium": 35, "advanced": 15 },
        "target_total_score_x100": 10000,
        "reference_question_policy": "strict",
        "style_preference": "",
        "material_id": "mat_yw_4a",
        "curriculum_selection_hash": "c3d4...64hex"
      },
      "rows": [
        {
          "row_id": "row_01",
          "position": 0,
          "title": "第一单元练习卷",
          "variant_label": null,
          "scope_node_ids": ["u1"],
          "scope_summary": "第一单元",
          "derived_selection_hash": "e5f6...64hex",
          "overrides": {},
          "effective_values": { "duration_minutes": 90, "target_total_score_x100": 10000 },
          "validation_issues": []
        },
        {
          "row_id": "row_03",
          "position": 2,
          "title": "第三单元练习卷",
          "variant_label": null,
          "scope_node_ids": ["u3"],
          "scope_summary": "第三单元",
          "derived_selection_hash": "789a...64hex",
          "overrides": { "row_requirements": "侧重阅读" },
          "effective_values": { "duration_minutes": 90, "target_total_score_x100": 10000, "row_requirements": "侧重阅读" },
          "validation_issues": []
        }
      ],
      "updated_at": "2026-11-24T09:30:00Z"
    },
    "prefill_suggestion": null
  }
  ```
- 若会话尚未启用多卷，`enabled: false, manifest: null`，如有未消费的高置信材料理解建议则填充 `prefill_suggestion`。

#### 2) 保存/更新多卷清单：`PUT /v1/workbench/sessions/{sid}/batch-manifest`

- **Headers**：`Idempotency-Key`（必填，1–200 字符）。
- **权限**：仅教师可写；校验 `owner_id`（跨教师 `403`）。
- **请求体**：
  ```json
  {
    "target_version": 12,
    "expected_manifest_revision": 2,
    "mode": "unit_series",
    "common_values": { "...": "与 /preparation/settings 同构" },
    "rows": [
      {
        "row_id": "row_01",
        "title": "第一单元练习卷",
        "variant_label": null,
        "scope_node_ids": ["u1"],
        "overrides": {}
      },
      {
        "row_id": null,
        "title": "第三单元练习卷",
        "variant_label": null,
        "scope_node_ids": ["u3"],
        "overrides": { "row_requirements": "侧重阅读" }
      }
    ]
  }
  ```
- **事务行为**：
  1. 获取会话行锁与 `workbench_commands` 幂等检查；校验 `session.version == target_version` 及 `manifest_revision == expected_manifest_revision`（不匹配返回 `409`）。
  2. 复用 `prepare_draft_input` 对 `common_values` 做基础校验（零 AI 调用），同步保存公共 `draft_setup`（确保公共设置与风格偏好入口一致）。
  3. 逐行生成稳定 `row_id`（新建行服务端分配 UUID，已有行校验属于本 `manifest_id` 并保留原 `row_id`）、派生 `derived_selection`、跑完 `validation.py`。
  4. 写入 `exam_batch_manifests`、`exam_batch_manifest_rows`，递增 `manifest_revision` 与 `workbench_sessions.version`，登记 `workbench_commands`。
- **错误码**：`403` 跨教师/无权、`404` 会话不存在、`409` 版本或幂等指纹冲突/任务执行中、`422` 公共字段非法或套数超限（首版清单上限暂配环境变量 `BATCH_MAX_PAPERS`，默认 12，不低于 2）。

#### 3) 退出多卷退回单卷：`DELETE /v1/workbench/sessions/{sid}/batch-manifest`

- **Headers**：`Idempotency-Key`（必填）。
- **Query / Body**：`target_version`、`expected_manifest_revision`。
- **行为**：将当前清单 `status` 设为 `CLEARED`（递增 `manifest_revision`）、保留会话的公共 `draft_setup` 与材料，不丢失老师填过的公共参数，返回 `{enabled: false, manifest: null, session_version: ...}`。

---

## 5. 前端设置页与状态流改造清单

严格遵守 **UI 克制原则** 与 **200 行单文件限制**：不把多卷状态塞进已 198 行的 [useDraftPaper.ts](../../apps/web/src/pages/conversation/useDraftPaper.ts) 或 174 行的 [DraftGuidanceCard.tsx](../../apps/web/src/pages/conversation/DraftGuidanceCard.tsx)。

### 5.1 新增文件与职责

| 文件 | 预估行数 | 职责 |
| --- | --- | --- |
| `apps/web/src/types/batchManifest.ts` | ~65 | 清单、行覆盖、问题项、预填建议 TS 接口 |
| `apps/web/src/lib/batchManifestApi.ts` | ~45 | `GET/PUT/DELETE batch-manifest` 请求封装并挂入 `api.ts` |
| `apps/web/src/pages/conversation/useBatchManifest.ts` | ~155 | 独立 Hook：拉取清单、本地编辑草稿、公共字段继承计算、行增删改与恢复继承、`sessionStorage` 未保存缓冲、幂等保存与退回单卷 |
| `apps/web/src/pages/conversation/BatchManifestSection.tsx` | ~150 | 考试设置页展开区：模式切换（A/B 平行卷 / 分单元出卷）、3 列表格（卷名 / 范围 / 单卷要求 +「调整」/ 移除）、新增行按钮、行级冲突提示、预填建议一键采纳或退回单卷 |
| `apps/web/src/pages/conversation/BatchUnitSelector.tsx` | ~110 | 基于 `snapshot.curriculum_selection` 主教材树的单元勾选器（按教材原顺序勾选，一键生成/同步行；同名单元候选点选） |
| `apps/web/src/pages/conversation/BatchRowAdjustModal.tsx` | ~140 | 点击「调整」弹出的轻量对话框：仅显示当前模式允许覆盖的字段，每项旁提供「恢复继承」按钮 |
| `apps/web/src/pages/conversation/batchManifest.css` | ~90 | 桌面工作台表格与抽屉样式 |

### 5.2 现有文件的最小改动点

1. [ExamSettingsView.tsx](../../apps/web/src/pages/conversation/ExamSettingsView.tsx)（当前 31 行 → ~45 行）：
   - 在基本信息「卷名」旁增加轻量按钮「生成多套」（开启后变为「返回单卷」），通过插槽 prop `batchSection?: ReactNode` 渲染 `BatchManifestSection`。
   - 底部主按钮文案仍为「保存并继续 →」；多卷模式下若存在 `blocking` 问题，按既有 `blocked` 机制禁用并在 `title` 提示具体缺失项（如“第 3 卷范围未匹配”）。
2. [DraftGuidanceCard.tsx](../../apps/web/src/pages/conversation/DraftGuidanceCard.tsx)（当前 174 行 → ~185 行，保持 < 200 行）：
   - 仅接入 `useBatchManifest` 的 `enabled`、`dirty`、`blocked` 与 `save(commonValues)`；当 `batch.enabled` 为 `true` 时，点击「保存并继续 →」调用 `batch.save(valuesToSend)` 而非单卷 `draft.saveSetup(valuesToSend)`；单卷用户行为 100% 不变。
3. [AIGenerationStage.tsx](../../apps/web/src/pages/conversation/AIGenerationStage.tsx)（当前 71 行 → ~95 行）：
   - 读取 `batchManifest`（或由 `DraftSixStepFlow` 透传）：
     - 若 `enabled === false`：完全沿用现有单卷出题页。
     - 若 `enabled === true`：展示已保存的多卷清单摘要表（卷名、范围、单卷覆盖项）与“修改设置”按钮；在阶段二接入前，主按钮显示「生成 N 套试卷（阶段二接入）」并保持禁用，**防止误点触发单卷 `/preparation/generate`**。

### 5.3 UI 克制与交互核对

- 默认折叠为单卷；不向单卷用户新增额外步骤、解释文案或确认弹窗。
- 不加“查看来源”“此操作不调用 AI”“模板与版式说明”等常驻说明文字；仅在存在真实冲突/缺失时在对应行内给出短错误提示。
- 顶部公共字段改动时，表内未覆盖该字段的行实时反映继承值；已覆盖的行保留覆盖值并显示短标签（如“侧重阅读”“80 分”）。
- 刷新页面后，`GET /batch-manifest` 自动恢复已保存的模式、行顺序、每卷范围和单卷覆盖；只读角色（`role !== 'teacher'`）可见完整清单，所有输入和按钮置灰不可写。

---

## 6. 阶段一验证与验收清单

### 6.1 后端离线自动化测试（`tests/test_exam_batch_manifest.py`）

1. **A/B 模式保存与约束**：默认生成 A、B 两行；尝试覆盖 `difficulty_level` 或 `target_total_score_x100` 返回 `FORBIDDEN_OVERRIDE`。
2. **分单元 4 卷派生与继承**：父范围含 1–4 单元，保存 4 行且第 3 行覆盖 `row_requirements="侧重阅读"` 与 `target_total_score_x100=8000`；验证每行 `derived_selection.allowed_leaf_ids` 仅含各自单元且 `selection_hash` 互异；更新公共总分为 12000 后，第 1、2、4 行有效总分变为 12000，第 3 行保持 8000；移除第 3 行覆盖后恢复为 12000。
3. **冲突定位**：提交超出父范围节点标 `OUT_OF_PARENT_SCOPE`；重名卷标 `DUPLICATE_TITLE`；`strict` 模板与单卷总分冲突标 `TEMPLATE_CONFLICT`；草稿可保存但 `ready_for_generation=false`。
4. **并发乐观锁与幂等**：旧 `expected_manifest_revision` 返回 `409`；同 `Idempotency-Key` 同载荷重放返回 `200` 不重复递增版本；同键异载荷返回 `409`。
5. **材料变化失效**：保存清单后更新父会话教材选择或附件，再次 `GET` 返回 `stale=true`，已保存行保留。
6. **跨教师拒绝**：以不同 `owner_id` 调用 `GET` / `PUT` / `DELETE` 全部返回 `403`。
7. **弱预填与降级**：高置信建议正确映射 4 单元草稿（同名单元带 `candidates`）；脏字段或低置信建议静默忽略，单卷材料理解与设置保存完全正常。
8. **退回单卷**：`DELETE` 后 `enabled=false`，原单卷 `draft_setup` 公共设置完整保留。

### 6.2 构建、行数与 PC 浏览器验收

- 静态门禁：
  - `.venv/bin/python tools/check_code_lines.py`（所有新增与修改文件 ≤ 200 物理行）。
  - `cd apps/web && npm run build` 与前端单测通过。
- **桌面 PC 浏览器验收**（仅验收桌面端，写入新的 `acceptance-runs/` 报告）：
  1. **教师角色 · 分单元 4 卷**：选教材 1–4 单元 → 点「生成多套」→ 选「分单元出卷」勾选 4 个单元 → 点第 3 行「调整」填“侧重阅读” → 保存并继续 → 浏览器整页刷新 → 验证 4 行顺序、范围与第 3 行附加要求完整保留，且出题页展示 4 套清单、不会误触单卷出题。
  2. **教师角色 · 公共继承与恢复**：返回设置页改公共总分 → 验证第 1/2/4 行跟随更新、第 3 行若已覆写总分则保持不变 → 点「恢复继承」生效。
  3. **教师角色 · 退回单卷回归**：退回单卷保存设置 → 原单卷六步流程（含无模板 `material_understanding` 路径）完整走通，控制台零报错。
  4. **只读角色**：切换只读视图查看同一多卷会话 → 清单与行详情完整可见，模式切换、编辑、调整、新增、移除、保存按钮全部禁用且无写入请求发出。
