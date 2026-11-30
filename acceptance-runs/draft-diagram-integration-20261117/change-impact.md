# 变更影响

DEV-25/FEAT-DRAFT-FIRST、FEAT-REFERENCE-LAYOUT；main/5dca92db，未提交现场。用户明确要求接入新题配图。
新增diagrams.py/diagram_projection.py、session绑定只读图片路由、word_inplace/image_parts.py；改变draft-generation-v1可选字段、draft-author Skill、worker/完成事务、当前图片投影、Word图片组装及统计。无新模型/依赖/表结构或生产迁移，无授权边界放宽；只接受声明式绘图，图片只表达公开题面。旧输出/历史兼容；Word renderer升级word-inplace-v1.20261117.1以拒旧缓存。
验证：89+34子测试、独立PG事务/归属/恢复、PC合成界面+真实图片HTTP、Word PNG关系与字节/单页目视、构建/200行。未测真实付费模型、数学语义及用户整卷打印。记录门禁不代签产品验收。
批准依据及回滚：docs/decisions/2026-11-17-draft-diagram-integration.md；回滚代码需保留历史registry及已生成文件，否则旧版本图片不可用。模型仍走dsh，预算/取消/迟到/UNKNOWN逻辑保持。本轮0模型请求。
