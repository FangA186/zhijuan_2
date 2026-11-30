# 初稿优先恢复原卷主要版式 — P0/P1 确定性基础交接

日期：2026-11-01。任务：FEAT-REFERENCE-LAYOUT / DEV-25 延续（`docs/plans/2026-11-01-draft-reference-layout-handoff.md`）。
本目录只登记 P0 基线 + P1 确定性实现与离线证据；不构成"参考版式链路完成"的产品验收，AI 语义绑定（P2）、浏览器角色/窄屏（P4）与 WPS 逐页对照（P5）未执行，留待授权。

## 本轮已完成

- P0 基线：冻结并转换真实参考卷 `shijuan/高新一小五年级语文试卷(1).doc`，提取并登记布局证据与哈希（见 `source-conversion-baseline.json`、`reference-layout-profile.json`）。
- 新增版本化 `DraftLayoutProfile` 契约 `contracts/draft-layout-v1.schema.json`。
- 新增确定性抽取器 `services/draft_first/layout_profile.py`（复用 `services/reference_layout/extract.py` 的 OOXML 读取）。
- 接通冻结链路 `services/draft_first/input.py`：有原生 Word 参考时冻结 `reference_major_layout_v1` + `layout_profile`，空几何保持 `PARTIAL/NOT_DETERMINED`，不再静默 `standard_draft_v1`/A4/单栏。
- 接通渲染 `services/draft_first/docx_helpers.py::new_document`：按 profile 应用真实纸张/方向/页边距/原生分栏。
- 扩展 `contracts/draft-spec-v1.schema.json` 的 `layout_preferences` 支持 `layout_status/layout_profile/reference_notes`。
- 定向测试 `tests/test_draft_layout_profile.py`：6 例通过；相关回归 42 用例 + 15 子测试通过；200 行门禁通过。

## 关键事实（本轮实测）

- 真实原卷：横向、页宽 375.06mm × 高 260.0mm（约 8 开，非 A4/A3）、原生 2 栏；16 张表格（1 张 11 列信息栏、14 张 2 列答题框表格模拟双栏、1 张 20×48 合并单元格总评分表）；4 个文本框；页边距上 45.35/右 56.7/下 62.35/左 28.35pt。
- 字体：宋体/SimSun、楷体/楷体_GB2312 已映射到已部署替代；`Arial Unicode MS` 需替换核查。
- 原件 hash `9b037fa9…` 与 `acceptance-runs/real-paper-browser-20261101/source.json` 一致；转换后 DOCX hash `d5494600…`。

## 后续补充（round 2–3）

- 修复 §6 反模式：`draft_first_confirmations.layout_version` 现在绑定实际 `layout_profile.layout_hash`（参考版式）或 `standard_draft_v1:纸张:栏数`（标准），不再是裸策略字符串；`admit_artifacts` 冻结 `layout` 指纹（version/status/layout_hash）到文件任务 `input`。新增 `layout_profile.layout_version/layout_fingerprint` 纯函数。
- 新增 `contracts/draft-layout-binding-v1.schema.json`（DraftLayoutBinding 契约，为 P2 语义绑定铺路）。
- 新增 `database/011_draft_layout.sql`（layout/binding revision 列 + append-only bindings 表；仅登记，未执行）。
- 前端 P4（确定性代码层）：`apps/web/src/lib/draftLayout.ts` 纯函数 + `DraftPaperStage.tsx` 用真实版式摘要替换硬编码“标准排版初稿”（显示横向/栏数/纸张/需替换字体/未知状态）。生产构建通过；`frontend_draft_layout.test.mjs` 4 例 + 既有 draft 前端 8 例共 12 通过（未做真实浏览器/WPS 验收，标“浏览器未验证”）。
- 新增 `services/draft_first/layout_binding.py`（P2 铺路：fail-closed 校验模型绑定提案——schema 一致、binding_hash、当前内容版本、可作答题全覆盖、未知/重复节点拒绝）+ `tests/test_draft_layout_binding.py` 6 例。
- **已执行迁移** `database/011_draft_layout.sql`（授权后，对 `zhijuan_local`）：新增 `draft_first_artifacts.{layout_revision,layout_hash,binding_revision,binding_hash}`、`draft_first_sessions.{layout_revision,binding_revision}`、append-only `draft_first_layout_bindings` 表 + 不可变触发器。证据 `migration-011-applied.json`。
- **P2 桥接**：`services/draft_first/native_bridge.py`（`draft_content_to_native`，PaperContent→原生 public-question，含 section 元数据、复合题→material_group、选项、图片、作答区、评分）+ `tests/test_draft_native_bridge.py` 3 例（输出通过 public-question schema 校验）；兼容表 `P2-native-bridge-compat.md`。
- **P2 端到端确定性渲染**：`tests/test_draft_native_render.py` 2 例——证明 `draft_content_to_native` 的 questions 经 `compile_native_manifest` + `render_native_public` 渲染出学生 Word（新内容替换、私有原答案排除、未绑定内容 fail-closed）。即确定性链「PaperContent→questions→manifest→原生渲染」已闭环；剩余仅模型产出 semantic bindings 这一环。

## 尚未完成（未测，不标 PASS）

- P2 语义绑定：原卷"固定框架—题组—评分字段—作答区"到 PaperContent 的 AI 绑定/原生模板输出（需模型调用授权）。
- P2 无分值→后加评分字段回填、动态题组克隆/删除、图片分类。
- P3 编辑闭环/版本缓存复用完整验证。
- P4 前端状态展示、内容编辑 vs 分页预览、失败恢复、下载标识。
- P5 原卷 WPS 对照、六文件逐页、L01–L17 全量、Notion 同步、`project_memory finish`。
- 数据库 `draft_first_artifacts` 的 layout/binding revision 列（未执行生产迁移）。

## 精确重现

```bash
# 冻结并转换真实参考卷（隔离转换，无网络、无模型）
.venv/bin/python -c "from services.template_documents.source_conversion import legacy_to_docx; \
  data=open('shijuan/高新一小五年级语文试卷(1).doc','rb').read(); \
  open('/tmp/ref_gxyw.docx','wb').write(legacy_to_docx(data, extension='.doc'))"
# 抽取版式 profile
.venv/bin/python -c "from services.draft_first.layout_profile import extract_layout_profile; \
  import json; print(json.dumps(extract_layout_profile(open('/tmp/ref_gxyw.docx','rb').read(), \
  {'template_id':'gxyw','source_revision':None,'original_sha256':'x'}), ensure_ascii=False, indent=2))"
# 定向测试
.venv/bin/python -m pytest tests/test_draft_layout_profile.py tests/test_draft_render.py \
  tests/test_reference_layout_extract.py -q
```

## 环境与改动文件

- 运行时：本机 `.venv/bin/python`、LibreOffice `/opt/homebrew/bin/soffice`（沙箱隔离）。
- 新增：`contracts/draft-layout-v1.schema.json`、`services/draft_first/layout_profile.py`、`tests/test_draft_layout_profile.py`、本目录证据文件。
- 修改：`services/draft_first/input.py`、`services/draft_first/docx_helpers.py`、`contracts/draft-spec-v1.schema.json`。
- Git 未提交/未推送；未触达数据库迁移、未触发模型调用、未重启服务。