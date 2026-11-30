# PPT Master 后端接入

2026-11-23，DEV-38。用户授权接入 PPT Master 后端，首页展示由 DEV-36 管理。首个接口接受主题、可选原文和页数，返回可编辑 PowerPoint；后端采用官方 Quick Generate 文字输入工作流。不同演示用途由主题和原文描述。文件上传与原生模板套用见下方 DEV-40 增补。外部图片服务、旁白和视频另行接入。

## 依赖与运行

PPT Master 固定为官方 v6.7.3，提交和 Skill 子树指纹见 `install/ppt-master.lock.json`。在仓库根用 `.venv/bin/python install/ppt-master.py` 安装，可用 `--source /path/to/clone` 复用对应 Git 对象，用 `--wheelhouse /path/to/wheels` 离线安装。完整上游 Skill、脚本、模板、许可证和署名文件保存在项目专属运行目录，文字生成所需 Python 依赖使用独立虚拟环境。

服务沿用 FastAPI、PostgreSQL、事务性发件箱和 Celery。用户简报在每次执行的只读 materials 目录内。dsh SDK 使用当前模型、协议和本机临时凭证代理，运行于单任务 macOS 沙箱。Skill 和解释器可读，原始简报禁止写入，网页、子 Agent 和外部素材服务不参与。官方检查及导出完成后，服务核对导出回执、PPTX 结构、原生可编辑文本和页数，记录文件哈希。超时或模型请求送出后失联进入待核对状态，不自动再次送出。结果文件位于 `.runtime/presentation-exports`。API 和 worker 使用相同项目文件系统。本次复用既有数据库表，无迁移。

## 接口

| 方法 | 路径 | 行为 |
| --- | --- | --- |
| GET | /v1/presentations/capabilities | 查询安装标志、版本、支持的输入及输出 |
| POST | /v1/presentations/jobs | 明确允许模型调用后创建任务，返回 202 及 job_id |
| GET | /v1/presentations/jobs/{job_id} | 返回状态；成功后含 download_url、哈希与文件大小 |
| GET | /v1/presentations/jobs/{job_id}/file | 下载通过校验的 PPTX；未完成或校验失败返回 409 |

真实提交可能产生模型费用。每次逻辑请求使用一个稳定的 `Idempotency-Key` 请求头。同键同内容返回原任务，同键不同内容返回 409。显式字段 `authorize_model` 必须为布尔值 true；主题 1–500 字，可选原文至多 50000 字，页数为 1–40 的整数，默认 8 页。状态包括 QUEUED、RUNNING、COMPLETED、FAILED、RECONCILING。权限沿用本机教师接口。查询和输入校验直接返回本地结果。

示例请求体：

```json
{
  "topic": "面向五年级学生讲解月相变化",
  "source_text": "围绕上弦月、满月、下弦月组织讲解。",
  "slide_count": 6,
  "authorize_model": true
}
```

接口字段与响应示例可通过本机 /docs 的 presentations 分组查看。已启动的任务依赖锁定的源版本，升级前处理队列中的旧任务。回退时先停止接收新演示任务并核对在途任务，再一同回退 API 路由和 worker 分发；已保存文件和任务记录可保留。

[官方仓库（固定版本）](https://github.com/hugohe3/ppt-master/tree/622bf0148bca4f697b0184322c7e2aa2a04520a2)

## DEV-40 参考材料与版式模板

用户于 2026-11-23 要求在 PPT 制作页面上传演示文稿、Word、PDF 与 TXT，作为创作素材和命题、模板要求。沿用本机教师权限、原先的提交授权、队列与下载接口。

- 新接口 `POST /v1/presentations/materials?filename=...` 接收原始文件字节，Content-Type 为 `application/octet-stream`。成功返回 201 及 `id/name/size/format/slides`。文档转换与文字提取在本机运行。旧版 DOC、PPT 经隔离 LibreOffice 转为 DOCX、PPTX；图像 PDF 的无文字页走本地 OCR。单次任务最多 10 个附件，合计 50 MB。原始文件名只作展示，私有存储和工作目录使用服务端 ID 和受控文件名。
- 创建任务新增可选 `materials: [{id,role}]`；用途支持 `reference`（参考内容）、`requirements`（命题与排版要求）、`template`（仅一个 PPT/PPTX）。缺省或空数组沿用旧文字请求的幂等指纹。含附件的重试绑定顺序和用途。能力查询返回可上传的后缀。
- Worker 在单次 dsh 只读 materials 内放置对应文件、按段落或页提取的正文以及用途清单。普通素材继续走 Quick Generate。指定模板时从上传文件运行 PPT Master 原生 roundtrip，按用户主题、要求和页数套用源页。交付前核对 roundtrip 回执、源文件及导入清单哈希、导出质量、页数、可编辑文本及产物哈希。页面移除操作移出本次选材，已提交任务引用的本机附件继续保留。
- 兼容与恢复：新前后端一起发布。回退前处理引用附件的在途任务；早先纯文本任务继续使用原有工作流。当前沿用本机单教师文件系统，不向浏览器提供任意路径或附件目录列表。
