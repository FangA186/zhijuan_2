# DEV-17 继续完成原版式学生卷

任务 DEV-17；功能 FEAT-REFERENCE-LAYOUT / FEAT-CONVERSATIONAL-WORKBENCH。共享 main，HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879；原有大量未提交修改保留，不提交、推送或清理。

用户要求：保留已有44小问与原蓝图，只修slot_015；重建原版式学生Word/PDF并逐页视觉及实际页面预览下载；完成摘要、展开完整题面及真实公开增量。沿用明确后续计费授权，旧UNKNOWN与费用不重放/不清算。

## 实际影响

- 部署已有 student_author high 配置、精确resume恢复、物理图形诊断与定向入口修复；模型gpt-6.1-sol，其他角色xhigh不变。
- 公开动态安全投影和单题展开：只展示验证后的学生公开内容、必要父材料及受信公开图；排除private/答案/原始JSON/工具参数/私有思考链。
- 同一message.delta合并时更新时间，保持真实等待/实际处理时间，不模拟输出。
- 不改变冻结原件、蓝图、题型、分值、组件、学生投影与检查门禁；不生成答案、盲解或发布；不迁移/清理数据库。
- 独立续修为新resume代，保留历史候选/检查/run_refs/UNKNOWN。纯文件重建不调用模型。

## 验证计划与实际记录

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| 部署前DB与运行空窗 | PASS；slot015唯一失败，无活跃排队/运行、outbox空、RESERVED0，UNKNOWN27 | preflight.json；子代理只读核对 |
| 已有修复针对单测23项 | PASS | deploy-tests.log |
| 部署前端构建 | PASS，chunk大小警告保留 | frontend-build.log |
| 精确重载API/worker/scheduler/budget | 完成，ready=true，未动旧dev08实例/MQ/历史 | deployment.md |
| 教师页面点击仅修复这1题 | 已真实启动resume6；后续结果待补 | public-stream-observations.jsonl |
| 公开实时增长 | 曾观察0→44、另一修正0→61；最终页面采证待补 | public-stream-observations.jsonl |
| 完整展开/桌面/390px/刷新/控制台 | 待实现部署及浏览器验收 | 尚未通过 |
| 最终原版式Word/PDF | 待45/45后新建并逐页视觉 | 旧文件过期，不引用为通过 |

## 决策与恢复

批准依据为本轮用户明确任务及旧后续计费授权。严格业务拒绝仍保留；生成失败仅修当前链路。恢复时先GET原运行终态，未知仅对账或已授权新attempt；保留好题与冻结hash。未达到视觉/页面要求保持DEV17 IN_PROGRESS、Bug OPEN。低于5%写完整交接。

本轮增加已完成但render_fit_report为REVIEW/accepted=false的原生学生草稿本地文件重建入口。原CAS/冻结/幂等不变，重建同job旧文件STALE，无新模型/outbox。批准/未知/活动/非学生不准入；7项针对检查PASS（completed-file-rebuild-tests.log），联合部署后浏览器实际按钮验收待补。

本地保真修复检查点：source baseline保留未显式选择学生节时的原全部节边界；复杂文档使用题区/源列流量保留，缺必要anchor及表格内部跨页不再放行，生产仍经sourceSHA/manifest/profile核验。该路径真实p70无URI测量时严格FAIL，唯一整段glyph定位fallback仍在开发，不能将试验APPLIED当最终通过。

response_blank仅纯下划线、冻结role与源单圈号全匹配时恢复源作答空结构呈现，保留candidate/hash；23项隔离测试PASS。双栏页脚按原数值几何和逻辑页序重建，当前公开标题替换源标题，清除原缓存/未知fields/关系；DrawingML真实探针原PDFgate PASS、6页正文像素保持，19项相关测试PASS。初次VML离页glyph失败保留。以上均尚需联合重建、最终逐页及浏览器验收。
