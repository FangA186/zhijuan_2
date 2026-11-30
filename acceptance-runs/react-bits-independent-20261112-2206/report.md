# React Bits 补测后的独立复核

日期：2026-11-12；执行：codex测试者和方案规划；关联 DEV-25。
环境：本机 /Users/fangzengxing/zhijuan_spec_v1_4；HEAD 5dca92db；存在大量既有未提交修改。
入口：http://localhost:3000/；使用 Screen 面板 Browser 的内置 Chrome。
结论：本次离线回归与限定范围页面检查通过；DEV-25 整体验收仍为 INCOMPLETE，不能声明 APP-E2E 或业务签收。

## 当前命令结果

| 检查 | 本轮结果 |
| --- | --- |
| .venv/bin/python tools/check_code_lines.py | PASS，0 maintained files exceed 200 lines；line-check.log |
| node --test tests/frontend_workbench_*.test.mjs tests/frontend_six_step.test.mjs | PASS，20/20，0 skipped；其中工作台16项、六步4项；tests.log |
| apps/web 下 npm run build | 退出0；tsc -b 与 vite build 通过，Vite 2.73秒 |
| impeccable detect --json 四个业务集成文件 | 返回 []，只代表静态检测结果 |
| .venv/bin/python tools/project_memory.py finish --task DEV-25 | FAIL；详见 finish.json，既有Bug检索过期及交接缺bug_ids |

构建提示 App-L6WVG96w.js 905.53 kB / gzip 283.21 kB，大于500 kB。未进行新增体积归因。
测试以状态和准入契约为主，不能单独证明动画、触控或真实模型流程。
未修改业务源码、依赖、功能/任务状态或 last_evidence；未提交、推送或发布。

## 证据复核

已读取 react-bits-supplement-20261112 的报告、verification-results.json、verify.cjs，核对9张截图存在及尺寸，查看AI出题截图。
原脚本通过 chromium.launch 另起Chrome，移动场景为 Playwright hasTouch/isMobile 模拟，不是真实手机，也不是本轮内置 Browser 实测。
原光斑检查只取 className/backgroundColor，未比较指针前后光斑变化；allSixStepsNavigated 等字段部分是固定赋值。
原减少动态效果检查在 networkidle 后取 visibility，能证明最终可见，不能单凭它证明立即可见或无过渡。
原补测未给出 DEV-25 finish 通过证据。本轮重新执行仍失败；200行通过与记录门禁通过是两回事。
原桌面AI截图处于淡入过程中，不能单张证明动画完成后的文字可读性；本轮已检查稳定状态并采样过渡。

## 本轮桌面实际操作（1280×800，教师视图）

1. 欢迎页宽1280，卡片宽680，无根级横向溢出；实际 hover 后光斑背景为 radial-gradient，光层透明度0.129106、边缘层0.080691。
2. 打开补测报告使用的会话 8f7700f4-fed8-5a9e-8ef2-69eecbcc6e4a；读取既有初稿，只导航，不修改题目或触发生成。
3. 真实返回状态下，AI出题导航禁用，不能把这份服务端会话称为原报告中已mock完成的会话。
4. 点击考试设置，requestAnimationFrame采样捕捉 opacity 从0到1、translateY从10px到0，约310ms恢复 transform:none；见 animation.json。
5. 点击初稿编辑、分值与检查、定稿下载，页面可进入且根文档宽1280；定稿确认按钮禁用，没有触发检查、导出或确认。
6. 为独立检查AI页，只在当前浏览器内存包装GET响应，注入示例考试设置；snapshot版本加偏移使页面刷新，runtime ready=false；所有fetch写请求阻断。
7. 夹具下AI页可进入；实际 hover 概览卡片，光层透明度0.0425919、边缘层0.113578；观察到径向光斑，卡片位置x38.4、宽337.8，没有遮挡文字。
8. AI生成按钮禁用并显示“验收夹具：禁止实际生成”；夹具没有写回服务端，不能作为真实业务流程通过证据。

## 本轮窄屏操作（375×760同源页面框）

当前浏览器工具未提供根窗口尺寸/触控/系统媒体偏好设置，使用同源iframe形成375px真实文档视口。
这覆盖响应式CSS与鼠标/键盘操作，不称为手机触控或根窗口移动仿真。

1. 空白会话35bce1d1-66c4-5375-850c-ec4478a3de4f：仅第一步可用，后五步禁用。文档宽375。
2. 输入“独立窄屏验收文字，不发送”，清空按钮启用。第一次自动定位点击被固定发送底栏挡住；向下滚动后按钮位于y563.9、宽46高40，实际点击清空成功，值为空。
3. 教材入口实际点击后进行了关闭操作，最终无打开的dialog；本轮没有采集弹窗打开状态的可靠尺寸，因此不新增弹窗适配通过结论。
4. 同一页面框载入有初稿会话；沿用仅浏览器内存的设置夹具，逐个点击考试设置、AI出题、初稿编辑、分值与检查、定稿下载。
5. 各阶段文档scrollWidth均375；AI信息卡x16、宽337、右边353，单列布局；导航有局部横向滚动。见 narrow.json。
6. 实际查看AI页和定稿页截图：内容在窄屏纵向排列，固定操作区存在；未验证所有内部表格、长文档和所有滚动末端的视觉状态。

## 减少动态效果与清理

在窄屏页面框内模拟 matchMedia 对 reduced-motion 返回true，再切换至AI页。
首个采样约8ms即 opacity=1 / transform=none / visibility=visible，直到356ms保持稳定，见 reduced-motion-simulated.json。
此结果只证明组件减少动态效果分支，不冒充系统偏好切换验证。
操作结束移除页面框、恢复fetch并导航回空白会话，清除所有临时注入。刷新后恢复真实禁用状态。
桌面观察期间 error/unhandledrejection 数组为空；未捕获首次加载之前的console历史，因此不声明全程console clean。

## 验收范围与待办

- 已符合：六步准入未由生产代码放宽，现有状态测试通过；普通过渡与光斑实际响应得到补证；桌面与375px已查页面无根级溢出。
- 未改且未重新验收：score_x100、学生公开投影、版本失效、可信检查、Hermes隔离、服务端角色权限及教学质量。
- 未执行：计费模型生成、发布、修改既有试卷、重新导出。参考acceptance/full-cases.yaml的生成和权限验收不由本报告代签。
- 仍待：DEV-25记录闭环；完整根窗口移动仿真/触控；系统减少动态效果；全程控制台及真实生成业务链。
- P2性能观察：构建大包提示，需按需分析；未认定本轮新增性能回归。
- 审查维度：实现与主题局部一致；响应式为限定范围通过。无完整键盘/对比度/性能量测，不编造五维总分。

截图：desktop-ai-and-narrow.png、ai-desktop-and-375.png。数据为本轮实际浏览器返回；示例试卷标题与设置为内存夹具。
本轮自动任务查询为空，无待暂停监控。同步与交接结果见 delivery.md。
