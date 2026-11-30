# DEV-14 用户纠正影响

main HEAD5dca92dbc0623998aae37f8bffeb4d013e104879；原dirty修改保留。用户明确要求不手填教材、在对话页直接选择封面，故替换上一检查点的文本+弹窗入口。

直接修改ConversationGuidanceCard、GuidanceFields、useTextbookSelection、textbookMatches；新增InlineTextbookSelector；TextbookCoverDialog的封面渲染增加紧凑尺寸，旧弹窗导出保持兼容但不进入当前流程。相关调用仍既有教材目录/封面GET、确认material_id。自动依学科年级及可选册次加载，选择填完整名称册次和ID；绑定/迟到/失败保守处理，不猜第一本。

保持原服务端可见性/坐标/名称、版本、学生公开投影、成本未知/旧run与计费准入不变；MIN-N06迟到边界只通过当前hook定向验证，不代签全部验收。无数据迁移/新权限/模型或Skill变更。新目标路径补入DEV14任务，原BUG20261021-005同ID追加纠正事件并更新Notion原页，不新造平行Bug。

证据report.md、browser-check.json、session-after.json、tests.log、build.log、lines.log及实际页面截图。初次测试harness缺新模块保留失败，修测试依赖后通过；390px按用户要求未重复。实现可局部回退，须保留其它dirty工作；无不可逆业务写入。
