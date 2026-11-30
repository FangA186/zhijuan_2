# DEV-11 结构更新后旧生成检查失效

日期2026-10-20。仅本链版本证据与当前展示修复；OFFLINE_PASS，浏览器未验证。

## 变化

- `save_structure`保存新结构/native时清除旧`render_fit_report`、教师复核状态/计数、file_job_id、失败阶段/原因、结构确认版本和旧授权规格版本；保留规格draft、其他配置及历史文件登记。
- 当前snapshot投影按native source_sha256、manifest_digest、structure_version和v2 semantic_profile_digest核对报告；缺绑定或任一不一致就隐藏旧报告及其复核状态/计数。已保存session无需SQL改写即可隐藏旧v1检查；不伪造新的NOT_RUN/PASS，不改旧报告或history。
- 后续native生成成功/机械溢出报告均带结构和语义profile版本绑定，使新报告可准确显示为当前证据。检查规则、渲染门禁及accepted=False不变。

## 验证

```sh
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_structure_evidence_invalidation tests.test_native_generated tests.test_workbench_unified_upload tests.test_student_workflow_mode tests.test_generation_reconcile_safety -v
.venv/bin/python tools/check_code_lines.py
```

23项PASS，无跳过；见`tests.log`。200行门禁PASS。

专项覆盖：保存时清旧证据而不删files；已有stale报告只读隐藏且输入不变；source/manifest/structure/profile逐字段缺失或不匹配隐藏；当前报告保留；新显式报告保留；native生成报告写入版本绑定；非native投影兼容。报告绑定测试使用隔离的假机械检查结果，只验证报告字段，不构成PDF或教学质量验收。

旧unified-upload测试仍期待历史文案“解析完成”，而当前实现早已返回“模板结构已更新”；更新断言匹配当前文案，未改变生产文案或放宽校验。

## 未测

未调用模型、写实时数据库、重启、操作UI或生成真实学生卷。本轮真实session v4 GET投影及新版本成卷/浏览器验证由root执行；历史旧报告本身继续保留，不作为当前证据。
