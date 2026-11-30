# DEV-12 混合上传当前链路验证

结论：本次混合上传修复PASS，正式应用/整卷90%验收仍留待独立会话。实测时间：2026-10-21（Asia/Shanghai），目录日期沿本轮开始日期。

## 环境与范围

Web3002/API8000，teacher，真实Hermes+gpt-6.1-sol。隔离测试会话9cc680a9-57d2-56ea-b8f7-8d59e9470ca0，自制1页2题PDF与章节范围PNG；未操作用户Chrome原草稿或替用户生成新卷/答案。重载API/worker/scheduler前运行任务0、pending outbox0、budget RESERVED0，4条旧RECONCILING保留。

本轮仅修PDF/Word与辅助图片混传，不重复用户免去的完整桌面/390px专项。实际IAB1280×720的上传、用途selector、禁用原因、@标签、提交、辅助预览、消息、重新打开、网络和console已实测。图片OCR使用现有隔离本地识别，未扩视觉工具权限。

## 实际步骤与结果

1. 以图片在前、PDF在后选择两文件。默认用途为“补充资料/参考卷”，图标与@chip仍存在。改PDF为辅助时，发送禁用并明确至少一个参考卷；两者均设参考卷时，发送禁用并解释单文档/多图片结构约束；恢复PNG辅助后可发送。
2. 两个附件各插入@，真实点击发送。browser-upload-request.json记录files顺序[章节范围.png,参考卷.pdf]、structure_upload_indexes=[1]、referenced_upload_indexes=[1,0]，HTTP实际接收。ACK后附件和草稿清空，发送消息保存真实asset/SHA/源版本/用途。
3. 正常worker和真实Hermes解析job4b5d9e75...COMPLETED，run1e235054...。页面显示结构完成、1大题2小问、10分20分钟；缺少地区/教材等保持待确认，没有确认生成新卷。原生版式未锁定，不能把这项当保真排版完成。
4. 只读实际来源包：top-level主原件仅参考卷PDF，pages=1、complete=true；辅助namespace单独complete=true/errors=[]且含图片专有校验词，主segments不含该词。范围图未变成试卷页/题数/题图。
5. 点击已上传范围图正常预览，显示补充资料，原图HTTP200；PDF和PNG下载字节SHA均与自制输入完全一致，见live-final-audit.json。后台预览可读辅助资产，题面/版式合法源没有因此扩大。
6. 无新附件、无@的纯文字消息请求“只回答本次补充资料的范围、排除章节和校验词，不修改/确认/生成”。browser-text-message-request.json中没有structure_upload_indexes或referenced_file_ids。服务端自动绑定本次上传辅助原件；真实命令job579c571c...COMPLETED/clarify，正确答出第十三章至第十五章、明确不含第十二章及青竹混合九号。信息只在辅助图中，证明不是仅接受上传但丢弃资料。clarify显示未执行表示未修改业务，读取已成功。
7. 中断后重新打开同一URL，v5的用途、结构、辅助引用及完整范围回复均仍在，task=null；browser-reopen-text.txt留证。当前新页console error/warn为空。没有额外模型重试/旧run重发。

## 反例、回归与成本

真实API6项非法用途均422：空主组、bool、重复、越界、PDF+图片同时当主卷，以及旧客户端未传用途的混合组合。隔离反例会话version1/messages/files/task保持空，见live-invalid-purposes.json。第一轮脚本误把上传ValueError预期写成409，观察到既有路由实际422后修正预期；没有放宽服务规则。

后端76项PASS（含20mixed）；前端32项+用途投影9项PASS（组间重叠不累计总数）；最终构建PASS、维护文件200行门禁PASS。独立review后端30与前端27项PASS，无本轮未修阻断，见review.md。旧单文档/纯图片、缺字段hash、冷恢复、非0主件、原文查重、源版本SHA、空OCR零模型、用途切换清旧context、普通文字/已上传@、unknown保草稿同key均有针对回归。

真实模型调用仅结构解析7403tokens、命令读取12415tokens，两条预算回执SUCCEEDED。命令回执task_ref/role为null，未伪造该预算字段；实际job/run单独核对。旧4条RECONCILING及费用保留，当前outbox0、RESERVED0，无答案/盲解/发布调用。

## 已知边界

补充资料依赖可读文本/OCR，无可读内容会在模型前明确失败，保留主来源证据；部分引用标PARTIAL_TEXT。本批至少一份参考卷；仅补充资料而无本批原卷不支持。限制仍为每文件15MiB、总30MiB、至多10个。

消息引用pill的待解析是接收时状态，不是当前任务进度；真实task和结构完成另行显示。普通命令处理中旧工作台可能短暂显示泛化“试卷生成中”，本次实际只有clarify，没有作者任务。旧UNKNOWN pending跨刷新内存边界未扩修。两项不在此冒充全局修复。

开发热更新期间曾清空本代理尚未发送的测试草稿，稳定后重新选择并完成上述实测；未向用户原会话提交任何内容，也不声称验证过其浏览器本地未发送草稿是否受HMR影响。
