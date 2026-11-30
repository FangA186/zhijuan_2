# DEV-21 同源Schema与阶段保留：当前验收报告

2026-10-24，任务IN_PROGRESS。**没有达到六组完整原版式学生Word/PDF验收，没有达到95%成功率。** 本轮已部署契约及阶段修复；新六组当前结构5/6通过、1组上游UNKNOWN，不按失败终态或成功处理。

## 实现与实际路径

模型实际请求为GPT Responses中转的text.format=json_schema、strict=true，并非直接OpenAI官方地址。canonical契约编译与后端最终输出使用同一份scoped Schema；物理页码、模板ID、补全ID/数量、蓝图父槽ID/数量进入请求约束。实际网关scope=true及后端哈希相同见schema-parity-live.json。JSON语法/字段约束不能替代题图对应、分值合计、材料关系与版式审核。

修复保留pattern、长度/数量、数值及判别条件；不支持的转换明确拒绝，不静默丢约束。结构、绑定、要求确认、上游状态独立公开。绑定失败保留已通过的结构，UNKNOWN不采用片段、不自动重发。成功补全保存后规格错误独立记录。版本/确认/预算/学生公开投影/隔离边界未放宽。原生绑定排队与12分钟执行窗口分离；只对已确认终态和结算一致的失败允许显式新任务。

## 六组材料与当前结果

唯一有效新队列为scoped-matrix.json；全部从原始注册文件读取并核对SHA。matrix.json里的单卷仅为早期作用域探针，排除最终队列。历史失败和费用均保留，未使用旧生成产物。

| 材料 | 结构 | 后续严格门禁 | 最终学生卷 |
| --- | --- | --- | --- |
| 七年级地理Word | 通过并保存 | 原生题区覆盖不完整 | 未生成/未验收 |
| 九年级数学Word | 通过并保存 | q1复合选择图覆盖不足 | 未生成/未验收 |
| 一年级语文Word | 通过并保存 | 绑定UNKNOWN，已解析结构逐字段未变 | 未生成/未验收 |
| 八年级数学Word | UNKNOWN | 原run只读对账仍未知，不重发 | 未生成/未验收 |
| 云南扫描PDF | 通过并保存 | 8页0可编辑元素，REVIEW_REQUIRED | 未生成/未验收 |
| 道法PDF及两张补充图 | 通过并保存 | 4页353元素、0题区绑定，REVIEW_REQUIRED | 未生成/未验收 |

stage-history.json保留各阶段任务ID，不用“当前选中任务”覆盖旧解析结果。stage-results.json记录诊断。版式阻断意味着题目生成、Word/PDF导出、最终逐页比较及真实下载**尚未执行/尚未通过**；参考页预览不冒充新卷。结构阶段5/6即83.3%，这也不是整卷成功率。完整交付通过数当前0/6。

## 验证

- 最终核心回归final-core-regression.log：25通过（旧regression.log为24项历史结果）。调用方caller-regression.log：55通过、13subtests，只有依赖弃用警告。
- UNKNOWN编辑原因修订后unknown-controls.log：9通过（与前述有重叠，不相加宣称总数）。
- frontend-tests.log：2通过；native-ui-regression.log：10通过。build.log构建成功，存在既有bundle体积警告。check_code_lines全仓0个超200行维护文件。
- 实际IAB教师页面：1440桌面、390窄屏；结构通过/绑定失败独立显示，UNKNOWN提示待核对，刷新保留状态。审核员和管理员编辑禁用；审核员native重试禁用、只读查询可用。页面无横向溢出；该轮控制台error为空。
- 证据：retained-structure-desktop.png、unknown-390-final.png；早期getScreenshot缩放图仅为工具展示，窄屏验收以完整390像素screenshot为准。browser-check.json记录路径与行为。
- 已修BUG002/003/004及deadline旧卡已同步Notion并回读；BUG005保留OPEN/待处理。无Git提交、推送或清理。

## 提供商兼容边界

OpenAI Structured Outputs文档：https://developers.openai.com/api/docs/guides/structured-outputs 。当前网关已请求严格Schema，但不能把中转参数存在当作提供商完整实现保证，后端继续验证。

DeepSeek strict工具调用为Beta路径，支持的Schema子集不同，minLength/maxLength/minItems/maxItems等不支持：https://api-docs.deepseek.com/guides/tool_calls/ 。当前适配器实际路由为GPT Responses，改模型名不能切换DeepSeek；旧DeepSeek转发测试与现实现不一致仍为缺口。未调用DeepSeek、未做provider切换，不能声明兼容通过。业务契约与阶段可复用，传输、图片能力、严格Schema能力和费用对账需独立接入回归。

## 下一步

补齐多学科题区/复合选项图/扫描PDF可编辑重建及可信版式绑定，再从已保存结构继续，不重解析成功内容。保持八数UNKNOWN原运行及费用，仅在有可信终态时推进。每组完成后才生成学生卷、逐页对照源版式、操作页面预览下载并刷新回读；禁止改用规范排版或放宽门禁换成功率。

补充：新六组实际parser请求全部scoped=true（gateway-scope-all.json）。一年级语文绑定只读查询后仍UNKNOWN，旧run不变；usage-receipts.json仅登记按本轮job_id精确匹配的解析/绑定回执，不冒充全部规划费用，UNKNOWN回执1187/1192保留。结构补全将地理/九数版本由1推进2，因此当前结构不再与解析初版字节相同；这属于有记录的补全，不是失败丢失。完整验证边界仍为原版式学生卷未通过。

后续规划：地理、九数、云南三组已保存新蓝图，均停于“等待参考版式处理”，未产生学生文件；道法规划终态FAILED；原生只读GET确认failed/completed=false/partial=false，错误为Invalid API response after 1 retries: slow response (98s) — likely upstream timeout，见civics-planner-terminal.json。新状态版式PENDING可能对应补全后的新结构版本，不代表旧绑定失败消失；旧失败在stage-history.json。

最终检查点：当前没有这批新测试处于QUEUED/RUNNING；两个UNKNOWN保持待核对。地理、九数、云南蓝图完成但版式未过；道法规划已知终态失败（上游慢响应），未生成学生文件。DEV21 IN_PROGRESS，finish记录闭环PASS只代表记录一致，不代替APP-E2E。
