# 纠错4：实际页面完整出卷验收

日期：2026-10-14；环境：macOS、本地Chrome，http://127.0.0.1:3002；角色：教师。
会话：bc1153eb-9fb8-5cdd-aad7-cf849c598478，最终v24。生成任务：c7441066-a61b-4c5d-8886-c6a5de2190e7。

## 结论
生成、续跑、成卷、预览与下载流程通过，23/23叶题、10000 score_x100、40分钟、无作文，标题纠错4。最终PDF 11页，DOCX可下载。题目受信状态均REVIEW，未标记学科正确性或正式审核PASS，未发布。

## 本轮必要修复
- BUG005：参考栏目名称与署名缺失误作阻断；规划输入明确批准考点优先，署名待补；真正冲突仍拒绝。25项定向检查及真实规划通过。
- BUG006：重试按钮错误进入聊天、吞resume错误、根路由拒绝独立会话；修为绑定现有会话任务的直接续跑。保留旧run_refs和UNKNOWN，新resume_attempt防止重用旧调用。9后端、3前端及构建通过，完整FastAPI路由与续跑投影10项通过，独立复核通过。实际桌面续跑与390px运行状态通过。
- BUG007：材料组作者与审核输入中的旧子题考点覆盖最终设计；两者共用输入规范化，保留冻结结构及修订版本联动。新增断句/默写不得在public给出目标答案的指令。13项定向检查和独立review通过；新模型输入策略未再触发真实付费模型作回归。

## 实际操作与产物
- 页面普通规划成功：8组23叶题，教师主要要求独立核对覆盖。
- 第二组盲解无terminal，965UNKNOWN；用户明确授权继续。首组11题哈希保持，蓝图哈希保持，旧未知记录保留，新attempt仅处理未完成组。
- 最后全部23题生成。实际内容检查发现文言组译诗且缺跨篇比较、断句标点和古诗默写答案预给。通过现有QuestionService.update_candidate版本化修订006/007，未新增单题重生成系统，未重做其他6组。两组revision2，原revision1存入历史；旧blind/reviewer证据失效，维持REVIEW。
- 用现有本地_render重新生成文件，无模型调用。页面实际打开PDF预览、点击下载PDF与DOCX；最终下载与服务端字节一致，证据final/final-state.json。
- PDF全部11页渲染检查，无缺字、重叠或内容裁切。存在跨页续题及较多答题留白，保留现有模板布局，没有进行额外排版改造。
- 主API、Worker、Scheduler最终重启；readyz READY。刷新v24仍成卷完成，PDF可预览，最后浏览器错误日志为空。PG/MQ/前端及DEV08独立环境未重启。

## 要求核对
标题、100分40分钟23题无作文；第一题书写；选择覆盖字音字形、排序、病句、文言实词、文学常识、词语用法；综合学习与仿写；两篇文言含释义、断句、比较、文言句翻译；四首指定古诗；一篇现代文考查修辞和人物形象。两处材料直接泄题已消除；学生文件无答案、解析或评分细则。

## 边界
教师姓名未可靠完成录入/调换，未伪造姓名或审核签字。23题仍需教师复核；修订版没有再做盲解模型调用。账本955/958/965等UNKNOWN保留，任务用量PARTIAL_UNKNOWN，不能当作0费用或完整对账。未提交、推送或发布；未扩修其他历史UI显示、页数压缩或无关测试fixture。

## 证据
- final/纠错4-学生卷.pdf；final/纠错4-学生卷.docx
- final/file-checks.json；final/final-state.json；final/contact-1.jpg；final/contact-2.jpg
- resume-after.json；question-correction-receipt.json；restart-final.json
- 13-resume-success.jpg；14-resume-390px.jpg；15-final-pdf-preview.jpg；16-final-after-restart.jpg
- metadata-policy-impact.md；resume-impact.md；group-author-impact.md
