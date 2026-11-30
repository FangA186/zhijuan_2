# DEV-12 文件引用当前链路验收

结论：本次@文件引用功能的当前teacher链路PASS；整体APP-E2E/试卷质量/90%不签。

环境：2026-10-20，本地web3002/API8000，真实Hermes及gpt-6.1-sol。IAB独立会话894eec5e-aee3-51ef-95df-2be5ccdadf07；初始实际1280×720，用户当前实际视口后来为498×764，未主动改viewport。用户Chrome原会话、未发送的两附件草稿未操作。API/worker/scheduler代码重载前确认无QUEUED/RUNNING、pending outbox0、budget RESERVED0，保留4条旧RECONCILING。

## 真实操作

1. 新建会话，点击@：空列表有添加附件引导，不会自动发送。选择自制DOCX+PNG，附件清单/菜单有Word和图片图标。
2. 输入考试范围看@（含空格路径），上下键/Enter只插入对应不可拆分图标chip，对话仍空；删除PNG附件同时删除对应引用，DOCX保留。
3. 按钮@后继续中文输入的相邻TextNode缺陷、中文冒号无空格@缺陷真实复现并修复（BUG019）。最终直接输入参考文件：@范围，菜单正常搜索；Enter精确保留前文、替换query为Word图标chip。Escape关闭，不会发送。
4. 真实点击发送DOCX引用，Network request为referenced_upload_indexes:[0]，target_version1；只上传最终仍在列表中的DOCX。服务端返回实际asset0776ab93-c222-47da-8a97-1699cb230eb3及SHA/源版本，并持久PENDING_PARSE元数据。ACK后草稿及附件清空。
5. 通过正常worker实际解析自制样本的原文，source_bundle complete=true/errors0/含唯一校验词。结构模型调用成功，但输出native_binding_proposal.student_section_id未满足schema，解析job FAILED；页面显示失败，未生成空白卷。此项为本次极简样本结构解析失败，不能算结构提取PASS，未修复或重发该任务。
6. 再加PNG，@列表同时出现“待发送附件”和“本会话已上传”两组，仅当前会话DOCX可选；截图browser-two-groups.png。移除未发送PNG。
7. 实际选择已上传DOCX，发送“只回答引用文件里的教材范围和唯一范围校验词，不修改、不确认、不生成试卷或答案”。Network传referenced_file_ids:[0776...]；真实Hermes命令job487c1556...COMPLETED/clarify，正确回答“上册第一单元”“青竹七号”，这两个信息只在文件中提供。页面显示已解析文本图标pill；clarify业务状态REJECTED/未执行表示未修改，不代表读取失败。
8. 刷新后消息、asset引用、范围/校验词回复保持；最终重新插入一个未发送的演示chip，见browser-final.png。console error/warn=[]，实时task=null、outbox0；未触发试卷生成、答案、盲解、发布或旧任务重发。

网络与持久化：browser-upload-request.json、browser-message-request.json、browser-network-responses.json、live-upload-snapshot.json、live-final-snapshot.json、live-runtime-audit.json。两次真实模型收费记录SUCCEEDED（7694与10831tokens），第二条预算回执无task_ref/role，不能伪造该绑定，实际命令job/run及内容回复单独验证。旧未知费用未改变。

实际API负例5项：跨会话原件409、重复ID422、不可用ID409、bool及越界index422；隔离拒绝会话版本/消息/task不变，live-negative-refs.json。无新的队列或模型请求。

## 直接回归及边界

后端65项PASS（含真实execute的空授权5项），前端29项PASS及发送链8项PASS（两组有重叠，不累计成独立总数），构建PASS，维护代码200行门禁PASS。独立复核见review.md；修前失败均保留。

本轮不重复用户免去的完整桌面/390px专项；实际teacher视口入口/菜单/图标/键盘/删除/提交/刷新/网络/控制台已实测。IME、粘贴安全、权限禁用、重排、未知POST同key、部分文本额度用离线harness覆盖；没有宣称真人输入法/全部角色真实浏览器或完整辅助技术测试。新图片@只读取已有OCR，未扩大视觉权限；无可读OCR/文本会明确拒绝，部分资料标PARTIAL_TEXT。历史上传消息的“待解析”为接收时资料状态，非当前解析进度。

功能以当前会话原件为边界，生成物/其它会话/任意路径不进入选择列表。原有整体工作台与结构失败状态文案等既存问题未在本次代签完成。
