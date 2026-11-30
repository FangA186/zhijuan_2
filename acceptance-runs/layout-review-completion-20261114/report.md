# DEV-25 打印排版闭环续接验证

2026-11-14；HEAD `5dca92dbc0623998aae37f8bffeb4d013e104879`，main；大量既有未提交改动全部保留，本轮未提交/推送。

结论：本轮实现修复及定向验证通过；真实整卷视觉验收仍 FAIL/REVIEW，不能宣称整任务完成或 APP-E2E 通过。

## 当前已验证

- 接手独立两项失败已复现并修复，失败证据 `before-tests.log`、`before-build.log` 保留。
- 版式两轮/UNKNOWN/白名单/审计/新建门禁定向回归；PDF缺符号/错序负例与源分栏几何，见本目录日志。
- 独立 PostgreSQL 容器 localhost:55439，独立 layout_test 库（无worker连接），仅本库应用现有 003–012 SQL。续修幂等/候选冲突/一次outbox/新建绕过/迟到取消真实事务通过。
- 原集成测试曾遗漏把artifact任务置RUNNING，触发既有安全门禁；修正夹具模拟真实worker进入运行态，未放宽生产门禁；原失败 `postgres-baseline.log` 保留。
- 实际当前27题旧映射无模型重建6页，所有节点/标题/符号/图片数量/纸张分栏机械PASS；`offline-quality.json`。服务器缺宋体/楷体/黑体的替代字体提示保留，WPS/整体视觉另验。
- Chrome隔离夹具使用真实组件和useDraftPaper，合成fetch禁止任何业务API。1440x900暂停2轮，双击续修只有1次请求；刷新保留RUNNING。390x844审核员所有生成/续修禁用，提示只读；无横向溢出（根390px，弹层358px）。两组控制台无错误。截图 paused-desktop.png、paused-mobile-readonly.png。
- 原会话实际UNKNOWN刷新后可返回工作台，打印明确结果待核对、禁止重发、用量待核对，不把缺失用量显示为零成本。

## 真实模型验收

- 第一次明确授权任务 `fde97b15-58c9-49f1-96c0-58c50758a653`，机械PASS；dsh导入页图遇目录权限错误转RECONCILING，原任务保留。用量未知，无自动重发。
- 相同12页/2文件在本地假provider复现EPERM，修复后到达假provider 1次且返回预设400，不消耗模型；目录literal读取不开放其他文件，实际OS沙箱正反例通过。
- 用户再次明确授权后，在独立验收会话 `4058bcab-da02-5c69-81f9-35cd8015309c` 创建 `5eb49728-184a-4be8-add2-d4539a13313c`，复制现有公开题目及映射并明确记录来源；不改原卷内容、不标记复制件为新命题完成。最多2轮，人工续修不代确认。结果为 FAILED/BLOCKED：模型成功返回 REVIEW 并真实写出2项格式修改，因普通行距覆盖 q26_space 的18pt留白被机械门禁拒绝。已修复渲染冲突并离线重放，6页机械PASS；未再调用模型，最终视觉未复核。

## 范围与不变量

- 不旁路dsh；每次工具工作区/原件只读/网络边界维持，修改只作用当前白名单格式。
- score_x100、题干、答案及学生投影保持；未知/缺页/机械FAIL不可被AI PASS覆盖。
- 采用需候选文件真实哈希与复核/内容版本一致；冻结历史不追改。
- 对照 acceptance/full-cases.yaml 的PDF/DOCX/JSON及隔离用例，仅本次Word参考样卷与相应安全边界被覆盖；三学段、教师答案、教学质量、发布和WPS终审未验。


## 最终结果与费用更正

- `tests-final.log`：60项版式测试通过；`runtime-tests-final.log`：30项角色/渲染/路由测试通过；`render-tests-final.log`：15项PDF/留白/标题检查通过；`usage-tests.log`：22项dsh计量与恢复测试通过。测试集合有重叠，不把这些数字相加作为独立用例数。
- `postgres-final.log`：11项真实隔离PG集成通过；`frontend-tests.log`：23项前端测试通过；`build-final.log`构建通过（保留大包提示）；200行门禁0超限，UI检测器无发现。
- 真实dsh复核覆盖原卷6页+新卷6页，1个复核回合、10次模型步骤、13个工具调用；审计证明实际写入`layout_edits.json`。报告10项问题，未被标PASS。
- **用量纠正**：旧实现仅显示最后一步75682 tokens。逐条累计后为386076（prompt327158+completion58918），含缓存输入，非费用金额。已修复live与recovery去重累计，并仅更正该FAILED任务的用量，保留`usage_reconciliation`旧值及依据。原`live-result.json`与live-blocked截图是纠正前快照；当前以`usage-reconciliation.json`和API回读为准。首次UNKNOWN任务用量仍未知，不能记为0。
- 已保存工具文件`validated-model-edits.json`离线应用，`offline-model-repair.docx/.pdf`为后修候选，`offline-repair-quality.json`为机械PASS。6页联系图检查：章节编号重复已消除，末页留白分配改善；选项纵排、部分括号换行、卷头和整体主要版式仍待对原卷核验；不是合格成卷交付。
- Chrome真实验收副本桌面/390显示BLOCKED、问题清单与用量；刷新仅GET `/paper`，无模型POST；控制台无错误。原会话UNKNOWN保持，未假改终态。临时浏览器夹具入口已删除，测试源码保留；浏览器尺寸已恢复。
- 新增/更新Bug 003–010及20261113-006；001/002本轮复验并补同步。010修复多步骤用量低报；009保留OPEN，原件对照与最终视觉未通过。
- Notion：本轮11条Bug（新10+原1）均更新/创建并回读登记指纹。总览及既有DEV-25迭代/验证卡同步当前结果；跨库统计接口要求Business权限，未执行全库数量核验，历史覆盖缺口保留。共享实施任务库按DEV-25查无原卡，本次沿用已存在的DEV-25迭代卡，不伪称共享库任务覆盖完整。
- `finish.log`只读记录门禁PASS；保持DEV-25 IN_PROGRESS，不登记本报告为整体通过的last_evidence。无提交、推送、发布或生产迁移。

最终浏览器回读：`live-blocked-corrected-usage.png` 已显示386076 tokens，刷新仅查询。独立PG测试容器已停止保留数据；本机API/worker在活动任务数0时载入最终修复。
