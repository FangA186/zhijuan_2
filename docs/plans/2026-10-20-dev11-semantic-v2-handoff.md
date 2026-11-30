# DEV-11 接手交接：真实学生卷已出，语义排版 v2 待跑通

交接日期：2026-10-20。仓库：`/Users/fangzengxing/zhijuan_spec_v1_4`。
用户本次要求整理交接，暂停继续开发和新的模型调用。本文为交接快照，不是验收通过报告。

## 1. 最重要的结论

- DEV-11 仍为 IN_PROGRESS，不能声明“90%排版通过”或整体完成。
- 已通过真实网页、后端和 Hermes 生成一份学生卷：12个生成单元、26个叶子小问，3页A3横向双栏、6张学生用图。实际网页预览、Word下载已操作并验证。
- 机械排版检查通过，但 Astra 视觉验收 FAIL：阅读材料与问题顺序错位、表格被句子碎片填入、部分主/子题编号缺失或重复。
- 针对上述根因的语义绑定 v2、编号角色、重绑 API/UI 已开发并通过离线回归；尚未成功采纳真实模型 v2 结果，尚未生成修正后的新试卷。
- 当前直接阻塞是预算代理容器导入新 helper 失败，导致 `strict_schema_unavailable`。2026-10-20交接时再次只读复现确认，尚未修复。

## 2. 用户目标、授权和边界

最终要从现有网页通过 Hermes 得到排版正确、可编辑和预览的学生 Word/PDF，至少90%格式正确。不能用另写脚本的成品冒充网页生成效果。

- 只生成学生卷，暂不生成答案、解析、评分细则；答案是后续付费功能，不调用答案盲解链路。
- 本次明确沿用 Hermes + 现有 GPT 中转，优先于 AGENTS 中的 DeepSeek 生产基线。
- 用户已允许 GPT 不限费用、继续修复；但 UNKNOWN/RECONCILING 必须对账，不能盲重发旧 run、清除费用记录或伪造零费用。
- 用户要求开发子代理使用 gpt-6.1-sol，最终验收由 gpt-6-astra 完成。
- 用户免重复桌面/390px专项检查；仍须实际页面点击生成、预览、下载、刷新检查。
- 原卷预览、历史导航等非成卷阻塞项靠后；不要扩展无关功能。
- 当前配置是为了展示效果暂定：新教材-小学语文统编版三年级上册，第1至4单元，100分，90分钟，练习，伊犁哈萨克自治州。不是用户正式确认的教学范围。
- 工作区有大量原有未提交及未跟踪文件，不得 reset/clean/覆盖他人修改；未获准提交或推送。

## 3. 可以直接看的实际样卷

- 页面：`http://127.0.0.1:3002/?session=90d500d0-2e7a-54d9-b98a-9e1150918887`
- Word：`deliverables/hermes-student-demo-20261020/三年级语文学生卷_效果样卷.docx`
- PDF：`deliverables/hermes-student-demo-20261020/三年级语文学生卷_效果样卷.pdf`
- 两份交付副本与后端登记产物字节相同，并非独立制作的替代品。
- 真正生成 job：`a25e7f32-d3d9-40c8-9083-a9ebee2ea449`
- 后端 Word：`uploads/templates/a25e7f32-d3d9-40c8-9083-a9ebee2ea449/259dd749-8a34-56a0-bf88-4723d55a57f1.docx`
- 后端 PDF：同目录 `c9e251a8-382c-5497-9ffe-6283e9706a03.pdf`
- 样卷状态是“学生卷草稿，版式及题目待复核”；不能据机械PASS推导教学质量或视觉PASS。
- 完整证据：`acceptance-runs/dev11-student-paper-20261019/report.md`、`final-artifacts.json`、`browser-download.json`、`render-after/page-*.png`。
- 已有阶段交接：`progress/handoffs/DEV-11--student-paper-effect-20261020.yaml`。

## 4. v1 根因与 v2 的修复方向

旧绑定证明了原子数量和覆盖，却没有充分表达材料、表格和编号的语义：

- p42–43 阅读说明及材料错绑 q11 叶题 prompt0/1，真正 q11 题干是 p44。
- p48 q13 复合题标题误作为共享材料根节点，造成生成的材料放在前面设问之后。
- p57–107 第二份材料及评价表错误归为 q16 的大量题干片段；q16真正题干在p109。
- q17/q20复合题标题与题干也误并到共享材料。
- 表格缺 header/row_label/rating/response_blank 等角色；模型把句子填进星级或留空格。
- 旧题号恢复依赖 owner/prompt0，无法可靠区分复合主编号与子编号。

