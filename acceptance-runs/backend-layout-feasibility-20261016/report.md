# DEV-11 接入前验证结论

2026-10-16。用户最新目标是通过现有网页与后端、Hermes真实生成完整正确试卷；先验证四库/native方法能否改善工具，再接入。此前人工样卷不计生产完成。本轮由gpt-6.1-sol子代理执行验证，gpt-6-astra主代理核查真实调用和证据。

## 实际完成

- Docling/MinerU处理同一已授权原Word并逐项比较段落、表格、图片和来源映射。MinerU保留3表8图及合并结构；Docling保留8图但将1×1答题框表降为普通文字。两者均没有可靠原XML段ID/物理分页，不能覆盖源锚点。见 `libraries/report.md`。
- Typst消费现有generated_content产生的公开测试对象并生成真实PDF；只能作为PDF分支，不能承担DOCX输出。Paddle在真实内存检查时NOT_STARTED，未识别三张图片，不能登记“接入通过”。
- 实际调用generated_content、原Word复用和render_generated_artifacts等后端函数，复现合法table/asset被拒绝、含图原件被拒绝、任务/版式未完成时仍拦截。公开接口夹具不包含teacher_answers，private变化不改变公开结果；11项隔离验证通过。结果保持REVIEW/accepted=false，不造真实任务。见 `native/report.md`。
- 核查Hermes实际输出public/private与native的slots/assets/teacher_answers合同，发现缺语义绑定及受信拼音/图表资产；12项离线断言验证当前缺口，实际模型请求0。现有提供商偏差单列，不在本轮偷偷更换。见 `hermes/report.md`。
- **修复已实测的后端字体差异。** 修改前同一Word经后端转换，黑体发生替换，第一页/第二页像素与参考不同；修后4项字体回归通过。最终加载应用真实配置，不覆盖soffice路径，调用现有隔离docx_to_pdf；三页尺寸、规范化文字、同PDFium scale1.5像素全部相同（changed_pixels=0/0/0）。这是真实服务函数验证，仍不是API/job/网页生成。见 `converter/configured-runtime/` 及 `converter/after-fonts/report.md`。

## 可吸收的思路与尚不能启用的部分

原生Word分节/表格/样式/图片关系作为排版基底，新公开题面按受信语义绑定回填，再由现有隔离转换生成同源PDF。这条思路有实物依据。将MinerU作为私有解析辅助有价值；Docling暂保留对照；Typst暂不引入第二条正式排版主链；Paddle图片能力待资源条件下实测。

完整接入暂不能启用：Hermes输出尚未自动对应原生段落/表格/图位置；现受信资产只支持算筹；native仍是样本定制；新系统模板验证身份未建立。不能仅取消现有含图拒绝、添加自动LOCKED或把本地脚本接到按钮上。下一步实施与验收门见 `docs/plans/2026-10-16-hermes-native-layout-integration.md`。

## 影响、失败与隔离

生产代码仅修改 `services/template_documents/source_fonts.py`，新增针对性测试；其他新增代码为 `tools/reference_layout_integration/` 下隔离探针。未改变任务队列、来源存储、公开投影、审批/发布或费用状态；未将任何夹具注册成生产试卷，未提交/推送。

本轮未重启既有API/Worker。字体修复已在加载当前应用配置的新进程中通过真实转换函数验证，尚未声称既有页面生成进程已载入，更没有将函数验证称作网页生成通过。

默认重型解析6GiB RSS/6GiB可用/600秒保护未变。默认线阻止的Docling/native/converter首尝试保留NOT_STARTED证据；依据前轮实际低资源测量，纯原生DOCX和无模型转换采用独立1GiB树/4GiB可用/90秒配置，不允许OCR/VLM使用该配置。实际调用均网络隔离/离线、不下载模型，进程退出释放已核对。Docling轻调用首次venv软链接解析错误保留，修正解释器路径后重试一次。

本轮没有新页面行为或实际网页生成，浏览器未验证；按用户要求不重复桌面/390px布局专项。实际网页Hermes端到端、真实新题质量、独立盲解、图片输入及通用Word仍未验收。MIN-02、APP-E2E、LIVE-QUALITY等整体用例不能由本轮探针代签。源隐私/隔离/失败不默认通过在探针覆盖范围内符合，生产新资产权限/版本仍待接线回归。

BUG-20261016-002登记本次字体差异，真实失败、修复和同配置渲染证据保留。Notion MCP当前不可用，保持待同步，不虚构回读。任务继续IN_PROGRESS；finish只检查本轮记录闭环，不意味着最终目标完成。
