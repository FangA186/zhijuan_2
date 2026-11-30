# BUG-20261009-018 修前证据

只读查询 job `cc4399d2-f252-4995-af5e-0c8deb1ae6dd` 对应的native run；未读取或记录模型正文、答案或推理文本。

- Native state：`status=completed`、`completed=true`、`partial=false`。
- Final output：字符串2213字符，`JSONDecodeError`第1行第2213列/位置2212；usage input=3267、output=948、total=4215。
- 预算reservation：HTTP 200、SUCCEEDED，token usage与native一致；该行的`finish_reason`和`content_json_valid`为NULL，不能据此确认provider函数结束原因。
- 安全结构探针：末字符为`}`；末字符删去后余下内容可作为JSON对象解析，结构括号计数多一个闭合，未发现未闭合字符串/结构。该探针不能归因额外闭合来自provider还是stream拼接。
- 原run未被重写或重试。没有证据表明其命中4096输出token上限，也没有证据说明它是截断结果。

修后合成回归在完整`finish_reason`、usage和`[DONE]`后提供无效JSON：proxy输出任何正文chunk之前拒绝，账本记`INVALID_OUTPUT`、`content_json_valid=false`、实际usage和finish reason；同一测试断言没有第二次上游调用。网络中断仍为`UNKNOWN`。
