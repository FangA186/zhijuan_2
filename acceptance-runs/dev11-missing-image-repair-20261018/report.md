# DEV-11 缺图受限修复入口回归

2026-10-18；范围：已完成模型输出的源证据限定修复；未执行计费调用、运行重启、数据库状态修改。

实际失败：job ca1e9fac-1550-47f4-9f51-95848b76512f，run_9b6978409c3148e8b30e8aad5ca11088 已完成，但绑定编译拒绝 NATIVE_IMAGE_BINDING_REQUIRED。修复计划入口只接收缺题覆盖，图段范围只接收 blank；已有 replace 混合题干无法进入受限修复。

已通过只读 GET 原 run，经 decode_final_payload 读取最终输出后执行真实 repair_plan。结果：missing_owners=[]；唯一图片修复段 xml-p36，owner=q9，冻结题型 pinyin_word_writing，对应 pinyin；真实关系 rId12/rId13/rId14/rId15，5 个非空文本部件；同源分节 xml-p1 至 xml-p141，前题号 xml-p35、后题号 xml-p38；唯一学生分节锚点 xml-p141；可编辑段数 11。未修改原输出。

修复仅放行经过源题号/相邻题号/同节/冻结归属证据核验的缺图 replace 段；原有图片语义冻结，答案 exclude 不变，不允许跨题、删非空文字、漏关系、覆盖已有图片语义。新增图片的实际 selector 与语义由隔离模型提出，随后走完整 compile/shape guard。

30 项定向离线测试通过，包含真实 OOXML 全链 missing-image-only admission/validate、错误归属、保留已有图语义、完整原子覆盖及越权拒绝；代码行检查通过。浏览器未验证；真实受限修复结果及学生卷导出未验证；Notion 同步待父任务处理。

补充：仅当 field 精确等于 native_binding_proposal.bindings.<受限段ID>.images，才允许移除已解决图片观察；相似前缀、未受限段、分值等观察仍冻结。
