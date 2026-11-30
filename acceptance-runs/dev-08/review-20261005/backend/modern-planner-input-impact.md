# DEV-08 规划父槽位输入合同强化

实际首次modern规划spec7/job a8a2b874-136f-4c94-9408-4be6d04d5244，输入为1父material_group/2叶子，模型最终返回新增slot_002，通用schema通过但原bind_design正确拒绝。安全只读诊断见modern-planner-diagnostic.json；原失败job与4252 tokens保持，不重放调用。

root明确授权本次输入合同强化：planning_input深拷贝通用SCHEMA，以当前冻结父槽位数量设置本次output_schema slots.minItems/maxItems，以父槽位ID清单设置slot_id.enum，同时提供expected_top_level_slot_ids。child_slots仍保留在父槽内，生产skeleton构造逻辑不变。

边界：这是通过Hermes送入模型输入的软合同明确化，未修改provider通用strict schema，不宣称provider强制；不改Skill、预算、模型或原binder。最终接收仍严格检查集合、重复、conflicts、难度及考点，不补造或删去模型输出。

验证：modern-planner-input-tests.txt记录26项直接离线PASS，含新测试1父2叶子的schema只允许父ID、不同请求与global SCHEMA不相互污染、新增槽位仍被bind_design拒绝，以及原planner/strict-output回归。维护行数0超限，diff检查通过。本次源码已freeze，实际新UI主动规划由root reload Worker后Astra执行，不能把离线合同检查当作新的真实规划成功。

记录：沿BUG-20261001-033追加范围明确化事件；不把模型违约扩大为服务端构造矛盾。实质性结果待独立新请求验收。未提交/推送/模型调用/数据库写入。
