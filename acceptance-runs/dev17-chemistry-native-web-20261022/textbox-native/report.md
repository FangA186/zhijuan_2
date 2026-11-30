# 原生静态文字框、镜像与重复图关系支持

本轮实现保持源不可变；没有模型/数据库/服务操作，没有改变原件规范化或阈值。原source的两框实际上各有Choice DrawingML与Fallback VML表示，共4inner段；outer xml-p1含自有文字，不能要求其selectors为空。只移除缓存的原XML内存诊断确认197p、2mirror；见source-safe.json，非规范化包准入证据。

## 接口与守卫

native_model.own_nodes/parts/text对段落仅取nearest w:p自身内容，内层框段不再计入outer。纯空holder parts=[]；有原自有标题的holder仍有独立text part。native_textboxes.textbox_mirrors(root)机械提取mirror→canonical关系，不修改source。严格静态XML/属性白名单拒绝关系、gfxdata嵌入缓存、field、object、未知shape、非矩形preset、旋转/多栏、可执行URL/CSS；范围有限，不泛化支持所有VML/Word图形。

成对要求仅一Choice(wps)+一Fallback、每支仅一txbxContent；每inner段原文字与格式签名一致，位置和外框宽高按Decimal精确一致，未知/不等即拒。保持197p和所有源props、geometry；只在公开输出时替换内容。单独静态纯VML框也可被显式绑定；其它pict仍拒，原OLE必须先经过独立规范化，不能直接放行。

inventory额外提供mirror_of与holds_textbox。mirror的inline_text_parts=0，固定replace/selectors[]/images{}，无独立公开atom；canonical必须replace（允许null selector清空）；holder必须replace，禁止blank/exclude整树。全部有内容或框holder必须映射。manifest自动重新计算mirror_of并入digest，不信模型assertion；strip_auto_binding_metadata(entry)从模型输入去掉node_hash/mirror_of，调用方由reconciliation/root接线。

renderer忽略mirror的独立消费，canonical公开替换后复制新runs（含换行/强调）到mirror，保留target pPr及两支框geometry，不保旧字。所有公开原子仍完整消费，重复atom、漏inner、删除holder/canonical、给mirror独立selector均失败。

重复图片关系：ImageOccurrences仅对经manifest绑定的单paragraph单blip生成新rIdZJOccurrenceN，retarget该输出节点；同段同rid重复仍AMBIGUOUS。sanitized新增可信relationship_clones=None，可克隆现存内部标准image关系且必须有新replacement；拒外链、逃逸/不存在源Target、错误Type、新ID碰撞及递归克隆。旧默认行为保留；两个paragraph可得到不同新PNG，输出包不reachable旧原图。

render_native_public新增public_assets=None，仅固定context/student_fields且value只有asset_id/alt；不得与text context重复，走相同asset resolver/consume，未消费系统图也失败。root提供fresh受信system resolver，不能将任意context图作为授权。

## 验证与限制

53项直接离线测试PASS，日志tests.log；10项新增textbox/occurrence专项覆盖源不可变、实际输出两支仅新公开字、换行与强调、197p基础固定、frame/style保留、漏映射/私有缓存/field/外链/坏frame、跨段两新PNG与旧图移除、系统asset边界、同段歧义。现有public/composite/group/generated/answer/numbering/boolean/small-table均通过；200行门禁PASS。

这些是受限原生能力与公开包完整性证据。没有声称化学语义正确、全部源排版可支持、真实Word/PDF>=90%、网页生产完成或最终验收通过。独立peer review仍须root安排；科学图部分已由reconciliation单独review通过，本报告不代替本轮textbox/clone的peer结论。

## Contact sheet只读意见

认可受信无损传输聚合，前提是每原occurrence唯一映射原SHA/paragraph/rid→sheet bbox，crop解码像素严格一致、无尺寸改变或标签覆盖、透明度不被白底改写；<=12 carriers、总PNG<=6MB、每张<=40MP，超限拒绝。完整40occurrence的manifest闭包仍保留，不能因载体少而丢原图；author不得拿原图/sheet。供应商内部可能缩放，不能由本地无损编码宣称模型已读懂全部图。

## 显式保留全源section补充

root批准后新增 compile_native_manifest(..., preserve_all_sections=False)。默认旧拒绝与无policy旧manifest保持不变；只有trusted传精确True且student_section_id=None、全部bindings无exclude时，保留原source所有section，manifest写section_policy=PRESERVE_ALL_SOURCE_SECTIONS并入digest。未知policy、非bool、同时指定单section、任何exclude、缺source/public内容仍拒。validate_manifest按唯一已知policy重建；没有模型可选字段、锁版凭证或public闭包例外。render保持原有null行为，完整保留原多section/多栏几何；仅既有tracking rsid清理不视为几何改变。旧semantic/recompile默认不自动继承此权限，未经接线将failclosed，不能悄悄降级。

最终扩展57项离线PASS（新增4section专项，3个sectPr的每项布局属性保持、旧源私字不留、未知policy即使重算摘要仍拒），详见更新tests.log。本报告仍非真实原卷输出/网页或最终验收。

## 独立审查后的元数据收紧

semantic_pipeline独立审查发现VML shape.id可保留自由源元数据（当前实物只是“文本框xx”，仍需泛用清理）。已在公开输出阶段调用sanitize_textbox_ids统一命名student-textbox-N，保留源、shape.type/#shapetype引用、style及几何不变；不新增title/alt许可，这些字段仍被白名单拒绝。shapetype ID须为已支持固定矩形引用，o:spid须为受限Office数值ID，不允许借自由字符串保留私有元数据。

新增真实输出包回归以OLD_PRIVATE_METADATA作为source shape.id：源不变、输出包全部parts均无该字串、type/style不变且系统ID正确；title/alt仍拒。更新后textbox/image-occurrence/section专项15项PASS、200行门禁PASS，见metadata-regression.log。此前57项全直链证据保持原时点，不把未重跑范围冒称最新全量通过。
