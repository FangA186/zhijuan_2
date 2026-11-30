# 附件大小单位修复
任务：DEV-11；2026-11-05；仅待发送附件大小格式。

原复现：42867 / 1024 / 1024 保留一位得到 0.0 MB。
改为按原始字节选择 B / KB / MB，42867 字节显示 41.9 KB。
直接修改：apps/web/src/lib/fileSize.ts、apps/web/src/pages/conversation/ConversationComposer.tsx。
无接口、权限、上传限制、模型或成本变化；上传仍需用户发送。
7 个运行时边界断言通过：0、1、1023、1024、42867、1048576、52428800 字节。
npm run build 通过，有既有大 chunk 提示，见 build.log。
用户后续提供的 Chrome 截图确认真实桌面显示 41.9 KB，文字与附件仍保留。
浏览器未验证：代理连接超时；未做独立桌面操作、刷新或窄屏验收，不声明 APP-E2E。
回滚仅还原本次 import/显示表达式并删除新增 formatter，不覆盖其他工作。

# 发送禁用只读诊断
GET /v1/workbench/sessions/ef492a27-af84-5ab5-b9bf-21b9ac39e6c7 返回 can_upload/can_message=true，但 execution_runtime.ready=false，原因 WORKER_UNAVAILABLE / DISPATCHER_UNAVAILABLE。
GET /v1/readyz 返回 NOT_READY，worker/dispatcher 心跳失效，budget 代理 HTTP 503；database/broker/author/solver 检查正常。
未启动服务、未发送附件、未触发模型；与文件大小显示无关。
