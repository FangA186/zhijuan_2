# 开发中失败观察

- 第一轮真实绑定197条binding/221条role因错误跨owner复合selector被严格拒绝，候选保存在任务中；错误堆栈 binding-first-rejection.txt。
- 纯数组schema首次扩展错误接受prompt/option混用，旧否定断言失败；已改同质两分支，原否定断言保持。嵌套anyOf还触发旧测试的items路径KeyError，展平为scalar/option-array/prompt-array三分支后通过。
- 字段图最初竖向堆标签与原整行旋转90度不符；已增加源规则线几何证明与旋转fresh绘制。旧白图正fixture不满足新证明，修为真实旋转规则线fixture，缺线/多线/反向/篡改仍拒。
- 一次30项WIP组合产生3失败5错误，原临时同名日志后被覆盖；这里保留已知执行摘要，不伪造原始输出。修复后新的整合日志41项通过。
- 源p65/p122缓存页界混run原填充探针失败；严格output-only split后197段均可填，源未改。
- 新进度组件曾被macOS大小写Vite缓存误解析，真实页面空白；改不同组件名并仅重启web，实际页面恢复，旧运行未重发。真实导入链证据和失败截图保留。

以上均为开发证据与回归边界，不是最终页面/成卷验收。
