# 变更影响

DEV-29，main HEAD5dca92db。保留已有未提交改动。
直接：AGENTS.md、ExamSettingsView.tsx、PaperSetupOptions.tsx、GuidanceFields.tsx。功能为材料理解后的考试设置。
用户批准规则与显示简化；字段值、校验、提交接口、计费确认、试卷生成逻辑不变。不新增默认值或后台推断。
现有相关6项前端测试/构建与真实桌面窄屏表单检查见report.md；旧测试加载器3项失败保留且baseline复现。
回滚只恢复本次局部显示修改，不覆盖用户其他改动；AGENTS用户明确规则不得未经用户要求撤销。
