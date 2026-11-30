# DEV-11 原生同段多选项绑定离线证据

日期：2026-10-18。Bug：BUG-20261018-010。结论：OFFLINE_PASS；真实 Hermes 受限修复、服务加载、PDF 排版和浏览器流程尚未由本报告验收。

## 失败与根因

授权原 Word 的 xml-p18、p22、p25、p32 各只有一个 OOXML text part，但各包含明确 A/B 选项；其下一段分别是 C。旧合同每个 part 仅接受 string/null，因此三个公开 option 原子不能完整绑定，不能以 source cardinality 或强行把 A/B 合并为一个选项处理。

原文件位于 `uploads/templates/2b12d157-5b0c-43af-8928-ed2ad002d63a/80b2a523-f38c-4dba-a02f-0f9e669c100d.docx`。报告不复制原试卷正文。

## 实现及边界

新增有限有序 selector 数组，保留旧 string/null。仅接受同 owner、2–4 个不同且连续 A–D 的 `/option/X/0` 原子；拒绝 prompt、asset、任意路径、原文或表达式。manifest 根据实际源 part 验证准确标签与安全水平空白；保持原 part 数量不变。renderer 逐 atom 消费公开 text，保留源 A/B/C 标签及选项间空白，既有缺失、重复、私有 payload 拒绝不变。

共享 helper `services/reference_layout/native_selectors.py` 提供 selector_atoms、flatten_selectors、source_option_layout、validate_source_selector。workflow 与 requirements 使用 flatten；asset_semantics 仅处理 images，无 composite text 遍历。canonical/native 两份 schema 接受新表示，最终 strict output 递归保留嵌套 pattern。

## 验证

`offline-tests.log` 保留已完成命令的输出：32 项通过，无跳过。新增测试覆盖有限语法、跨 owner、重复、逆序、缺失源标签/间隔、未映射公开原子、重复消费、两份合同及 strict 嵌套 pattern。

实际原 Word 四组 A/B、C 段落复制至临时内存 DOCX，只用测试公开内容进行隔离渲染；逐组断言源标签、精确选项间空白和原段 `w:pPr` 不变，C 保持独立段落。该测试使用真实源布局属性，但不构成渲染后 PDF/网页视觉验收；原文件缺失的其他环境会明确 skip，当前环境实际执行且没有跳过。

单文件 200 行检查通过。没有模型调用、数据库写入、服务重启、发布或 Git 提交。后续 parser 修复逻辑由独立开发代理负责，本报告不替它签收。
