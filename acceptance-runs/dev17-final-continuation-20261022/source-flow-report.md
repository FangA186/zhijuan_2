# DEV17 原题区流量修复与证据

本报告范围是原题区流量、测量可信性与纯本地联合导出，不签署最终视觉、网页下载或教学验收。

## 已确认根因

- 原参考卷是复杂多节、双栏 Word，源内含 197 段、42 个 DrawingML frame（含镜像表示）、两个表格。
- 旧 linebox 仅支持简单正文段落，图文、表格及跨栏长段被排除，较短新题使后题和配图提前进入原本的页/栏。
- `student_source_package` 在未选择 student_section_id 时仍剥除段内节边界，与实际 renderer 不一致。现在仅显式选择学生节时统一几何；否则保留源全部节边界。
- renderer 新增的 keepNext 与表头重复设置会重新组合原流，复杂源流模式恢复原对应属性。
- 原私图有两次 source crop；PDFium 返回未裁 bitmap object 的边界，不能直接把该边界当冻结 Word 的可见 display-frame。

## 当前实现

`native_lineboxes.py` 仍先验证原 source hash、manifest digest、paragraph topology、structure version、profile digest 与 columns，再对含图/表格的复杂卷调用 `native_source_flow.py`；原简单文档签名及路径保留。

新流程按原物理主问及源页/栏划分连续 region；跨栏原段独立保行。同区文字变长和变短可相抵，剩余缺行以同字号空白换行占位；没有修改候选题、源图框、原字形、原字号。源栏底可测空白仅在下一区进入其他源栏且容量足够时使用，并独立记录。不能容纳、不支持的网格或无法定位均失败。

表格逐行核对源最大行容量，补足源允许的空行，并对每个有字 cell 验证最后输出所属页/栏。所有 42 个 Word frame 的位置、尺寸及 wrap 几何序列与来源完全相同。PDF 每页 image 数量、源页/栏及 frame 继续检查，不用总图片数代替题属。

第14题 xml-p70 的普通 hyperlink probe 缺 URI。仅在 probe 内逐字拆分其纯文字 run 后得到真实 URI 行框；图像不动，逐页文字及像素 `unchanged_probe` 全部相同。仍缺锚点才尝试严格唯一全文 glyph 定位；重复 XML/PDF 文本、别段包含、部分/缺字、跨页分片、多行混大 glyph 都拒绝。定位专用单行 fallback 不提供推测行高，不能用于补行。

## 当前纯本地联合输出

- `joint-student.docx` / `joint-student.pdf`：从当前 45 题不可变 public 候选通过 production render_native_generated 调用生成；没有更新数据库或任务注册，没有模型调用。
- `joint-render-report.json`：6页、原机械 gate PASS、32个 region 通过；总体仍 REVIEW，accepted=false。
- `joint-pdf-pages/page-1..6.png`：本次新 PDF 实际逐页渲染。
- `source-flow-trial-report.json`：32区、所有表格 cell 原页/栏、42个 frame 几何绑定及两次 crop 的唯一实际匹配证据。

源 p141 的未裁对象宽343.45pt，右裁41.57%后的真实框宽200.7pt，与新框一致；源 p178 左裁59.755%、右裁-0.426%后的框宽139.7pt，与新框一致。两次都由冻结 srcRect、冻结 frame 尺寸、保留的 XML occurrence 几何和唯一实际 frame 匹配证明，没有删除 guard。

p178 图仍在原第6页左栏题区，其 y 相对源下移31.2pt，已以 source_display_bounds、actual_display_bounds、display_delta_points 明记。不能称逐像素复刻。

## 明确保留的失败与未测项

- trial1..9 的错误测量、细分区域过窄、大区域内部跨页、缺URI、frame/crop误比等证据保留。trial4的首锚点通过并不证明整区通过，已增加表格、边界及图片检查。
- 原 source 第5页右下浮动表格本身延伸至纸边，并与该栏页脚重叠。本次可视联合输出复刻了这一源固有问题；不能据“源也如此”声称可读性通过，仍需主代理逐页判断并记录。
- 此处没有浏览器验收，没有重载服务，没有提交/推送/清理Git，没有修改44题或原蓝图。网页最终重新生成、真实预览/下载及最终视觉由主代理继续执行。

## 检查

- `source-flow-integration-tests.log`：26项针对测试通过；覆盖源节保留、区域行数交换、过大区域拒绝、空测量拒绝、末table row跨页拒绝、全文重复/部分/缺字/多行假单行拒绝、crop唯一匹配，以及旧linebox与导出gate兼容。
- `source-flow-final-tests.log`：最终源码修改后的同一26项重跑记录，以该文件实际结尾为准。
- 每个新增自有代码文件均少于200物理行。
