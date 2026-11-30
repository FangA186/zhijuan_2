# 影响
DEV-25 / FEAT-DRAFT-FIRST，用户明确要求参考卷来源切换牌堆与图标。
直接修改DraftRequirementSources与preparationMaterials.css，新增ReferenceSourceCard及referenceSourceStack.css。既有LibraryDialog、文件预览与上传用途处理复用，接口与数据库合同不变。
仅本地来源视图切换；隐藏背面不可交互。参考库选文件和本地选文件仍需显式动作，输入框补充不变。
11项回归、构建和4组浏览器动作/减少动态/权限/刷新验证通过；生成未执行。为恢复实际UI检查启动既有本地Docker与PG，无数据修改。
