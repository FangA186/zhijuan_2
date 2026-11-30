# 源文本linebox最小占高：开发实现与离线证据

2026-10-20。本目录是私有源/候选的离线probe实验，不是公开学生产物。无模型、数据库写入、worker/API重启或gate变更。root负责native_generated接线与最终完整渲染/页面验收。

## API与支持范围

services/reference_layout/native_lineboxes.py提供preserve_source_lineboxes(source_original_bytes,candidate_docx,manifest,*,structure_version,profile_digest,converter=docx_to_pdf)，返回adjusted bytes和无源正文report。依赖native_linebox_probe/pdf/flow/grid/ink小模块，均低于200行。

仅测量body直接普通文本段；table/图片/field/hyperlink及复杂内容不探针。原source-ID序列来自原件除exclude后的有序paragraph，源student baseline与candidate段落数/结构拓扑必须相同。source SHA、manifest digest、structure version/profile digest及candidate前后hash绑定report。探针仅给既有run原位包不可访问URN链接，不加可见字，不修改字体/pPr；私有probe永不返回公开artifact。

每个源/候选都用同一隔离converter生成bare和probe PDF。页数/页面尺寸、非空白文字序列、图片发生数与逐像素墨迹必须不变，才读/A/URI的可信xml-pID矩形；未改公开链接权限或网络能力。

先解析docDefaults、default paragraph style/basedOn和当前pPr，确保当前及承接段before/after=0，无自动/contextual spacing；exact行高从原OOXML取得而非minRect猜。字号必须显式且不大于exact行高，复杂position/vertAlign等及组合附加符保守unsupported。允许family/多run不同，但源/现exact规则和实际列宽不变。真实settings mirrorMargins用于奇偶页左右边距交换；这是源几何定义，不是增加容差或文本猜测。

所有URI矩形共享一个规范最高top固定的exact网格phase，顶/底必须整格对齐（0.1pt容差）；按格union去重，覆盖有洞则unsupported，不用min/max补缺行。矩形枚举逆序/排列不改变结果。再以glyph中心唯一归属URI，完整glyph bbox必须在唯一行格内（0.5pt容差）；越格、模糊归属、邻近无锚定glyph等均unsupported，不以字号代替实际墨迹检查。单段不得跨页/栏；当前和next分别须在source同一flow及candidate同一flow；不要求两份文档绝对页/栏编号相同。

仅对支持的短段一次性设置after=max(0,source_linebox_height-actual_height)换算twips；不减少长内容、不按页数调参、不修改字号、内容或图片，不把text linebox称作总flow frame。普通w:br尚未扩入本轮支持范围。

## 证据

- urn-body-runs-summary.json与urn-body-runs-raster-and-frame-summary.json：限定probe源3页、actual2页，文字/图片发生数保持；5页像素差全部0。源80个有矩形ID、candidate76个，共同76个；无测量的空白/复杂段不猜。
- production-helper-skip-details.json：旧严格family/逐rect高度版本17font/20linebox unsupported原因元数据；它是旧实现快照，不是后续放宽门禁或新证据。
- grid-helper-final-report.json：新exact网格+glyph+真实mirrorMargins版本，旧failed candidate得到10处已证明正delta，总4040twips（202pt）；原source/current不变，未保存或公开该adjusted candidate，未据页数调整。未支持的段及原因逐项记录。
- production-helper-tests.log：12项PASS，无跳过，包括真实隔离converter多run/不同font的多行变短fixture：probe零墨、next paragraph anchor推进量精确等于所加delta（0.1pt误差界）；内容保持，style隐藏spacing/auto/contextual、stale、复杂段、重复ID、exact网格重叠/洞/乱序、glyph越界及组合符负例。含root的3项fullgate integration证明APPLIED不能掩盖PAGE_COUNT_CHANGED或TEXT_MISSING，输出仍REVIEW/accepted=false。

此处尚不声明最终三页恢复或Word/PDF视觉通过；完整渲染必须继续经过原PDF gate并由root逐页查看。不得向公开产物保留URN/probe元数据。
