# 变更影响
DEV-25；用户明确要求等待处理成功再跳转、全局黑色线条遮罩、删除冗余反馈，并排查当前排队。
前端：preparationState/usePreparationAdvance统一设置准入与自动跳转；PreparationStage/ConversationComposer禁用处理中操作并移除冗余说明；WorkbenchTaskOverlay/TaskLineAnimation全局状态；顶栏状态标签校正。
后端：只在MinerU既有隔离子进程中转换内部SVG图片，输出仍是原有PNG资产与middle_json引用，无API/数据库迁移，无新的模型或依赖。
保留不变量：任务未确认不得通过、未知不重发、解析结果非题目正确性签收、原件/版本/角色权限保留。实际请求与文档内容不注入生产提示词。
验证：22前端、8后端、4组Chrome状态回放与实际原件零模型完整预处理。恢复的原任务首次处理失败记录保留；真实AI重试交由用户明确点击。
旧网关readyz缺口和旧未知运行保留。安全边界、批准依据及兼容详见docs/decisions/2026-11-13-preparation-completion-and-svg.md。
