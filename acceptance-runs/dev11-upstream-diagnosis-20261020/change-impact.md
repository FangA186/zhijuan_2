# DEV-11 上游诊断变更影响

本轮行为：为proxy补安全HTTP阶段与错误分类，修正未知事件误判；不修改模型/凭据/题目/旧费用记录。直接调用方为SSE stream→helper→账本与Hermes；新增helper只读挂载，原服务与旧账本保留。

验证：HTTP诊断70项及独立29项，兼容76项（重叠）；真实schema-only上游1485tokens但本地旧白名单误拒，新六图248356B探针完整成功2964tokens。无真实原卷重发/页面操作/答案调用。旧f35无法回溯，费用UNKNOWN不变；最终产品验收未做。

信任边界：只有白名单状态/MIME/错误code/param与安全trace入日志，非SSE最多8193B程序分类不输出正文；未知非error/reasoning整帧丢弃，不提供终态或usage；错误/坏帧/畸形terminal不默认成功。
