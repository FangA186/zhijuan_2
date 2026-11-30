# 参考版式与真实新建入口交接

## 当前结果

2026-11-02完成两层验证：原目标v6内容保持不变的F1–F5修复；以及用户实际“新建→上传→教材范围→初稿→修改→评分→版式→确认→六文件”的页面流程。

- 原目标：`7d194647-93a7-559a-8f5c-3d53af3c348d`，内容6/评分9/布局3/绑定3；文件目录 `deliverables/reference-layout-20261102/final-v3/`。
- 从零验收：`1c790b30-3ada-5f30-89aa-832de4976bea`，内容3/评分4/布局2/绑定3；最终任务 `c0760e20-2432-475c-9181-085fbbd53b71`，六文件READY，目录 `deliverables/new-session-entry-20261102/final-layout-v2/`。
- 用户原阻塞会话：`293cd7f0-639e-55cb-bf75-a14b8f6b95d0`已通过页面显式切换；文件/消息/参考结构/教材范围未丢，旧CANCELLED任务未重发。

## 修复要点

真实原Word容器绑定、完整公开内容投影、无分值契约、明确来源失败状态、字体及分节、版本/失效/答案缓存已接通。

新建HTTP入口原子初始化draft-first，历史不批量升级；旧题型别名统一，未知mixed仍明确拒绝；需求修复最多三次。新增真实作答行/作文行数检查、源自动编号隔离、嵌套独立评分单列、过期预览提示及无分值不显示0分。模型402/TRANSPORT优先作为服务失败分类，不进入空输出格式修复。

当前renderer：`draft-containers-20261102.6`。已重载空闲本机API/worker，未动历史UNKNOWN、broker、scheduler及其他隔离环境。

## 证据

- `acceptance-runs/draft-reference-layout-production-20261102/REPORT.md`：F1–F5及L01–L17矩阵、原v6保护证据。
- `acceptance-runs/new-session-entry-20261102/REPORT.md`：从零实际页面路径、失败与修复过程、最终六文件和WPS。
- 最后回归223 passed +45 subtests；4 skipped不计通过。隔离DB8 passed，前端9 passed，构建和200行门禁通过。
- WPS新卷Word5/5/7页，PDF5/6/9页；分别记录兼容分页差异。

## 边界及后续

软件链路已验证；验收样卷教学评价保留REVIEW，难度覆盖、开放题和教师答案需客户教学终审。未提交或推送，DEV-25整体产品任务仍IN_PROGRESS，不把局部验证冒充生产权限/所有学科/所有模板签收。下一步应独立复验当前真实页面与样卷，并按确认的文件清单再决定Git提交。
