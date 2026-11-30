# Native 后端接入第一阶段可行性验证

结论：公开内容驱动的OOXML替换内核可以在隔离探针中复用；当前Hermes任务→现有渲染→原生样卷的完整接入仍被合同、语义绑定、资产受信规则和source-specific编译器阻塞。本阶段没有接入生产主链。此前人工样卷及其视觉分数只属实验，不构成网页产品或Hermes生产完成证据。

最终机器结果为 `run-v2/results.json`；11项隔离测试在 `tests.log`。`run-v2/接口夹具.docx` 仅供检查四元组接口和新包部件，不是试卷：20个人造short_answer公开对象、预先拆分的112个文本片段、6张标有FIXTURE的占位PNG，没有真实Hermes运行或规划。不得给它补造任务、LOCKED、检查证书或COMPLETED。

## 已实际调用的现有后端合同

| 函数 | 本次真实输入边界 | 实际结果 |
| --- | --- | --- |
| `generated_content` | schema-valid合成candidate/public、最小plan/structure、DRAFT映射；没有任务状态 | text映射成功；替换一份同样schema-valid的private答案后公开结果不变 |
| `generated_content` | public schema及candidate schema均允许的table块 | ValueError：模板渲染暂不支持题目内容块：table |
| `generated_content` | schema允许的asset引用块 | ValueError：模板渲染暂不支持题目内容块：asset |
| `_student_docx` | 同一最小plan/rows/structure，DRAFT版式 | 内容/数量/分数检查后进入真实renderer，被LAYOUT_NOT_LOCKED拒绝 |
| `render_reference_template` | DRAFT，不补锁定指纹 | LAYOUT_NOT_LOCKED；没有渲染文件 |
| `render_generated_artifacts` | 没有COMPLETED的合成job | 拒绝“整卷生成任务尚未完成”；没有伪造完成态来穿过门禁 |
| `reuse_source_package` | 实际授权Word bytes及真实SHA256，仅提供DRAFT source manifest | DOCX_UNSUPPORTED_OBJECTS；当前函数整体拒绝word/media、drawing及浮动对象，不能接当前含图原件 |
| `render_counting_rods` | 新拼音图kind的合成请求 | Unsupported diagram specification；当前只支持算筹 |
| `diagram_asset_matches` | 6个public schema允许且PNG/SHA自洽的隔离占位图引用 | 6个均未被受信图资产校验接受；schema允许asset不等于生产资产受信 |
| 公共schema校验器 | 既有人工native的slots/assets/teacher_answers载荷，仅作拒绝测试，不交学生renderer | 不符合PublicQuestion |
| native schema校验器 | 真实generated_content返回的questions/fields/materials | 不符合native所需slots/assets/teacher_answers |

调用发生在真实仓库模块，没有mock掉上述函数。合成job不代表真实任务、内容质量或检查通过。私有答案只在负向渠道隔离测试的rows夹具中存在，不进入native学生renderer；native探针参数也不接收teacher_answers。

## 当前真实调用链与丢失点

`generation_reconcile` 先读真实结果rows，核对规格/当前模板/会话版式快照，再resolve原件；调用 `render_generated_artifacts`，返回后才储存文件、登记学生audience和workflow。该链的版本、任务完成及受信检查门禁不能由新renderer绕开。

`render_generated_artifacts → _student_docx → generated_content → render_reference_template → reuse_source_package → docx_to_pdf → finalize_render` 是当前Word最终路线。`_student_docx`另检查plan叶槽数量、rows槽集合和总分。`generated_content`只消费candidate.public，按 `plan.template_slot_id → question_bindings.template_slot_id → structure_question_id/number_label → question_ref` 输出整题拼接文本；共享材料按generation_material_group_id另映射。它不输出原生段落/表格格子级语义，且 `_text`在table/asset处提前失败。

原生样卷需要108个正文/表格段落槽，其中嵌句有五段，合计112个独立文本片段，另有6个图资产角色。现有public题目有prompt、options、children、table headers/rows、asset引用；没有“这个block是哪个源段落/内嵌图左右段/多级表头单元格”的可验字段。当前每题question_ref的扁平文本不能无损反推这些角色；尤其不能按换行或旧run长度比例猜回填——此前原生v2已经出现此类语义/字号污染。

source-specific限制仍在：现有native_model只支持一份原件SHA、20题、129分析段和6学生图；题型brief及body[45]/[64]/[84]/[85]等政策也是样本定制。探针没有解除这些限制，更没有将它自动用于任意用户上传文件。

## 实测可复用的隔离适配边界

探针签名为：

```text
render_native_probe(
    source_docx: bytes,
    source_manifest: {filename, sha256},
    structure: 当前源hash下的编译锚点,
    bindings: {source_sha256, structure_digest, text, images},
    public_projection: {questions: [PublicQuestion...]},
    public_assets: {asset_id: {sha256, media_type, data}},
    pdf_converter=None
) -> (artifacts: [(audience, name, mime, bytes), ...], fit_report)
```

这是本地验证接口，不是新HTTP端点或生产受信证书。源hash在解析前比对，编译结构必须与该原件当前分析完全相同，bindings还绑定该结构摘要；这只能验证内容一致性，不能代替可信存储、会话授权或正式版式审批。

文本选择器只允许指定公开question local_id、prompt block、option id/content block、table header/cell；不允许任意字典路径访问private/answers。公共对象按真实PublicQuestion schema逐项验证。108槽及part数必须完全匹配，长度按源容量上限验证；未知/缺槽、额外公开题/内容块、未覆盖表格格子、没有原生答题区映射的answer_space_lines请求全部拒绝。不推断缺失字段，不截断或缩字放过。

