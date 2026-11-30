# DEV-39 `/ppt` 页面视觉重设计验收（参考 ppt.ai）

2026-11-25，macOS arm64，`main`，HEAD `5dca92db`。参考 `https://ppt.ai/zh/online-ppt-maker-ai` 的居中 Hero 与一体化悬浮输入卡设计重排 `/ppt` 页面，完整保留首页布局、三张不可点击静态样页（含 `?example=report` 排序）、后端四接口对接逻辑及全部参考文件上传/粘贴/用途选择能力。

## 变更要点

- **居中 Hero 与柔光画布**：浅蓝紫柔光渐变自然过渡到纯白底面，居中双行标题（深墨+品牌蓝强调）与单行简介，半透明顶栏保留知卷入口与胶囊「返回首页」。
- **一体化悬浮输入卡**：将「主题」「参考正文（选填）」整合为统一圆角输入框架，焦点高亮清晰；底部工具栏左侧收敛为「添加文件」胶囊按钮（带已选数量徽标，保留全局粘贴监听与用途/版式模板选择）和紧凑「页数」胶囊输入，右侧放置简短费用提示与蓝紫渐变「生成 PPT ↑」主按钮。
- **附件与状态视觉统一**：已上传文件以紧凑圆角标签条呈现在输入区底部，任务状态卡与待恢复卡沿用同一居中宽度与卡片圆角，下方三张静态参考样页保持不可点击并补齐居中标题与卡片描边。

## 验证结果（Chrome `158.0.8127.37`，`1440×900`）

- `.venv/bin/python tools/check_code_lines.py`：PASS（0 个文件超过 200 行）。
- `cd apps/web && npm run build`：PASS（`tsc -b && vite build` 通过）。
- `node --test tests/frontend_presentations.test.mjs tests/frontend_workbench_chrome.test.mjs`：12/12 PASS。
- 桌面 Chrome 实测：
  - 首页居中「新建试卷」与顶栏「PPT 制作」未受影响，进入 `/ppt` 只读本机 `/v1/presentations/capabilities`（零 POST）；`/ppt?example=report` 将「工作汇报」排第一，`<figure>` 内零交互元素，点击不跳转，「返回首页」正常。
  - 表单校验、多文件上传（`.pptx` 选为「版式模板」+ `.txt` 选为「参考内容」）、连点单次提交且 `materials` 顺序和角色准确入参、轮询完成、离线样稿 PPTX 下载 SHA-256 一致、下载 409 错误拦截均通过；零未预期控制台错误与页面异常。
- 未测项：真实模型计费生成仍待用户确认后执行。

[首屏截图](ppt-hero.png) · [已附文件截图](ppt-with-files.png) · [已完成态截图](ppt-completed.png) · [浏览器记录](browser-result.json)
