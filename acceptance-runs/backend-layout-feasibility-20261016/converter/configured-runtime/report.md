# 真实应用配置的转换器入口验证

2026-10-16。此前测试手动指定`dependencies/bin/override/soffice`包装器，不能独立证明实际应用配置可用。本次专门验证此前未覆盖的部署入口，仅新增本目录证据，**未覆盖converter路径、未修改.env或任何隔离规则**。

加载应用同一入口`services.api.settings`，由原`_load_env_file`读取配置；未输出Settings对象、环境变量清单或任何密钥。只记录本任务必需的转换器路径：

- 配置值：`/opt/homebrew/bin/soffice`。
- 实际resolve：`/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/libreoffice-headless/libreoffice/LibreOfficeDev.app/Contents/MacOS/soffice`。
- `isolated_command`的runtime_root：上述`LibreOfficeDev.app`，确实与包装器入口的`dependencies`不同。

`configured-profile.json`中的sandbox模板仅以审计目录调用原`isolated_command`构建，用来检查未改动策略；不是捕获实际转换临时目录的命令日志。真正转换仍由原`docx_to_pdf`创建私有临时root，复制输入，限制网络、用户目录读取与写入范围，未注入额外allow或不安全fallback。

## 一次实际调用

对同一正式v6学生DOCX字节调用现有`services.template_documents.source_conversion.docx_to_pdf`，未调用API/job或数据库；没有加载其他模型库。资源配置树RSS1GiB/available4GiB/无进展90秒；内部转换超时85秒。

本次真实完成2.03秒，1秒采样最大197,656,576B（约188.5MiB；离散采样非绝对峰值），未触线，guard.release.verified=true。正式Word字节未改。源hash为`bf9b2a4e8b34a361d373f254e59ce3786cda29961c8db1ddf3429a5fc75d8171`。

实际结果：`backend-student.pdf`共3页。与已验v6参考PDF使用相同PDFium5.14.0、scale1.5逐页比较：

| 页 | 尺寸 | 规范化文字 | changed pixels | 同栅格像素 |
| --- | --- | --- | ---: | --- |
| 1 | 相等 | 相等 | 0 | 完全相等 |
| 2 | 相等 | 相等 | 0 | 完全相等 |
| 3 | 相等 | 相等 | 0 | 完全相等 |

字体集合每页与参考一致，包含`STHeitiSC-Medium`、`STSongti-SC-Bold`、`STSongti-SC-Regular`、`ArialUnicodeMS`、`TimesNewRomanPSMT`。实际几何/文字/像素和字体事实见`comparison.json`；逐页截图在`backend-page-1.png`等。不同PDF metadata/文件hash不作为失败条件。

## 结论范围

**本机实际应用配置的native soffice入口，在原隔离规则和修复后font_environment下，能将该v6 Word渲染为与已验参考逐像素相同的三页PDF。**不是仅包装器结果推断，也没有调整配置/隔离换PASS。

这仍不是网页点击端到端、真实新题生成、四库主链接入、所有字体/部署环境通过。先前包装器证据保留，本报告是另一个入口的独立实际证据。
