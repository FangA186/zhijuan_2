# DEV-25 参考版式 F1–F5 修复检查点

2026-11-01。结论：**部分实现，完整交付不通过**。本报告不是新参考版式六文件验收。

## 当前结果

- F1：新增定稿准入及worker防误标门禁，参考来源未绑定时拒绝用通用排版冒充定稿。**生产模板绑定任务、编译调用、历史显式采用新布局仍未实现**。
- F2：新增独立公开上下文（文本、资产、父子/顺序/来源元数据）；不接收上下文的旧调用方收到unknowns。真实快照8段阅读正文完整进入context；作文24行正确计数。语义材料依赖未猜测，须后续绑定。生产调用方、嵌套复合题及表格结构投影仍待完善，故不关闭F2。
- F3：未知/不支持/读取失败分别返回UNKNOWN/UNSUPPORTED/READ_FAILED；无纸张事实保持null。STANDARD_SELECTED只由显式参数产生。页面区分标准预览和参考来源。**标准选择API及完整失败恢复尚未接通**。
- F4：叶题无分值使用null，新建独立draft-native-question-v1契约，旧PublicQuestion仍拒绝null/零叶题分值。**原生renderer尚未接入此模式，空评分框及旧分清除未完成**。
- F5：提取时间不再影响layout_hash；修正确认函数把整份spec误传为preferences的问题。字体实际应用、多分节、版本持久化、失效和缓存闭环仍未实现。

## 验证与保护

- regression.log：90 passed、15 subtests passed；无跳过。
- frontend.log：5项前端状态测试通过；build.log：生产构建通过，有既有bundle体积提示。
- lines.log：0个自有代码文件超过200行。
- preservation.json：本轮实时GET与独立验收快照的content/scoring/spec/confirmation完全相同。未执行业务数据库写入、迁移、模型调用、任务重发、服务重启、提交或推送。
- 实际Chrome教师页面：目标会话显示内容v6、评分v5、100分和六个旧下载。点击“返回初稿与修改”成功，新提示“标准排版预览”可见；browser-baseline.txt、browser-editor.txt/png。这里只验证旧会话兼容和提示，未验证新参考版式入口。
- WPS：读取当前打开的旧current-renderer-with-profile.docx，字体栏仍为MS Gothic日文名；wps-baseline.txt/png。未改动该文件，**不是新产物验收**。
- 新导出Word/PDF、原件逐页对照、390px、审核员、控制台/网络完整检查、另一份DOCX/图文样本：NOT_RUN。

## L01–L17 状态

L01未新增原卷布局视觉核对；L02离线状态修复；L03仅桥接材料/空间及内容不变核对；L04仅契约基础；L05–L14未完成生产原版式验证；L15旧会话读取通过、PDF来源仅状态测试；L16只有旧六文件可见，没有新六文件；L17教师桌面初稿入口及标签已检查，窄屏和其他角色未测。以上均不构成整项APP-E2E通过。

## 下一步与重要限制

1. 将native_projection的public_context/public_assets/context_nodes纳入受信绑定输入、manifest完整消费检查；材料依赖不能按相邻题号硬猜。
2. 实现显式无分值原生renderer，不能直接把新null投影传给旧评分渲染器；补模板评分字段、动态题块及图表处理。
3. 接通生产布局/绑定任务、append-only版本和显式启用API，替换layout_admission中的保守阻断；只有完成源绑定才允许参考版式定稿。
4. 实现字体主题/样式替代及多分节，然后重新确认并生成新artifact ID；旧文件与题目答案不变。
5. 再执行页面→原版式预览→WPS→六文件及L01–L17。当前用户请求尚未完成，DEV-25必须保持IN_PROGRESS。

## 记录闭环

BUG-20261101-012–016均保持OPEN，已创建Notion记录并逐条fetch核对标题、待处理状态与正文，再记录同步指纹。project_memory finish为PASS/IN_PROGRESS，只表示检查点记录闭环；不表示功能已完成。决策见docs/decisions/2026-11-01-draft-native-unscored-contract.md。
