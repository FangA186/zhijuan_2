# 多样卷真实解析与可靠性验证

任务：DEV-12；本轮覆盖上传与结构解析调用链。用户要求四份根目录 Word、云南 PDF 和当前失败的混合材料分别测试，95% 为待证明的整体目标。

现场：main，HEAD 5dca92dbc0623998aae37f8bffeb4d013e104879，大量既有未提交修改均保留；未提交、推送或清理。

直接变更：structure_runtime 提供物理页坐标契约；template-structure-parser Skill 区分纸面页码和物理页；structure_feedback 将确定的历史页码错误映射为安全提示；ConversationalWorkbench 在失败终态显示服务端安全原因。

不改变：原卷内容、页码越界校验、原生保真校验、UNKNOWN 状态、旧费用及旧失败。无迁移，不降低验证规则。新解析按独立会话计费，矩阵不自动重试。

验证：12 项离线回归已通过，包含双页拼版、越界子题拒绝、未知结果和混合附件。六组真实调用已准入，结果继续记录 observations.json。最终学生卷生成、逐页视觉和预览下载尚未通过，不把解析成功计作交付。

风险：多图 Word 的既有 STRUCTURE_ONLY 限制；PDF 原版式成卷能力；模型随机输出错误。六组固定样本不能证明任意试卷95%成功率。首次失败、受限修复、最终交付必须分列。

后续定位：两组PDF和地理复测均明确声明材料组成员但漏反向关联。新增 structure_group_normalization，仅补齐唯一明确声明，原严格校验不变，接入 Hermes final_payload。见 DEV-057 决策；24项定向回归PASS。只读回放：两个PDF物理页引用及完整结构PASS，地理复测完整结构和native编译PASS；未改写旧失败或记作新上传成功。
