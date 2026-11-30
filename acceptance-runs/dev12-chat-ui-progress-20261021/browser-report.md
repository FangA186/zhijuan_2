# DEV-13 当前聊天行为浏览器实测

环境：2026-10-21，本机前端3002/API8000/后台worker+scheduler，IAB桌面1280×720，教师。当前批准Hermes+GPT中转gpt-6.1-sol。未生成新学生卷/答案/盲解/发布，未重放旧UNKNOWN。

## 当前原会话

会话0207c7ce-a39d-5ea2-ade7-1097ad8dd745。刷新后原句中@九年化学素养（二）——问卷.docx保留原名原位，只有一个行内文件入口，用户右侧/分析左侧，未见“你/知卷助手/知卷引擎”标记。没有下挂重复原文件大卡。点击引用打开原文件预览对话框，PDF.js显示6页；点击下载原文件成功，下载1443581bytes、SHA256与用户原件5d42ee367f4cf71816df6e4c9ec9adbd242f9f6b9216cc1a0de406dfe90e67de一致。关闭后回到原会话，刷新后引用仍可点击。最终console error日志空。

原任务d713在QUEUED时没有started/run，不能称AI分析。恢复worker/scheduler后原outbox107只投递同任务；后续本地过期guard被旧映射泛化UNKNOWN，页面如实显示“正在核对任务结果/已待核对”，不自动重试。当前截图browser-final.png为历史核对界面，绝非成功生成试卷。

## 新隔离真实解析测试

通过页面“新建试卷”，新会话5b338db0-49b9-5ebe-8b4a-0b04faaca557，上传已知安全合成参考卷.pdf，在编辑器选择@引用，发送“仅提取结构，验证分析进度，不生成新卷或答案”。点击后真实看到左侧等待后台开始、已排队0秒、AI尚未开始及阶段列表。原始QUEUED DOM由本轮工具返回保留。下一次检查已自动完成，无手动刷新/重发：job7a3a4528-1df1-4b3a-9e4c-1aa2aefc2339，12:26:06.108Z创建、12:26:06.660Z开始、12:26:19.575Z完成；Hermes run255d8169…，1页/实际1308结果字符，单调用，从started冻结12分钟阶段deadline且在原总bound内。仅结构提取。

browser-progress-completed.png是完成后的截图，不冒称捕获了模型流式中间态；当前真实任务证明页面准入→后台→Hermes→结构保存→页面自动终态完整。阶段/收到字数的中间态还通过实际反馈投影与离线组件用例验证，未伪造百分比。

## 验证边界

本轮重点按用户要求实际点击文件、预览、下载、输入、@选择、发送、刷新；SSE断线只读GET与切会话迟到回包用定向hook测试验证。按用户先前指示不重复390px专项布局检查，窄屏未实测；审核/管理员及整卷排版90%非本轮验收，不代签独立最终会话APP-E2E。原化学文件的6页预览不是原生保真或图语义验收。

证据：browser-final.png、browser-inline-and-left.png、browser-download-check.json、browser-progress-completed.png、live-smoke-completed.json、final-frontend-tests.log、final-backend-tests.log。旧inline-files-report.md的等待DTO/build事项已由最终构建与本报告替代；早期失败日志保留，不混计PASS。

## 最终历史终态校正

独立closeout-review.md核对正向控制流证据后一次CAS成功，closeout-applied.json为FAILED/v8、sessionv3，原错误/期限/费用unknown/原件不变、无新outbox/结果/模型调用，其他4旧unknown完整snapshot不变。刷新后顶栏“参考卷解析失败·待修复”，左侧“参考卷分析已停止 / 本地解析阶段已过期；原任务保留，不自动重发。”，无spinner/动态计时，原位@仍在。browser-stopped-final.png为最终截图；browser-final.png保留校正前真实核对历史，不再作为当前状态。最终console error空。补终态后前端18项PASS、独立4项通过，live-message-binding.json显示upload:真实message ID已正确投影。
