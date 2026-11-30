# DEV-08 专用 PostgreSQL/API/Worker 集成

日期：2026-10-09。目标库：`zhijuan_template_editor_20261009_test`。测试启动前对来源连接确认`127.0.0.1/zhijuan_local`，只替换库名；隔离子进程设置`ZHIJUAN_SKIP_DOTENV=1`并移除Hermes/DeepSeek密钥。每条psycopg连接断言`current_database()`。解析使用FakeParser，没有模型调用。

| 验证点 | 结果 |
| --- | --- |
| 上传准入 | HTTP 202；写入原件、source revision、初始草稿、parse job和原子outbox；准入时source_bundle为空 |
| 全局mapping hydrate | FakeParser只返回source alias映射；Worker从原source segment hydrate v2文档与私有答案，草稿递增，答案仅经独立teacher answers接口读取 |
| CAS与晚到proposal | 旧If-Match返回409；解析期间草稿变化后，晚到结果转为proposal、不覆盖当前稿；proposal采用要求当前ETag |
| 取消竞态 | 运行中取消先RECONCILING；结果晚到后保留proposal，不能覆盖原草稿 |
| 失败与原件保留 | 注入schema非法字段后Job安全失败；错误不泄露答案文字，草稿和原件仍可读取 |
| DOCX派生资源 | 原件与转换PDF的`source_asset_id`、page_urls关联；教师资产接口可读取DOCX/PDF和分页预览 |
| Compact输入硬限 | 合成33个大段文本超过16,000字符；job在parser调用前FAILED，planned_calls仍未设置，parser调用数为0 |
| 私有来源迁移 | source s3从unclassified转document后新版本private不再含s3；undo按可信source恢复unclassified；再转answer后只在teacher answers中出现，未指定题目使用`reference:s3`；同时确认教师可继续修改原题正文 |
| RECONCILING重启恢复 | legacy version1 snapshot缺source_revision但source表一致时可从新Runtime重建validation request并仅GET已存`run_id`；source表revision变化则GET前FAILED。其余覆盖成功draft保存、UNKNOWN退避、失败usage/error结算、取消late proposal，outbox不变 |
| 清理 | 测试只清理自身模板/job/outbox/草稿/私有答案并恢复current selection/job原值；所有`pg-test-*` job清理后为0 |

执行：运行`tests.integration.test_template_document_postgres`的3项测试、private迁移1项和`tests.integration.test_template_reconciliation_postgres`的5项测试，共**9/9 PASS**。专库测试不证明真实Hermes/DeepSeek输出正确、Celery/RabbitMQ真实worker重启行为或真实题目结构质量；fresh real parse由root另行记录。
