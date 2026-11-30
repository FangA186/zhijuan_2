# BUG-20261009-028 修前证据

Root只读审计真实新job `fb1d3498-dc50-42d1-8488-344d803df0dd` / native run `run_b906fb8a3cd84a498ae5240a61453764`，并将预算reservation与该run明确关联；本文件不包含模型正文、答案或推理。

- Provider request完成状态：HTTP 200，`finish_reason=length`。
- 用量：input=9049、completion=4096、total=13145 tokens；strict-function arguments计长9902 chars。
- Budget reservation 869当时被代理记作UNKNOWN，因为stream parser在读到`length`时立即抛出，没有继续读取后续usage帧，也未给Hermes明确完成截断的结果。
- Hermes job状态FAILED；无draft输出。该job/reservation保留待root/Astra按可信账本read-back处理，不重发、不修改原记录。

该失败说明全卷mapping未受schema错误阻断，但4096 token输出帽不足以完成主卷mapping。修复为template_parser独立受信16384 token硬上限与180秒阶段期限；其他角色保持4096。流式finish_reason=length后继续读取usage，结算TRUNCATED_OUTPUT并向Hermes发usage-only chunk及明确截断错误；不补JSON、不重试。
