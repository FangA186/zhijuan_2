# 知卷打印排版与 dsh 视觉修复闭环交接

快照：2026-11-13。仓库 `/Users/fangzengxing/zhijuan_spec_v1_4`，分支 main，HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`。大量既有未提交/未跟踪内容，**不得 reset、clean、覆盖或把全部改动归于本次**。未提交、未推送。

## 用户最新已确认要求

1. 新题按上传原卷主要版式生成 Word/PDF，不是下载原卷，不允许自动退回标准初稿。
2. 编辑工具栏删除“版式设置”“更多”。打印弹窗仅保留 Word/PDF 两种选择、必要状态与错误；删除下方已有文件列表及灰色说明，最大宽520px。
3. 独立作答区只留空白，不要“作答区”标签及成组横线；题面填空、编号填空、带实际语义的内容不能删除。
4. 标题按原卷独立两行，题号沿原卷 `1．`，不要 `第1题`。用户WPS截图还显示选项竖排、卷头空间等差异，**并未认可整体版式**。
5. 生成后自动让AI对照原卷与新卷全部页面看图，并使用真实工具修改问题、重渲染复核。先自动修复最多2轮；之后仍有问题必须停止，显示问题并明确提示继续会消耗tokens，用户手动确认后继续修复到正确。未知/失败/无法修复必须明确停止，不能伪PASS。自动计数应统计已应用的修复轮次，最终复核也有模型成本。
6. 用户明确指定 **dsh**，要求去掉AGENTS中的Hermes唯一框架规则。本地AGENTS已改为dsh，保留隔离/版本/验收不变量；不要再次问框架选择。
7. 用户希望额度到1%时总结交接。助手无法读取账户实时额度，已说明无法精准监测；本文件为可更新交接。用户若说停止或已到1%，更新快照后停工。

## 当前会话与真实证据

Chrome `http://localhost:3000/?session=d27400e4-1279-5e2a-9388-bf149bebed39`。
教材：新教材-人教版初中数学九年级上册；原卷《九年级数学试卷.docx》；已有内容v1共27题；参考用途strict（参考原卷题型与题量），题卡分离。已有初稿120分钟。第二步表单曾显示120/150分钟来源冲突且时长未选，本轮没有保存该表单或重新出题。

- 真实模型排版任务 `49784425-0e9d-4fee-b7c3-5c4c8456695e`：用户授权后通过电脑插件点击Word预览一次；20:22:32—20:24:12，映射SUCCEEDED但Word渲染因8处作答区标签检查失败。45229 tokens（prompt23798、completion21431、cacheRead6016），不能再次把它当作未调用；candidate/compiled_candidate保留。
- 无模型重建 `f19a71a8-3fbe-43f5-97c4-5741f688855e`、最终 `c7e68254-7b01-4552-8da1-12d84eb03aee`：reuse_proposal=true、attempts=[]；最终COMPLETED、renderer_current=true（当时版本20261113.2），实际Chrome下载列表出现Word16.5KB完成。
- `acceptance-runs/blank-integrity-fix-20261113/rebuilt.docx` / `.pdf` 是该重建件。Word节点完整；PDF质量仍FAIL，q25/q26垂直符号提取顺序错误（视觉AE⊥CF/CD，pypdf读成AECF/CD⊥），不能忽略数学符号换绿灯。服务器PDF6页，WPS参考4张，不可混为同一种页数证据。
- `BUG-20261113-005` 已因留白检查与无模型重建修复设FIXED；`BUG-20261113-006` 是PDF提取顺序OPEN。先前失败及PASS范围均留在记录中，不覆盖历史。

## 已完成且验证过

- 两格式打印弹窗、520px及删入口，桌面/390px真实浏览器与隔离回放通过。
- `referencePrintPreview.ts`：读取新会话版本；Word走原模板layout-jobs，PDF/图片走reference_pdf_layout；有同版本rebuild_available时走rebuild，不重复映射模型；失败不退标准。
- `blank_space_contract.py` 与 `blank_answer_space.py`：统一纯标签/横线到空白段落；Word/PDF检查每节点唯一书签、行数、至少18pt高度、无文字/图形/横线占用、无跨节点。真实题面/语义文字不能豁免。11后端+6前端、构建、200行门禁与实际Word下载通过；finish当时PASS。
- 标题/题号最新修复（尚未入账或同步Notion）：
  - `template_title_layout.py` 仅当下一源header段落恰是当前title后缀时，恢复两段标题，不复制原作者/学校文字；`template_fields.py` 与 `render_template.py`接入。
  - `template_choice_layout.py`从重复原题号提取分隔符，`render_student.py`默认沿用，教师显式format仍优先。
  - `tests/test_template_title_number.py` 2项加blank_space_integrity6项，共8项通过；首轮断言把空run当失败，改为比实际拼接文本，未改变业务逻辑。
  - 已用真实原Word+已保存映射离线重建，Word完整性PASS，无模型调用。产物 `acceptance-runs/title-number-fix-20261113/rebuilt.docx` / `.pdf`；第1页PNG `/tmp/title-number-page1.png` 已查看，标题分成两行、数字题号已生效。**选项仍竖排、总体留白和分页未完成原卷视觉验收**。
  - `layout_versions.py`本地版本已提升 `draft-containers-20261113.3`。**这个最新版本尚未刷新运行中的API/worker**；线上仍可能缓存.2。

## 中断时正在写的代码——未完成，不可当生产已接通

