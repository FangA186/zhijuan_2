# DEV-25 本次变更影响

分支 main / HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879，存在大量既有修改，未提交/推送。

用户行为：打印恢复当前复核状态；同内容新建/旧任务重建不重置修复次数；两轮后显式确认最多再3轮；UNKNOWN不重发；采用/下载要求机械与视觉结论均当前有效。

直接模块：draft_first 的状态投影、准入/续修/采用、渲染/格式/PDF检查；dsh材料请求、OS目录读取、最终回复解析；打印组件、API/类型、useDraftPaper与finalizeState；对应隔离测试。新增审计历史、采用守卫、PDF阅读顺序及PrintLayoutReview组件。

不变：题面、答案、评分整数、图片、安全投影、盲解边界、纸张分栏、原材料只读、模型服务配置；未加RAG/题库；历史被冻结证据不改。无数据库结构迁移，只在单独PG验收库执行已存在SQL。

成本：初始2轮修复加每次最终复核；手动继续需确认3轮上限，最多50轮且停滞停止。本轮实际模型只按两次独立授权发起，第一次UNKNOWN用量未知，第二次一轮复核75682 tokens；后续离线修复未调用模型。

验证：本目录tests-final.log、runtime-tests-final.log、pdf-tests-final.log、postgres-review.log、postgres-baseline-after.log、frontend-tests.log、build-final.log及实际浏览器截图。APP-E2E与整体版式保持未通过；细节见report.md。

决策：docs/decisions/2026-11-14-layout-visual-review.md。恢复以局部文件为单位，保留所有旧修改、原任务和产物；不能把源码回退等同于复核通过。
