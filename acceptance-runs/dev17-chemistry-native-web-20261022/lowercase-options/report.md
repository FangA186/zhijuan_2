# 原生选项小写字母保真

OPTION/LABEL/FIXED有限扩展为A–D或a–d，保持源exact case，不调用upper()。同owner连续composite仍2–4个，混case/非连续/重复仍拒；source scalar a配selector A（或反向）明确CASE_MISMATCH。generated给option/a的冗余A前缀也拒，而不是产生a．A．或悄悄改字母。旧uppercase行为保留。

label-only邻图规则仍强制null文本part、冻结choiceleaf、同段owner一致、image option/同caseletter/0，源a．、NBSP b．、NBSP c．按字面保留；不存在将图放prompt且遗失options的例外。native schemas/Skill由root同步，不由模型assert固定metadata。

直接调用方检查：author_slot/native_requirements/component_shape_matches按实际option ID查找，没有硬转uppercase；apply_shape会按native lower IDs建立a/b/c并过滤默认A–D。student/public JSON Schema接受lower IDs。未改无native的默认选项骨架，也未放宽题型/计分或图资产校验。

49项离线PASS、200行门禁PASS（tests.log）；新增3小写专项覆盖source/generated大小写拒绝、旧uppercase规则、真实DOCX→freshPNG绘图选项渲染以及author skeleton ID。freshPNG测试使用与p197小写/空白一致的合成DOCX fixture，不冒称实际normalized全卷或原公式语义已通过。原件实际全compiler与最终Word/PDF视觉检查由root继续。

没有数据库、模型、服务操作；没有复用原卷公式图片给author，没有重发旧run。

## Initial choice guard独立审查与实际p197隔离验证

root新增native_initial_choices已确认在compile_initial_binding schema之后调用，未接入旧native/rebind路径。独立新增tests/test_native_initial_choices.py 6项覆盖2–4真实upper/lower独立IDs、prompt-only缺options、AB/CD/ABCD/opt_a、unknown/parent owner、mixedcase/gap/excess、每choiceleaf独立闭包与多block同option正常，输入不变；当前化学链无阻断。该guard保守拒绝non-choice叶子上的独立option绑定，不宣称扩大一般true_false初始选项能力。

已拿root指定机械PASS artifact normalization-equivalent.docx（SHA7afa3a49…）的真实xml-p197隔离测试：4parts、实际rId52/54/56、source a．/4NBSP b．/4NBSP c．，用3个全新受信scientific PNG（公开合成PUBLIC a/b/c标签，不是原公式/真实题目）替换，frame extents保持、source字节不变、lowercase options完整。输出actual-p197-fresh-public-test.docx与安全摘要actual-p197-safe.json；脚本actual-source-probe.py可审计，不调用模型/DB或重新规范化，不冒称真实整卷或PDF视觉验收。

最终56项直链PASS（tests.log），含新增6 initial guard与4 lowercase专项以及三native合同+最终provider schema的小写与homogeneous校验；200行门禁PASS。前述49项属于较早阶段，最终以56项日志为准。
