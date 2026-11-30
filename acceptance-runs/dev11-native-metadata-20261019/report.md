# DEV-11 原生合并元数据标题修复

状态：OFFLINE_PASS；浏览器未验证。未重启服务、未改数据库、未请求模型。

已有真实结构xml-p2为三年级语文单文字容器，旧合同缺少可用的有限合并元数据selector。本次新增context/grade_subject_label，仅由公开规格中的非空grade_label与subject_label拼接。已有string/null及有限选项数组合同保持兼容；三处严格schema同步。

教师工作台新增补齐标题信息绑定按钮，调用现有注册router中的专用POST native-metadata-binding。服务要求If-Match会话版本、源hash与manifest digest匹配、没有活动/UNKNOWN/RECONCILING任务、保存的年级与学科完整、源首题之前唯一replace单part [null]文本与拼接值逐字相等，并存在唯一同段unresolved。只替换该selector并移除该观察，结构版本递增，全manifest及public shape重新校验。既有save_structure使授权、模板确认、蓝图及生成job引用失效。未添加泛用绑定编辑器、原文模板、发布批准或自动生成。

验证：47项定向离线测试通过（tests.log）；npm run build通过；tools/check_code_lines.py通过，零超过200行的维护文件。测试覆盖真实OOXML渲染、私有答案排除、未就绪元数据、上下文有限白名单、版本hash冲突、活动任务拒绝及既有原生/composite/repair guard。

影响：原生context生成、Hermes解析合同/提示、原生校验编译、工作台教师专用修正入口和按钮。无迁移、无新增计费调用。源精确不匹配时保持待核对，不猜测教材/年级别名或保留源内容。现有会话待当前模型结束并受控加载新服务后，经真实按钮采用。最终Word/PDF及页面验收由主任务补充，本文不能作APP-E2E或最终学生卷通过证据。

Bug：BUG-20261019-001；检索凭据progress/generated/bug-search/DEV-11.json。Notion待同步。主任务统一填写handoff和finish，避免覆盖其账本。
