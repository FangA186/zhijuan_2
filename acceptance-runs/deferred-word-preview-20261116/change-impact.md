# 影响记录

DEV-25 / FEAT-DRAFT-FIRST、FEAT-REFERENCE-LAYOUT；main/5dca92db未提交现场。
用户行为：新材料流程的原Word预览能完成下载，支持已有子题及未改首行标题的独立学科行。
直接修改layout_source.py、word_inplace/guard.py、values.py、compile.py及3份定向测试；调用方layout-jobs准入、Word worker、缓存版本检查。无接口schema/数据库迁移/模型/Skill/权限改变；renderer版本递增，旧文件不作为当前缓存，需重新生成非模型Word。
验证64+8子测试、构建/200行、真实桌面下载及刷新复用；详见report.md。保留源哈希/版本、对象归属、旧答案清理和节点覆盖门禁。未测PDF、WPS逐页、教学、其他角色。
批准：用户指明当前Word预览问题要求修复；只创建不调用模型的Word任务。失败日志及任务保留；可回退代码但不得覆盖原件或冒用旧renderer产物。
