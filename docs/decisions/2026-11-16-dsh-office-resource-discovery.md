# DSH Office资源按安装布局发现

依据：2026-11-16用户要求修复Office技能资源定位并检查关联启动问题。
当前安装包0.2.2-rc.3将Office技能放入app.asar；固定runtime/office-skills导致启动前失败。
接入支持已验证展开目录、标准unpacked目录、固定ASAR技能目录，核验4份实际技能内容后返回Electron可读取的位置。不提取或修改安装包，不使用空目录绕过，不改变工具隔离。
当前插件只传assetRoot/pythonEnvironment，移除过时cli/node配置；安装manifest记录实际运行版本，缺失时unknown。
本地资源缺失以明确错误码返回，不消耗错误解释模型；预留预算结算及临时代理关闭维持失败资源边界。无数据库迁移，旧任务不重发。
验收：acceptance-runs/dsh-office-resources-20261116/report.md；真实SDK握手、ASAR技能读取与隔离Word读取通过，真实模型原任务未重试，不代签材料理解结果或所有部署平台。
