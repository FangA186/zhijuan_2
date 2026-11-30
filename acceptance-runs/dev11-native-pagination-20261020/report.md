# DEV-11 同叶题图与源表头有限分页

2026-10-20。仅native_pagination.py及native_render小接线；OFFLINE_PASS，真实产物由root再次逐页核查。未改native_generated、lineboxes、图尺寸、文字、合并单元格、行高或机械页数门禁。

## 行为

- 源证明同owner、selector_aliases映射同公开leaf、原始邻接body题干段→单图image-only段，semantic角色必须question_stem→diagram且source_order匹配；仅二段keepNext=1/0。非leaf共享材料parent、不同owner/leaf、blank/table/exclude/material间隔、硬分页、混图文、多图、无语义证据均不连接。实际q12/p46题干与p47图具备同leaf q11.2安全metadata。
- 表格只认源table_coordinates匹配、开头连续且最多4行的table_header-only行；无文本且无公开映射的合并cell可忽略。任何table_cell/rating/其它公开角色都不属于header-only，不以“含一个header”判整行header。仅纯header前缀设置tblHeader重复，header段keepNext连接第一data行，第一data行最后段为0，后续数据不锁成整体。
- 可将紧邻表格且短、同source owner/同投影owner的material_title/question_heading caption连首表头，不连整材料组。单行混合header+判断内容的table2/q20不设重复表头。无需对v1默认None行为做迁移。
- 诊断仅追加既有table_layout_report.pagination，含版本、paragraph IDs、table index、header row indices、first data row及caption ID，无源正文。v1 None保持XML和既有report字段不变。

## 验证

before.log保留两个真实render_native_public接口失败复现：题干图缺keepNext；已证明表头未设重复属性。

```sh
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_native_pagination_render tests.test_native_pagination_tables tests.test_native_pagination_diagrams tests.test_native_structural_layout tests.test_native_leaf_pagination tests.test_native_public_renderer tests.test_native_answer_space tests.test_native_group_projection tests.test_native_table_layout tests.test_native_generated tests.test_native_semantics_v2 tests.test_native_semantic_context_guard -v
.venv/bin/python tools/check_code_lines.py
```

64项PASS，无跳过；after.log，code-lines.log。13个新专项覆盖真实renderer图几何不变、两层header/首data终止、table2混合行拒绝、非连续或超过4行拒绝、角色/坐标不符、空合并cell、短caption、各图题边界和v1 None完全不改XML。

首轮扩展回归唯一失败是原版本绑定测试用假profile digest不满足同期新增linebox冻结守卫；root仅调整该字段测试的fixture并mock其已由独立测试覆盖的linebox边界，生产guard不变。失败日志保留integration-before-fixture-update.log，随后完整64项PASS。

## 边界

本代理无模型调用、真实生成、DB/worker写入、服务操作或真实源重渲染。静态属性及离线回归不代替LibreOffice分页效果/逐页视觉QA；root仍需检查q12题干与图同页，以及table0/1断栏时表头与数据关系、table2不重复整题。源hash、全部公开atom及机械检查门禁不变。

## table1结构空作答cell与有限整表补充

root实际首轮3页生产重渲染已证明q12题图成对与table0 caption/header+data正确，但table1四行小计划表仍拆至两页且次页无表头。源p128/p130是可信blank+answer_space_for=q19，含37个原空格及圈号；分页在fill前执行，原rowfacts将此种待清空作答cell当unmapped，导致忽略table1。不能要求源此时已纯空白。

按职责拆出native_table_row_facts.py与native_table_pagination.py。只有整cell每段均可信blank、同answer_space_for、无公开selectors/images、仅普通text runs且无field/sym/object等才作为待清空结构作答cell忽略，其owner必须与同行唯一公开绑定owner一致；分页helper不读取或保留原词，后续正常blank处理删除原圈号/文字。只有全表所有行可证明同source owner、同真实公开leaf、总行≤4且最多3个data行时有限keep整表，末data末段0。向前仅最多4个同owner/leaf且每段源长≤80的question_heading/question_stem，无hardbreak、遇q18或材料/其他边界即停。大table0仍只header+首data及原短caption；单行混header+判断内容的table2仍不重复。

small-table-before.log用隔离mock关闭新增blank识别，重放旧unmapped处理失败，未改源或生产文件。源形状完整renderer E2E证明原圈号/旧答案sentinel全不进入输出、blank cells最终文本为空，3段前缀和4行整表keep生效。small-table-after.log为最终70项相关回归PASS、无跳过；200行门禁PASS。新增同owner/leaf与field/sym/未知段负例、有限长度/段数、parent拒绝；先前q12/table0/table2专项保持通过。代码稳定，实际fullcall复核及BUG-015/016范围由root本地QA后补齐。

## 最终本地生产产物开发QA

root已用同job生产renderer完整重渲染至 acceptance-runs/dev11-real-v2-continuation-20261020/render-v2-final/。report.json page_count=3、mechanical_pdf_validation.status=PASS，但整体status=REVIEW且accepted=false。pagination metadata为p46/p47题图pair；table0 header rows0/1、caption p64且small=false；table1 header row0、prefix p122/p123/p124且small=true；table2未列入重复header处理。root逐页开发QA确认q12题图同page2，table0 caption/header/data完整同栏，q19标题题干及完整四行计划表同page3，table2判断不重复。分别登记BUG-015/016；保留render-v2与render-v2-pagination原失败/中间产物，不签90分或正式视觉验收。

独立预算审查仅一次执行四个指定paginator测试模块，共19项PASS，无阻断，覆盖blankcell源圈号/答案sentinel不入输出、owner/leaf/4row/4prefix/末0、mixed table2、q12、geometry与v1 no-op；没有改实现或重复linebox测试。本报告如实保存该审查回报，不伪造独立工具日志。

## 当前老师网页与实际下载件核对

root完成当前老师网页session52/workflow completed（同job052）实际操作：Word与PDF预览均3页，下载与刷新成功。final-delivery-audit.json记录HTTP200、下载件hash等于backend及report；DOCX XML与render-v2-final一致，final-export/pixel-comparison.json记录实际下载PDF三页逐页像素差均0。因此015/016的本地开发QA产物与当前网页实际文件身份一致。证据均在 acceptance-runs/dev11-real-v2-continuation-20261020/ 下：final-delivery-audit.json、browser-results.json、final-export/pixel-comparison.json及三页PNG。范围仅当前老师链路和该次产物，不签90分或APP-E2E；Notion由root统一同步。
