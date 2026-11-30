# DEV-11 原生学生卷链路回归（2026-10-18）

本报告是隔离离线组件与真实 LibreOffice 转换证据，不是网页或真实 Hermes 成卷验收。

## 改变与证据

- `requirements-runtime.lock` 正式锁定当前实际安装的 `pypdfium2==5.0.0`。
- `native_baseline.student_source_package` 经实际隔离 `docx_to_pdf` 转换；合成原件含学生双栏、表格、图片及独立答案节，排除答案段后获取学生页基线。生成 PDF 同样真实转换。
- 原生 PDF 机械门禁覆盖学生基线页数与尺寸、空页、实际文字缺失（含重复字符数量）、图片遗漏、文字及图片越物理页界。新增图片越界拒绝。内部裁切、重叠与语义审核仍明确 `REVIEW`，不能将机械通过当作逐页视觉通过。
- 导出前使用既有 `_matches_slot` 和 `_question_score` 复核候选题与冻结计划；单题题型、分值、顺序、section/template 身份篡改及材料组子题分值交换被拒绝进入渲染。记录 `BUG-20261018-002`。
- fullflow 测试显式替换存储构造，`ZHIJUAN_SKIP_DOTENV=1` 下无需数据库配置。模型返回是测试夹具；只调用 `student_author`，标准答案、solver/reviewer 均未调用。

## 实际检查

- `native-tests.log`：34 项通过，包含真实 soffice 的 `test_student_native_flow`、原生公开渲染、图形资产、模板工作流、生成导出门禁。
- `pdf-gate-tests.log`：新增缺图测试后 5 项真实 PDF 对象门禁通过。
- `tests.log`：36 项批次中 35 项通过，教师听力稿单项转换出现一次无合法 PDF 输出；`listening-retry.log` 原命令单项重试通过（1 项）。此前同组生成渲染两项也已通过；保留失败日志，不归为学生原生功能通过证据。
- 200 行门禁：0 maintained files exceed 200 lines。
- `tiny-student.docx` / `tiny-student.pdf` / `flow-result.json` 是合成两题公开夹具产物，不含原共享材料、原答案；Word 保持可编辑表格、双栏和可信新图。不是上传真实卷或真实模型产物。

## 范围与遗留

学生公开投影、分值整数、未知检查不默认通过、无答案生成与无自动发布边界按本轮断言符合。未触发任何计费模型、数据库写入或公共进程重启。

实际上传 Word 的完整语义绑定和真实网页任务仍待主链验收；本轮未以旧固定 20 题、固定 body 索引或 SHA 白名单代替它。未验证内部裁切、页内重叠、图题分离及桌面/窄屏浏览器，DEV-11 仍 IN_PROGRESS。

Bug 记录需要 Notion 同步及回读；本子任务未写 Notion，交由主任务汇总。主任务负责影响/交接、任务记录与 finish 门禁。
