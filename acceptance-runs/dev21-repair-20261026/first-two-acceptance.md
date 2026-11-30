# DEV-21 地理、九数当前交付检查

2026-10-26，本机 http://localhost:3002，教师视图；地理会话v36、九数v39。保存题面和蓝图，文件阶段单独重建；旧文件、旧运行、UNKNOWN费用记录保留。

| 组 | 技术检查 | 逐页版面 | 网页预览、下载、刷新 | 教学审批 |
|---|---|---|---|---|
| 地理 | PASS | PASS，8页 | PASS，桌面和390×844 | REVIEW，学生题面模式未执行答案与盲解 |
| 九数 | PASS | PASS，3张横向纸面/6个逻辑页 | PASS，桌面和390×844 | REVIEW，学生题面模式未执行答案与盲解 |

产物位于 deliverables/dev21-six-papers-20261026/，复制自真实网页下载且与当前READY文件及渲染报告版本一致。技术PASS不代表教学签字或远程生产环境认证。

## 实际检查

- 原件身份仍对应冻结矩阵；源题区、原字体/图框、分栏、分页与答题空白保留；未改为规范排版。
- 地理全部8页此前逐页对照，最终页脚修复后全页差异仅在底部标题/页码。最终8页页脚逐项查看，1至8页完整，页6题33标题未截断。geo-footer-only-diff.json证明正文未发生新变化；不是用差异工具替代首次逐页检查。
- 九数最终3页实际打开查看，包括坐标题选项、圆符号相邻汉字、统计图、分值和逻辑页码1至6。第11题D项放大确认为140°，无重复答案（math9-q11-check.png）；第16题方框为待填写运算符，负根使用横线。
- 两组Word经本机相同渲染器转出后与当前PDF逐页像素一致；页图在geo-footer-final-pages和math9-footer-final-pages。可编辑Word没有改成整页截图。
- 真实网页依次点击当前Word/PDF预览、下载、刷新。发现Word预览误选同任务旧PDF的404，已修复当前配套选择并重启API后复测，实际预览恢复。
- 390×844下预览关闭/下载按钮可达，页面可滚动；下载内容与当前文件完全一致；恢复桌面尺寸。
- 审核员视图展开文件重建及绑定校正后按钮禁用并说明仅教师可操作，恢复教师视图。此为本机角色视图检查，不冒充远程身份权限认证。
- 最终窗口网络177条响应/事件无非取消失败、无HTTP>=400；控制台warn/error为空。见first-two-browser-network.json、first-two-browser-console.json。

## 证据

- geo-live-files.json / math9-live-files.json：当前READY和历史STALE文件及下载比对。
- geo-live-render-report.json / math9-live-render-report.json：当前服务端校验结果、原件绑定与空间检查。
- geo-footer-page-equivalence.json / math9-footer-page-equivalence.json：Word/PDF逐页一致。
- geo-word-preview-desktop.png / math9-word-preview-desktop.png：当前Word预览。
- geo-final-390.png / math9-final-390.png：真实窄屏PDF预览。
- current-preview-tests.log：16项测试、11子测试通过；two-paper-complete-tests.log：431项测试、122子测试通过（预览修复前的完整回归）。

剩余四组继续实施；本文不声明六组完成、95%成功率、教学审批完成或已公开上线。

## Superseding finding, 2026-10-26
The original geography visual acceptance is reopened: current source inspection found explicit `w:b w:val="0"` was converted to bold in 83 replaced paragraphs. See `first-two-font-weight-impact.json` and `explicit-font-weight-bug-search.json`. The defect is fixed locally and the new geography render succeeds, but its live replacement and renewed visual/browser verification remain pending. The existing geography deliverables are retained as prior versions, not current final approval. Math9 has no such replaced paragraphs; its established release is unaffected by this specific finding.

## Geography font-correct release verified (v38)
The reopened font issue is now resolved for geography. Current Word `7800594d-f34e-5035-830a-ee3b0d27848e` and PDF `c191f07d-7ef5-56ba-9e05-fa5bbe04c96d` were generated through the actual website from retained questions. All 8 font-correct pages were visually inspected (`geo-font-final-pages/1.png` through `8.png`) and equal the current downloaded PDF pages. Re-rendered Word is pixel-identical on all 8 pages (`geo-font-page-equivalence.json`). Desktop Word preview, 390-pixel PDF preview, downloads and refresh retain v38/current file IDs. Network and console checks have no errors (`geo-font-browser-network.json`, `geo-font-browser-console.json`). Screenshots: `geo-font-word-desktop.png`, `geo-font-pdf-390.png`.
The delivery folder contains the new files; previous v36 files remain under `prior-versions/geography-v36/`. Technical/visual/browser scope restored to PASS. Teaching approval remains REVIEW; no answer/blind-solve claim is made.
