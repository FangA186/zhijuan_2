# Astra 独立验收：动态题型结构恢复与空白产物读取

日期：2026-10-11（Asia/Shanghai）  
任务：DEV-09；Bug：BUG-20261011-001、BUG-20261011-002。  
结论：**PASS，仅限本次后端结构解析兼容、既有任务恢复状态及已登记空白 DOCX/PDF 读取。** 未发现本次两项修复的实质阻断；不签署浏览器页面、完整出卷或学科质量验收。

## 验收范围及证据层级

- 独立读取受影响源码、直接调用方、TemplateStructureV1 Schema、两份针对性测试与 Bug 记录；保留共享工作区原有修改，未把其他历史差异归入本次范围。
- 父代理诊断及恢复事实来自 diagnostic.json、recovery.json、readback.json；未读取原始上传文件、完整模型输出、私密日志、.env、.runtime、Docker Env 或数据库。
- 开发报告的 4 项动态题型测试和 2 项产物读取 fake 已通过。本复核阅读测试覆盖与实现，不重复运行已通过测试，没有新增需要额外 fake 验证的具体风险。
- 独立现场证据仅来自现有精确会话和两个现有空白产物 URL 的无副作用 HTTP GET。没有重传图片、重跑任务、生成文件、提交审批或请求模型。

## BUG-20261011-001：PASS

`contracts/template-structure-v1.schema.json` 的 kind 合同为 string/null。`services/workbench/structures.py` 继续先执行完整 Schema 校验，移除的是与合同冲突的第二层固定题型枚举；未放宽隐私字段拒绝、题目 ID 唯一性、整数分值及合计、材料组引用和绑定校验。structure_worker 保存前仍校验模板 ID、结构版本、来源页码，并走原有会话版本围栏。

`services/workbench/template_binding.py` 把原 kind/null 原样写入题槽，没有默认为 short_answer 或将未知类别转换为其他可生成类别。能力集合沿用 `services/exam/template_structure.py` 的现有 `_KINDS`；不支持的叶子 kind/null 产生 `STRUCTURE_KIND_UNMAPPED` 且 blocking=true，结构原有 unresolved 继续产生阻断项。保存时 candidate_eligible=false 并失效旧选择。`TemplateConfirmations.confirm` 和 `get_for_generation` 均拒绝 blocking review_items；生成安全投影还保留逐题能力白名单。因此“结构能保存”没有被等同于“该题型已支持生成”。

Schema 错误以校验器名称和经过限制的字段路径传递；worker 只接收白名单形态的 Hermes 错误码，其余退为 HERMES_RESULT_UNCONFIRMED，不把模型内容、答案或私有推理当诊断信息。

独立 GET 时间 `2026-10-11T14:31:57Z`，入口 `/v1/workbench/sessions/e20db5f3-f312-5238-8e12-7565759cca9d`：

| 核对项 | 实际结果 |
| --- | --- |
| 会话版本 | 6 |
| 任务 | 4d14558f-eebc-4c08-9eeb-7be43812a4bf |
| 状态 / stage / error | COMPLETED / done / null |
| 结构 | 6 个大题，total_score_x100=12000 |
| unresolved | 11 项，仍需核对 |
| 恢复消息 | 存在“已恢复”消息 |

原 Hermes run 的 completed=true、partial=false、9535 input + 12477 output = 22012 tokens，以及恢复复用原输出且新增模型请求为 0，采用父代理安全诊断与恢复证据。本复核没有重新请求原 run，也没有重算或伪造调用用量。旧失败消息保留采用 recovery.json 的记录。

## BUG-20261011-002：PASS

`WorkbenchUploadRepositoryMixin.get_file_registration` 使用参数化 SQL 按 file_id 取单条登记；`TemplateService.read_asset` 在已有原件登记路径之后加入 workbench 登记读取。登记存在但不匹配时返回失败，不继续到 source_bundle 回退。

新读取分支要求 URL 中 template_id、asset_id 为规范 UUID，且与登记 id/template_id 精确匹配，同时 kind=blank、status=READY、MIME 为 PDF 或 DOCX。存储键由校验后的 UUID 与固定 MIME 扩展名构造，不采用登记中的任意 storage_key/路径/下载地址；最终调用既有 TemplateFileStore.read，继续拒绝直接符号链接及越出存储根目录的解析路径。模板资产路由仍受现有 local_teacher 边界约束。

独立 GET 两个 readback.json 中登记的既有产物：

| 产物 | 资产 ID | HTTP / 字节数 | 内容与响应头 |
| --- | --- | --- | --- |
| 空白模板.pdf | 004d7fa7-aa4a-4cc9-81a8-7d9f3b1ff1cb | 200 / 87382 | `%PDF-` 签名有效，application/pdf，inline |
| 空白模板.docx | 5cdcddb3-0936-489f-92c7-ee0b8f01617b | 200 / 37332 | ZIP 签名有效且含 word/document.xml，DOCX MIME，attachment |

两者均返回 Cache-Control: private, no-store 和 X-Content-Type-Options: nosniff。仅在内存核对签名和 DOCX 包入口，未保存或读取文档正文，未做页面渲染质量判定。

## 限制与尚未签收

- 11 项 unresolved 和未映射叶子题型仍然阻断后续确认/生成；本次恢复没有声称这些问题已解决，也没有扩展生成能力。
- 浏览器未验证。父代理记录 CUA 两次因 request-header policy 载入失败，本复核未绕过限制，不声明页面完成或 APP-E2E 通过。
- 未执行整卷生成、学科正确性、原卷图像理解准确率、PDF/DOCX 视觉版式、其他历史 Bug 或整个 DEV-09 的验收。
- Notion 同步及项目记录 finish 门禁由父代理另行处理，不以此报告替代其同步回读或任务签收。
