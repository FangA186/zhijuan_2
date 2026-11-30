# 前端候选独立静态检查：NEEDS WORK

日期：2026-10-09。基于前端报告所声明的冻结候选。没有浏览器操作、HTTP写入或模型调用；不声明APP-E2E。

## 已运行复现

执行 `node acceptance-runs/dev-08/ai-template-editor-20261009/astra/frontend-structure-probe.mjs`：

- UI-S01：跨大题移动关联材料的题组，`moveQuestion`为材料生成新ID，但复制的内部block保留原ID，原材料仍在旧大题。因此整个document出现重复block ID，违反后端稳定ID唯一约束，无法正常保存。
- UI-S02：`splitQuestion`将父题直接替换成children，丢失父题blocks（可能是公共题干/说明/来源内容）和material_ids，子题也没有继承关联。现有单测只做空父题的merge后split，未覆盖原件已有父题内容。

初始输出留在 `frontend-structure-initial.json`；修复不得覆写这份失败。

## 静态交互缺口（待实际浏览器核对）

- 默认所有题目都展示选择框、题型、分值、移动目标、删除、材料操作，偏离计划“平时只显示卷面内容，选中后属性工具”。已请求收起到当前题属性区。
- 来源定位只setAnchor，没有展开默认收起的原件对照。内容块来源入口仅group-hover可见，image/table分支缺定位入口；需键盘和窄屏可达。
- 大题属性/操作条未换行，需390px验证。

已将以上证据直接发给前端Luna，并通知root。后端及部署完成前不以mock替代实际浏览器通过。

## 定向修复复验

2026-10-09：原独立probe复验输出 `frontend-structure-regression.json`：移动后重复block ID为空；拆组父级说明仍在，子题继承原材料及提升后的公共说明材料。UI-S01/02在该探针范围修复；HTTP保存/浏览器操作仍待验。源码同时改为题号选择后显示题属性、来源按钮常规可达并支持图/表、定位时展开原件。

新增静态路径问题已通知开发者：

- UI-S03：原件完整性 required 同时包含 page_preview、document_pdf和original带分页的三套key。同一13页可能要求39个key分别加载，未按物理原件页去重。
- UI-S04：表格“完成编辑”按钮设置editing=false后，click冒泡到外层又设置true，无法退出。应阻止该按钮冒泡或收窄进入编辑的点击范围。
