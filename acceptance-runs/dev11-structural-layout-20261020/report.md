# DEV-11 原生作答线与题干选项有限保留

2026-10-20。范围仅生产native renderer的两项真实排版行为；结论OFFLINE_PASS，不设页数目标、不放宽机械/内容门禁。

## 复现与修复

1. 原blank分支总是fill空串，纯下划线及带underline格式的空白写作行也被抹掉。新helper仅对可信manifest action=blank且有answer_space_for、源段全部为空白/_/全角＿、仅含安全文本runs时保留原段及其源下划线/underline。含字、答案、其他可见符号或复杂非文本节点不保留，仍用原空串分支；不新造作答线或公开atom。
2. 同叶题题干与选项原本没有可维护的有限keepNext关系。依据既有semantic_components及selector_aliases，仅question_stem/option、同源owner且同公开leaf、原始直接邻接body段可形成最多8段链；最后选项显式keepNext=0。table、blank/exclude、材料、复合heading、owner/leaf变化及硬分页均断链。在删除exclude段之前处理，防止删除后错误跨过边界。公共题干、字体、纸张、atoms和编号规则不改。

根任务给出的q13安全metadata中，第二小题q13_2的stem与A/B/C选项均映射同公开leaf q11.4，属于此范围；q13复合heading不参与跨leaf链。

Bug检索已执行，读取相关既有BUG-20261016-001（旧特定源回填format/keepNext）及BUG-20261018-011（作答行数冻结）。本次是生产native renderer缺少对应结构处理，不把旧修复当当前验收。

## 测试

`before.log`保留真实render接口失败复现：3测试中4个断言失败，原作答线为空且题干选项没有keepNext。

```sh
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_native_leaf_pagination tests.test_native_structural_layout tests.test_native_public_renderer tests.test_native_answer_space tests.test_native_group_projection tests.test_native_table_layout tests.test_native_generated -v
.venv/bin/python tools/check_code_lines.py
```

修后36项PASS，无跳过，见after.log；200行门禁PASS。覆盖真实DOCX renderer保留安全marks/underline、清除答案文字、同leaf题干/选项；table/空白/exclude/材料/heading/owner/leaf/硬分页/缺语义证据/过长链均不连接；terminal截断既有keepNext；除keepNext外XML几何/文字相同；公开atoms/图片/作答行数既有守卫回归保持。

## 未做

本代理未发模型、改实时DB/worker、重启、触发真实生成或自行重渲染用户产物。根任务将基于已保存结果离线验证源writing lines及q13分页；本报告不替代实际PDF、页数门禁、页面或视觉验收，不声明3页目标或最终学生卷通过。

## 根任务本地实际产物对照

root已通过同job生产renderer离线重渲染`acceptance-runs/dev11-real-v2-continuation-20261020/render-structural/student.pdf`：第11题作答下划线恢复；q13第二小题及选项整体移下一页，不再题干选项分离。DOCX及page-1/page-2 PNG同目录。该对照仅开发QA；产物仍2页，未放宽3页门禁或声明正式视觉验收。分别登记BUG-20261020-012与013。

## BUG-012混源标签遗漏的窄扩

root复核发现q14的p53/p54虽有answer_space_for，源77字符含74条下划线及3个标签字符，纯段谓词仍导致整条作答线清空。mixed-rule-before.log保留该失败。保留纯marks快路径，混源但有原下划线时仅逐安全text节点保留原下划线及原空白，全部源文字、数字、圈号和其它符号删除，不按文字长度补空格，run原样式/pPr不变；混文字而无下划线仍全清空（包含q19 p128/p130类情况）。不改源、候选、frame helper或native_generated。最终38项针对PASS/200行PASS，见mixed-rule-after.log；混源真实产物由root重渲染复核，本代理未生成或写DB。沿原BUG-012追加事件，Notion留root重新同步。
