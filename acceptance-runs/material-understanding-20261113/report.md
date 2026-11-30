# DEV-29：AI统一理解材料与公共错误模块

日期：2026-11-13（Asia/Shanghai）。批准依据：用户确认计划并要求开始，使用Luna代理。本次复用现有已迁移的DSH框架与模型路由，没有提交、推送或发布。

## 已实现
第一步的参考卷、补充附件只保存原件，不以MinerU解析成功为前提。点击下一步后统一读取教材目录/所选范围、原始文件与文字；AI返回固定字段，缺失/冲突留空。读取失败或无效输出最多一次程序补救；服务认证/限流及UNKNOWN不按文件错误重复调用。第二步保留人工修改与主动清空，已保存值优先于AI初始建议，第三步使用确认值。
公共错误模块覆盖FastAPI异常、校验错误、SSE错误及后台任务终态；固定error对象，稳定错误码/HTTP状态由服务决定。错误AI独立无工具角色，一事件一次、8秒截止、固定说明兜底，前端统一规范化并兼容旧格式。

## 当前验证
- 44项后端测试、29 subtests通过；2个前端测试文件通过；构建、200行检查与设计机械检查通过。日志见backend-final.log、frontend-final.log、build-final.log、lines-final.log、design-check.json。Vite保留既有chunk大小提示。
- 原Word字节保存一致，上传未建解析任务：storage-smoke.json。
- 实际Chrome教师页面选择教材，点击下一步，新任务8aca787a-5077-4a40-ab8b-18e50651ca61完成，只有一个AI run，直接读取原DOCX，不经MinerU补救。读取覆盖教材目录、Word正文/表格/属性及文字来源；结果见browser-live-result.json。
- 真实6页PDF最终直接读取一次完成，28.78秒：live-pdf-final.json。早期失败与补救记录均保留，不能混称首轮全部成功。
- 最新错误AI实际调用2.01秒返回AI说明，固定结构正确：live-error-final.json。早期5.11秒证据仅属历史版本。
- 浏览器验证标题清空后刷新保持空；补填标题、浙江/杭州、90分钟、中等难度、参考题型题量、题卡分离后保存。数据库回读值一致，重新打开和返回设置仍保持，成功进入第三步。见saved-settings.json、browser-final.png。
- 390×844实测根级scrollWidth=390，无横向溢出；审核员视图标题和保存按钮禁用，恢复教师后可操作。见settings-390.png。观察到的两条控制台error来自Chrome扩展，未发现应用自身error。
- 外层OS实测：授权材料可读、原件副本不可写、其它项目文件不可读、转换临时文件可写、只有本次模型通道端口可连接。见external-confinement.json、network-isolation.json。

## 失败与修正
首次运行因sandbox工作目录为相对路径，初始化失败，未发送prompt；改绝对路径并无prompt验证。随后只读工具无法读取Word压缩正文，曾由MinerU补救完成；恢复Office技能与受控命令工具。macOS不允许嵌套Seatbelt，改由强制外层OS策略承担文件/网络限制，DSH内部不再重复嵌套。错误中转最初误用Chat Completions认证与路径，按安装SDK源码修正为Messages/x-api-key，并测试拒绝跨主机重定向。一次PDF上游流中断/请求次数上限失败已保留，最终PDF单次直接读取通过。
新任务起初被旧ParseJobRepository的template_parse类型过滤而空返回，始终QUEUED且无run；新增独立job仓储后只重投这个尚未开始的验收任务。恢复服务时发现launchd已自动拉起worker，停止重复手工worker，保留单一托管消费者。
浏览器验证发现AI初始值覆盖保存值及自动缓存空题卡方式，已分别修复保存值优先级与缓存人工修改标记，最终回读通过。

## 边界
本轮覆盖本机材料理解、设置保存与第三步读取确认结果，没有触发新卷生成或发布。真实教材库目前只保存目录/章节，不含教材全文；输入明确标记该范围。扫描图片、复杂图形内容准确率与所有用户材料仍需持续样本验收，不声称全卷公式正确或生产签收。新角色隔离当前依赖macOS sandbox-exec；Linux部署未验收，不会无隔离启动。BUG-20261113-003的旧式公式符号问题保持OPEN。

最终记录门禁finish-final.json为PASS。Notion DEV-29明细与项目总览已写后回读；FEAT-DRAFT-FIRST原功能卡按编号未检索到，明细待补。最终无QUEUED/RUNNING任务时重载API及单一托管worker，health HTTP200；原16条未知/暂停任务保持。
