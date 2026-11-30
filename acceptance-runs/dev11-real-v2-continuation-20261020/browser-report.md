# DEV-11 最终网页窄修与实际浏览器QA

2026-10-20。root以teacher身份在真实侧栏IAB完成当前流程；两张最终截图均498×764像素，此处不推测CSS尺寸。本轮未另跑宽屏或390专项，用户已豁免；本报告不是全部布局或90%视觉验收。

修复017：完成后NativeLayoutStatus曾继续静态提示“原生模板已就绪，可继续生成学生卷草稿”。root已以workflow completed与current_native_draft联合判断，改为草稿已生成、题目及版式待复核，并指向当前预览/下载。修复018：当前视口下预览原下载入口文字被hidden sm:inline隐藏，icon入口缺accessible name，真实getByRole按“下载原文件”查找no_matches；已补明确aria-label，Word/PDF下载入口均可定位并实际下载。

实际操作/回读：刷新后session v52，任务COMPLETED、workflow completed/current draft标签保留；Word预览3页、PDF预览3页，预览弹窗的“下载原文件”通过实际downloadMedia成功。browser-console.json为[]，本次测试console新增0；final-web-build.log构建PASS。

本轮记录时另只读核对实际Downloads字节：Word50782 bytes，SHA256 `024fda3f45fd2a7bef6155a7ddb2edc30c926db3c1e944bb28a5f2cd8fc4885c`；PDF349497 bytes，SHA256 `9913cdf7438ee1ca8e240cb439bea90d5fdfca187682463782f500450e572546`。均与final-delivery-audit中的后端/渲染登记相等，不只证明下载动作被点击。

边界：最终产物mechanical PASS、3页6图，但报告仍REVIEW/accepted=false，requires_teacher_review=true、26叶题待复核，答案与盲解NOT_RUN。usage_status仍PARTIAL_UNKNOWN、tokens_used=null，不把未知费用写成0；另真实render命令有23668 tokens已知用量。017/018仅按这两项可见反馈/可访问下载入口修复FIXED/PASS，不关闭主视觉/内容缺陷或签90%。

证据：native-status-before.txt、native-status-bug-search.json、preview-download-bug-search.json、browser-results.json、browser-console.json、final-web-build.log、final-delivery-audit.json、browser-completed-after-refresh.png、browser-pdf-preview-final.png（均在本目录）。本小块只补017/018与本报告，不改代码、work/Notion/root主报告。
