# 变更影响

任务DEV-25，功能FEAT-REFERENCE-LAYOUT/FEAT-DOCX/FEAT-EXPORT；main HEAD5dca92db，保留未提交修改。

直接修改source_fonts.py、font_staging.py、layout_versions.py、test_source_fonts.py；调用方为共用docx_to_pdf/legacy_to_docx及初稿/文件渲染。无schema/数据库/模型/网络变化。

用户可观察变化：以后新渲染任务的原字体缺失时按宋/楷/黑有序回退，个人已安装字体可被隔离转换读取。仍保留原字体声明、缺失警告及严格检查，输出内容安全边界不变。

批准依据：本次用户明确要求安装SimSun并改进配置；此前允许缺字体回退。字体暂存不扩大转换器HOME或网络权限。与此前禁止伪装原字体的约束相容。

验证和失败证据见report.md。回滚可恢复本轮前字体配置并恢复renderer标识；不删除用户字体或历史产物。本轮没有成功安装新字体；未批准新计费调用。
