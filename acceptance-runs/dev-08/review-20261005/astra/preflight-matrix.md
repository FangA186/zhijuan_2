# DEV-08 2026-10-05 独立验收准备

执行者：GPT-6-Astra。状态：NOT_RUN。来源为当前源码、计划、handoff004及旧r5；旧证据不算本轮PASS。

只允许隔离API 8018、Web 3002及root确认的验收数据库。常用8000/3000、旧未知账单不改。真实模型调用仅在root明确runtime ready后开始；每轮搜索4search/10read/3candidate/180s。

| 编号 | 最小验证 | 必要证据 | 当前 |
|---|---|---|---|
| OCT05-EDIT | 当前job绑定If-Match；缺失/旧/跨job拒绝；材料、子题、答案、评分保存新revision | 实际PUT/GET、PG历史与hash | NOT_RUN |
| OCT05-CHECK | 新revision重建可信检查、旧盲解/复核/裁决不可复用，旧裁决重提拒绝 | 新checks revision、adjudication API、PG | NOT_RUN |
| OCT05-PRINT | 教师背景下学生导出仅独立公开打印面；不打印/保存 | Chrome实际DOM、print frame布局、截图 | NOT_RUN |
| OCT05-EDITOR | 学生预览不渲染Evidence；保存成功/失败恢复；桌面及390px刷新 | 可见DOM、网络、console、截图 | NOT_RUN |
| OCT05-MODERN | 已上传现代文模板确认后真实规划与原创材料组，子题绑定与评分正确 | 新job、公开题面与可信检查摘要、真实用量 | NOT_RUN |
| OCT05-ENGLISH | 真实英语小场景尊重词表与语篇限定 | 新job、约束映射、可信检查与真实用量 | NOT_RUN |
| OCT05-SEARCH | 新有界搜索取得地区真实完整可预览候选；不使用CTAN占位样卷 | provider工具事件、来源、预览、确认 | NOT_RUN |
| OCT05-INVALIDATION | 地区/模板/教师约束改变后旧确认及规划失效 | UI导航刷新与服务端冲突 | NOT_RUN |
| OCT05-USAGE | 所有run完整凭据才tokens known；partial/unknown维持unknown | native-run receipt摘要、job终态 | NOT_RUN |

MIN-08要求重新盲解/检查；若仅恢复确定性校验，必须拆分记为局部PASS，不能宣称完整MIN-08。MIN-N05旧证据要求过期确认拒绝。正式学生API、发布PDF/DOCX、三学段全链路不纳入本轮已完成声明。

已发现交接记录遗漏：handoff004仅列打印/编辑/Notion待办，未列r5仍未执行的现代文/英语、真实地区完整网络候选、上下文失效最终覆盖。913及81+56离线数量来自交接，尚未独立复跑。

浏览器准备：cua.getState()及Chrome nameSession先后30秒超时；Chrome表面可发现与选择。尚未操作页面、上传或触发模型。既有安全拒绝blob及file chooser不重试，不变更浏览器安全设置。
