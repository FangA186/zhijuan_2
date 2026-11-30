# 变更影响
DEV-25 / FEAT-DRAFT-FIRST，用户明确要求简洁卡片布局；main工作区保留原有修改。
直接文件：DraftRequirementSources.tsx、preparationMaterials.css；设计规范DESIGN.md。
调用方PreparationStage/DraftRequirementsStage沿用原属性及选择逻辑；无schema、依赖或数据库变化。
验证：11项定向回归及真实桌面/390卡片布局、键盘、文件用途、刷新、只读通过。实际文件提交及模型未执行。
恢复只针对本次卡片结构与对应样式，不回滚共享工作区其他变更。
