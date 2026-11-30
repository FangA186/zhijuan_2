# BUG-20261005-007 英语正确选项词汇范围

实际验收证据：Astra的english-examined-vocabulary-membership.json确认冻结206词的allowed_vocabulary中不含正确选项careless，原ENGLISH_VOCAB_SCOPE仅验证snapshot hash后恒REVIEW，漏掉可确定的越界。

原生成job f52baa76-7715-4998-9261-6faacd3378a9的q01现已教师编辑为revision2。本轮只读隔离验收库generation_job_result_revisions中的generated revision1，保存公开题面、选项、教师correct_option_ids以及冻结词表快照为tests/fixtures/dev08-english-vocab-original.json；不读取/保存私有推理或答案解析，不把当前教师修订当旧生成样本。四个原选项careful/careless/accurate/harsh，正确opt_b=careless。

## 最小守卫

- english_scope_check先核验冻结snapshot完整性与hash，再对结构有效候选调用english_vocabulary小helper。
- 仅single_choice/multiple_choice的全部选项由纯text组成、且文本为单个英语词（至少2字母；允许词内连字符/撇号）时，按correct_option_ids检查casefold词汇；递归材料组叶子。
- 未登记且无可疑语法/形态解释的正确单词判FAIL，manual_allowed=false，不以人工裁决豁免确定越界。原careless被正确拦截。
- 允许词、句子选项、非纯文字/单字母选项及常见功能词继续REVIEW，不扫描所有题干功能词。若正确词的可能原型在冻结表中，保守s/es/ed/ing/er/est/ies/ied候选和少量have/be不规则形式仅保持REVIEW，不自动许可或认定语义正确。careless不被映射为care/careful等派生关系。
- 结构无效时保留原STRUCTURE FAIL，跳过词汇解析，防止错误结构绕过或解析异常。其他规则与整体英语教学人工复核保留。
- CHECKER_VERSION从14升级15，以区分新增受信规则；旧存储检查仍是旧版本证据，未自动重写历史结果。

## 验证

failure-before.txt保留修前5项直接行为测试中的2项失败（原词汇及材料组/多选）；tests-after.txt记录51项相关离线PASS：原样本careless、允许ACCURATE casefold、句子选项不误判、registered原型保守REVIEW、has/had/having、careless非care派生、单字母标签、材料组叶子、多选正确词，以及英语来源hash/生成调用链/通用validator/教师编辑与review回归。

维护代码0文件超过200行，受影响tracked diff检查通过。未调用模型、未写既有数据库、不改Skill/预算/角色隔离，不宣称新的真实生成成功或历史生成已重检。Astra可对归档原样本独立运行本地新checker；新实生成验收需要独立授权请求。

## 影响与批准依据

直接调用方services.validators.candidate中的ENGLISH_VOCAB_SCOPE以及author→validator、保存编辑→validator受影响。原有确定FAIL会进入既有受限修订流程，不扩大修订预算或自行重发未知调用。root明确授权新增007和谨慎形态边界。

此守卫只能确定一部分纯单词选择题范围违背；OCR词表可能存在漏识别、搭配或功能词适用性等教学风险，不证明整体英语语篇/词汇/难度合格。审批/正式发布仍未实现。Notion、任务账本、finish由root负责。

独立追加边界：Astra首次probe发现registered go的went及registered do的did误判FAIL，原失败证据保留independent-failure-before.json。补少量went/gone及did/done原型映射，普通功能词/缩写继续REVIEW；不依赖模型语法自称、不引入lemma依赖。新增两组四选项回归与功能词/缩写回归后最终51项PASS。
