# DEV-09：已登记空白模板资产读取修复

日期：2026-10-11。父代理只读现场诊断确认，结构解析任务已恢复为完成状态且已写入空白 DOCX/PDF；两个下载 URL 曾返回“模板原件不存在”。

## 修复

- `TemplateService.read_asset` 在现有原件file_refs之后，按workbench文件主键查找该资产登记；若登记存在，则不会将错模板、错类型或不受支持的文件回退到原卷 `source_bundle`。
- 只接受登记中的资产ID、模板ID完全匹配，`kind=blank`、`status=READY`，且MIME为PDF或DOCX。由已校验的UUID和受限MIME恢复 `TemplateFileStore.save` 使用的固定存储键，并交给 `TemplateFileStore.read` 校验路径边界。
- 缺失登记仍沿用原件/source bundle既有读取路径。未修改结构契约、原件bundle、数据库schema或页面。

## 验证

仅运行 `.venv/bin/python -m unittest tests.test_workbench_blank_asset_read`：2项fake测试通过，覆盖现有 `TemplateService.read_asset` 对已登记blank的读回，以及错模板、非blank登记拒绝。`.venv/bin/python tools/check_code_lines.py` 报告0个超200行维护文件，`git diff --check`通过。

未连接数据库、生成文件或调用模型。API需重启后，由父代理用现场已有的两个blank ID验证下载和PDF预览；业务完成状态仍以父代理现场回读为准。
