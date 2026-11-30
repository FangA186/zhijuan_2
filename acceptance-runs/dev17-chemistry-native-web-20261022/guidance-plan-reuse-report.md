# 既有蓝图继续入口防重复规划

实际调用链：GuidanceCard原按钮submit(...,true,ackSource)→useConversation.submitGuidance→/guidance confirm_and_continue=true→guidance_submission authorize_generation=true→GenerationWorkflowService.advance更新spec并PlanningService.start。旧卡未读取plan_resume，所以原版式已就绪时仍存在误点重新规划风险。

最小前端修改：仅server plan_resume.eligible=true时启用已确认要求只读摘要，不渲染旧确认提交按钮，并引导上方“复用原蓝图，按原版式继续生成”。明确“修改要求并重新规划”只打开本地编辑，不立即请求；真实字段/教材ID变更才可显式保存并重新规划，标注新模型费用。改回原值、数值/范围分隔符/空白的等价格式不算真实变更；可放弃未保存更改保留原蓝图。不改变未有可复用蓝图的旧路径。

所有useState/useEffect和教材hook保持在渲染分支之前，组件标注@refresh reset。13项前端针对回归PASS（guidance-plan-reuse-tests.log），build PASS（guidance-plan-reuse-build.log），200行门禁PASS。Vite实际GET GuidanceCard及helper返回200 JavaScript，正确导入，无HTML回退（guidance-plan-reuse-vite.json）。最初旧测试loader未解析新helper的失败保留，按实际helper增加解析后通过，没有mock掉新guard。

未修改后端状态或服务、未调用模型或操控浏览器；实际教师角色旧入口可见/禁用/编辑与窄屏交互需root原tab验收，不签页面完成。
