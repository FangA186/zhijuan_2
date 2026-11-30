# Word/PDF读取实测

用户明确提供两份文件进行读取能力测试。原件未修改，未进入生产命题、盲解或历史重跑流程。

| 文件 | 本地读取 | 原文件送Hermes运行 | 完整页面图片送Hermes运行 | 完整文字送Hermes运行 |
| --- | --- | --- | --- | --- |
| 七年级上册道德与法治参考答案及评分标准(1) (1)_副本.docx | 64段、1表、0嵌入图片、约2700字；字体配置后渲染3页 | 未读取成功；返回拟调用shell文本，非文件内容 | REVIEW；模型报告图片解析unsupported_request，未提供内容证据 | 成功辨识科目、24道选择题48分、4道非选择题52分、末题28题22分 |
| 学生试卷 (7).pdf | 8页各有文本层，完整提取3157字；末页有经纬网/等高线等图 | 未读取成功；返回拟调用shell文本，非文件内容 | REVIEW；模型报告全部页面图片解析unsupported_request，未提供内容证据 | 成功辨识七年级地理、36题100分75分钟、末题36题社区防灾图与地形剖面6分 |

原文件和页面图片测试的网关状态均completed，但没有可验证内容证据，不能据此认定读取成功。只确认当前Hermes/代理/模型配置下的测试结果，不泛化为所有模型都不支持图片。网关源码的多模态内容规范只支持text/image_url，明确拒绝file/input_file；Runs路径仍受理并完成请求的现象需要进一步修正。

文字输入是本地读取后传给AI，不是原始文件直传；PDF图形内容不能由文字提取覆盖。Word原始渲染缺中文字体，补充系统字体路径后已正常，原文件未变。

6个新运行总用量16062 tokens（各运行报告usage.total_tokens合计）；未调用外部搜索，未自动重发UNKNOWN。运行ID、终态、usage、完整模型最终答复保存在本机私有 .runtime/file-read-test-20261028/，不复制答案正文到公共报告。

当前结论：两份文件的文字可读取并供AI分析；完整原文件直传与页面视觉读取尚未打通。不是完整图文生产验收。

## 补充：隔离视觉直传测试

根据DeepSeek官方Vision与Files API文档及Hermes源码，以既有同镜像新建只读隔离Hermes，使用同一账本代理及同一个deepseek-flash官方模型路由，设置model.supports_vision=true和agent.image_input_mode=native，保留原服务与历史任务。审计官方代理上游主机为api.deepseek.com。将Word渲染为3页图片、PDF渲染为8页图片，分别提交全页，两个新运行均返回每页内容证据；已比对首末页信息。不是原始文件二进制直传。

PDF第8页整页100dpi图形专测将等高线100/120/140米误读为100/150/200米；在300dpi局部图上正确读取可见的120/140米，但裁剪缺失最外侧100米，不能视为整张图所有内容准确。模型的PASS是自报，不代表系统验收；文档/图形质量需要多样样本验证。

隔离视觉全页2次及图形/高清图2次，总usage为20425 tokens，记录见独立运行回执。测试容器已停止，原API与Worker未改配置，生产图片问题仍未修复。新模型替换尚无必要结论。

公开文档： https://api-docs.deepseek.com/guides/vision/ 、 https://api-docs.deepseek.com/guides/files_api/ 、 https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/fs/tool-fs/README.md 。
