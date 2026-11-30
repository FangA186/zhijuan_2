# UI-B01 双尺寸浏览器回归：限定 PASS

2026-10-09，Chrome独立profile/CDP9341，Web3002/API8018，真实失败草稿c0fa…/v1，仅GET。原FAIL `browser-mobile-scroll-probe.json/png` 保留。

390×844实际：portal编辑器y0、高844，header自然增高91；单一正文滚动区域clientHeight720/scrollHeight1939。答案按钮scrollIntoView由y1286移到y466，可点击。随后滚至原件并点击下一页，真实分页GET200，页码2/13。答案独立GET200返回该版本空答案，未伪造内容。header和失败banner视觉不重叠；document宽384没有横向溢出。

1440×1000实际：同一编辑器可滚至答案区域，原件面板可读，页面宽1434不超视口；没有pageerror。网络没有POST/PUT/DELETE。无current generation job的既有GET404仍产生资源console error，故不称整个页面控制台零错误。

证据 `r017-browser-mobile-scroll-probe.json`、`r017-panels-evidence.json`、`r017-mobile-panels.png`、`r017-desktop-panels.png`、`r017-mobile-original-page2.png`。panels JSON的通用status坐标取到了头部保存状态，不能作为失败banner坐标；banner是否覆盖以实际截图核对。

此结论只覆盖UI-B01滚动与头栏修复、失败恢复和真实私有GET路径。没有完整AI文档，不能替代题目结构编辑、IME、保存/刷新/并发冲突或整份原卷的业务验收。
