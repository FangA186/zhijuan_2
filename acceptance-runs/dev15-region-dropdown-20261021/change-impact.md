# DEV-15 变更影响

main HEAD5dca92dbc0623998aae37f8bffeb4d013e104879；保留既有dirty。任务DEV15/FEAT-CONVERSATIONAL-WORKBENCH。用户行为由手填省市改为省→市下拉；更换省清旧市，完整旧标签可回显，无默认地区。

修改GuidanceFields，新增ConversationRegionField/regionSelection；复用现有RegionPair、GET /v1/exams/regions，不修改共享选择器、后端、省市目录或submit接口。只从可信目录拼完整标签，仍走原服务端完整省市校验。新组件目录加载失败重试/卸载守卫，保持其他表单值和已有教材选择。

定向前端14、既有地区与guidance HTTP后端、build和200行通过；真实教师页浙江→杭州→江西清空→上饶、禁用原因、目录200和console验证见report.md/JSON/截图。MIN-N06迟到守卫局部保持，不代签全部验收。按用户要求未重复390px；其他角色/生成未测。无数据库迁移/新模型费用/权限/框架/合同变化，无不可逆副作用；局部回退须保留其他修改。
