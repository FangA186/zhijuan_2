# DEV-08 后端复验 2026-10-05

执行范围：当前工作树的题目版本编辑、当前结果读取、原生用量终态回执与占位裁决边界。未提交、未推送、未重启既有服务、未调用模型。历史 handoff004 的913项测试不作为本轮验收证据。

## 当前结论

- BUG-20261001-046：原有事务、opaque token、If-Match、结构/分值拒绝、append-only已有；编辑后仅产生不可人工解除的失效marker，没有重检入口。现保存时生成新版本的受信deterministic报告，旧blind/reviewer均不沿用，缺失语义证据继续REVIEW。当前job的question_revision_id同步，叶子/槽位旧裁决清除。
- 当前题目读取改为同一SQL statement快照连接current job/result，保留spec/plan revision/hash fence，candidate与edit_revision取同一行。未用旧job结果绕过当前版本检查。
- BUG-20261005-001：终态事件原先可以用其他run_id覆盖admitted run的usage，也会继承上一终态的flags。现先核对admitted ID再修改snapshot，每个终态单独写native proof；不完整native/partial/missing usage仍未知。矛盾total或重复native ID不得结算，金额不推算。
- BUG-20261005-002：PG裁决API原先使用内存mock，允许旧审批返回或重新提交。生产持久模式写入返回501，GET先刷新再返回空当前审批集合，保留历史记录。本地mock明确SIMULATED。

## 本轮证据

- `failure-before.txt`：修前10项合成测试，5 failures、1 error，覆盖混run receipt、继承旧flags、不完整证明和编辑无新检查报告。
- `offline-tests-final.txt`：79项直接离线回归PASS，无skip；包含新边界、编辑、Worker结算、Hermes用量、生成、review、模板worker及workflow safety。过时mock更新为新的current_results读取面；真实SQL spec/plan围栏另由PG验证，未放宽安全期望。
- `postgres-tests-final.txt`：6项实际PostgreSQL集成测试PASS，无skip。root创建且授权唯一写库 `zhijuan_dev08_review_20261005`，连接前核对原loader host=127.0.0.1与原dbname=zhijuan_local，替换为专库，子进程环境不传模型key。仅003/004/007迁移和合成数据。
- PG验证：同token并发仅一200、另一412；活动任务/发布/kind/score/stale令牌拒绝且无history写入；连续编辑归档revision1/2；UPDATE/DELETE历史被DB触发器拒绝；编辑后新检查与新token刷新一致；当前spec和plan变化隐藏旧结果。
- HTTP契约验证使用实际FastAPI/TestClient与真实PG，synthetic exam测试harness仅覆盖current-only路由限制以隔离测试ID，生产限制未改。验证If-Match缺失428、格式422、成功200、stale412、新client读取新token、PG裁决写501/读空。此不等同实际浏览器验收。
- `source-hashes.yaml`记录freeze时源文件指纹，仅辅助识别变化。

## 不变量与未验收范围

| 项目 | 结论 |
| --- | --- |
| score_x100整数及冻结slot结构 | 符合：现有validator硬失败仍拒绝保存 |
| job/slot/revision/content绑定opaque token | 符合：同一SQL读取、transaction If-Match围栏、真实并发验证 |
| 编辑后旧检查与审批失效 | 符合当前安全边界：清除旧检查/裁决，禁止PG未受信审批重挂 |
| 新版本deterministic重检 | 已实现并通过离线与PG验证；语义缺证据仍REVIEW |
| MIN-08真实重新盲解与受信版本审批 | 未实现/未测；不能声明完整MIN-08 PASS |
| 正式发布 | 生产route仍501，本轮未扩展 |
| 原生完整用量才结算 | 合成回归符合；未执行新的计费run，不声称新的真实用量验收 |
| 学生公开投影与Agent隔离 | 本轮未修改；不代签这些范围验收 |
| 浏览器、桌面/窄屏、角色 | 本轮后端未实测，交由Astra独立验收 |
| 常用数据库/既有业务数据 | 未写；root另行授权验收专库部署007 |
| Notion/任务finish | root负责；本报告不代签DONE |

## 迁移与保护

007 DDL不需修改；其revision列和append-only触发器在新专库已实际执行。root确证已有验收专库尚未部署007，必须经本轮授权部署后才能验证浏览器保存。没有去除或放宽publish501、活动任务、冻结结构/分值、schema strict或未知用量边界。
