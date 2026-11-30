# Word预览接续修复

2026-11-16，DEV-25，main/5dca92db，保留用户未提交现场。

## 原因与改变
1. 新材料理解把结构标记reference_structure_deferred并冻结原DOCX来源；layout_structure只支持旧structure/mineru_outline，准入422。补充新流程来源解析，必须与当前material_reference_id及冻结template/revision/hash一致，不虚构题目结构。
2. 真实Word任务进入后因subquestion被原位换题guard拒绝。现允许question下的一层subquestion及其option/answer_space，使用已有递归渲染；未知节点、嵌套子题、漏节点/旧答案/版式检查不放宽。
3. 原卷第一行标题未改变、第二行“数学试题卷”不在新标题字符串中，旧检查错误拒绝。仅当首行完全未改且第二行为标准学科试卷标签时保留独立第二行；其他未知短句仍拒绝。renderer升级word-inplace-v1.20261116.1以防旧缓存/旧worker产物混用。

## 当前验证
- before.log：2个新流程来源失败；subquestion-before.log：子题反例1失败。原两次真实排版FAILED保留；title-failure.json记录卷头错误。
- tests-final.log：64 passed、8 subtests；采用--import-mode=importlib以适配既有相对导入测试。初次默认pytest收集失败是测试模块导入模式问题，未删用例。
- build.log：前端构建通过，既有大包提示；lines-final.log：0维护代码超过200行。
- 1440×1000，Chrome for Testing、teacher、真实本地API/worker，browser.py：打开同一会话→编辑→打印预览→Word按钮启用→点击创建word/authorize_model=false任务→COMPLETED并下载17864字节；哈希与candidate相同。刷新同入口再点击POST=0、复用相同任务，下载哈希相同。控制台/页面异常及HTTP错误均0。截图desktop-0.png、desktop-1.png已目视核对成功提示。
- 真实任务21f226cd-952f-4675-a456-0f67f03806ac；原27道题、16子题、60选项、16作答区的公开节点覆盖通过。原件与内容未修改；本轮两个失败任务和最终任务均无模型调用，未发布或客户确认。
- 原Chrome无CDP，CUA连接超时，未关闭用户窗口；使用独立桌面浏览器。默认PC，仅教师入口；当前固定教师视图无角色切换，未声称其他角色验收。

## 范围与边界
对应APP-E2E的预览下载子链通过，不代表整套APP-E2E、教学或排版签收。质量仍REVIEW/word_only，非视觉PASS；WPS页码更新、分页逐页视觉、既有无评分却含满分说明警告未在本轮处理。PDF未做。保留所有安全用例，未绕过源版本、哈希、旧答案、缺图/缺题、权限或审批检查。
