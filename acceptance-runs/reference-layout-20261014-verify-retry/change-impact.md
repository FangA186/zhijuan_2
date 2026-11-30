# 变更影响记录 · DEV-11 修复轮（OCR 合并与句尾截断）

任务 ID / 功能 ID：DEV-11（Bug：BUG-20261014-008）
实际分支、HEAD、未提交修改：`main` @ `5dca92db`；工作区保留全部未提交/未跟踪内容，本轮未提交/未推送。
本次要改变的用户行为：上传图片参考卷时，被颜色过滤抑制的印刷行（如原图14的 q12/q13 综合学习块）进入候选与教师私有复原预览；复原预览中行尾文字不再被渲染丢弃（字号在超出行框宽度时按上限收敛并报 PREVIEW_FONT_SIZE_SHRUNK）。
本次明确不改变的行为：锁定/成卷规则、学生路径隔离（raw OCR 恢复行仅存在于教师私有 PREVIEW）、纸张尺寸未知处理、命题/生成流程、适配次数上限；版式输出恒为 PREVIEW、accepted=false。

## 实际影响
- 直接修改的模块与文件：新增 `services/reference_layout/ocr_rows.py`；修改 `services/reference_layout/image_vision.py`（接入合并、元素带 `ocr_row_source`）、`services/workbench/reference_layout_preview.py`（宽度上限字号）；账本 `progress/extra-tasks.yaml`（DEV-11 target_files 通配改具体目录）、`progress/work.yaml`、`progress/bugs/BUG-20261014-008.yaml`。
- 调用方、共享 schema、依赖和依赖方：`assemble._image_layout` 是 `extract_image_candidates` 唯一调用方；合并只在 image_vision 内部发生，`ocr_rows` 无外部消费者；预览字号仅影响 source_restore 预览路径（`render_source_restore_element` 的 `font_size_px` 分支），不影响学生成卷的 estimate/overflow 判定与 DOCX 原包复用路径。
- 新增/删除/重命名路径，脚本未映射内容：验收证据新目录 `acceptance-runs/reference-layout-20261014/fix-20261014-ocrmerge/`、`acceptance-runs/reference-layout-20261014-verify-retry/`。
- 数据迁移、兼容、模型/Skill/工具权限、成本影响：无迁移；提取仍为本地 macOS Vision，未新增模型调用或费用；候选区域数量增加（98/92/31）使候选校正列表更长，属预期。
- 应保持的回归行为及编号：BUG-20261014-008 的原始症状（默认单栏丢弃版式）继续由既定方案处理；已有 23 题与旧 11 页文件保留不变。

## 验证计划与执行结果
| 组/用例 | 为什么要跑 | 实际命令/版本 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| 合并单元行为（补插/去重/置信度门控/越界钳制） | 新逻辑的合成直测 | `unittest tests.test_reference_layout_extract` | PASS（30 项合计 OK） | tests 输出 |
| 真实三图端到端 | 合并与字号修复的实际效果 | 本地 Vision + render_reference_template（/tmp/validate-fix.py） | 14图 q12/q13 恢复且配对正确；缺字 537→0（页2 余 1 字经目视证实为提取伪缺陷） | fix-20261014-ocrmerge/validation-summary.json |
| 目视渲染 | 证实句尾完整、非纯框/半字 | QuickLook 栅格化 page2/page3 | 此前被截尾巴全部在位 | fix-20261014-ocrmerge/visual-page*.png |
| 行数门禁 | 自有代码单文件 ≤200 行 | `tools/check_code_lines.py` | 0 超限 | 命令输出 |
| 真实浏览器全链路 | 失败→重试→候选→页序→持久→预览 | In-app Browser 1440/390 双档 | job COMPLETED、页序建议含约第12题、PREVIEW+未校准提示、刷新持久、控制台 0 错误 | reference-layout-20261014-verify-retry/report.md |
| 预览接口内容核验 | q12 块与句尾在服务端产物中 | 会话绑定教师私有预览 GET | page2 含初中/朝花夕拾，page3 含拉煤/期） | report.md 第 6 步 |

## 决策与恢复
批准变更记录：DEV-11 方案与 2026-10-14 交接授权（只验方案内功能，不重做 23 题、不计费测试）。
失败后的恢复步骤/不可逆影响：改动均为工作区未提交文件，可按文件回退；无数据迁移与不可逆影响。
尚未确认的风险和下一动作：estimate_width 对真实字体步进的近似靠 0.92 边际吸收，极端字符组合若再现丢字会以 PREVIEW_RENDER_DRIFT 报告（不掩盖）；三格式样本、23 题按区填入、锁定成卷与最终纸型（用户确认）仍待做。
