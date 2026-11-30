# MinerU 文件读取切换 · 本机验收

2026-11-10，DEV-27。新上传默认使用 MinerU 4.0.12，原读取器保留。实测范围为本机 macOS、localhost:3000 工作台、8000 API、现有 PostgreSQL/队列及 Worker。

| 入口 | 观察结果 | 证据 |
| --- | --- | --- |
| Word 原生读取 | 合并表含 colspan=2，配图可读取，并与原 XML 图片关系绑定。南安原模板读取出 12 个文字块；同源渲染有 2 个物理页。 | file-tests.log |
| 扫描 PDF | 纯图 PDF 在禁止联网的本地进程中 OCR 成功，识别到 Reading。 | check_documents.py、file-tests.log |
| 老师上传 | 独立会话提交南安参考卷、设计要求 Word 及通知 PDF。一次真实 uploads POST，入队标签 MinerU；主卷与两个补充材料组分别保存。 | live.cjs、admission.json、readback.log |
| 真实结构整理 | 模型提取了听力、口语交际、读写三个栏目，未确认可复用试题。初次接收被原空题结构门禁拒绝。仅复用同一已终止回包，核对来源、运行、版本和实际用量，按新的栏目模式原子保存。最终 COMPLETED/layout_outline，无已验证题目结构。 | recover.py、recovery.log、readback.log |
| 下一步与刷新 | 教师在 1280×920 和 390×844 进入验收会话，选择仅参考版式并填写题量，刷新可恢复。审核员无修改权限，无页面横向溢出及控制台错误。后端拒绝严格题型复用，显式版式选择可冻结包含两份补充材料的初稿输入。未派发初稿。 | browser.log、1280-outline.png、390-outline.png、readback.log |
| 回退 | 单独设置 legacy 后分别读取一份 Word 和一份 PDF 均通过；旧引擎使用相同来源包合同，运行版本可从任务/来源包回读。 | rollback.log |
| 回归 | 后端 80 项、8 个子例，前端 27 项、构建与 200 行检查通过。三个旧图像隔离用例的 fixture 曾把图片误传到预算字段，已改成显式 vision_inputs 并保留原断言。 | tests.log、frontend-tests.log、build.log、lines.log |

原始已完成会话未重跑。本次只授权一次真实模型整理；没有对带完整试题的第二份原卷再调用模型，没有生成新试卷、参考答案或发布文件。表格、纸张及配图的逐页排版签收不在该轮文件读取验收范围。
