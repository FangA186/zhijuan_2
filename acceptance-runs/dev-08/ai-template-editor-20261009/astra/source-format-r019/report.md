# SRC-003 物理图块回退回归：限定 PASS

2026-10-09，对初FAIL相同4类合成样本运行真实本地预处理（非模型）。未覆写初次失败证据。

文字PDF2页、扫描PDF2页、混合PDF1页、多图2页，现在每个物理页均有独立visual_fallback来源段，带有效asset_ref和needs_review=true；来源ID同时在对应page.source_ids可查。跨页文本标记继续保留。

独立直接调用add_visual_review检查：全部visual来源进入private unclassified，保留kind=image/asset_id；受信服务增加unresolved，并保持teacher_acknowledged=false。模拟模型事先把任一整页source归document时抛错拒绝。该负例仅验证服务边界，不冒称真实AI结果。

证据 `source-format-results.json`、各完整bundle、`independent-visual-checks.json`。原图在上级synthetic/，未重新制作输入以迎合修复。

限制：worker接线、schema持久化、教师在浏览器归类/排除、混排答案页保护和确认门禁尚待整链部署。前端旧unclassified渲染与“作为试卷内容”只创建text块，需要对接image来源；已通知开发者。真实公式/表格自动语义识别未通过，只确认物理图像有回退且未被默认公开。
