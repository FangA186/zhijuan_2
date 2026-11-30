# 原生制表符、源选项标签、fresh图片裁剪与overlay独立审查

最终86项直接离线PASS、200行门禁PASS（tests.log）。没有数据库写入、模型调用、服务操作或原件规范化重写。

## Tab分组与输出拆run

原件p9含3独立w:tab，旧parts只取w:t无法证明A–D的空格分隔。其它7段还存在rPr+tab+t的混合run；最初严格拒绝已暴露真实阻断。root补充授权后，parts按paragraph自身叶t/tab/blip文档顺序分组，属性w:pPr/w:tabs中的tabstop不算内容分隔，不改源XML。fill_paragraph先通过native_tab_runs.split_tab_runs，仅将rPr/t/tab组成的混合run无损拆为相邻pure runs，复制原rPr/runattrs/child顺序；之后原有文本fill只处理pure文本run，tabrun保持原位。含field、drawing、br等其它child仍拒绝。

实际原件安全结构诊断p6=3,p9=4,p16=4,p17=3,p19=7,p21=4,p22=4,p139=3parts，见source-safe.json。正常renderer测试保证3tab原位、tabstop属性与tab字体属性不变、旧私字全部替换、原bytes不变。没有将tab冒作空格或放宽复合option spacing guard。旧manifest若以旧tab分组保存，重验可能failclosed，需要显式重绑；不会自动重绑或重新调用模型。

## 图前label-only

native_fixed_option_labels.source_fixed_option_candidates提供source-only hint(part_index/source_prefix/option_id/image_relationship_id)。只有源part纯A–D标签+安全空白，紧接同段唯一image、文本selector为null、图片selector为同letter的OWNER/option/LETTER/0、owner为冻结choice leaf且段内非context owner一致，才服务端派生fixed_option_labels字典入manifest摘要。nonnull文本selector包括option/A/1不能冒作author文本；wrongletter、AB/CD发明、prompt图片、mixedowner、非choice、非紧邻拒绝。

renderer只保有限结构prefix，不消费公开text；图片占option/letter/0，仍正常trustedasset消费与最终闭包。原文包含其它字时绝不保留；model自行附fixedmetadata不构成证据。strip_auto_binding_metadata同步去除fixed_option_labels。metadata篡改即使重算摘要也会在source重建时失败。

边界：孤立A标签本身不证明属于哪一道choice题，服务端不能从两种同为choice的owner凭空推断全卷题号。此处可证明字母/紧邻关系/冻结choiceleaf与段内owner一致；全卷sourceheading归属仍由绑定语义与审核负责，不把它宣称为自动教学正确性证明。

## 新公开PNG裁剪

ImageOccurrences.bind调用native_fresh_image_crop.clear_fresh_image_crop，只针对当前exact blipFill/directoneblip，要求内部标准image关系、无r:link、最多一个directsrcRect、有限数值。给fresh publicPNG时srcRect四边设0，保留source provenance、display extent、anchor/columns与原源crop；多crop/未知路径拒。真实原件无非零rot/flip；本改动没有泛化图形变换支持。

合成回归含同rid两次原crop r41570与l59755/r-426、两个不同新PNG，原框extent完全不变、输出两个crop全0、源仍旧crop、旧图不reachable。不能用同原大图重复关系的不同裁剪继续裁掉新独立图。

## Plan-native overlay独立审查

发现并保留失败复现：旧validate_native_overlay只比较携带hash字符串，改plan.slots但保旧hash/同步传改slot仍True；auth.layout_sha256变化也未拒。root已修，tests/test_plan_native_overlay7项全PASS，含真实session/version/plan_job/layout_mode/request_hash授权fixture、PENDING工作slot、canonical_spec/hash/layout/request_hash错配拒绝。make_overlay要求undecorated generation_template(include_native=False)精确等于旧plan template、旧plan没有native req；有效投影只补源导出的req/answerlines，不改canonical/spec/planhash/slots，不调用planner。默认无overlay仍拒未绑定req；current source/native freeze仍由effective_native_slot核验。

当前未发现overlay剩余阻断；与root的事务CAS/显式授权/UNKNOWN不重发守卫共同使用。此报告不代表真实成卷、原版式>=90%或最终视觉验收。
