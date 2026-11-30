# 上传文件选择卡片：独立视觉验收

执行者：gpt-6-astra high。日期：2026-10-07。**限定视觉范围PASS，application_verified=false。** 本轮只验“上传本次参考卷”卡片，不复用Oct05报告作为新PASS，不扩展业务、模型或数据库验收。

## 环境与受检版本

- 隔离API8018与Web3002实时HTTP200；Chrome154.0.8037.98，新的临时profile/CDP9340，命名session `dev08-picker-astra-20261007`。
- 桌面1440×1000、窄屏390×844；仅查看现有spec17，未修改提示词、地区、模板或数据库。
- 唯一受检产品文件：`apps/web/src/pages/foolproof-setup/wizard/TemplateUploadPanel.tsx`，91行，SHA-256 `9c42d3fc98871d564bf35aea3d2e4b30bd5a042186214118e1a50b9c56fcd75d`，与Sol冻结值一致。
- 代码冻结前没有取得旧裸input的实际截图，未把历史图片冒充本轮before。当前卡片实际截图已查看。

## 实际检查

| 范围 | 结论 | 证据 |
|---|---|---|
| 桌面视觉 | PASS | 卡片图标、必填badge、格式/10个/单15MB/总30MB说明清晰；卡片宽742px，主按钮154px；document宽1434不超过视口1440。card-desktop.png/json。 |
| 390px布局 | PASS | 卡片、装饰选择入口和主上传按钮按窄屏排列；卡片与上传按钮均268px，左右58/326，document宽384不超过390。card-mobile.png/json。 |
| 原生输入与整卡点击 | PASS（入口） | input仍是multiple file，accept保持PDF/DOCX/PNG/JPG/JPEG，display=block、opacity=0，整卡中心命中原生input；aria-label为“选择参考卷文件”，aria-describedby正确关联格式说明。card-desktop.json。 |
| Tab与焦点 | PASS | 聚焦原生input后Shift+Tab/Tab能返回该input，focus-within为true；CSS过渡结束后的2px indigo ring实际可见，桌面/390均留图。focus-desktop-settled.json/png、focus-mobile-settled.json/png。初始即时CSS采样处于过渡起点，未用它误报焦点失败。 |
| Enter/Space/点击 | PASS（入口限定） | 每个视口分别按Enter、Space并点击，真实input click各触发一次，共6次。仅在input click监听中preventDefault抑制最后打开系统chooser的默认动作；未读、选择或注入文件，未改变权限设置。keyboard-click-desktop.json、keyboard-click-mobile.json。 |
| 空文件/必填/禁用 | PASS | 本轮files=0，上传按钮disabled，必填badge及格式/数量限制可见；原有已确认上传参考卷继续展示。没有按上传按钮或修改业务条件。card-desktop.json、card-mobile.json。 |
| 网络与控制台 | PASS | 455条浏览器请求无写入请求、无template-search请求、无8000请求；页面错误0、console warning/error0。只读API确认spec ETag仍17、附加prompt仍空。本轮模型0、DB写0。runtime-verdict.json、network.json、errors.json、console.json。 |
| 真正选择文件、选N文件、长文件名、原件预览和unknown重试 | NOT_RUN | 不重试此前被拒绝的file chooser/blob/文件权限，不用程序注入File模拟真实用户选择。该范围不在本轮视觉PASS之内。 |

Sol现有构建与7项直接相邻mock回归见`../frontend/report.md`；Astra已读测试内容，它们支持来源/确认门禁及模板恢复逻辑，**并未证明已选N文件或长文件名在实际浏览器中的布局**。Astra没有重复运行这些已通过测试。

## 结论与边界

本次卡片空文件视觉、原生焦点与键盘选择入口、禁用状态通过；没有发现本轮产品缺陷。实际系统文件选择器与已选态明确未测，不声明完整上传E2E、正式权限或整卷APP-E2E。

所有用户未提交代码保留。没有修改产品源码、提交、推送、触发模型/检索、上传POST、业务参数写入或数据库操作。常用Chrome与8000/3000未被操作。

收尾：源文件hash再次核对一致，仅关闭本人的CDP9340临时Chrome；截图与证据保留，用户日常Chrome未停止。
