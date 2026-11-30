# DEV-11 P0 已知事实与要求表单

范围：主方案 7.1；HEAD 5dca92db，保留既有未提交修改，无提交/推送。仅指导卡片、事实投影、要求提交及直接测试。账本、Bug记录及Notion由主代理统一登记。

修复前代码可直接复现：Guidance卡片初始化七年级/上册/前两单元/乌鲁木齐；摘要缺值显示100分90分钟27问A4单栏；后端缺值选七年级教材、北京及前两单元。检索收据见bug-search.json（相关旧BUG-20261013-001仅为线索，本缺陷建议单独登记）。

现在来源事实 < 会话known_values/draft < 受信state.workflow.draft < 本次教师表单。源地区只标为原卷地区；目标地区须匹配目录。事实投影采用业务字段白名单。三学段12个年级可选；未知教材/册次/范围/地区/总分/时长/用途可实际填写。教师编辑不会被相同卡片的后台刷新覆盖。表单未知/非法数值禁用按钮并显示原因；总分最多两位小数，提交score_x100整数。后端独立校验年级坐标、教材身份/版本、地区身份、范围列表、用途、时长和总分；拒绝不匹配教材，保留既有workflow与补齐派发门禁。

验证：
- backend-unit.log：25项通过（事实、提交、既有题型/分值提示、标题、HTTP路由）。真实FastAPI TestClient路由，隔离mock持久化/调度/返回snapshot，不触发模型。
- frontend.log：6项通过；事实优先级、unknown、三学段、既有卡片提交/提示/空标题测试。
- build.log：TypeScript与Vite构建通过。
- browser-report.json：真实Chrome，教师组件1440和390px；原卷三年级回填、未知项无默认、全部表单填报、按钮禁用/可用、下册与80分/60分钟请求载荷、刷新恢复来源、无横向溢出、无控制台错误。截图teacher-1440.png、teacher-390.png。
- 真实旧会话10998559-aec7-54a2-81e1-a71858b63860经实际入口只读查看，截图real-session-desktop.png；未发送消息/上传/计费/发布。组件交互在独立Vite页面夹具完成，回调本地捕获，无真实后端POST，不能宣称完整APP-E2E通过。
- backend.log保留首次加入既有PG路由测试时4项setup失败（DATABASE_URL禁用），后以隔离HTTP测试验证本次路由行为；不把PG缺失当通过。

不变量：分值整数、三学段、未知不得默认为通过、无计费/发布权限改变符合；学生权限/发布/真实生成/真实数据库写入未测，原有安全门禁未删除。minimum-cases的三学段规格与教师确认范围要求仅本次表单层覆盖，非全阶段签收。

限制：活动API未重启，真实会话GET后端仍为进程已加载版本；新版后端由定向服务/HTTP测试验证。学生/审核角色独立授权回归未在本子任务验证。主代理需统一Bug ID/影响交接/Notion及finish门禁。

## 最终复核补充

- 当前后端28项通过：submit从SpecService.get_spec(session.exam_id)读取真实当前规格，覆盖只有exam_id/state而无顶层spec/workflow的repository形状；state.workflow.draft保持更高优先级。教师更改学科/年级/册次/教材版本时不会继承已失配旧material_id；明确提交的material_id仍必须严格匹配。
- 教材明确版本先筛选同学科/年级/册次候选；唯一结果才采用，多结果或无结果422。两种版本共存时可正确选择明确后者，未明确版本不会默选第一本。
- 实际规格字段为stage；generation_workflow._ALLOWED及_build_spec使用stage，前端ExamSpec亦为stage。stage_year与grade_label一起严格计算。
- roles-report.json：真实原会话教师/审核员/管理员在1440及390px只读核对，审核员/管理员无可提交指导表单，网络仅GET、无控制台错误。工作台没有学生选项，未伪造学生角色或把客户端角色切换称为服务端授权。学生真实API权限未测。
- 修前源码没有单独保存，初始会话读取得到的明确硬编码属源码观察；backend.log是移除默认后旧测试依赖默认的失败，不能称为修前失败复现。旧API对照由主代理保存。
- 主代理保存的实际修前复现：live-before-restart.json，真实三年级会话v5 GET 200，source_layout纸张/栏数/字号均null，而旧API known_values返回A4/1/12。该对照为实际失败证据，取代仅源码观察的不足。

## 新版真实API刷新核验

主代理安全重启API后，live-after-restart.json证明同会话v5 GET200，仅投影title/语文/三年级，无A4/1/12和总分时长伪造；替代前文“活动API未重启”的当时限制。重启第一次launchctl remove/submit竞争曾短时无服务，重试恢复，相关运行失败由主代理留证，不伪称一次成功。

live-refresh-report.json：新版真实API和真实原会话，教师1440/390px各加载后、刷新后均三年级/语文正确；教材、册次、目标地区、范围、总分、时长、用途仍为空；纸张/栏数/字号明确未提供／待确认；按钮禁用并有补填原因；无横向溢出、无控制台错误、网络仅GET。截图live-teacher-1440-refreshed.png及live-teacher-390-refreshed.png。未实际POST要求，未触发计费或发布；实际完整成卷流程依然未验收。
