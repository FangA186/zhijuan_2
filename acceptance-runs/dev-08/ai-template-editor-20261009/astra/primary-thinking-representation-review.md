# 第六次原卷映射的独立表示审阅

对象：native `run_389bc8daae584c94bd0c8539f9d857aa` 的最终JSON；只读GET，没有读取/保存推理delta，也没有修补原结果。

**结论：10个section节点由3个纯外层容器和7个叶section构成，不能据此把原卷改判为10个大题。** 外层节点仅含section子节点，不含自身question/material。它们违反现有扁平canonical schema的parent约束，属于表征不合；受信服务拒绝该run正确，不能在旧run上手改通过。

26个question节点包含21个顶层题目及5个嵌套子题。这里是对最终图结构的观察，不是通过题数计数宣称题目内容、分值、图片归属或答案关联正确。

通用无损容器展开只有在严格限定的情况下才可能成立：外层没有自身题目/材料/选项；图无环且所有叶section可达；所有祖先来源块与标题都有明确保留位置；分值约束不矛盾；不依赖标题正则、固定题数或本卷oracle。若canonical没有可保持原顺序的容器标题位置，应继续拒绝并让新请求遵守明确flat合同，不能静默丢弃标题。

另一个当前可用性缺口：此次各section.title和各question.label均为空，section分值均null。即使展开成功也会产生大量待填属性，不能称全文可编辑模板完成。Skill禁止返回source text的措辞可能误伤短元数据提取；可明确允许按源摘取标题、题号、时长、标注分值，同时继续禁止重写长正文和答案。分值缺失仍null，禁止猜测。

源引用及节点详情证据：`primary-thinking-independent-structure.json`、`primary-thinking-final-mapping.json`。最终JSON保存的是语义映射，不含推理流。原失败状态保持；第七次请求独立验收。
