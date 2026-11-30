# 受限公开科学图绘制交付

实现：scientific 新图种接入现有 save_diagram → PNG/SHA/spec元数据 → trusted重渲染 → native PNG resolver；保留所有原有图种。没有模型、数据库或服务操作，没有复用原卷图或读取原卷答案。

公开形状合同：`diagram_kind=scientific`；`diagram_shape={family,panel_count,aspect_ratio}`。family 是 apparatus / particle_model / graph / chemical_expression / illustration；panel_count 是1–8整数；aspect_ratio是0.05–20有限宽高比，精确到3位小数。装订线0.048不在支持范围，不能改名为题图跳过。

公开绘图spec：`{kind:scientific,family,width,height,panel_count,elements}`，width/height为128–2560整数，1–160元素。每元素有type和panel(0–N-1)，所有面板必须出现且实际墨迹包围盒不能重叠。line/arrow使用两点points，polyline使用2–40点points；rect/ellipse使用box=[left,top,right,bottom]；text使用x/y/text/size，字号12–40整数、文字1–64字符。坐标是像素，距画布边缘至少8px；字体实际墨迹仍须完整在画布内。固定黑线白底，不接SVG/XML、文件路径、URL取图、脚本或附加字段。缺字、NaN/infinity/bool坐标、空线、倒置框、越界、未知图形、缺面板、超限明确拒绝。

所有公开标签组成alt（前缀公开图：，含family），最大500字符；不输入或渲染private字段。natural-language标签是否含教学答案不能由形状校验证明，依赖既有学生公开角色隔离、审题及教师复核。metadata须可逐字节重渲染PNG，alt/SHA一致；native shape_matches另外核family、面板数、宽高比，不接受任意现成asset引用。

合同：public-question/student-candidate/candidate三份公开diagram spec与template-structure/native-template-bindings/native-semantic-rebind三份原生语义schema同步。JSON Schema负责基本形状，运行时负责跨字段坐标、ratio精度、字形/墨迹及资源预算。

验证：tests.log 46项离线PASS（新增10项，含实际PNG、所有primitives、5family、极端ratio、native元数据篡改、schema、完整student候选→materialize→公开schema→冻结component检查、source sentinel不进入author、旧图种与student privacy）。所有维护代码<=200行。synthetic.png为人工合成primitive示例，已实际查看；不是原卷、生产命题或化学装置正确性证明。

限制：无任意化学仪器识别、自动仪器模板、曲线平滑、颜色填充、富文本上下标或LaTeX排版。公式可使用字体支持的纯文本Unicode，不能声称等同原OLE公式；缺字必须失败。panel_count证明受控分组和几何分离，不证明化学语义。不得把renderer通过当作>=90%原版式保真、题目正确或教学验收。bootstrap/native闭包/实际Word-PDF/网页及视觉验收由root链另验。独立peer review待root安排，当前仅开发者验证。

Bug记忆：检索DEV-17“科学配图 diagram 化学”，读取BUG-20260924-009及BUG-20261021-010；本次图形能力升级不关闭原版式绑定缺口，账本/Notion由root统一维护。
