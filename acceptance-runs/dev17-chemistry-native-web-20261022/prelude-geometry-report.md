# DEV17 受信前置/大题元数据与显示图片事实

源前言模块不按pID识别。首个MAIN题号前仅整part证明：冻结header.title、纯座号标签、纯学年度格式、完整分值/时间语法、有限element/mass公共事实。大题标题全卷扫描，必须已确认section名称/序号相同，后缀只可由有限题数/评分说明tokens完整组成；普通题文、答案/姓名等扩展字句拒绝。镜像无独立atom。

Atomic metadata整paragraph先完整解析，再按原text/tab part证明：first selector context/atomic_masses，later selector context/atomic_masses/part/N，空part留null；proof各存subset+is_header，公开列表合并去重且规范重验，不丢Na。schema仅text selectors精确加入四种context及atomic子part；image/asset_semantics不扩，component_roles仅noncontext路径。Skill和runtime attach函数约定只允许受信parts，不允许question绑定或role。

编译强制证明part的replace/exactselector，不允许转q1正文或越位context；record proof和freeze重算摘要绑定source/structure。新normalized bootstrap强制，legacy无proof的旧textcontext保留默认行为，但新增context无证明拒绝。新卷只渲染confirmed spec标题/分值/时间、固定座号空栏、等长学年空白（第_学期）、规范atomic subsets/简洁新section标题，不把原学年/评分说明当新要求。

真实已保存normalized源只读核对：8个parts包括p1/p2/p4[1]/p5/p6[0]/p6[2]/p7/p88；原子量全集C/H/O/Na。这里只保存anchor/selector与公共元素，未输出题文。见prelude-real-source-proof.json。旧源因并行tab guard曾拒绝，修复owner完成后才重测，未绕过guard；瞬态inventory/格式fixture失败日志保留。

图片事实：attach_private_image_geometry(inventory,source)给每个自身blip exact occurrence追加source_crop整数、display_extent_emu和round3显示ratio。WP frame唯一extent优先，仅无WP时用单一pic xfrm；歧义、非法/空crop、错误occurrence拒绝。不裁剪/缩放/drop任何源pixel。validate_display_shapes在new normalized scientific compile/freeze强制与exact occurrence显示ratio一致；systemform和旧legacy行为不变。

真实40occurrences均提取成功，仅两处crop：p141/rId42 displayratio1.995，p178同rid displayratio1.389；crop负右值按来源保留。见source-image-geometry.json。未改renderer/源DOCX/原图片。

prelude-regression.log：77项直接回归PASS，涵盖sourceproof、whole atomic/tabs、section正负例、实际编译/freeze、真实公开渲染替换、strictschema、geometry/shape约束与旧native/semantic调用方。prelude-code-lines.log：0维护文件超过200行。没有模型调用、实时DB修改或服务操作；新原子量author metadata由root在独立overlay路径接入，仅使用public_atomic_masses(record)返回的安全parsed list。
