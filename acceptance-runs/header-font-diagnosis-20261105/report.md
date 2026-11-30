# 参考版式卷头、字体与分页修复
DEV-25，2026-11-05。当前会话ef492a27-af84-5ab5-b9bf-21b9ac39e6c7；原版式任务c681d746-bb2e-4e21-8fab-4854f205b809。

## 失败复现与原因
1. 原稿学校/班级/姓名/考号同在p2，被映射为student_name；clone_frame以固定姓名占位覆盖整段，漏3字段。不是字体导致文字不可见。
2. 原Word字体声明保留，但服务端未安装Noto Sans CJK SC、Noto Serif CJK SC；仅DOCX生成，PDF与quality=REVIEW阻止采用，未采用导致最终导出绑定缺失。
3. 字体补齐后真实转换暴露原5页/预览8页：源选项为2列制表行，新稿逐行单列；body样式误借用说明行的大段距。仍须遵守major_layout_v1原有页数边界。

## 修复与影响
- template_identity.py仅允许受信字段名和空白占位符组合，保留全部字段及横线；不复制原题、答案、已填姓名或字段指令。template_fields.py复用，非单份文件补丁。
- 安装官方Noto CJK SC Regular/Bold四文件，服务端专用字体目录并安装到当前用户Fonts。字体声明不替换。Serif Regular以官方Git blob cba8a4783cc38574ac7cda52cae7d9b4241c07a5核验。下载曾发生断流和超时，最终分段下载并校验完整文件；未使用403镜像内容。
- 从至少两行一致的源选项制表模式确定列数；从至少三段、多数一致的源题干提取段距，不编造压缩值。公开选项重新渲染，保留独立书签、来源字体及原始纸张分栏。
- 版本升为draft-containers-20261105.10，旧预览不可当新结果采用。
- 中间表格keepNext设置曾串联题组导致14页；改成末行所有单元格解除keepNext，已有行断言覆盖。未修改或放宽页数/完整性规则。

## 实际验证
- final-tests.log：42项通过；row-break-test.log：3项加强断言通过；lines.log：200行检查通过。
- 源与新稿XML核对四项字段及占位符完全一致。
- source.pdf与preview-fixed.pdf真实转换；quality.json：PASS，原5页/输出6页，geometry_preserved=true，无Word/PDF缺失节点，无缺图。
- 用documents技能render_docx.py渲染并逐页查看rendered-final/page-1到6.png：卷头四字段、两列选项和作答横线可见，无明显缺字、重叠或越界。主观题答题区有正常跨页续行，未声称逐像素相同。
- 通过不调用模型的rebuild接口复用已有proposal，生成新任务3a740d10-5c70-43ae-a4c6-9c70a7cb227b；live-preview.json确认COMPLETED、quality PASS、DOCX/PDF两个入口。
- 调用账本重建前后未增加。未替用户采用版式、重新确认、生成定稿套件或修改题目/评分。

## 边界
当前确认仍属于此前版本流程；用户需核对新预览后采用并重新定稿。浏览器及WPS未独立操作验证；不声明APP-E2E或教学终审。页面设计图未实施，本轮未改前端布局。
字体来源：https://github.com/notofonts/noto-cjk 。完整字体摘要见.runtime/document-fonts/noto-cjk/manifest.json（不打包凭据）。
