# P2 桥接：PaperContent → 原生 public-question 兼容表

日期：2026-11-01。范围：`services/draft_first/native_bridge.py` 的确定性投影（复用原生 `render_native_public` 前的字段兼容结论）。本表是"接手先列字段兼容表"的交付物，用于决定桥接适配；模型语义绑定与原生渲染的端到端验证不在此表内。

## 字段映射

| PaperContent 节点/字段 | 原生 public-question 字段 | 映射规则 | 未知/局限 |
| --- | --- | --- | --- |
| `section`（根，含 `text`） | `section_id`/`section_title`/`section_order` | `node_id`→`section_id`，`text`→`section_title`，按 `order` 递增 | 无 |
| `question`（有 `subquestion` 子） | `material_group`（`children`） | 顶层复合题必须为 `material_group`（原生 schema 强制：非 material_group 的 `children` 上限 0） | 题组标题作为 `prompt` 文本，不单列 |
| `question`（无子题） | 叶子 `question` | `kind` 由子节点推断 | 无 |
| `subquestion` | 叶子 `question`（`children` 成员） | 递归 | 无 |
| `option` 子节点 | `options[].{id,content}` | `node_id`→`id`，`text`→`content` 文本块 | 选项标记 A/B/C 已含在 `text` |
| `image` 子节点（含 `asset`） | `prompt[]` 的 `asset` 块 | `asset.asset_id`→`asset_id`，`alt_text`→`alt` | 题意图 vs 装饰图需语义绑定判定 |
| `answer_space` 子节点 | `answer_space_lines` | 计 `answer_space` 子节点数 | 行数/高度需语义绑定判定 |
| `question/subquestion` 类型 | `kind` | 有 `option` 子→`single_choice`，否则 `short_answer` | 填空/多选/判断/作文需语义绑定判定 |
| ScoringPlan `items`（`kind=question`，`KNOWN`） | `score_x100` | 按 `owner_node_ids` 填到叶子 | 见下 |

## 已识别的阻抗不匹配（P2 语义绑定/渲染阶段需解决，桥接层不臆断）

1. **无分值初稿**：原生 schema 要求非 material_group 叶子 `score_x100 >= 1`；无分值阶段不能填 0（伪造）也不能沿用旧分（泄露）。当前 `draft_content_to_native` 仅在已评分内容下产出合法 schema；无分值内容留给语义绑定/渲染层决定"评分框留空但满足 schema"的方式，并记录 `unknowns`。
2. **题意图/装饰图分类、作答区行数、精确题类**：均需模型语义绑定，确定性投影只给出保守默认并登记 `unknowns`。
3. **原生清单（manifest）**：仍由语义绑定提案经 `compile_initial_binding`/`compile_native_manifest` 生成；桥接层不伪造绑定。

## 结论

采用**桥接适配**（而非抽取公共渲染能力）：`draft_content_to_native` 提供确定性 `questions` 投影，语义绑定与 `manifest` 复用现有 `native_binding_*`/`render_native_public` 链路。桥接层只做可证明的映射，其余交受信语义步骤，失败不静默。
