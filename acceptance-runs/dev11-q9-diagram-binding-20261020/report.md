# q9拼音图顺序与资产来源只读核查

2026-10-20。范围仅真实job052 slot009的公开图定义→注册→加载→selector→已导出Word位置，不解题、不判断目标词答案，不改代码/候选/数据库，不调用模型。

可信GET原student-author run_da52d42fddc04aa98eb3d5e92de17ce4的completed最终public，在程序内逐项比对：四图仍依次位于public.prompt索引2/4/6/8。原diagram spec与登记metadata spec完全相等；纯受信render所得PNG hash/alt、公开asset引用、load_native_diagram_png读取字节及render-v2 Word的rId12/13/14/15嵌入字节逐项一致；冻结native图类型/音节数/空格数亦匹配。其间非图public blocks原样未变。

结论：没有发现本地资产注册、selector_alias或图片映射把第三/第四图交换。已观察到的语境与图定义组合在原始模型public输出中即是同一组合，属于内容待复核；本检查没有求解或给出正确替换顺序，不扩展单题revision架构。主视觉/内容记录BUG-20261020-002继续跟踪。

safe证据audit.json仅含IDs、hash、数量、类型和一致性布尔，不包含题干、拼音词或答案、推理。机械/资产一致性不等于教学内容正确或整体验收通过。
