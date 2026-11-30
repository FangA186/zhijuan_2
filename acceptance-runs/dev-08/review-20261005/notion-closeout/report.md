# DEV-08 Notion 镜像闭环（2026-10-05）

已完成17条当前待同步DEV-08 Bug镜像：更新5个原卡，按本地路径/Bug ID查重后创建12个新卡。17条都在写入后实际fetch回读属性与正文，与当前导出内容逐项匹配，再登记当前content_hash。最终本库这些17个Bug的copies均1，无重复卡；重新notion-export后DEV-08待同步为0。其他任务仍有2条待同步，不在本次范围。

原卡更新：BUG-20261001-033、035、036、038、040，全部保留原Notion URL，先fetch原正文/属性。新卡：BUG-20261001-043—047、BUG-20261005-001—007。007先暂停直到后端最终freeze；旧未泛化payload没有写到云，新最终payload不含实际试卷内容、正确答案关联或模型私有推理，只保留通用Bug事实和本地证据路径。

当前连接self、datasource schema和enhancedMarkdown均读取并存于initial-0/1/2.json。目标datasource=f3c8bff7-9608-47a4-8a3c-6084d22e8677。所有写payload、写response、fetch-before（旧卡）、fetch-after与readback-comparison均单独留存。Notion自动链接.py及冒号/方括号转义只按渲染同内容规范比较；未忽略实质文字差异，无截断/未知块。首个属性请求URL被API400拒绝，未写入；改用fetch已确认的UUID后成功，失败记录仍保留。

证据索引：

- summary.json：数量、当前未同步及边界。
- dev08-pending-export.json：初始当前待同步清单；007旧版仅本地留存。
- new-ids-dedupe.json、final007-dedupe.json：创建前真实SQL查询无匹配。
- verified-stable-16.json、verified-final007.json：实际fetch比较通过。
- mark-synced-stable-16.json、mark-synced-final007.json：回读后按当前hash登记。
- final-mirror-deduplication.json：17条各1卡的实际数据库查询。
- final-pending-export.json：最终当前待同步全局清单，DEV-08为0。

本轮只修改progress/bugs/notion-sync.json及本目录记录，没有改Bug YAML、任务账本、handoff或前端代码。Notion已修复标签和展示副本不认证当前产品、题目准确性或正式发布；真实/离线/未测边界保持本地事实原样。
