# 上传必填与附加提示词影响

改变：新的参考卷搜索准入关闭，上传完整性与来源校验成为模板确认、规划、生成的受信条件；ExamSpec追加optional additional_prompt，canonical保存并冻结传给planner/author/reviewer。

模块：contracts、SpecService、planning输入、generation context/reviewer、模板confirmation/generation/service、API start/planning、search service/runtime/tools/Worker、当前selection恢复元数据。

兼容与迁移：无生产数据库迁移。006只用于fresh集成测试。保留既有搜索任务/工具用量/原卷阅读/取消对账；旧search确认及无upload provenance的旧plan不能新启动生成，需要上传完整原卷并重新确认规划。additional_prompt缺省兼容为空；修改它走现有spec revision失效机制。

约束：source_kind仅从受信版本读取，客户端metadata不是授权；complete、版本指针及manual acknowledgement继续检查。对未知已有调用只RECONCILING、不重发或清零。附加提示词不给工具/发布/预算能力，不进入blind solver。

验证与证据：report.md、66项直接回归、49项保留模块回归（含重复）、2项fresh真实PG；旧模式实现用例显式test-only政策mock，新生产关闭测试无政策mock。浏览器与部署交root/Astra。

批准依据：root转达用户新要求并指定字段/最大长度/关闭范围；这是FEATURE范围变更，无新增BugID。源码freeze后root执行必要all-offline、专属服务reload及现有8000加载同一策略。
