# DEV-08 Astra 独立验收检查点（2026-10-05）

完整任务验收未通过。实际环境为隔离 API 8018 / Vite 3002 / PostgreSQL `zhijuan_dev08_acceptance_20260930`。Chrome extension桥接普通超时后，经root明确安排，使用全新临时profile的Chrome154 headless/CDP9338；未复用私人profile，未改安全设置，未访问旧拒绝blob或重试受拒file chooser。

| 范围 | 本轮实际结论 |
|---|---|
| PG版本编辑 | PASS：材料/子题/答案解析/评分描述PUT200；缺If-Match428，非法422，其他结果token412，旧token412，冻结子题分值修改422。PG历史追加保留；q01到revision3，q03到revision2。 |
| 新版检查 | 确定性检查重新绑定PASS，旧blind/reviewer证据清除；真实重新盲解未实现，仍REVIEW。不能宣称MIN-08全通过。 |
| 旧裁决 | 负例501明确未实现受信审批；页面签名/正式发布禁用。没有人工批准或发布。 |
| 学生独立打印面 | PASS：背景5评分区，真实导出按钮创建独立iframe，1打印root/0答案评分区/0完整私有solution/0宿主导航；只抑制最后print()，未保存PDF或物理打印。 |
| 编辑器学生预览 | 桌面/390px：0私有Evidence tabs、0评分DOM、0编辑input；实际布局未横溢。 |
| 保存失败与脏状态 | 实际stale PUT412后按钮恢复、输入保留；q1本地未保存时保存q3，q1仍“检查未知或已失效”，本地内容保留；q3保存导航与刷新后可见。 |
| 真现代文 | FAIL：两次明确独立规划。首轮模型额外父槽位（4252tokens），次轮非空conflicts中把“unknown但不构成阻断”写成冲突（4327tokens），均被binder正确拒绝；未生成现代文。 |
| 真英语 | 功能链路生成完成但业务范围FAIL：真实词表OCR206词、规划5056tokens、生成6native runs/44274tokens完整对账；答案careless和干扰careful均不在所选词表，accurate/harsh在。保留教学REVIEW，不声称题目正确。 |
| 真地区搜索 | FAIL：一次e5e1f705...92.49s，DeepSeek工具失败，search1/4、read0/10、candidate0/3；usage unknown，native取消已核对，不自动切provider/重试；刷新POST仍1。 |
| 模板预览与上下文失效 | PASS于合成上传模板：现代文HTTP PNG1131x1600实载、桌面/390px确认状态可见；spec6→7旧plan失效且旧questions隐藏。合成卷不计网络真卷。 |
| 审核页真实性 | 实测固定印刷预检✓和group0分失败。修后390px“未验证”与禁用原因实测PASS；group递归3分修后仅离线，尚无当前材料组可作实测。 |
| 盲解页签 | 原null引起实际崩溃已复现。修后English canonical不崩、0ms明确未报告，但steps{text}仍出现四条空白，等待最小复修。 |

初始3002误指8000时只有244次GET，没有写请求；立即退出并由root重启正确路由。后续1986条网络记录全部指验收8018，四PUT（两412、一题保存200、一规格保存200）及一次规划POST202符合操作。该初始误路由不计验收PASS。

正式学生API、受信身份审批、正式发布PDF、DOCX、真实现代文、地区完整真卷正例尚未完成；没有拿离线数量、hash或任务COMPLETED代签产品验收。
