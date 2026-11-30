# DEV-11 实施检查点

用户授权：实施docs/plans/2026-10-14-reference-layout-fidelity.md，仅计划内测试。GPT-6-Luna开发；当前主对话无法运行中切模型，已告知用户由独立GPT-6-Astra代理负责验收。用户随后明确先按原图比例复原预览，物理纸型稍后确认。

## 分工
- layout_extract_luna：services/reference_layout、source_bundle、Vision Swift工具，真实源图OCR/方向/坐标/框线；不得假定纸型或物理分页。
- layout_render_luna：shared renderer/blank/generated直接调用方、job冻结版式fingerprint；仅锁定才最终渲染，PREVIEW可原图比例。
- layout_workbench_luna：API/JSON原子状态/异步job/UI、局部有界overflow适配。
- layout_acceptance_astra：已制定独立矩阵，开发稳定后再启动最终审查。
根代理协调/真实浏览器和重载/记录，不发新计费模型，不改已有23题。

## 真实样本
会话bc1153eb-9fb8-5cdd-aad7-cf849c598478，template8dd8d078-b4b3-4c22-a2b4-f8b2721ced1c，旧23题已完成；旧11页版式用户判不合格。源图只读下载/tmp/reference-layout-input/。根视觉核对13、14应逆时针90度，15原本正向；内容顺序13→14→15；双栏不能自动当两张物理页。原卷主编号1–21、q12/q17含子问，展开23叶，不能把新全局1–23直接当源题号。

## 当前状态与拒收点
原始轻量提取没有坐标；初版模块只有review_required拒绝，已要求继续实现真实定位。现有候选LibreOffice预览3页保持相对比例，但全页OCR虚线框仅是定位调试图，根代理已明确不接受为复原预览。正在补原件文字/字号/框线可见的私有对照复原预览；最终学生模板仍禁止复制原题答案/批注。
DOCX原包复用、区域校正可操作性、实际23子题映射和有限适配闭环均须验收，不能仅给接口占位或所有锁定都拒绝。物理尺寸不明不应阻止比例PREVIEW，但最终LOCKED需用户确认。

## 记录
DEV-11已登记extra-tasks/work，BUG-20261014-008 OPEN，DEV-034决策与change-impact已写。没有服务重启/当前业务DB写入/付费模型调用；子代理会在私有TemplateFileStore保存本地派生预览文件。
