# DEV-24：实际英语整卷生成与下载

时间：2026-10-29；本地 main / 5dca92dbc0623998aae37f8bffeb4d013e104879。工作区已有大量未提交修改，本轮未提交、未推送。

## 当前结果

当前业务会话 `3891e753-233a-55ef-839d-3e152352f245`，generation job `b1668ba0-118d-4979-bf20-efa4e7f1eabc`。实际DeepSeek Harness生成19单元、61叶题、100分，学生Word/PDF及独立教师听力稿Word/PDF已登记READY。最终状态session version 65 / workflow completed。学生PDF 9页、教师听力稿PDF 7页。文件生成/可下载链路PASS；教学审核、答案正确性、发布审批仍REVIEW/NOT_RUN。

## 真实链路及卡点处理

1. 重新完成需求理解与确认；仅新增native-binding行政消息不再意外使已确认需求失效，真正用户需求变更仍失效。
2. 使用已保存的321段绑定候选本地校验，补充源编号证明的嵌入空格与共享字母库表达；正式绑定job `b57558c6-8c55-49b4-86a3-6612d91b3064` COMPLETED。
3. 原规划dsh已经终态完成；读取其同一运行结果，验证蓝图后入库，没有盲重跑。修复turn/end等待与业务事件映射、并发回执版本冲突。
4. 学生模式增加独立listening_material角色和私有教师朗读稿存储；学生candidate保持public，学生产物与教师稿分开。
5. 第一次出卷发现本地派发前失败，先取证再恢复；缺少run_id本身不再算未派发证明。其他8个RECONCILING和2个PAUSED历史任务状态/usage未修改。
6. 19单元首轮完成后，发现短文中自带圈号和实际编号空格重复；仅修订第15—17单元，其余保留。又发现第60题translation任务被生成成比较题；只修订第18单元，最终明确为翻译、引用句确实在新材料中。
7. 逐页检查发现源Word后附“试卷分析”错误绑定为学生题面。最终渲染独立核验唯一分析边界、全部叶题在此前覆盖、其后无选项/图片，排除附录和其生成占位内容；卷首及分区元数据按冻结事实恢复。冻结任务和原模型结果保留。
8. 修复a.m.等缩写误伤选项前缀、完形题号遗漏；把源Word完全页外的图片转为同段内联，不删除图片、不放宽PDF失图检查。
9. 最后两次仅本地重建文件，旧文件标STALE保留；没有重出整卷。当前教师听力文件标签不再误写“历史排版”。

## 产物和机械检查

- `deliverables/学生试卷.docx` / `学生试卷.pdf`：公开学生卷。
- `deliverables/教师听力稿.docx` / `教师听力稿.pdf`：教师配套材料，不含学生答案核验结论。
- `fit-report.json`：major_layout_v1，mechanical_pdf_validation PASS。源学生部分基准10页，生成9页，符合有限分页；纸张/分栏不变，11个图片实例可见，未报缺字、页外图文或固定表格裁切。
- `downloads.json`：4个真实文件端点均HTTP200，记录Content-Type、长度和SHA256。
- 浏览器实际点击学生PDF/Word下载，分别落在Downloads的“学生试卷 (23).pdf”和“学生试卷 (19).docx”，字节与服务端附件一致。
- `pages/`：逐页栅格图及总览。人工视觉检查9页学生卷、7页听力稿无可见乱码/文字重叠/丢图；保留原有跨页表格与答题留白。未做WPS/微软Word人工打开验收，Word由实际LibreOffice转换为上述PDF。
- 当前翻译题明确，卷首分区分数保留；不是所有题目学术正确性的签收。

## 浏览器验证

环境：localhost:3002，API8000，IAB真实浏览器。教师视图刷新后恢复同一会话、自动进入检查与导出。预览按钮打开PDF.js，显示9页；学生Word/PDF下载按钮实际工作。审核员视图切换后文件入口仍可查看，未触发任何生成操作；不以此声明服务端RBAC已完成。

页面教师材料文案已核对。桌面和窄窗口均检查下载控件可见可点；工具请求390宽度，但实际DOM报告innerWidth=582、scrollWidth=582，因此记录为582宽窄屏，**390断点未获有效实测**。进度栏维持横向滚动。控制台error记录为空。证据：`pdf-preview.jpg`、`downloads-narrow.jpg`、`downloads-desktop.jpg`。

## 回归

- `final-regression.log`：54 passed，9 subtests passed。
- `runtime-render-regression.log`：48 passed，24 subtests passed（含9个与上组重复测试，不相加宣称独立测试总数）。
- 早期`pytest.log`69 passed、15 subtests；只作为当时检查点证据。
- `web-build.log`：TypeScript/Vite构建通过，有既有chunk大于500KB提示。
- 200物理行门禁：0超限。
- 未运行全量1975项旧套件；不沿用之前agent的无新增失败结论。

## 边界和后续

交付为可下载的**学生卷草稿**。答案、盲解、教学准确性、正式发布未执行；教师应结合独立听力稿复核后使用。原绑定的语义质量并未全面解决：本次增加了来源证明的渲染纠正，旧公开candidate及实时生成预览仍保留原组件结构，下载的最终文件才是经过学生边界处理的版本。不能将本卷PASS扩展为任意附件或全框架迁移验收。

BUG-20261029-001至006均保存本地记录并经Notion写入/回读。实现决策：`docs/decisions/2026-10-29-embedded-gaps-and-listening-materials.md`。本次无清库、无Git提交/推送、无发布、未重发历史UNKNOWN运行。

工程记录：产品任务DONE要求独立reviewer，当前没有独立签收，DEV-24维持IN_PROGRESS。首次finish在解析Markdown验收引用时报错；未修改门禁或伪造独立审核，恢复据实进度后重跑记录检查。
