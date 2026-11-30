# BUG-20261009-021 修前证据

来源：Astra在专用合成UI草稿上报告的实际操作；模板仅包含合成源段，无真实试卷答案。

- 操作：将 source `s7` 从 `unclassified` 通过教师界面改为 `document` 并保存。
- 草稿保存：HTTP 200，生成 `draft_version=18`，文档中新增s7块且对应unresolved移除。
- 私有接口：`GET answers?draft_version=18`仍返回unclassified包含`s7`；同一source同时出现在公共草稿和私有未归类结果。
- 原件与草稿版本保留；未发生解析或计费调用。Astra随后撤销回到v19并暂停复验，未覆盖该修前状态。

该证据来自子代理现场回报；当时未持久化原始response文件，本报告只记录允许审阅的状态与source ID，不保存答案或原文内容。
