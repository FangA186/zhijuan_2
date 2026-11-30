# DEV12 对话输入文件引用：前端实现与定向回归

2026-10-20。仅本轮前端代码/测试，未读取或操作用户Chrome未发送草稿，未触发模型、API写入、服务动作、账本或Notion变更。根线程另建隔离IAB会话做真实浏览器验证；本报告的浏览器部分待根线程实测证据，不预签APP-E2E。

## 实现

ConversationComposer保留原上传与发送表单/labels，输入改为contenteditable。typed @或可点击AtSign按钮打开可搜索文件菜单；分“待发送附件”和“本会话已上传”，只接收当前snapshot中original/READY且显式session/exam归属匹配的文件，不读历史会话或generated文件。空态给出添加附件引导，权限不允许时禁用。选择只改草稿，不发送请求。

引用是contentEditable=false的真实行内chip，包含共享PDF/Word/图片SVG图标及安全文本文件名、移除按钮；附件清单与菜单也使用同一图标来源。文件名通过React文本或createElement/textContent渲染，不用innerHTML；粘贴只插text/plain，literal @或粘贴伪造HTML不会产生真实引用ID。

菜单支持上下键、Enter选择、Escape关闭及活动选项滚动；IME composition/isComposing/keyCode229不误选或提交。Backspace/Delete可移除相邻原子chip。删除chip不删除待发送附件；移除pending附件会清对应chip和草稿文本。File对象本地稳定key跨File[]重排保持，提交时从当前File[]重算0-based indexes；不信任旧数字索引。上传引用使用当前session带命名空间key，editor按session_id remount，旧uploaded ID不跨会话保留。

getDraft即时返回纯文本@filename和ConversationFileReferences；仅submit调用root负责的state.send(text,refs)。主state没有新增独立引用列表。受控text同值不重建DOM，内部回声通过lastEmitted识别，避免附件移除与受控同步竞态把已删除chip重新变成悬空文字。busy/未知POST回退不会清chip或重置caret；成功ACK由root清text后才清编辑器。文件菜单不被Composer外层overflow裁剪，附件清单单独滚动。

## 验证与证据

`node --test tests/frontend_file_mentions.test.mjs tests/frontend_file_mention_editor.test.mjs tests/frontend_file_mention_composer.test.mjs tests/frontend_conversation_files.test.mjs tests/frontend_conversation_reconnect.test.mjs`：23项PASS，无跳过，tests.log。含13个新回归，覆盖scope与文件类型、稳定File索引重排/移除、chip安全创建/删除、typed @/按钮caret/搜索/上下EnterEsc、IME与纯文本paste、未知POST/busy不重建DOM、选项减少后的键盘索引及stale selection、真实refs提交/权限/表单label；另外10个直接调用方回归保留通过。

前端`npm run build` PASS，build.log（有构建体积提示，不是失败）。所有自有模块和测试均低于200物理行，按types/options/DOM/hook/editor/popup/icon拆分。测试使用本地最小DOM与React hook harness核对行为，不冒充真实浏览器Range/布局验收。

## ownership与未测

本代理拥有ConversationComposer.tsx、FileMentionEditor.tsx、FileMentionPopup.tsx、FileTypeIcon.tsx、fileMentionTypes/options/DOM.ts、useFileMentions.ts及三个测试/测试harness。未改root负责的useConversation.ts、apiWorkbench.ts、types/conversation.ts；FileMentionReferences仅alias根线程共享ConversationFileReferences。后端schema/归属校验/持久file_references及root发送冻结逻辑由其它owner负责。

代码已冻结供root隔离会话894eec5e-aee3-51ef-95df-2be5ccdadf07真实IAB操作。待补：真实菜单点击、当前视口、网络refs payload/刷新后的message引用、unknown POST与实际组合输入。未对当前生产学生卷或教学/视觉结论作变更。

## BUG-20261020-019：真实IAB分裂文字节点搜索修复

root隔离IAB实际复现：已有文字后点击@按钮插入独立TextNode，再输入中文query产生相邻新TextNode；旧atQuery仅检查caret节点，菜单随搜索关闭。本轮只改atQuery，向前读取同父节点相邻纯TextNode；不跨chip、BR、其它元素或文本换行。匹配后把@的全局偏移精确映回起始文字节点，Range仍以真实caret为终点，保留指令和caret后文字。

新增split-query精确测试3项；修前2FAIL保留split-query-before.log，修后加直接范围共26项PASS（split-query-after.log），构建PASS（split-query-build.log）。包括@与query分别成node、多个query节点/中间caret，以及atomic/换行/email边界。检索回执已单独保存bug-search-split-query.json，避免共享生成回执被其它代理覆盖。019卡/Notion/交接由root统一登记。

源码已再次冻结供root保留原隔离session草稿重测；此处仅声明离线修复通过，不代签该真实复现已恢复。

019附加前缀修复：真实IAB常见中文指令“范围看@”和“文件：@”没有空格，旧空白边界规则无法打开菜单。本轮允许中文及中英文冒号/标点前缀，仍排除紧邻英文email localpart字符A–Z/a–z/0–9/._%+-及连续@@；保留chip/换行隔离。显式At按钮在英文词后补安全分隔空格后插@，保证打开且不改写原词；已有合法query继续复用。支持fill后caret落在element边界且前child为Text的正常Range，仍准确覆盖@和query、不吃caret后文字。

prefix-query-before.log保留修前失败，prefix-query-after.log直接范围29项PASS；prefix-query-build.log构建PASS。新增中文无空格、中英文colon/标点、root-element caret、邮箱/连续@@负例及英文词后按钮正例。独立检索回执bug-search-prefix-query.json。源码已再次冻结，根线程继续原隔离会话真实IAB回归；本报告不以离线通过替代当前真实复现验收。
