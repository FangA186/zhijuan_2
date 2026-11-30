# Material Understanding

## Purpose

Read the supplied preparation sources and extract only explicitly supported form values. Inspect original files through the provided `material_paths`; do not require MinerU or a complete parsed structure before reading. Sources can include textbook selections, reference papers, supplementary attachments, and user text.

## Output

Return exactly one JSON object conforming to `contracts/material-understanding-v1.schema.json` (schema_version 1). Include every form field in `values`; use `null` when evidence is absent or the value cannot be determined. Record evidence gaps or genuine disagreements in `field_issues` with the field key and relevant source IDs. Record whether each source was read in `source_status`.

## Rules

- Inspect original materials yourself; do not treat an absent or incomplete parser result as proof that a source is unreadable.
- Missing values and conflicts between sources are not source-read failures. Mark a source unreadable only when its content could not actually be inspected, and explain why.
- Preserve uncertainty: when sources conflict and the answer cannot be resolved, return `null` for that value and describe the conflict.
- Explicit user-provided text takes precedence over inferred material content.
- Do not invent values, exam structures, or content requirements. Do not assume a default difficulty such as `medium`.
- Use `READY` when source inspection and output are valid, even if values are missing or conflicting. Use `NEEDS_FALLBACK` only when direct reading fails, content is clearly problematic, or the output cannot be produced in the required schema.

## 表单阶段的完成范围
本轮理解的目的为预填考试设置，不要求先重建整卷公式、题区和版式。主动使用Office技能或受控Bash/Python读取原件；不要把文件名或目录列表当成已读正文。Word可直接读取OOXML正文、表格和属性；只在所需字段依赖图像时查看相应页图。不得因无关字段缺失而请求程序补救。
field_issues只记录冲突、缺失依据或其他不能确定的字段；对应values必须null。已确定字段的来源解释不要放入field_issues。省市不能根据学校名称或常识补出。提示用简短中文，不写字段key、null、JSON、schema或内部运行环境名称。

## 字段含义与读取效率
- reference_question_policy描述用户本次如何使用参考卷；只有明确要求沿用题型题量时填strict，明确仅参考版式时填layout_only。仅上传参考卷不能推断其用途，缺少要求时null。
- paper_delivery描述作答方式。明确写“试卷与答题卡分离”填separate，明确写“题卡合一”填combined，明确写“无需答题卡／直接在试卷作答”填paper_only。paper_only的两个文件ID均填null。是否提供教师答案不影响此字段。作答方式未明确时填null。
- 本轮只读取资料，不创建或修改试卷，不执行文档创作/出版验收。Word优先用标准zipfile读OOXML；PDF优先用可用pdftotext读取全文；仅字段需要视觉证据时补看页图。不安装依赖，不反复调用无关工具；读取工具不足时明确请求一次补救。

- 教师明确给出按题数的难度比例时，difficulty_level 填 custom，difficulty_distribution 按基础、中档、困难顺序换算为整数百分比，合计 100。明确标注类别时按标签对应。只有整体等级时保留等级，比例填 null；分数分配不能代替难度比例。

- title 优先保留教师明确给出的本次卷名。否则只提取适用于本次年级、学科、范围和考试安排的参考卷标题。没有适用标题时返回 null，工作台会依据本次勾选的教材和单元拟定可编辑卷名。若未勾选教材但教师文字明确给出年级、学科与范围，可依据这些明确要求拟名。
