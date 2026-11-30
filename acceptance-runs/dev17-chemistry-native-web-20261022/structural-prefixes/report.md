# 有限结构编号与字面系统标记支持

root明确授权的有限变更：

- MAIN允许全角“．”或“、”之后立即出现数字，适配1．2024年；ASCII小数点仍要求后面不是数字，1.2仍是正文，不当作编号。
- 唯二结构标记白名单为【分析与总结】、【反思与交流】，仅允许出现在括号子题编号之前。sourceprefix只保标记、括号号码与空白，绝不包含后续源题文。未知marker不能升级为prefix；metadata中追加旧题字无效，generated错marker/错编号拒绝。
- 项目编号仅“项目一”至“项目十”，source必须精确【项目X】，生成body-only或相同冗余【项目X】可接受，不同项目/双编号/空正文拒绝。新增trusted numbering_role=project，printed_label有限兼容项目号，不改冻结label或owner角色规则。

实现时发现必要直链阻断：native_text原有【...】表示强调，会剥掉系统标记方括号。现fill_paragraph增加可选trusted literal_prefixes（默认旧行为不变），render仅从经过源验证的numbering prefix派生，前缀按字面保留；其后新正文仍走原强调解析。未知/含源题文/类型不符前缀拒绝，不是通用“保留源文本”开关。textbox mirror复制已渲染run，因此字面marker与新强调在两套表示中一致。

真实原件只读内存验证xml-p8/p136/p138/p185全部推导出对应冻结编号角色，source-safe.json仅保存有限系统prefix与owner/label，不保存题文。无提案改写/数据库/模型/服务操作。

验证：71项定向离线PASS，含5新增结构prefix专项、实际DOCX渲染sourceprefix+freshbody、未知marker/metadata私字拒绝、小数点、项目1–10、保留字面系统括号与body强调分离；旧圈号/options/semantic/编号/学生privacy/textbox/clone/section等保持通过。200行门禁PASS。证据tests.log与source-safe.json。

白名单来自本轮root明确决策，需root统一写决策/账本；本报告不扩大任意【源文字】的权限，不证明化学内容、版式保真或真实生产验收。后续真正输出仍需新显式修复任务、全compiler和视觉门禁。
