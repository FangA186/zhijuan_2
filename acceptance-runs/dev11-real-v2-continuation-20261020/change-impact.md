# DEV-11 本轮变更影响

任务DEV-11 / FEAT-REFERENCE-LAYOUT、FEAT-CONVERSATIONAL-WORKBENCH；main，HEAD5dca92db，大量原有未提交变更均保留，无提交/推送。

本轮目标：在真实网页同一会话通过Hermes采用语义v2，生成并交付只有学生题面的Word/PDF；保留旧未知费用，避免重做好题。正式视觉验收按用户要求另开会话。

## 实际影响

- services/workbench：semantic显式新尝试、冻结输入/受限拒绝提案反馈/源公开闭包、结构证据失效；失败学生槽可信准入/CAS/唯一outbox和snapshot投影；native导出在原机械检查前保留源文字占高。
- services/reference_layout：共享owner角色合同、源context分区守卫、纯结构作答线、同leaf有限选项连接；私有隔离URN探针测量普通body文字linebox，source/candidate几何可信后补正占高差，复杂结构不猜。原页数、字号、图、文字保留和边界门禁保持。
- apps/web：显式语义重试和失败题恢复，明确再次计费、好题保留、旧费保留；严格资格/任务版本latch与未知POST只GET。新增类型和同源客户端，无外部JS或题库。
- skills/template-semantic-rebind：冻结manifest/完整coverage/owner role及受限来源反馈；仍Hermes唯一框架。生产输入不读取验收报告、开发记录或答案。
- 模型：用户指定应用gpt-6.1-sol，沿用既有Hermes+GPT Responses中转；不调用答案/solver/reviewer。用户授权GPT费用和持续修复；未知调用不自动重发，不以新成功证明旧费为0。
- 记录：BUG006–013、002开放更新，DEV036/037决策，新增独立报告与交接。无数据库迁移/清理、接口破坏、生产发布或审批。

## 验证与不变量

| 范围 | 实际结果 | 证据 |
| --- | --- | --- |
| Hermes真实v2提案完整采纳、源SHA/分界/公开闭包 | PASS，structure4/profile2、134components/29numberroles/6images | v2-adopted.json；冻结/guard/反馈分阶段报告 |
| 实际网页确认要求→规划→学生作者 | 真实执行；spec/plan revision2，job052 | planning-start.json、generation-completed.json |
| PARTIAL_FAILED仅失败题恢复 | 实际单次click，同job仅slot003 resume1；11好结果hash/blueprint不变 | generation-before-retry/admitted/completed.json；后端38/前端17PASS |
| 学生公开投影、答案隔离、原费未知 | 12候选/16children无private字段；旧f35/1025UNKNOWN保留 | dev11-v2-student-safety-20261020/report.md |
| 作答结构线与同叶题不分离 | 原4失败复现、混标签遗漏再复现，最终38定向PASS；同真实候选本地PDF核对 | dev11-structural-layout-20261020/report.md、render-structural/ |
| 原PDF门禁不被布局padding绕过 | 3定向PASS；测量错误先拒绝，PAGE_COUNT/TEXTMISSING仍FAIL，成功仍REVIEW | linebox-export-tests.log |
| 真实首次2页导出 | FAIL，NATIVE_PAGE_COUNT_CHANGED；未登记READY；保留失败 | render-first-failure.json、render-failure/ |
| 源linebox最低占高与最终导出 | 12定向/真实converter与独立12PASS、最终3页完整mechanicalPASS；仍REVIEW | DEV037、dev11-source-lineboxes-20261020/report.md、render-v2-final/ |
| 最终网页预览/下载/刷新 | 当前teacher实际v52预览Word/PDF各3页、下载HTTP200/hash一致、刷新保持、0新console；不签APP-E2E | browser-results.json、final-delivery-audit.json、final-export/pixel-comparison.json |
| 桌面/390px专项 | 用户明确免重跑，不称已重测 | 当前请求边界 |
| 答案、盲解、教师审批/发布、90%正式视觉 | NOT_RUN/未签；学生卷内容仍REVIEW | 用户要求另开会话，002保持OPEN |

## 决策和恢复

DEV036把旧费用未知与新业务授权区分，旧记录追加审计而不伪造终态。DEV037仅补源文字可验证的占高差，不通过空白页/缩字/放宽规则换绿灯。源、提案和原候选保持；页面再次提交新调用须用户明确操作，未知POST只GET核对。重试失败槽出现活动/未知/版本不匹配时拒绝，无新计费调用。渲染失败保留候选及诊断，可沿本地重新生成文件路径恢复。

已知风险：本次只实测当前教师会话，不代全学段、正式身份权限、发布和教学正确性验收；第9题拼音图与句子语义仍需内容复核。哈希/机械检查/开发测试不代替另开会话的独立验收。


最终增量：native_pagination/native_table_row_facts/native_table_pagination对可信header/blank与同leaf小表有界连接，70定向+独立19专项PASS，最终实际文件逐页核对。NativeLayoutStatus的完成态提示与FilePreviewModal下载aria-label在当前真实视口验证并重新构建通过。BUG015/016/017/018分别跟踪，未改模型角色/成本权限或公开内容。指令路由使用了一次Hermes模型解释；实际文件重建没有重新命题/答案调用。当前交付物为网页下载的真实后端产物，不以QA副本代替。