已新增：
- `skills/layout-visual-reviewer/SKILL.md`：要求逐页比较，用dsh原生文件/Office工具写真实 `layout_edits.json`，服务端白名单应用；不改题干/答案/分值。
- `contracts/layout-visual-review-v1.schema.json`：PASS/REVIEW、issues、source_pages_checked/output_pages_checked。
- `services/agent_runtime/dsh/layout_tool_output.py`：从隔离workspace读取该文件，限制大小、拒绝文件本身symlink，追加tool_edits。**还需要严格验证编辑项，以及证明真实工具调用/目录隔离，不能仅存在文件就认作安全。**
已修改：
- dsh `adapter.py` 收集工具文件；`launch.py`把新角色纳入现有受限工作区策略；`prompt.py`允许新角色视觉输入/文件工具、声明schema。
- `services/agent_runtime/contract.py` / `skills.py` / `validation/final_payload.py` 注册角色及schema。
- `services/draft_first/runtime.py` 注册新角色、vision_inputs、material_paths、12次原生工具交互上限。
  **注意：capability_grant_ref仍写isolated-draft-first-no-tools，必须纠正语义并验证dsh实际工具策略；目前代码只接了角色，未接业务调用。**
  **注意：本次把所有角色input_payload加入skill_instructions，可能影响既有prompt，需专项回归或收窄到新角色。**

刚做过上述Python文件py_compile与check_code_lines通过（0个>200行）；没有完整新角色测试、真实视觉调用、修复执行器和UI续费确认验证。

## 下一Agent必须完成的链路

1. 对照Git现场保留改动，读取AGENTS/current/BUG005与006，更新当前Bug检索回执。
2. 写决策与任务影响记录：用户明确授权dsh、2轮自动+后续token确认；AGENTS规则更新应同步资料入口/Notion。
3. 构造原卷与新卷逐页视觉输入（全部页，原件与候选hash/页码清楚）；提供授权DOCX/PDF材料只读路径。遵守vision_max_images=12、max_bytes=6MB等当前限制，超限分批或明确不支持，不能丢页默认为通过。
4. 实现真正工具编辑的服务端白名单执行器：只允许当前节点/卷头格式，不允许改题面/答案/分值、读其他会话、网络外传或任意路径；验证来源/内容/渲染版本。修复前后文件和工具审计都保留。
5. 在layout_worker接入“渲染→看图→工具修改→重渲染→再看图”的持久状态机。明确2次是修复次数；完成前最终复核必须实际执行。机械检查与AI视觉结论分别存储，AI不能覆盖FAIL。
6. 2轮后停在待用户确认状态：后端保存轮次、缺陷、token用量、候选hash，不能靠刷新/重建/换格式绕过。新增显式确认继续API及前端按钮，提示token消耗；确认绑定当前候选及内容版本、幂等键。未知响应不自动重发。确认后继续到检查通过，停滞/不支持/时间预算失败要清晰说明，不无限扣费。
7. 审批采用/定稿需绑定最终当前产物与复核结果；历史冻结产物不追改。当前PDF 006要修复或保持FAIL，不可由AI一句PASS覆盖。
8. 离线边界测试：两轮门限、确认前拒绝第三轮、双击幂等、刷新恢复、取消/迟到、版本改变、工具越权、缺页、未知模型结果、真实内容丢失、文字/图片保留。单文件<=200行。
9. 当前标题题号证据可直接接续，不必再次计费映射。验证实际原卷视觉与新修复闭环，并用电脑插件实际操作入口/确认按钮/下载，覆盖桌面和窄屏。未测项目明确列出。
10. 补Bug/独立交接/work账本、生成current、finish和Notion总览/明细回读闭环；未通过不得宣布整体验收完成。

## 服务与工具注意事项

- `.venv/bin/python`；前端 `npm run build --prefix apps/web`。
- 实际API可能是孤儿uvicorn，不要仅凭launchd名字重启。上次监听8000是PID98476（现在已结束），正确注册为`com.zhijuan.local.api`；worker为`com.zhijuan.local.worker`。先lsof核对PID/cwd、检查QUEUED/RUNNING，再重启；不要重发历史RECONCILING。
- 电脑插件：`cua.getTab`及getState曾超时；`cua.getApp('com.google.Chrome')`可用。按最新AX索引操作，不复用旧索引；CUA完成后提交completion_summary。
- 不输出.env、密钥、模型私有推理；只读取所需任务公开输入/状态。
- 未提交推送；不要自动调用全量含模型测试。

## Notion指针

总览 `3e5a7a41-f60a-812c-996b-ea045d251110`；原UI交接卡 `416a7a41-f60a-8107-8428-ee6e36de1464`；原UI验证卡 `416a7a41-f60a-8187-95f0-e00830572439`。
BUG005 `417a7a41-f60a-8170-8ba6-c2b42917ed53`；BUG006 `417a7a41-f60a-8121-9d30-e2e54fb4b628`。
最新已同步到blank-integrity-fix检查点；**标题/题号与dsh闭环脚手架尚未同步、尚未完成**。

## 2026-11-14 接续检查点

后续已完成安全/状态/UI与计量修复，真实dsh已读12页并调用工具；整体视觉仍未通过。当前记录以 `progress/handoffs/DEV-25--layout-review-completion-20261114.yaml` 和 `acceptance-runs/layout-review-completion-20261114/report.md` 为准。本文件上文保留当时快照。

## 2026-11-14 最终续接结果

用户随后授权不限次数模型测试，现已完成本交接的参考Word打印闭环：当前renderer3、真实两轮格式修复后最终机械/逐页AI双PASS，网页Word/PDF下载哈希与WPS三页回读通过。最新入口为 progress/handoffs/DEV-25--layout-review-final-20261114.yaml 和 acceptance-runs/layout-review-final-20261114/report.md。原失败与UNKNOWN保留；不据此代签教学或整个项目。
