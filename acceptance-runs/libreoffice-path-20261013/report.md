# LibreOffice命令发现修复

任务DEV-09；BUG-20261013-004；2026-10-13。

只处理用户指定的转换器缺失问题。机器已有Codex附带LibreOffice，但服务常用PATH目录没有soffice，项目也未配置ZHIJUAN_SOFFICE_PATH。现有docx_to_pdf通过该变量或shutil.which查找程序，其他隔离与输出校验未改变。

唯一运行环境修改：新增 /opt/homebrew/bin/soffice 软链接，指向已有原生可执行文件。未安装软件、未改业务代码/环境密钥文件、未重启任何服务。

使用清空继承变量且只保留服务常用PATH的命令环境，command -v解析到新增入口，soffice --version返回LibreOfficeDev 26.8.0.0.alpha0，退出码0。首次wrapper相对路径失败已纠正，详见configuration.json。

按此前用户要求未运行测试套件、浏览器测试或实际DOCX转换。未重发失败任务/调用模型，旧会话FAILED状态未被伪改为成功。命令可发现并启动的配置修复已完成，不代表旧任务已恢复或转换全流程已验收。

影响：本机服务的默认soffice查找获得已有安装入口；原显式ZHIJUAN_SOFFICE_PATH优先级、转换隔离、文档输入与PDF输出校验不变。若将来Codex清理对应本地依赖目录，该软链接需要重新指向有效安装。

恢复：仅删除本轮新增的/opt/homebrew/bin/soffice软链接；保留其指向的已有软件。无需数据迁移。
