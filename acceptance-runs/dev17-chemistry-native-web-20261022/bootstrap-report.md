# DEV17 初次原生绑定：持久后端离线

接口：POST /v1/workbench/sessions/{id}/native-binding，authorize_model严格true，If-Match、Idempotency-Key，本机教师限制，不接受client proposal。独立template_parse/structure_only/native_bootstrap任务，一次调用，独立ref/run/outbox。同key回读；同原件任何非明确终态阻断。已有native记录拒绝bootstrap覆盖。

冻结完整structure、generation draft(spec/blueprint)、workflow、spec_revision/plan_hash、source_revision/原DOCX SHA、source bundle hash、会话版本。worker认领用原版本CAS，重复delivery不能再次parse。prepare只允许非空source_normalization；模型前重新检查冻结上下文。私有candidate、SHA与编译拒绝诊断仅存job，不进入API/学生投影。最终事务只写native_template、task和消息及job终态，不改source_bundle、结构版本、规格/模板确认/原plan/workflow。

UNKNOWN保持RECONCILING且不自动poll，无run不补POST。专用GET可显式reconcile；通用reconciliation入口也先路由到bootstrap GET-only，不能走旧save_structure。新attempt仅教师新POST：旧本地prepare失败无run/usage可再尝试；或旧SUCCEEDED但编译拒绝，candidate/hash/run明确且完整受信budget_proxy用量绑定旧task_ref时带服务端反馈。其它未知/partial/预算未确认一律阻断。

绑定完成后plan_resume仅窄接受：当前task对应COMPLETED bootstrap，record digest、source、完整冻结spec/blueprint/structure和plan_hash一致；继续复用原COMPLETED蓝图，不规划。

bootstrap-regression.log：68项PASS，含新API/worker/仓储/显式GET/候选修复/合法bootstrap后复用plan与旧直接调用方；最后将同template未知status统一failclosed后bootstrap-final-guard.log专项4PASS。bootstrap-code-lines.log：0维护文件超过200行。

待root接口：native_binding_runtime.NativeBindingRuntime.prepare(job,bundle)返回仅{'source_normalization': 非空dict}，内部完成artifact/source能力校验；parse/reconcile同RunResult且task_ref=workbench-structure-{jobid}，hermes_run_admitted事件携run_id；native_binding_compile.compile_initial_binding(bundle,job.native_frozen_structure,payload,normalization=job.source_normalization)返回含同一normalization的native record。目前两模块尚未在本工作树出现，对其使用mock完成离线测试，尚未完成真实机械接口联测。

本报告无真实DB变更、模型调用、队列任务或服务重启；不签网页/业务验收。源转换/normalizer/runtime/compiler及科学图由其他owner负责。

## 归一化来源与WEB入口追加

统一native_source(bundle,file_store=None,normalization=None)，normalization严格为manifest+artifact。默认原件路径不变；变体必须匹配原SHA、受信机械PASS与accepted、同template安全artifact ID/path、artifact/normalized SHA。compile/freeze/render/recompile/semantic输入和vision读取同一record归一化产物。新快照明确original_source_sha256/normalized_source_sha256/source_normalization_digest；无变体旧快照不增加字段。自动mirror_of/node_hash经strip_auto_binding_metadata移出模型previous bindings；mirror private_inline_text为空，仅canonical保留原文本，不重复算atom。root的systemassets/section policy接线保留。

root真实Runtime/compile已就绪后，使用合成原件、模拟artifact storage/normalizer证明做真实函数联测（未调用模型）：prepare本地_request preflight与compile_initial_binding 2PASS；source accessor/mirror/篡改/路径守卫6项PASS；最后源与runtime组合8PASS。95项直接后端综合回归PASS（native-web-backend-regression.log），科学图只读安全审查10项随source组合59项PASS，无修改科学图代码；结论不代签科学内容正确性。

snapshot仅增加只读native_binding/plan_resume投影，不改workflow/版本；server判断可绑定、可修复、可复用蓝图及精确plan_hash/layout mode。网页新增“完成原生版式绑定”和“复用原蓝图，按原版式继续生成”，严格只用server eligibility；本地预处理、等待准入、持久run已确认后AI绑定、对账、失败分明。没有标准排版回退，提示费用和不重新规划。POST前sessionStorage持久latch；超时/5xx后只GET，刷新不自动重复POST；明确409/412/422等准入拒绝才允许后续显式操作。失败修复只在server can_retry为真开放。

前端17项针对回归PASS（native-actions-regression.log），最后build PASS（native-actions-build.log）。保留两次构建失败记录（DTO插入位置未命中与nullable task），已按实际类型/空值保护修复；projection初始mock history缺fetchall的失败也保留并修正fixture，未放宽server guard。200行检查PASS。未操作浏览器、实时数据库、模型或重启服务；当前WEB仍须root实际教师入口及窄屏验收。

## 当前绑定运行的可见进度

按root报告的真实RUNNING/parsing任务新增内容无关进度投影：native_binding.started_at/updated_at严格解析真实保存时间。页面独立NativeBindingProgress组件给出原件保真检查→AI图文绑定→结构校验保存三阶段，只依据已保存stage/run和终态显示完成/进行中/等待，不估计百分比。显示真实已用时及最近状态更新时间，时间明确包含本地处理与等待；UNKNOWN不标完成并声明仅核对、不重发。

时钟useState/useEffect始终在earlyreturn之前，定时器清理覆盖空snapshot/有snapshot；父组件原hook数量未改。当前API未加载新投影时从同task既有started_at/updated_at回退，不借其它task时间。新worker源码在SUCCEEDED payload持久时标validating；未重启当前运行worker，因此不声称这段源码已在当前run生效。

native-progress-tests.log：10项前端PASS，覆盖真实时间、终态冻结、未知阶段与hooks顺序；native-progress-backend-tests.log：8项PASS，覆盖安全时间投影及worker调用链。构建结果见native-progress-build.log。本次未写实时DB/调用模型/重启worker，实际页面HMR与运行中的阶段展示由root核对。

进度UI最终构建PASS。macOS模块大小写冲突修复为NativeBindingProgress.tsx + nativeBindingProgressState.ts，失败构建原样保留于native-progress-build-before-case-fix.log；最终10项前端PASS、8项后端PASS、行数门禁PASS。没有为此重启实际worker。

## Vite旧模块图缓存修复

root实际页面刷新仍空白，旧时间戳转换曾指向已删除的大小写冲突helper。进一步将组件彻底改名NativeSourceBindingProgress.tsx/export NativeSourceBindingProgress，Actions只导入新路径，纯helper保留nativeBindingProgressState.ts，不再存在仅大小写区分模块。

实际直连当前Vite localhost:3000 GET检查（非构建推断）：包含失败时旧?t=1792605243517的App→Workbench→Actions→新Progress组件→State五项均200/text/javascript；转换后Actions导入新.tsx，组件真实export存在，无HTML fallback（vite-importchain-after-rename.json）。10专项与最终build PASS。浏览器模块缓存清理/仅WEB重启由root执行并在原tab验收；本人未操控浏览器、未重启WEB/worker/调度器。
