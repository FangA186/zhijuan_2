# React Bits 组件基础安装

日期：2026-11-12。用户提供官方仓库并要求安装。范围为前端第三方组件及依赖安装；未改业务页面、不登记功能完成，也不借无关任务结项。

## 结果
已按官方手动源码安装方式保存 TypeScript + Tailwind 的 Stepper、AnimatedContent、SpotlightCard，带许可证、固定提交和逐文件哈希；源码未改。位置 apps/web/src/vendor/react-bits/。使用示例见该目录README.md。
依赖精确锁定：gsap 3.13.0、@hugeicons/react 1.1.10、@hugeicons/core-free-icons 4.3.3。
既有React19、Tailwind3、Vite和docx-preview均保留；未添加整套展示站依赖。第三方原样源码按项目规则免200行限制。

## 验证与边界
npm ls三项依赖通过；npm run build（TypeScript及Vite）通过，1903模块，保留原有大包提示；代码行数门禁0超限。四份上游文件哈希与固定提交一致。
本次没有业务页面接入和浏览器验收；构建成功不等于页面改版或组件可用性终审。用户现有试卷会话不变，未模型调用、提交或推送。
安装后npm audit报4项：katex low、postcss-selector-parser moderate、source-map-js high、vite high；未涉及新增的三个包。本轮不做破坏性依赖升级。

## 失败尝试与恢复
reactbits.dev/r/返回HTTP403，按官方支持的手动源码方式从GitHub固定提交取源。
初次npm命令误在仓库根执行；确认只生成本轮三项依赖后，将其package.json/lock/node_modules移至.runtime/react-bits-misplaced-install留存；实际依赖已安装在apps/web，没有覆盖已有前端修改。

## 后续设计约束
React Bits是交互组件来源，不替代布局设计。后续按教师操作流程验证信息层级、密度、主操作、键盘及桌面/窄屏。Stepper不得以本地步号替代服务端准入；已安装不代表现有工作台改好。
