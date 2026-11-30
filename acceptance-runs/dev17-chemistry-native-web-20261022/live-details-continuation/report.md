# DEV-17 完整公开题面展开补齐

本检查点为本地实现与隔离验证，未代签浏览器验收。没有重启服务、模型调用、Git提交/推送/清理。

## 失败复现（修复前）

先新增 tests/test_generation_live_details.py，再运行隔离 unittest。首次结果为 5 项执行，3 ERROR / 1 FAIL / 1 PASS：

- 长题与选项用例：`KeyError: 'question'`，原投影仅600字excerpt。
- 父材料用例：`KeyError: 'context'`，原details未给共用材料。
- 图预览用例：原模块不存在完整题面图预览解析能力。
- 时间用例：连续message.delta合并后timestamp实际仍为`2026-10-22T07:00:00+00:00`，预期最后合并时刻`2026-10-22T07:00:05+00:00`。
- private污染拒绝用例原本通过，保持拒绝。

上述为本轮实际工具输出的摘录记录；没有把摘要构造为原始失败日志。

## 改变

- 只有整份candidate通过student-only schema后，completed条目增加完整QuestionPublic叶题及祖先共用材料；祖先children清空，避免把兄弟题混入单题。
- 摘要仍最多600字。details展示完整prompt、options、数学/表格、共用材料及已验证公共图片。旧快照缺可选字段时保留原摘要fallback。
- 只对本叶题/祖先实际引用的asset读取内容寻址文件，并用现有trusted renderer验证。PNG/SVG以data URI预览，避免独立会话误请求current试卷资产。缺图或不受信图明确标为不可预览。
- 图预览缓存最多128项，key包含asset_id、alt、精确bytes、元数据SHA256；命中仍重新load_diagram核当前bytes的SHA并重读元数据。缓存仅节省图片复现，不影响业务验证。
- message.delta合并时更新时间，保留完整增量和原事件条目。

## 验证

- backend-tests.log：12项PASS，无跳过。覆盖长题大于600字、完整选项、多层父材料、private污染、可信SVG、坏图/坏元数据、缓存防损坏、真实合并时间，以及已有公开流边界用例。
- frontend-tests.log：2项SSR行为PASS，覆盖完整内容/选项/材料/图、private不呈现、旧字段fallback、任意URL不加载。
- npm run build --prefix apps/web：实际构建PASS；只有已有大chunk提示。
- code-lines.log：0个维护文件超过200行；所改文件diff空白检查PASS。

额外尝试旧tests.test_activity_stream时发生导入失败：`ImportError: cannot import name 'output_chunks' from 'tools.live_budget_stream'`。该旧测试未执行，不计通过；未扩大修复该无关入口。

## 当前44题大小与性能（只读）

同一job当前44题完整generation_display为279,285 UTF-8字节（约273KiB），含38个唯一公共图，base64合计229,868字符。图缓存冷构造1.0730秒，暖构造0.8518/0.8778秒，包含仓库读与逐题schema校验；未缓存业务验证。SSE只发送版本通知，图片随GET安全snapshot读取。

## 待root继续

题目执行结束后安全重载API/worker（当前执行中未重启），实际桌面与390px验证摘要/展开全部/单题展开/图片加载/父材料/刷新；用当前题真实public_chars变化与时间证明公开流，不以SSR或旧截图代替。
