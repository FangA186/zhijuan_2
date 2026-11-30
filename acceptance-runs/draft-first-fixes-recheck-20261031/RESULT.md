# DEV-25 F1–F5 修复独立复验

日期：2026-10-31（Asia/Shanghai）。结论：原始5个最小复现均已改变为预期结果，但F3邻近合法结构仍会漏整题，暂不整体签收。

本轮独立运行现有测试、原审查脚本的副本和扩展用例；未改业务代码、未写业务库、未迁移、未调用模型、未重发95d6任务。所有证据保存在本目录，不覆盖此前审查证据。

## 逐项结果

| 项目 | 本轮结果 | 实际证据 |
| --- | --- | --- |
| F1 地区 | 原缺陷通过 | _values使用真实地区文字＋合法教材替身可返回610000/610300及目录版本。原脚本传curriculum=None现在改报缺教材，不是地区错误；不能仅凭报错变化宣称通过，因此补了完整_values成功测试。extended.json |
| F2 幂等键 | 原缺陷通过 | 同一hook实例、相同ASK、两次模拟response lost，operation_id完全相同。retry-reproduction.json；仅证明客户端重放ID，不等于隔离库端到端只创建1任务已经重验 |
| F3 答题卡子题 | 原复现通过，扩展不通过 | 直接根section下的q1→两个subquestion均有编号；但共享材料下题目、嵌套section下题目全部漏掉。reproduction.json/extended.json |
| F4 独立评分 | 原缺陷通过 | 实际确认版DOCX含“书写评价（2分）”。reproduction.json |
| F5 书签 | 原缺陷通过 | manifest与DOCX实际书签同为draft_e0417928efb829deba05，真实OOXML中存在。PDF页面坐标null仍未完成，不与此结论混用 |

## 剩余阻断：F3-R1（P1）

路径：services/draft_first/render_student.py::answer_sheet_docx，当前约69–77行。

现实现只枚举roots(content)，再找每个root的直接question子节点。PaperContent合法结构允许：

```text
section → shared_material → question → option/answer_space
section → section → question → option/answer_space
```

这两种结构均通过validate_paper，但answer_sheet_docx遍历不到question，实际导出只含标题、状态、时长和用途，题号/选项/作答区全部缺失。代码未报错，仍可被当作成功文件交付，必须修复。

独立复现输出：
- answer-sheet-shared_material.docx：合法阅读材料题组，导出遗漏第1题与选项。
- answer-sheet-section.docx：合法嵌套section，导出遗漏第1题与选项。
- extended.json：两组valid_paper=true、question_present=false、option_present=false。

### 修复方向与验收条件

按语义树的稳定顺序递归发现所有可作答题，不依赖题目一定是根section直接子级。section/shared_material是容器，应穿透；question/subquestion按作答层级分别生成，避免父子重复作答区。每个子题的选项只属于它，不汇入兄弟题。

至少覆盖：普通题、根section下复合题、共享材料下多题、两级section、跨section多题、共享题组中的复合题。生成answer-slot清单，并比对所有应作答question/subquestion ID；输出遗漏应明确失败，不能产生READY空答题卡。补图片/评分独立栏场景，避免修遍历时丢资产或重复独立项。

只增加“共享材料的一层”特例不足以解决通用嵌套；不要通过限制合法PaperContent树结构来掩盖渲染遗漏。

## 测试与部署边界

- backend.log：36 tests OK，真实重跑，不读取.env，无模型调用。
- frontend.log：5 tests passed；build.log：tsc＋vite成功，既有chunk大小提示。
- 200行检查：0 maintained files exceed 200 lines。
- 当前本机8000 OpenAPI仍无draft-mode/draft-jobs；当前配置数据库仍无draft_first_sessions（runtime.json）。未自行执行迁移或重启新代码，因此浏览器全流程仍无法在现有业务环境验收。
- 本轮没有重跑一次性隔离Postgres的3项集成测试，没有真实模型整卷，没有真实Word/PDF逐页视觉验收，不冒称这些已通过。

## 重跑命令

```bash
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL= .venv/bin/python -m unittest tests.test_draft_content tests.test_draft_scoring tests.test_independent_scoring_legacy tests.test_draft_worker tests.test_draft_render tests.test_draft_review_fixes
node --test tests/frontend_draft_guidance.test.mjs tests/frontend_draft_panels.test.mjs
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL= PYTHONPATH=. .venv/bin/python acceptance-runs/draft-first-fixes-recheck-20261031/reproduce.py
node acceptance-runs/draft-first-fixes-recheck-20261031/retry-probe.mjs
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL= PYTHONPATH=. .venv/bin/python acceptance-runs/draft-first-fixes-recheck-20261031/extended.py
npm --prefix apps/web run build
```

下一步：修复F3-R1并新增覆盖完整层级的渲染用例，然后在获准的隔离/验收环境部署新服务与迁移，进行真实浏览器和文件验收。现阶段可签“4个原缺陷复验通过，F3局部通过”，不能签完整P0–P4或产品完成。