图选择器必须指向实际public asset块；源6关系槽须全覆盖，资产必须存在、PNG可解析、bytes/SHA/asset_id三者一致，未绑定或未知资产拒绝。这里的PNG manifest只来自隔离夹具；它不通过现有生产算筹SVG资产注册/重现规则，因此不能绕过生产ASSET_INTEGRITY。完整接入必须由可信的服务端图资产生产者提供等价受信证明。

原生内核只接上述公开槽/图，不接教师答案。实测能使用既有native模型/文字重建/包清理低层函数生成真实DOCX，删除原答案节和两张答案图，保留3张表及6张新占位图，并返回和现有渲染同样的artifact四元组容器。fit_report始终REVIEW、accepted=false、locked_version/layout_hash为空、production_integration_verified=false。该正例是人为预拆分的运输合同测试，既不是当前Hermes作者输出，也没有证明自动语义映射或生成质量。

本探针没有执行PDF转换，返回仅1个DOCX artifact，`page_count=0`和`pdf_execution=NOT_EXECUTED`不是零页通过；整个DOCX/PDF对交付合同尚未完成。可注入现有docx_to_pdf作为下一步组合边界，但本轮按主代理要求不重复它。现有后端真实转换由主代理独立记录在 `../converter/`：v6学生稿3页同A3，page3像素一致、1/2页有小差异，不能称完全相同；该函数能力也不能替代本探针与真实生成任务的完整串联验收。

## 最小第二阶段步骤与验收门（尚未实施）

1. **先确定Hermes公开内容到布局角色的合同。** 从真实plan槽、父子题和共享材料标识出发，服务端生成可版本绑定的原生语义清单；选择受支持题型，保留typed table/asset信息，逐项说明如何得到所有段落、内嵌片段和图角色。需要扩public/author block角色时先改schema与校验/公开投影合同，而不是让模型直接提供108个任意文件坐标。门：真实Hermes candidate通过既有校验；所有公开子题、材料、选项和表格单元格恰好有绑定，缺失/重复/未知均拒绝。
2. **补受信拼音/思维图/漫画资产生产者。** 当前仅算筹SVG的materialize/ASSET_INTEGRITY不够。服务端根据新的公开图意图确定性产生图片/编辑对象、校验内容与hash并纳入公开资产存储，模型不能自行铸asset_id；拼音学生图不夹带目标汉字答案。门：合法新图能通过真实资产校验；错hash、未登记ID、教师答案泄漏及不支持图种失败。
3. **抽取通用public-only原生核心，替换样本硬编码。** 编译清单必须自动识别原生段落/表格/图片关系、学生/答案范围和源分节，不带固定body索引/固定题数/SHA语义。可信清单绑定source/structure/layout版本与资产角色；未知文件或低置信分界明确unsupported。学生核心不再要求teacher_answers；教师输出走独立私有renderer。门：至少当前原件和另一个结构不同的授权Word各自独立通过来源绑定、答案裁剪、字段/外链/批注修订清理、几何与真实PDF验证；禁止只放宽硬编码白名单后直接上线。
4. **在现有授权/任务门禁后接入。** 保留generation_reconcile的真实任务、规格、选择、layout snapshot和原件存储验证，在render_generated_artifacts/_student_docx合适处选择已验证native后端；公共输入先投影，不把rows整包/private交学生核心；保留artifact audience/文件登记约定，复用实际PDF和fit验证。门：未完成job、DRAFT/过期版式、变源/变结构/变资产均仍阻塞，不补造LOCKED或COMPLETED；失败不注册伪文件。
5. **最终只认真实网页任务链。** 用户上传/命题要求 → Hermes真实作者/独立盲解与用量记账 → 公共内容/可信新资产 → 原生模板 → 本后端实际DOCX/PDF → 现有页面操作与下载。门：新卷内容真实不同且教学审查合格，学生包无原答案，整卷逐页硬门禁及主代理独立版式验收通过。人工夹具、旧人工样卷94分、纯schema通过及本阶段transport DOCX均不能计生产完成。

## 执行证据与限制

`tests.log` 11项通过：实际服务合同阻塞/门禁、公开文本隔离、source/structure变化拒绝、未知/缺native槽、未知图槽、缺失/损坏/多余资产、private/teacher输入拒绝、公开多余片段拒绝、显式选项与表格格子映射、额外格子拒绝、未绑定答题区拒绝。首次测试夹具把长标题片段误用于短学科槽，容量门禁正确拒绝，保留 `tests-first-fixture-capacity.log`；修正夹具而非放宽限制。

首次保存CLI在默认6GiB可用内存门槛下NOT_STARTED，保留 `run-guard/result.json`。主代理明确授权纯原生XML/接口验证采用RSS1GiB、available4GiB、90秒轻量配置后，`light-contract-guard[-v2]`真实完成，最终采样峰值见其result.json且释放verified=true；默认OCR 6GiB三线未修改。本轮没有OCR、模型加载/下载、PDF重跑或计费调用，不调用API，不读写真实任务库，不造任务/锁定/检查状态。

最终运行 `run-v2/` 增补验证：供真实服务正负调用的合成rows candidate整体通过candidate.schema，public也通过public-question.schema；私有差异对照仍用schema-valid的新私有答案。不等于候选语义/盲解或任务完成通过。`service-source-hashes.json`保留本阶段前后目标服务及native模块SHA，全部一致。只新增本任务native_probe*.py和隔离测试/证据，所有维护代码单文件≤200物理行。
