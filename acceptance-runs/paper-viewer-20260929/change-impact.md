# DEV-06 变更影响

本次行为：新增本地只读试卷资料页面，读取现有 `reference-papers/catalog.json`，筛选并预览已保存的 PDF／图片，Word 提供下载。

直接影响：`tools/paper_viewer.py`、`tools/paper_viewer_static/`、`docs/local-development.md` 与专属测试。仅监听 127.0.0.1:8089；不修改教材目录、试卷原件、业务接口、命题或审核流程。原卷访问使用目录内已登记文件路径并校验解析后路径，拒绝越界文件。

验证：单元测试、浏览器桌面与窄屏操作、代码行数和 JavaScript 语法检查，结果见 [报告](report.md)。当前试卷资料的采集、地区与教材匹配准确性不在本次页面验收范围。
