# DEV-11 源文本linebox占高修复

2026-10-20，开发及本次学生导出mechanical验证已通过；真实fullcall由root执行并回读，最终视觉/教学验收未签。helper已冻结，不扩普通w:br支持。

`preserve_source_lineboxes`与native_linebox_probe/pdf/flow/grid/ink拆分实现：仅读取源与候选body直接普通文本，通过私有run URN精确绑定paragraph ID；同隔离转换器证明probe页/字/图/像素不变后，使用源OOXML exact行高单网格、完整矩形union及实际glyph bbox校验测量文本linebox。显式解析style继承和mirrorMargins偶页列框，当前/承接段零before/after/auto/contextual且同flow才一次性补正after。长文不压缩，不改文本/字体/图、不按页数调参；原完整PDF gate不变。

12项定向PASS，无跳过：真实多run不同font converter fixture零墨并证明下一anchor精确推进delta；覆盖style继承、奇偶镜像列框、乱序/重叠/缺洞/offphase、glyph越格/无锚定、组合符/stale/复杂段及root三项fullgate integration。源真实限定probe3页、旧candidate2页的五页像素差全部0。

最初**旧failed candidate**试跑得到10处正delta，总4040twips（202pt），当时未据该统计预签页数。后续root正常生产fullcall已对最新blank/keepNext候选确认3页，mechanical PASS、errors为空，linebox报告仍为10处4040twips，最终总报告保持REVIEW/accepted=false。table、图片、字段、复杂内容、普通br、无法准确量测或跨flow等均skip/拒绝，不推断空白高度。

根线程27项相关集成PASS（integration-regression.log），budget独立重跑12项review READY。实际fullcall证据为render-v2/report.json及同目录学生Word/PDF。该结果不等于90%视觉通过；q12图题分离及tableheader孤栏仍由独立pagination修复跟踪，未并入或扩大本frame修复范围。

证据：`acceptance-runs/dev11-real-v2-continuation-20261020/render-failure/probe/production-helper-tests.log`、`urn-body-runs-raster-and-frame-summary.json`、`grid-helper-final-report.json`、`production-helper-report.md`。探针只留在私有实验目录，不进入公开artifact；没有模型调用、数据库写入、服务重启或提交。浏览器未验证。

本轮闭环：BUG-20261020-014仅登记本次学生导出开发mechanical PASS。新增当前证据：`acceptance-runs/dev11-real-v2-continuation-20261020/render-v2/report.json`、`acceptance-runs/dev11-real-v2-continuation-20261020/integration-regression.log`。
