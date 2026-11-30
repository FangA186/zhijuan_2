# 本地模型请求次数拦截修复

2026-11-16；DEV-29；HEAD 5dca92db，保留大量既有未提交修改。

## 当前结论
本地 ProviderProxy 取消累计请求次数封顶及 max_iterations 到 HTTP 次数的映射。正常工具续轮不再被本地 429 拦截。仅修复本地传输层，不改变模型、Skill、任务修复轮次、已配置业务预算、截止时间、取消、OS 文件/网络隔离及幂等/未知结果处理。

## 原失败证据
会话 e5b9cb5e-6ab3-537c-b2ca-8ee6a4c01e4c，任务 c57d5349-303c-4167-b0ed-33ca7ab9ef42：draft_author、1份材料、max_iterations=1。已有事件仅提取事件类型和状态：首轮模型完成工具调用，第二步出现429、5次SDK重试，最终DSH_PROVIDER_RATE_LIMITED。未读取/复制私有推理或试卷正文。原FAILED和attempts=1保留，未重发。

## 修前与修后
- before.log：旧代理第13–15次返回429；launch四角色传max_iterations=1后第二次均429，6 failed（含子用例）、4 passed。真实任务本地上限为1。
- tests.log：45 passed、34 subtests passed；覆盖15次连续请求、四角色启动、真实上游429不伪造成功/代理不重试、认证/路由/重定向拒绝、deadline、适配器取消/终态/用量/工具策略及Office资源。
- callers.log：16 passed；出题payload、材料理解未知结果不盲重试、真实macOS sandbox拒绝跨会话读与原件写。
- lines.log：0 maintained files exceed 200 lines。
- deployment.json：active=0、pending outbox=0时精确重载API/worker；health与原会话GET200、runtime READY；原任务FAILED、attempts=1，0模型调用。

## 验收边界
MIN/APP取消与预算、隔离要求仅覆盖上述定向离线/OS用例，不代签全套应用验收。本次无页面改动，浏览器未验证；真实模型整卷出题、题目质量和打印未验收。旧失败页面的“未自动重试”是既有持久化错误文案，实际SDK发生过5次本地拒绝重试，不能据其判断调用数量。本次不改写历史任务/错误。原报告不代替当前真实模型验收。

## 记录闭环
BUG-20261116-003、原DEV-29卡和Notion总览已同步回读；Bug指纹已登记。finish.json PASS只证明记录闭环。历史全库覆盖仍未全量复核。
