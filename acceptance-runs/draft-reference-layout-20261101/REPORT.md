# 初稿优先恢复原卷主要版式 — P0/P1 报告

日期：2026-11-01。范围：`docs/plans/2026-11-01-draft-reference-layout-handoff.md` 的 P0/P1 确定性基础。结论：仅登记离线/确定性证据，不构成"参考版式链路完成"的产品验收；P2 及之后的 AI 语义绑定、浏览器与 WPS 对照均未执行。

## L01–L17 逐项状态

| 编号 | 场景 | 状态 | 本轮证据/边界 |
| --- | --- | --- | --- |
| L01 | 当前真实 DOC 原件识别 | PARTIAL | `reference-layout-profile.json`：横向、375.06×260.0mm、原生 2 栏、16 表（11 列信息栏 + 14 张 2 列答题框 + 20×48 合并评分表）、4 文本框已确定性提取；"装订区/大题框"语义分类属 P2，未做 |
| L02 | 版式信息为空不静默 A4 单栏 | PASS（离线代码层） | `test_empty_geometry_is_never_claimed_as_identified`：无原生 Word 时返回 `STANDARD_SELECTED` + 说明，`layout_status` 不伪造 `READY` |
| L03 | 内容 v6 复用不重命题 | NOT_RUN | 需真实会话与模型调用 |
| L04 | 无分值初稿保留框架不泄旧分 | NOT_RUN | 需 P2 评分字段映射 |
| L05 | 后加评分正确填入、小计不重复 | NOT_RUN | 需 P2 评分字段映射 |
| L06 | 单句/单题修改准确、旧文件过期 | NOT_RUN | 需浏览器 + 模型 |
| L07 | 新题长于原题允许换行不覆盖 | NOT_RUN | 需 P2 动态题组 |
| L08 | 题数/子题数变化增减动态区块 | NOT_RUN | 需 P2 模板克隆/删除 |
| L09 | 图片/合并表格/文本框分类 | PARTIAL | 表格合并/嵌套、文本框数量已确定性登记；题意图 vs 装饰图语义分类属 P2 |
| L10 | 字体与 WPS | PARTIAL | `fonts` 已登记：宋体/SimSun/楷体/楷体_GB2312 已映射；`Arial Unicode MS` 标 needs_substitution；WPS 逐页未做 |
| L11 | 撤销恢复 | NOT_RUN | 需真实流程 |
| L12 | 来源/布局版本改变旧产物失效 | NOT_RUN | 需 P2/P3 绑定版本与 DB 列 |
| L13 | 模型超时/失败/未知不假成功 | NOT_RUN | 需模型调用链路 |
| L14 | 模板含答案/批注/修订不泄教师信息 | NOT_RUN | 需 P2 原生包卫生处理 + PDF 检查 |
| L15 | 历史 standard 会话/PDF 源兼容 | PASS（离线，部分） | `test_standard_preferences_preserve_existing_behaviour`；PDF/图片源走 `reference_notes` 显式不支持原生模板（`build_layout_preferences` 代码路径），未跑真实 PDF 会话 |
| L16 | 六文件及页面 | NOT_RUN | 需真实生成 + 浏览器下载 |
| L17 | 宽窄屏及状态 | NOT_RUN | 需浏览器 |

> NOT_RUN 一律不作为已通过；PASS 项仅限上述离线/确定性证据，不含浏览器、WPS 或模型验证。

## 定向测试

- `tests/test_draft_layout_profile.py`：6 通过（横向双栏 READY、表格与原生分栏分离、字体分类、空几何不冒充、profile 应用真实页设置、标准模式向后兼容）。
- 回归：`test_draft_render.py`(4)、`test_reference_layout_extract.py`(4，1 项历史 fixture 报错不属本轮)、`test_draft_{scoring,unscored_confirmation,teacher_coverage,pagination_fields,answer_tree,text_tables,option_labels,content}`(34) = 42 用例 + 15 子测试通过。
- `tools/check_code_lines.py`：0 个维护文件超 200 行。
- 两个 schema 均通过 `Draft202012Validator.check_schema`。

## 证据文件

- `source-conversion-baseline.json`：原件/转换后哈希、字节数、转换器。
- `reference-layout-profile.json`：真实参考卷 `DraftLayoutProfile` 全量输出（含 layout_hash）。
- `SUMMARY.md`、`change-impact.md`：见本目录。