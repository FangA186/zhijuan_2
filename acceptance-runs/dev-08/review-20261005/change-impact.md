# DEV-08 当前代码复核与修复影响

用户于2026-10-05要求复核其他AI接手后的实际完成情况，修复问题及方向偏离；开发代理为GPT-6.1-Sol high，独立验收代理为GPT-6-Astra high。原真实模型计费授权继续有效，产品4次搜索/10次读取/3候选/180秒限制不变。

Git现场为main、HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879，大量原有未提交修改已保留。本轮没有stage、commit或push。任务与功能继续IN_PROGRESS。

## 行为与直接影响

- 版本化题目编辑：受信数据库同时读取当前规格与规划；编辑令牌绑定当前题目、版本与内容。保存后重跑确定性检查，旧盲解、模型复核和审批失效；缺少新语义证据继续REVIEW。
- 编辑器：多个未保存题目的旧检查不能因保存另一题重新出现；保存成功但重新读取失败时先移除旧PASS；错误反馈恢复按钮并保留用户输入。
- 真实回执：只有已准入的同一Hermes run可以结算，拒绝旧终态标记、重复run、缺失字段和token算术不一致；不推断费用。
- 启动：Repository的方法内部加载既有revision helper，避免API的导入顺序掩盖Worker/Scheduler冷启动循环。
- 学生产物：递归公开字段白名单保留题组顺序与材料，剔除嵌套私有字段；独立打印文档检查canonical solution中的资源与字体错误。
- 审核与证据页面：canonical blind_evidence及steps.text正常显示，缺失/失效证据明确说明。去除虚构hash与PDF/A4检查成功；不受信的旧人工结论不计准入。正式版本审批和发布未实现，前端禁用，PG接口501。
- 规划：请求内schema副本明确父槽位数量与ID，不改变通用schema或最终合同守卫。两次真实现代文规划失败均保留，不删除conflicts换通过。

## 环境与迁移

API 8018、Vite 3002显式指向8018、独立RabbitMQ vhost、Hermes作者/盲解/搜索角色及预算代理。旧日常API8000和页面3000未写入。本轮Vite初始误用默认API8000被Astra只读检查发现，尚未触发写请求即停止；修正后保存compiled routing与HTTP证据。

007只部署到zhijuan_dev08_acceptance_20260930，迁移前后5条已有结果payload哈希不变。另建zhijuan_dev08_review_20261005执行实际PG集成回归；没有部署生产或共同日常数据库。见runtime/schema007-deployed.json、runtime/routing-ready.json和backend/cold-start/。

原外部费用UNKNOWN记录保留；搜索调用用量缺失继续未知，不记零。未配置Firecrawl，不能声称备选实测通过。

## 当前验证与限制

backend/、frontend/保留先失败后修复的直接回归；astra/保留真实API、PG、桌面和390px操作证据。最终质量与独立结论将分别写入quality-final-r2/和astra/final-report.md。

打印验证为独立学生文档与打印媒体渲染，不是正式PDF/DOCX产物或物理打印。真实区域完整卷搜索、现代文成功成卷、教学范围及质量仍必须分别验收；所有离线或局部通过不能登记完整方案DONE。API返回公开投影之外的正式学生权限面、发布审批等仍按基线缺口处理。

## 恢复与后续

已有题目历史和外部执行记录保留，旧版本不覆盖；后续先读取本轮独立报告再决定新模型请求。不得通过放宽题目合同、词表、私有信息隔离或REVIEW门禁制造完成结论。

最终验证：quality-final-r2的9个离线suite均PASS，其中Python688项0skip；前端最终76项及构建PASS。Astra独立完整结论FAIL、application_verified=false，17项矩阵详见astra/final-report.md。17条DEV08 Bug Notion镜像已逐项回读，pending0；任务finish记录检查PASS，task仍IN_PROGRESS。
