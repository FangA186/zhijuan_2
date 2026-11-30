# BUG-20261021-001 变更影响

任务DEV-12，main/5dca92db，已有未提交修改保留，无提交推送。用户明确批准修复化学DOCX的WMF/VML预处理故障。

来源层：DrawingML/VML逻辑图遍历、最小图片wrapper隔离转换、PNG派生、原pN/rId/ordinal/SHA绑定；实际原件完整预处理6页40图引用，不丢图片，不修改原件。现有图片/外链/字节/解包/像素/timeout/complete安全边界保留。

模型调用层：原卷含旧式对象且超12图，增加受信能力判断；SUPPORTED旧路径不变，unsupported仅结构提取、明确REVIEW/NOT_COMPLETE/null native proposal。原native编译、视觉数量/字节/角色限制不放宽；损坏包或不可信关系仍hardfail。保存时重算能力，非null提案拒绝，并持久可见未解决提示，不签DRAFT_ONLY_READY或保真验收。

调用方：template_documents/source_docx及新vector/image helper；workbench/structure_runtime/native_parser_capability/structure_capability/structure_worker，生产结构Skill和直接回归。无SQL迁移、新模型框架、模型通道或工具权限增加。继承既有LO隔离限制，不宣称完全主机不可见。

证据：before-pillow.log原失败；vector-experiment.json真实10图转换；real-prepare.json真实6页/40图/全部来源绑定；offline/direct/native-capability/root-capability专项与独立review另存本目录。重载前检查活动任务/队列/预算；网页只对已知FAILED无run任务作明确新上传，不重发旧UNKNOWN，不生成新卷、答案、盲解或发布。

最终范围：本缺陷读取和结构解析，不代签该化学卷原生保真排版/题图语义/整卷质量。失败仍保留原件、旧任务和费用；可回退本功能增量，不清库。
