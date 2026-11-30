# DEV-11 原生表格固定行高修复

OFFLINE_PASS。当前真实源只读：11个exact行高，全部283twips；内存应用新helper后exact为0。

既有native-word-v6审计明确记录该源缺陷，历史native_fill曾将exact改为atLeast。正式native_public路径遗漏了此步骤。本次新增通用helper，仅对已有行高元素改变hRule，原val保留为最小高度；表宽、网格、合并、单元格边距、正文和字号不改变。允许内容自然撑高，不裁字或缩字。

成功及溢出报告记录native-table-minimum-height.v1、行号和原最小高度。PDF页数、缺字、页面边界、图片数等门禁保持不变，布局改变仍需实际转换与逐页核对。

26项定向测试通过，详见tests.log；XML结构除行高规则外相等，长正文完整保留，既有40twips最小值及grid/merge保持，PDF缺字guard继续拒绝。200行门禁通过。真实最终PDF与页面由主任务继续验收，不据此声明最终卷完成。

BUG-20261020-001。无模型调用、无运行时数据写入、无重启。

实际隔离转换补证：使用现有docx_to_pdf对合成40twips最小行高、长英文正文表格进行真实LibreOffice转换，原validate_native_pdf为PASS、errors=[]、1页。此为合成容纳回归，不代表真实学生卷视觉验收。
