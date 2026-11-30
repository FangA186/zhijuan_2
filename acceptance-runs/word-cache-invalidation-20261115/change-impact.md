# 影响记录

DEV-25 / FEAT-REFERENCE-LAYOUT；main HEAD5dca92db，未提交现场保留。
直接修改word_inplace/compile.py版本与referencePrintPreview.ts完成分支；既有layout_state.public_layout负责版本兼容投影，未重写。
行为：旧安全版本首次预览触发新任务；新版本复用；旧worker迟到完成拒绝下载。历史文件仍保留，不清库不迁移，不触发PDF/模型。
版本边界：安全检查规则也是renderer身份的一部分，未来安全规则改变必须同步升级版本并验证旧缓存失效；不能因正常输出hash不变省略。
验证/结果：见report.md和原始日志。用户本次明确授权直接修复，服务无活动任务时重载；未提交推送。
回滚：可恢复本次代码改动但须继续把受影响旧安全版本标为过期；不能单独降回.6重新放行旧结果。历史任务无需回写。
