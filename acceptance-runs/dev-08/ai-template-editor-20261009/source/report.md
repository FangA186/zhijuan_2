# 原件预处理定向验证

日期：2026-10-09。范围只限物理来源、转换隔离、图像保留；不代表AI语义或产品整体通过。

用户授权DOCX的原始OOXML共有133个非空段落与11张嵌入图。隔离LibreOffice显式系统字体配置修复了中文空白/重复字问题；正文改用OOXML顺序，PDF只用于视觉对照。Astra独立验证133段文本及顺序、11图像像素与尺寸一致。65段不能唯一映射PDF页码，保持null，不伪造定位。原字体失败和PDF字形顺序失败证据分别保留。

对文字PDF、扫描PDF、混合PDF与两张图片的独立合成样本，Astra发现仅保留OCR文字无法表达矢量三角形、分数线与表格几何。现每个PDF页面及上传图片都有带稳定source_id的真实页图；DOCX出现表格或OMML时也保留页图。它们默认进入教师私有未分类区及待核对列表，不能由模型自动公开含答案的整页。教师分类与后端保存迁移尚需整链验收，物理图块的存在不等于公式已准确转写。

| 检查 | 当前证据 |
| --- | --- |
| 原件字体与文本顺序 | `../astra/source-ooxml-regression.md`、`../astra/source-ooxml-regression.json` |
| 非授权HOME文件读取隔离 | `test_template_source_coverage`本机sandbox canary拒绝 |
| 11项源定向单测 | `test_template_source_visual_review`、`test_template_source_docx`、`test_template_source_coverage`通过 |
| 四种格式页图保留 | `../astra/source-format-r019/independent-visual-checks.json`：真实asset_ref、每页source_id、强制私有与待核对、拒绝模型预先公开均通过 |
| AI语义解析、纸面编辑与最终确认 | 此报告不签收；单独查看当前真实模型和Astra应用报告 |

主DOCX含6个物理表格，新版预处理因此比旧144段缓存多13个视觉核对来源。下一次真实运行使用新的上传和来源版本，不覆盖旧任务证据。
