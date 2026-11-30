# DEV-25 当前Chrome真实原卷版式调用

2026-11-13（Asia/Shanghai）。用户明确授权使用电脑插件、当前教材和文件执行一次真实调用。通过cua_repl操作当前Chrome原会话，未用后台POST代替页面点击。

## 输入与操作
会话d27400e4-1279-5e2a-9388-bf149bebed39；教材新教材-人教版初中数学九年级上册，原卷九年级数学试卷.docx；第二步参考原卷题型与题量、题卡分离。使用已有27题内容v1，未重新出题、未改设置或上传附件。第二步有120/150分钟来源冲突且表单时长未选，本轮未保存；已有初稿仍为120分钟。
电脑插件浏览器连接两次超时，改用Chrome原生App接口后成功。检查材料和设置，返回编辑→打印预览→点击Word预览一次；页面禁用两按钮并显示生成中，随后明确显示失败。

## 真实结果 FAIL
任务49784425-0e9d-4fee-b7c3-5c4c8456695e，20:22:32创建，20:24:12失败。一次draft_layout_mapper结果SUCCEEDED，compiled_candidate及candidate均已保存；无第二次提交。
服务端usage：prompt_tokens=23798、completion_tokens=21431、total_tokens=45229、cacheReadTokens=6016。未据此估算金额。
页面错误：版式映射已完成，文件渲染失败：Word内容缺失：q20_space,q21_space,q22_space,q23_space,q24_space,q25_space,q26_space,q27_space。
未下载新Word/PDF，未采用版式，未确认定稿；不宣称主要版式或内容质量通过。

## 根因核对
blank_answer_space将纯作答标签/横线节点转换为空白段落，但word_quality.assert_word_output调用template_quality.fragments时仍要求非横线文字“作答区：”出现在输出。8个answer_space均因此失败。前轮5个渲染测试没有覆盖完整性检查调用链。BUG-20261113-005重新打开，保留旧实现测试证据边界。
本轮仅真实验证与诊断，没有改实现、放宽检查或重试模型。后续须同步留白表示和完整性验证，验证空白节点/行数/书签保留后，复用已保存映射进行无模型重建。
