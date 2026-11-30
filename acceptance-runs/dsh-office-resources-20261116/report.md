# DSH Office资源定位与启动诊断修复

2026-11-16，DEV-29。HEAD5dca92db/main，保留现有未提交修改，无提交推送。用户要求修复Office技能位置并检查同一调用链关联问题。

## 根因与改变

现安装DeepSeek Harness 0.2.2-rc.3的技能位于app.asar内@deepseek-ai/dsh-skill-office/assets；项目硬编码runtime/office-skills，启动前抛FileNotFoundError并被材料worker统一转成MATERIAL_UNDERSTANDING_FAILED。真实失败任务7459d423…/61323c16…均无run_ids；原材料可读、内容校验通过。

新增office_runtime.py：先验证旧展开目录/标准unpacked目录的4份有效SKILL文件，再验证安装包ASAR中的固定4项并返回Electron可读虚拟路径。仅有空目录不算通过；文件缺失、损坏/越界索引明确失败。不开包、不下载、不修改安装包、不扫描用户资料、不扩大隔离权限。

同时修复：
- 移除当前插件schema已不使用的cli/node配置，使用assetRoot和pythonEnvironment。
- 本地资源缺失返回DSH_OFFICE_RESOURCES_UNAVAILABLE；材料任务保留error_code和简短可操作提示。明确配置错误不调用AI解释，不泄漏原始路径/异常内容。
- 启动失败释放已保留预算；构造client失败关闭临时provider代理。中断结果逻辑移至launch模块保持原语义，adapter≤200行。
- 原静态0.2.1-rc.3运行标记改读安装manifest；无有效manifest为unknown，不编造版本。自定义binary按自身资源根读取。

## 验证

- initialize.log/json：实际安装版DSH在原BoundedDshClient/OS沙箱下启动、initialize握手成功并shutdown；没有session/prompt，provider requests=0。
- tools-probe.log：同OS沙箱下Electron实际读取4份ASAR技能；安装包Python/python-docx读取合成Word成功；写materials及读取未授权项目文件均被拒绝。
- final-regression.log：33项unittest通过（ASAR/旧目录/损坏资源/版本/适配器/会话/工具策略/错误投影/隔离）。callers.log另18项pytest通过（材料runtime及错误模块），有2条既有依赖弃用警告。
- tests.log保留初版两个测试路径断言失败（macOS /var到/private/var真实路径），测试修正为比较规范化路径；error-tests.log保留Mock内置_lock冲突，测试fixture显式覆盖后通过。未放宽安全断言。
- code-lines.log：0维护文件超200行。
- 无QUEUED/RUNNING后重载本地API/worker；健康接口200，原会话仍可读、材料与失败任务保留。历史任务未重发。

## 未做与边界

原模型材料理解没有自动重试，无计费模型请求；本轮证明组件定位、真实初始化和隔离文档读取可用，不把它等同原任务理解结果已成功。用户可在服务重载后主动重试理解材料。

未更改UI布局、题目/评分/模板、MinerU补救规则、Word/PDF渲染策略；本轮无实际浏览器或真实AI端到端验收。Linux与其它打包版不外推。验收要求APP-SECURITY部分由真实OS沙箱正反例验证，APP-E2E/LIVE-QUALITY本轮未测。DEV-29保持IN_PROGRESS。

## 记录闭环

finish记录门禁PASS；当前Bug、原DEV-29与Notion总览均写后回读，指纹已登记。本轮子集同步不代表历史全部明细补齐。
