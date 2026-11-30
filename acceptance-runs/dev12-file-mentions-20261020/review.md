# DEV-12 独立复核

由budget_admission代理只读复核，不编辑代码、不写实时数据库、不调用模型。初轮发现refs-only空正文仍可授权advance_workflow/update_spec的P1，root交后端窄修并保留authority-before.log的2项失败。修后独立23项后端新引用/authority与16项前端引用/发送用例通过（均为开发回归，不是实际网页）。最终结论：本轮未修阻断0。

已核对：当前会话original注册、source SHA/版本、所选asset及派生lineage、总文字额度、未解析拒绝、pending File快照索引、refs幂等摘要、文件名剥离及不可信字段。空正文变更拒绝，clarify只读及真正直接教师指令保留。

旧限制：普通消息未知POST的pending仅保存在内存，同signature同key；刷新或修改内容可产生新key，普通message准入不全面禁止RECONCILING。本轮没有自动重发旧run，也不声称全部UNKNOWN场景被封闭。

真实IAB由root独立操作，见browser-report.md。此复核不代签整卷90%或独立Astra最终验收。
