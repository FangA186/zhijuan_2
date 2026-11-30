# DEV-24 主要版式策略验证

2026-10-29；用户已明确批准题目/分值/选项/图片/答题区完整，纸张/分栏/主要布局保留，允许有限字体/间距/换行/分页差异。

新锁版默认major_layout_v1，显式exact_layout_v1和历史无策略快照继续严格；策略冻结在锁版和生成任务里，事务准入与渲染核验一致。新建native任务及复用蓝图生成采用major。既有任务不覆盖、不重发。

代码：reference_layout/fidelity_policy.py、native_pdf_gate.py；workbench/layout_workflow.py、layout_admission.py、native_generated.py、native_template_workflow.py、native_effective_slot.py、plan_resume_guard.py、reference_layout_pdf_check.py、reference_layout_integrity.py；API锁版模型、路由及任务准入。规则见 docs/decisions/2026-10-29-major-layout-fidelity.md 和 contracts/layout-fidelity.yaml。

49项定向测试通过（tests.log）：分页容差、纸张变化拒绝、缺字失图拒绝、出界拒绝、旧策略、未知策略、生成调用链、锁版schema、复用蓝图、原生内容完整性。

真实本地合成渲染产出synthetic.docx/pdf及synthetic-report.json；机械检查PASS，报告保持REVIEW/accepted=false。已查看synthetic.png，单页中文公开题面正常，无乱码或裁切。此样本只有一句合成题面，不代表实际15页61题或复杂图片版式验收。

失败尝试：新增fidelity_policy参数后旧mock调用断言失败，更新断言以检查明确exact策略后通过；测试命令曾引用不存在的test_native_effective_slot模块，后改为实际调用方用例，没有将缺失测试计为通过。

代码行数门禁0超限。未调用计费模型，未改当前业务会话或锁版状态，未清理scheduler，API/Worker未重启。浏览器未验证；实际业务卷生成与主要布局视觉验收未完成。当前会话native内容绑定错误不因90%目标自动放行。

追加参考区域字号容差回归：6项策略测试通过，含新增的11pt参考字号对12pt实际字号放行、缺字仍拒绝用例。与前述49项合计50个不同测试通过。
