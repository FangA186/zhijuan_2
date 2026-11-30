# 首次真实解析观察：FAILED

日期：2026-10-09。root启动的真实job `efe11884-c08d-4c05-a1ec-6a61860f00a0`，模板 `c0fa0902-a942-4baf-8da0-922227acb003`。Astra只读观察，没有重发、取消或改draft。

HTTP真实终态为FAILED / stage=failed，错误 `HERMES_OUTPUT_INVALID:SchemaValidationError`，第1/22段，未产生output_draft_version。返回明确提示不会自动重发。用量reported：input2385/output676/total3061，cache_read256；没有把失败记零费用或成功解析。草稿仍ETag `"1"`。

只读PG事务先断言数据库为 `zhijuan_dev08_acceptance_20260930`，确认对应草稿v1、confirmed_template_version为空。独立container inspect确认parser独立state volume、rootfs只读、cap_drop ALL、no-new-privileges，仅挂受控profile和只读parser Skill；没有DATABASE环境变量或Docker socket挂载。profile工具集为空、memory/user-profile关闭、max_turns1、api_max_retries0、auto_recovery_cycles0。未读取或输出密钥、模型私有推理。

浏览器：独立临时Chrome/CDP9341，1440×1000，真实Web3002/API8018。步骤1/2可操作、无pageerror、无页面横向溢出。无当前generation job的GET404产生console resource errors，不能称控制台零错误。只读请求证据在browser-initial-observation.json和browser-existing-template-menu.json。

恢复问题：原解析job ID只存在编辑器内存，刷新/重开没有按template恢复任务；FAILED模板入口只给重新解析，不能独立重开现有草稿查看失败和原件。root允许将真实UPLOAD_KEY写入本人的临时profile用于恢复选择，但当前匹配的旧current-selection优先覆盖该选择。没有通过注入parseJobId或mock数据冒充恢复成功。缺陷已通知前端和root。

证据：live-initial-job.json、live-initial-draft.json、live-readonly-metadata.json、browser-runtime.json。真实AI质量/结构/答案输出无可用结果，相关矩阵项仍未通过；UI保存、冲突、IME、390和完整画布待部署修复后继续。

## 第二次真实调用与恢复回归

root修复并明确新建job `cc4399d2-f252-4995-af5e-0c8deb1ae6dd` 后，Astra读取到FAILED，第1/22段，`HERMES_OUTPUT_INVALID:JSONDecodeError:L1:C2213`，无output_draft_version。未自行重发。新latest-job接口返回该真实最新任务，前端刷新后保留本机真实上传选择、从API恢复任务、允许查看失败原件草稿；该恢复路径定向通过，没有注入parseJobId。

只读浏览器已看到失败消息和真实13页PDF第一页，未有POST/PUT/DELETE。自动化最初使用旧按钮名“原件对照”超时，实际可访问名称是“原件”；修正测试定位器后继续，并以编辑器内的FAILED状态等待，避免把加载瞬间截图当终态。

UI-B01实际390阻断：编辑器y20/h824，内部没有可滚动容器；答案按钮y1271、原件面板y1387，超过844视口，scrollIntoView后坐标不变。顶部固定56px头栏中的确认按钮换行压到状态栏。已将明确布局链和证据交给前端修复。证据 `browser-mobile-scroll-probe.json/png/mjs`；目前不能称窄屏页面通过。