v2保留原文件、几何、学生/答案分界、图片形状、原子闭包与投影双射；增加受信表格坐标/文本容量、有限语义角色及源编号角色。共享材料必须排在依赖题之前；复合题标题投影至第一个子题而非材料根。
作者仅得到公开角色/容量/编号约束，不得到原卷正文；纯留空格不能生成答案，星级格不能填句子。冻结快照加入 semantic_profile_digest，兼容历史v1。

## 5. v2 代码入口

| 职责 | 入口 |
| --- | --- |
| 严格模型输出契约 | `contracts/native-semantic-rebind-v1.schema.json` |
| 编译入口与冻结守卫 | `services/workbench/native_semantic_compiler.py`、`native_semantic_guard.py` |
| 角色、容量与源表格约束 | `services/reference_layout/native_semantics.py` |
| v2投影、作者公开输入、精确错误反馈 | 同目录 `native_semantics_projection.py`、`native_semantics_public.py`、`native_semantics_diagnostics.py` |
| 主/子题源编号角色 | 同目录 `native_numbering_roles.py` |
| 实际渲染接线 | 同目录 `native_render.py`、`native_generated.py` |
| 重绑服务与模型运行时 | `services/workbench/semantic_rebind.py`、`semantic_rebind_runtime.py` |
| 模型输入源ID约束 | `services/workbench/semantic_selector_contract.py` |
| 隔离模型Skill | `skills/template-semantic-rebind/SKILL.md` |
| 当前容器错误位置 | `tools/deepseek_json_contract.py:74`、`tools/semantic_selector_contract.py` |

新增 POST `/v1/workbench/sessions/{id}/semantic-rebind`，要求 If-Match 与 Idempotency-Key，通过持久化outbox入队。角色 `template_semantic_rebind`，单任务一次调用，1800秒截止时间。
成功后经正常 save_structure 递增结构版本、失效旧确认/规划；保留旧任务、候选与文件。失败候选留存，不偷偷改写模型输出。
页面按钮“校正材料与表格绑定”，忙碌/未知结果会禁用并解释原因。

## 6. 最新真实尝试与当前阻塞

会话 `90d500d0-2e7a-54d9-b98a-9e1150918887` 最近核对版本36，仍没有被采用的 semantic_profile。
会话任务投影显示 QUEUED，但任务仓库实际为 RECONCILING；接手须重新查询，不能只信页面摘要。

第一次：

- job `b4cbf898-84b6-4773-9f68-c7fe1861fc5f`
- run `run_de7bdb04de12425781588ac318a5cd13`
- 模型完成，回执SUCCEEDED，60710 tokens、8图；本地契约拒绝，因此job FAILED。
- 模型误用了生成目标ID `mg_s4_1` / `s2:slot:1` 和 `/passage/0` 等路径，而应使用源 `mg1` / `q9` 和 `/prompt/N`。
- 原始拒绝提案：`acceptance-runs/dev11-semantic-layout-20261020/attempt1-rejected-proposal.json`。
- 此后已收紧schema pattern、源ID提示和输入裁剪：不再向模型暴露生成target值，排除教师图，只保留学生图；原输出没有人工修改。

第二次（当前）：

- job `6dead88a-93fb-4a0e-a452-0250d996c0f3`
- run `run_0f395f6d63d24bbfb3a30adab09ea8a5`
- job RECONCILING；native failed，completed=false，partial=false。
- 错误：`HTTP 503: {"error":"strict_schema_unavailable"}`。
- 最近查询没有该任务绑定的budget回执，RESERVED为0；这不等于可以伪造零费用终态。
- 原因：预算容器 `/app` 为平铺模块，`from tools.semantic_selector_contract import preserve_patterns` 导入不到 `tools`，且新helper未挂载。
- 本次交接只读再次复现命令：

```bash
docker exec -w /app zhijuan-workflow-20260922-live-budget-proxy-1 \
  python -c 'from live_budget_responses import output_schema; print(bool(output_schema("template_semantic_rebind")))'
```

输出 `ModuleNotFoundError: No module named 'tools'`。优先做最小模块打包/导入修复，再在实际容器离线验证schema。仅改成flat import还不够，helper也必须可用。
不能随便裸跑compose重建：现有contracts/ledger等挂载和启动覆盖必须保留。也不能直接SQL改job终态、抹掉旧run或盲点重试。
第二次需要依据native失败与预算准入证据经正常对账路径处理，缺负向准入回执时保留未知状态并补齐证据机制。

