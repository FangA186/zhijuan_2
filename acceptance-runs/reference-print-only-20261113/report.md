# DEV-25 原卷版式打印与精简弹窗

2026-11-13，main HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879；已有未提交修改保留。
用户明确确认“新题按原卷版式生成”，删除版式设置、更多、已有文件列表及灰色说明，缩窄弹窗；独立作答区域仅留白。

## 变更影响
DraftWorkspaceTools删除两个工具入口，弹窗最大520px；DraftPrintPreview删除已有文件区域和说明。新referencePrintPreview读取最新会话版本，Word走layout-jobs并下载候选文件，PDF/图片走reference_pdf_layout，禁止回退标准产物。第二步reference_question_policy仍通过content_outline.reference_content_mode影响内容安排与版式分页检查，不能替代实际模板绑定。
PaperNodeView将纯作答区标签/下划线节点显示为空白，保留原节点数据。blank_answer_space由学生与原模板渲染共用，将这些节点按既有行数转为空白段落，不追加长横线；题面填空、编号填空及带语义说明的作文格保持。无题目/评分数据库修改。renderer版本提升为draft-containers-20261113.1，旧参考预览不视为当前。
不修改生产Skill或schema；原卷Word排版任务仍可能调用模型，只有教师点击按钮时执行。本轮没有触发计费模型或原卷排版任务。

## 当前验证
- 前端build PASS（既有大包警告）。27项前端回归PASS，覆盖最新版本读取、原卷成功、失败禁止标准回退、缺PDF/旧renderer/内容变更、PDF显式绑定、冲突不自动重发及编辑定稿既有流程。
- 5项后端测试PASS：纯作答留白行数、非空语义不删除、无长横线、带字数要求作文格与编号填空不破坏。
- check_code_lines PASS，0文件超200行。
- Chrome headless：1440/390，原真实会话初稿可见8处留白，无版式设置/更多；弹窗520px内、无已有文件列表和灰色说明；关闭刷新及审核员禁用通过。布局截图已人工查看。
- Word/PDF成功与冲突采用隔离layout-jobs响应回放，下载GET读取已有真实文件，pageerror=0，无标准artifact-jobs请求。browser.json明确模拟边界，不将原文件字节当成新模板结果。
- 本地无QUEUED/RUNNING任务，仅有历史RECONCILING时重启既有worker/API加载修改；不重发历史任务。

## 不变量/未验收
符合：原卷来源与内容版本校验、学生公开产物、不伪造定稿、失败不回退标准、题面填空保留。真实原卷新文件的分页、图片、主要版式与教学正确性未验收；本轮不宣称APP-E2E或原卷视觉PASS。旧标准初稿下载报告仅为旧路径的历史证据，不证明本轮原卷排版。
恢复方式：回退本轮指定文件增量及renderer版本；不删除用户文档、节点与历史文件。

## 闭环
BUG-20261113-005同步Notion并回读登记指纹；finish PASS。总览及原UI交接/验收卡已更新回读，交接223份、Bug362条；整体任务仍进行中。
