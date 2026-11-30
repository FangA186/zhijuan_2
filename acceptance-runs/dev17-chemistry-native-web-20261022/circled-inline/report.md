# 源圈号证明的跨owner原生inline合并

实现有限prompt复合selector：数组2–10个唯一scalar OWNER/prompt/N（N 0–99），可跨owner。既有option数组仍2–4个、同owner、连续A–D；mixed prompt/option、重复/非法路径不接受。schema与Skill由root负责，当前homogeneous合同专项已通过。

新native_circled_selectors只在源part有数量匹配、开头无额外旧字、连续①–⑩且每segment非空题文时允许。私有旧题字全部被consume的新公开正文替换；只保受信圈号prefix、尾部纯规则空白/下划线/安全标点suffix。未要求必须有underscore，适配原卷空白+句号；普通任意文本、漏圈号、错序/重复圈号、空题段均拒。不能用模型标签作为源证明，不能改叶子数或蓝图合并小题。

compile_profile逐segment计算max_characters=max(4,len(segment.strip()))，不把整个paragraph容量重复给每atom。复合圈号必须question_stem、label_owner_id精确等于相应leaf owner且该owner无children。sourcecirclenum与冻结number_label精确一致；每component有独立circled numbering_role，输出时可接受无编号正文或相同冗余圈号，错主/子/圈号或双编号拒绝。public_semantics允许公开circle labels，未传任何旧题文。scalar④及其它独立圈号题同样受编号guard约束。legacy无profile渲染若有结构label也核对owner，不能任意重排owner绕过。

必要调用链修复：render_selector对复合圈号逐atom登记numbering消费，保持最终numbering与公开atom闭包；source_facts保持真实part，profile只在分段作用域取raw_text。profile image循环仅跳受信context/student_fields（源证明由rootcompileguard先核验），其它context图片明确拒绝而不是KeyError或无条件放行。

真实授权原件只读内存诊断：xml-p91仍1part，精确映到q16.1.1/.2/.3三个scalar，圈号①②③，每段容量18、response-rule长度12。source-safe.json仅安全元数据，未保存原题文/变造提案，未采用任何模型输出。④不在本数组范围，保持独立源part绑定。

验证：最终66项定向离线PASS，含7新增圈号专项、旧options、主/子编号、profile/semantic角色与容量、public renderer、textbox/clone/sections、student diagrams/privacy；tests.log。200行门禁PASS。没有模型/DB/服务操作，没有重发旧run，不说明旧失败费用归零。真实生产修复job、新输出Word/PDF及视觉保真仍需root后续操作和独立验收。