## 7. 已有离线证据与未验收范围

- `acceptance-runs/dev11-semantic-v2-20261020/report.md`：核心47项通过；渲染集成扩展54项通过。
- `acceptance-runs/dev11-numbering-roles-20261020/`：编号角色、前导空白回归证据。
- `acceptance-runs/dev11-semantic-rebind-flow-20261020/report.md`：流程/严格schema/receipt测试，最终输入裁剪相关21项通过，前端build通过。
- 这些测试集有重叠，不可相加宣传总覆盖量；离线DOCX集成模拟了PDF转换，不代表真实PDF验收。
- 最近维护代码行数门禁0超限。v2实际采纳、重新规划生成、最终Word/PDF视觉验收仍未完成。
- `acceptance-runs/dev11-semantic-layout-20261020/` 保留两次真实任务和第一次拒绝结果。
- 主视觉问题 `progress/bugs/BUG-20261020-002.yaml` 保持OPEN；此前已同步Notion，最新v2失败/进度尚需补记并同步回读。
- Notion原卡：`https://app.notion.com/p/3fea7a41f60a812f9b61e0c5df0a8e68`。
- 当前摘要/账本未将v2标为完成；之前finish通过只代表之前记录闭环，不能当当前产品验收。

## 8. 接手执行顺序

1. 阅读本文件、根AGENTS、DEV-11当前摘要/任务卡、BUG-20261020-002和上列报告，检查相关文件Git状态；只处理本链路。
2. 修预算代理flat模块导入/挂载，实际容器离线调用output_schema通过后，再考虑任何真实调用。
3. 对账第二次native失败任务，保留旧run/费用未知证据；同时排查会话QUEUED与任务RECONCILING投影不一致。
4. 正常页面发起语义重绑，严格采纳v2；检查mg1材料p42–43、mg2材料p57–107先于依赖题，复合标题不再当材料根。
5. 核对表格header/row_label/rating/response_blank及源主/子编号角色，任何原子丢失或私有答案混入必须拒绝。
6. 按正常失效/确认/规划链路重新生成学生卷，保留旧样卷；不要用手工复制题目或脚本替代Hermes。
7. 实际网页预览、下载、刷新，并逐页对照原卷学生3页核查6图、材料顺序、表格、题号和内容完整性。由Astra作最终视觉验收，达到目标才声明90%。
8. 更新BUG、Notion回读、影响记录、独立handoff与账本；账本变更后生成current，再运行finish。未通过仍如实IN_PROGRESS。

## 9. 运行环境与原卷定位

- API8000，web3002，PostgreSQL55432，RabbitMQ55672，author8644，parser8645，budget8650。
- 调用链：parser `http://127.0.0.1:8645/v1/runs` → `http://budget-proxy:8650/v1/responses` → `https://drc.totokens.cc/responses`。
- 应用当前模型gpt-5.6-sol、xhigh；gpt-6.1-sol是开发子代理模型，两者不要混淆。
- 本地budget请求体限制200,000,000 bytes，不是网页上传限制或模型上下文长度。
- API/worker/scheduler使用 `com.zhijuan.local.*` launchd服务；重启前核对活跃任务/队列，旧RECONCILING不删除。
- parser容器 `zhijuan-dev09-template-parser-20261010`；budget容器见上面的复现命令。
- budget账本 `/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite`；只读核对，不能按时间相近把无task_ref回执强行归给任务。
- template `c5d1c6e7-f2c8-4f24-acb9-0e300f6b01e9`。
- 原卷 `uploads/templates/2b12d157-5b0c-43af-8928-ed2ad002d63a/80b2a523-f38c-4dba-a02f-0f9e669c100d.docx`。
- source SHA256 `d3e3244fac7e176dd271c5ed00c840d4d7121a1cd293a6758f6cd3dc8298c5e6`，学生分节 `xml-p141`。
- q9 p36 rId12–15四张拼音图；q12 p47 rId16思维导图；q16 p62 rId17对话图；教师p145/rId18、p157/rId19排除。
- 早期四库研究入口 `docs/plans/2026-10-15-four-library-test-handoff.md`、`acceptance-runs/four-library-20261015/`，历史研究不代替当前v2上线验证；不必从零重做四库评估。

接手时以源码、实时任务和新证据为准；本文ID与状态是交接时快照。
