# Word旧预览失效与重建验证

2026-11-15，DEV-25，BUG-20261115-001。main / HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879；保留用户既有未提交修改，无提交推送。

## 改变

Word安全策略标识从word-inplace-v1.20261114.6提升为word-inplace-v1.20261115.1；服务端既有renderer_current投影使旧完成任务不再作为当前预览复用。前端新增完成时再次检查renderer_current，拒绝旧worker迟到结果的下载。源文件、历史任务和历史产物不删除、不改写；无需迁移。

本次处理的是安全规则升级后的预览缓存，不承诺发现/修复所有产品缺陷。没有改变题目、署名、评分、版式、安全白名单或采用/定稿门禁。

## 失败复现与离线验证

- before-backend.log：新增旧版本投影断言在修前失败。
- before-frontend.log：旧worker迟到完成应拒绝下载的断言在修前失败。
- backend.log：57项相关检查通过（版本投影、安全/页眉页脚/格式/署名/策略/worker）。随后新增旧问题源重建失败不保存测试，cache-tests.log中4项专项通过；与前组重叠3项，合计58项不同后端用例。
- frontend.log：11项通过，含旧预览重建、当前结果复用、过期迟到完成拒绝、安全失败不回退旧下载、署名修订失效。
- build.log：前端构建通过。code-lines.log：0文件超过200行。
- 合成旧问题源含夹带答案说明；当前worker明确FAILED且store.saved为空，无新下载对象；禁止模型/PDF入口的mock断言保持。

## 真实运行与浏览器

先只读确认generation_jobs中QUEUED/RUNNING为0，随后重载launchd com.zhijuan.local.api和com.zhijuan.local.worker。不重发PAUSED/RECONCILING任务。

API 127.0.0.1:8000、Web localhost:3000，独立Playwright Chromium。使用既有验收会话4058bcab-da02-5c69-81f9-35cd8015309c，仅按Word按钮触发本地无模型重建。

- 重载前旧任务f9ce3478-c1d1-4888-82af-b1934dd54c34投影renderer_current=true；重载后false。
- 教师1440×900：编辑→打印预览→Word，真实POST /layout-jobs仅1次，生成任务63390e24-cca3-4c14-840d-37e04075ddce；下载hash与服务端候选一致。
- 刷新并重进预览，再次下载：POST为0，复用同一新任务。
- 教师390×844：预览、下载、刷新后再下载，POST均为0，根宽无横向溢出；截图已查看。
- 两种宽度切换审核员：Word按钮禁用并说明只读。
- 两种宽度控制台/页面错误均0；browser.json记录结果，截图保留。
- runtime-after.json：新任务renderer为20261115.1，attempts=0；旧任务仍COMPLETED、renderer仍20261114.6，未改写。
- 四次下载hash均为3063e3cd89ad62e57ae15042d2a15390fcc863aa90bcf8120e55362953c7013b，与修前正常样卷完全相同。升级安全版本不会凭空改变正常文件内容。

## 边界

acceptance/full-cases.yaml关于版本变化后旧证据不可复用：本次验证预览层的renderer失效，新任务不借用旧检查。原采用/审批流程未修改，未重做全流程签收。

学生公开内容、安全失败不保存、历史不可变、Word-only无PDF/模型边界符合本轮测试。没有重新进行WPS逐页视觉验收：本次渲染字节完全相同且不改变排版，旧WPS证据只指向同字节样卷，不外推所有模板。

原有复杂模板、身份体系、评分文案冲突和PDF限制仍在；DEV-25继续IN_PROGRESS。

## 记录闭环

Bug记录检查及finish PASS；本次BUG-20261115-001、原DEV-25明细与Notion总览均更新并回读，指纹已登记。此前其他Agent未同步的Bug仍属于历史待补范围，本轮未宣称全库同步。
