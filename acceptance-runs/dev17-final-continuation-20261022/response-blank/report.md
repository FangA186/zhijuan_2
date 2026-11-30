# 表格作答空标记的原版式呈现

只修纯排版，不改candidate、public、分值、蓝图或既有图资产。无模型/数据库/Git操作，未重启服务。

## 当前失败与修复前复现

只读核对当前参考源和first-completed-student.docx：xml-p157处源表格仅1个圈号结构标记（U+2460），新public为4个下划线，源/新字号同为12pt。窄列把4下划线排成多行，撑高整表。现有preserve_source_answer_rule只处理action=blank，而此处是replace/response_blank，原路径不会保留圈号。

先写测试并运行：4项中正例FAIL（实际`____`，期望`①`），新helper导入ERROR，另外两项PASS；之后实现修复。该结果为本轮工具输出摘录，不冒充原始失败日志。

## 有限呈现规则与公共原子闭包

- 原manifest验证仍先核source hash、node hash与结构绑定；semantic_components来自冻结语义profile。
- 只允许原表格内、replace、无图片、单一string selector、冻结role=response_blank且有table_coordinates的part。
- 源part去空白后必须恰好一个圈号U+2460..U+2473；generated必须只有横/全角下划线和有限横向空白，至少有下划线。正文、混合下划线文字、显式生成圈号、普通table_cell/question_stem、图片、body段落均不变。
- `render_part`仍先按原selector消费原public atom一次，完整闭包和双射集合检查保持。只在最终Word呈现时，用源已确认的单圈号表达同一“学生尚未填写的作答空位”。不改candidate、公有atom值或hash，也不重新绑定或跳过任何atom。
- 同一可信response_blank语义检查对`____`和`①`均接受；两者均无实质题干或答案。只有已冻结源圈号可恢复，不凭空造编号。
- 审计记录paragraph_id/selector、源/生成/呈现文本SHA256、固定呈现来源、empty-placeholder等价类别以及public_atom_consumed_once。没有在报告写原题正文。
- 字号、单元格宽度、行高和paragraph topology不改；恢复源一个字符后避免机械4字符折行。未改PDF gate，后续仍用真实DOCX/PDF检查完整性。

## 验证及边界

tests.log中23项隔离测试PASS，无跳过；覆盖真实生产renderer接线、12pt保持、public对象未变、审计hash、public多余atom仍拒绝、上述负例及既有blank/原生渲染回归。200行门禁PASS。

root/visual_prep将继续对45题真实新文件整体重建与逐页核对；本报告不宣称表格页归属或原版式视觉已经通过。
