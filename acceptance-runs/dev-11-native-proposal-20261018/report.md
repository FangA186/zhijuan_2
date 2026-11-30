# DEV-11 原生 proposal 与草稿投影离线检查

2026-10-18；当前共享未提交工作区。仅此轮范围 OFFLINE_PASS；真实浏览器、Hermes调用及学生卷生成未验证，不构成APP-E2E或DEV-11完成。

## 改变与合同

现场已完成模型 images=[{relationship_id,selector}]、asset_semantics=[{selector,diagram_kind,diagram_shape}] 数组合同，compile_proposal兼容历史dict并规范化回内部map。本轮未重写该实现，新增最终prepare_strict_request工具schema的回归：拼音、对话、思维导图均保留字段，所有本地$ref可解，禁止动态字典和答案字段，重复relationship/selector不能覆盖，历史dict与数组编译相同DRAFT_ONLY_READY。统一parser Skill的前后文数组措辞，未新增模型权限。

BUG-20261018-003：snapshot原先没有原生状态，页面只看旧参考版式。新增native_layout白名单投影与原生草稿提示，仅输出草稿状态和人工复核/未执行检查边界；不输出source、manifest、私有图语义或绑定。结构digest不匹配、伪LOCKED、批准状态异常均不投影就绪。当前页面隐藏不适用的旧手工版式卡，沿现有guidance/messages入口继续，无新坐标输入、确认或计费入口。

## 验证

- offline-tests.log：24/24通过，涵盖最终严格schema、旧dict与数组、原生工作流、隔离学生文件服务链、图证据及快照投影。
- frontend-build.log：TypeScript与Vite构建通过。
- check_code_lines.py：0 maintained files exceed 200 lines。
- 额外旧test_strict_json_output联合运行20项，19通过，1失败：test_provider_request_is_strict_and_response_is_only_unwrapped期待DeepSeek /beta/chat/completions，当前共享实现是GPT Responses。此为既有provider迁移测试冲突；没有改环境、provider或放宽测试。所有HTTP均mock，无计费调用。
- 浏览器未验证；主线程负责真实页面检查。没有重启公共服务、提交或推送。

## 影响与余项

入口链：GET /v1/workbench/sessions/{id}返回安全状态；前端getWorkbenchSession恢复后显示NativeLayoutStatus；现有POST guidance/messages推进GenerationWorkflowService，学生模式admit_generation调用native_admission/freeze_native，不要求旧参考版式LOCKED。投影不替代原件hash和manifest的正式准入检查。

答案未生成语义仅针对学生卷流程；未实现支付、答案预生成或发布资格。原有完整模式不变。真实任务的角色调用、费用、文件及逐页版式仍需实际验收。Notion同步与任务finish由主线程合并处理，DEV-11仍IN_PROGRESS。
