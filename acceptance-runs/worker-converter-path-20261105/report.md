# Worker转换器路径修复
2026-11-05，DEV-10，BUG-20261105-003。
本次任务142150bd-d5f0-4c51-8d9f-bc856517017b于19:44:51在preprocessing失败：原件隔离预处理未能确认完整性；未调用模型：缺少LibreOffice转换器。
根因：恢复worker时通过launchctl直接执行Python wrapper，PATH未包含转换器所在目录；_soffice仅检查显式配置或PATH。转换器本身已安装。
修复：在本地.env显式配置ZHIJUAN_SOFFICE_PATH为已安装的运行时转换器；无其他配置修改、不记录密钥。确认无活动作业后重启本项目worker。
验证：模拟launchd最小PATH，以现有docx_to_pdf隔离转换原同名42867字节文件，生成403307字节合法PDF；conversion.log。实际readyz READY；PG调用账本0；原失败任务未重发。
限制：未触发模型、未重试上传；浏览器未验证。通用页面错误缺少具体转换原因，未在本轮改UI；端到端解析仍待用户重试后核对。
