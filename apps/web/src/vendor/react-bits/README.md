# React Bits

已按官方手动源码安装方式接入知卷前端，使用 TypeScript + Tailwind 版本。
上游：https://github.com/DavidHDev/react-bits
安装说明：https://reactbits.dev/get-started/installation

## 已安装

| 组件 | 用途 | 依赖 |
| --- | --- | --- |
| Stepper / Step | 多步骤导航与内容切换 | @hugeicons/react、@hugeicons/core-free-icons |
| AnimatedContent | 内容出现和状态过渡 | gsap |
| SpotlightCard | 卡片指针交互 | React |

上游源码原样保存在此目录，版本与逐文件 SHA-256 见 `upstream.json`；许可证见 `LICENSE.md`。
GSAP 与 Hugeicons 已安装在 `apps/web/package.json`，锁文件记录精确依赖。
不要将此目录作为整个页面设计规范；业务布局、禁用原因、服务端步骤状态和权限仍由知卷组件负责。

## 使用

从 `src/pages/` 下引用示例：

```tsx
import { Stepper, Step, AnimatedContent } from '../vendor/react-bits';

<Stepper nextButtonText="下一步" backButtonText="上一步" completeButtonText="完成">
  <Step title="教材与要求">准备材料</Step>
  <Step title="考试设置">核对设置</Step>
</Stepper>

<AnimatedContent distance={12} duration={0.2} trigger="mount">
  <p>已保存</p>
</AnimatedContent>
```

这是组件用法示例，不代表已接入真实命题流程。生产步骤必须绑定服务端状态；不能直接以组件内部步骤替代业务门禁。
三份上游组件均包含减少动态效果偏好的处理；正式采用时仍须核对键盘操作、对比度、桌面和窄屏。

## 后续添加与更新

官方支持 shadcn/jsrepo CLI 和手动源码安装。本机访问 `reactbits.dev/r/` 返回 HTTP 403，因此本次从 GitHub 固定提交安装同一套官方源码。
添加组件时只取需要的 TS-TW 源文件和其声明依赖，保留许可证并更新来源记录。
更新前对比上游提交与本地适配，不覆盖业务组件；不要执行整个展示站的安装来替代组件安装。

本轮仅安装组件基础，未替换工作台页面。前端验证：在 `apps/web` 执行 `npm run build`。
