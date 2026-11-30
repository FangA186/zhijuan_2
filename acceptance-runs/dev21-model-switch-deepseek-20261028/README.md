# 模型切换验收：DeepSeek V4.1 Flash（deepseek-flash）

日期：2026-10-28

## 变更
- 活动模型：`deepseek-flash`（官方展示名 DeepSeek-V4.1-Flash；没有 `-1017` 后缀）。
- 上游：`https://api.deepseek.com/responses`；GPT 中转（drc.totokens.cc）下线。
- 费用代理：DeepSeek 侧放宽 `anyOf/oneOf` union，仍用严格 `json_schema`；本地校验保持原 schema。

## 证据
- 中转模型列表只有 GPT（gpt-5.6-sol/gpt-6.1-sol 等），没有 DeepSeek；
- DeepSeek 官方 `/models`：`deepseek-flash`、`deepseek-v4-pro`；
- 网关探针：`deepseek-flash` 返回 `response.completed`，费用代理无 upstream 错误；
- 真实模板解析任务 `aa9e0419-6a03-47f2-9805-a27f8d44643d`：**COMPLETED**，output draft 2。
- JSON 模式尝试失败（模板解析 399 项 schema 缺失字段），已改为“放宽 union + strict schema”。

## 未完成/边界
- 之前失败的工作会话 `6529879a` 仍无结构：它绑定的是旧失败任务，模板级 reparse 不会自动回写工作会话；
  需要重新上传一次（现在会走 DeepSeek 成功链路）或做结构修复。
- 解析已在模板层验证；生成/渲染尚未用新模型跑完整卷。
