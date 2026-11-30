# 生成模型切换为 DeepSeek V4.1 Flash（deepseek-flash）

日期：2026-10-28；范围：作者/解题/模板解析/规划/工作台命令、费用代理上游、模型配置。

## 批准依据
用户明确要求：“整体模型换成 deepseek-v4.1-Flash-1017，gpt 的模型帮我先下线，这中转不稳定”。
官方 API 的实际模型 ID 是 `deepseek-flash`（展示名 DeepSeek-V4.1-Flash），没有 `-1017` 后缀；本轮按官方 ID 配置。

## 决策
1. 所有活动角色模型：`deepseek-flash`；不再使用 `gpt-5.6-sol` / `gpt-6.1-sol`。
2. 上游从第三方 GPT 中转（`drc.totokens.cc/responses`）切换为 DeepSeek 官方
   `https://api.deepseek.com/responses`；费用代理仍作为唯一出口，使用 `DEEPSEEK_API_KEY`。
3. DeepSeek Responses 不接受 `anyOf/oneOf`，也要求 object 带 properties：
   - 费用代理在发往 DeepSeek 前把 union 放宽（可空字段转 type 数组、对象 union 合并 properties），
     仍使用严格 `json_schema`；
   - 本地仍用**原始严格 schema**校验返回值（`final_payload` / 候选校验），非法结果照常失败；
   - 放宽仅限 provider 侧约束，不改变本地验收。
4. `.env`、compose、Hermes profile/solver/parser 配置、示例环境全部改为新模型与官方上游。
5. 官方文档确认 Responses API 的 `text.format` 完整支持；DeepSeek 同时提供 JSON Output
   （`json_object`，只保证合法 JSON，需 prompt 含 "json" 且可能返回空内容）。本项目继续使用
   `json_schema` + union 放宽，以获得字段约束；JSON Output 仅作为备选。

## 影响与边界
- GPT 中转不再被调用；第三方中转故障不再影响出卷。
- 结构化输出由“供应商强制 schema”降为“JSON 模式 + 本地校验”，解析/规划的无效 JSON 仍会失败，不会静默通过。
- 费用账本与预算代理逻辑不变，只是上游 URL/Key 与模型名改变。
- 需要 DeepSeek 官方 Key 有效；模型 `deepseek-flash` 的图像输入能力已由接口声明，模板解析的 vision 路径待真实解析验证。

## 验证
- 网关 `/v1/responses` 探针：`deepseek-flash` 返回 `response.completed`，费用代理记录 SSE、无 upstream 错误。
- 直接官方探针：`/responses` 200；原 schema 因 `anyOf` 被 400，放宽 union 后 strict schema 通过。
- 长郡模板解析任务 `aa9e0419` 使用 DeepSeek 完成（output draft 2）；此前中转失败任务 `51a2edae` 未被修改。
- JSON 模式（`json_object`）尝试失败：模板解析返回缺少必填字段 399 项，已放弃，改用放宽 union 的严格 schema。

## 回滚
- 恢复 `.env` 的模型 ID 与 `ZHIJUAN_UPSTREAM_URL` 为中转地址，恢复费用代理 `json_schema` 模式；
- 重新创建 author/solver/budget/parser 容器；无数据库迁移。
