# DEV-08 Bug Notion 回读 r2

生成时间：2026-10-01 08:50:10 UTC

范围：仅DEV-08本地Bug记录；Notion用于镜像，不作为产品验收证据。

数据源：[知卷｜Bug 修复记忆库](https://app.notion.com/p/17d2f4a6209345f38337c1e0d5b4cb2f)（f3c8bff7-9608-47a4-8a3c-6084d22e8677）。

结果：41 条本地 DEV-08 Bug 记录全部通过本轮真实 Notion fetch 回读；标题、状态、正文可见文本、当前导出 hash 与同步元数据均匹配。当前 `notion-export` 中 DEV-08 待同步数为 0。

r2增量包括：

- 原页指纹刷新：BUG-20261001-002, BUG-20261001-003, BUG-20261001-004, BUG-20261001-005, BUG-20261001-009, BUG-20261001-010, BUG-20261001-013, BUG-20261001-018, BUG-20261001-021, BUG-20261001-022, BUG-20261001-024, BUG-20261001-026, BUG-20261001-027, BUG-20261001-031, BUG-20261001-033。更新正文仅同步本地记录中的补充证据，没有扩大旧证据的结论。
- 032、038：原页追加本地记录已冻结的Astra实际 API、桌面、刷新证据，并在同步后逐页回读。
- 015：按最新记录首次创建页面，逐页核对标题、状态和完整正文后登记哈希。
- 041、042：保留上一轮针对新增Astra/API证据的原页更新与回读。

读取方法：对每个 DEV-08 YAML 计算当前指纹和预期正文，通过data source按Bug ID排重，逐页fetch并核对标题、状态、正文可见文本、`notion-sync.json` hash及回读完整性。Notion对文件名自动链接、标点转义以及041英文空位行内代码的渲染按可见文本标准化。

| Bug ID | URL | 导出 hash | 回读 |
| --- | --- | --- | --- |
| BUG-20261001-001 | [Notion](https://app.notion.com/p/3eba7a41f60a81789071d80178a01474?pvs=204) | `e7cbb99bcd888622f3207b6c8585e92ba8186befc5771e200c8435e6c97c794f` | PASS：标题、状态、正文、hash |
| BUG-20261001-002 | [Notion](https://app.notion.com/p/3eba7a41f60a81e09e78c9d6c67663f3?pvs=204) | `50ed7a87c199470f57ab9df7fb32e436238173a4d5a28ad4e7e483e64eaf6f4a` | PASS：标题、状态、正文、hash |
| BUG-20261001-003 | [Notion](https://app.notion.com/p/3eba7a41f60a815eb19beda96fbe5572?pvs=204) | `90dbeaa845bdcf90107283b8820172acd2f9becc02940326e37927a2b4a1aad4` | PASS：标题、状态、正文、hash |
| BUG-20261001-004 | [Notion](https://app.notion.com/p/3eba7a41f60a81f2809bdfc68da3eaf1?pvs=204) | `00cf975d31beb8e77c78bf3e9032d693b428c4d71ebd1e26f2a9e3aca88ae73b` | PASS：标题、状态、正文、hash |
| BUG-20261001-005 | [Notion](https://app.notion.com/p/3eba7a41f60a81799728ed522e914667?pvs=204) | `ef82709148cb1a4d6a04bee169d4eb482880ad4f4ed89b887d92373bf5fdb47e` | PASS：标题、状态、正文、hash |
| BUG-20261001-006 | [Notion](https://app.notion.com/p/3eba7a41f60a8145b431e57c8cad1fce?pvs=204) | `f7210aa81ccc2a3484ade96820c221c1b11ab5bea4fc41e436193fc36020cd21` | PASS：标题、状态、正文、hash |
| BUG-20261001-008 | [Notion](https://app.notion.com/p/3eba7a41f60a818691e8dabf30e37788?pvs=204) | `bd788861154cbb681b947be4f9373c3ccf000a8207c74bd29495592d1c3bed31` | PASS：标题、状态、正文、hash |
| BUG-20261001-009 | [Notion](https://app.notion.com/p/3eca7a41f60a813292b3eee712b93514?pvs=204) | `4084c71442e99e8789e4b8ea9757c01a169fcbba00e59b736191a6c9864b775f` | PASS：标题、状态、正文、hash |
| BUG-20261001-010 | [Notion](https://app.notion.com/p/3eca7a41f60a8193bfacde03ef09bf69?pvs=204) | `c02b74eb15963b9f08c07f68eff99481912bf547e8fca044db1e75be35e0d6d1` | PASS：标题、状态、正文、hash |
| BUG-20261001-011 | [Notion](https://app.notion.com/p/3eca7a41f60a81f18072fd3fba149129?pvs=204) | `2e6d6567bdcbfaca76f43e76db75e1225ce7244d43fa70884da6801040f9547a` | PASS：标题、状态、正文、hash |
| BUG-20261001-012 | [Notion](https://app.notion.com/p/3eca7a41f60a816fb224ec09f52e4842?pvs=204) | `9f90e96f7e13ff1a1ba2ca123139a9c76a850ba7072fdb0210aefedd8c6cb959` | PASS：标题、状态、正文、hash |
| BUG-20261001-013 | [Notion](https://app.notion.com/p/3eca7a41f60a81318e30df2e7e4da45b?pvs=204) | `de869c919d4e2ce248dd1aabbc65c689c6e9fb67cf24149098452d339f88ccf3` | PASS：标题、状态、正文、hash |
| BUG-20261001-014 | [Notion](https://app.notion.com/p/3eca7a41f60a81ca9ef6d31b5ce38079?pvs=204) | `4e424ceb4f115e3fe7f16809892d3f3cc883873c359f7f3e9bb5586678ae56d8` | PASS：标题、状态、正文、hash |
| BUG-20261001-015 | [Notion](https://app.notion.com/p/3eca7a41f60a81578149ff91aa5fa967?pvs=204) | `55f668107da3812a5e18fdc2b4c5021a5df51152f1451dde9ca7f81c7de6bd8e` | PASS：标题、状态、正文、hash |
| BUG-20261001-016 | [Notion](https://app.notion.com/p/3eca7a41f60a81bdbdaac32a2ed5225c?pvs=204) | `630d0400f1155cfc7c4340620f281f9aeedf4910b591f49c062b8f3f56b578fa` | PASS：标题、状态、正文、hash |
| BUG-20261001-017 | [Notion](https://app.notion.com/p/3eca7a41f60a81008641d2bbaca4e02d?pvs=204) | `87c123c59d6ae39d7c41004a6c138cc886aeaaa70ac7a784864f7571a6c6d5a8` | PASS：标题、状态、正文、hash |
| BUG-20261001-018 | [Notion](https://app.notion.com/p/3eca7a41f60a819f8a4fd103711a5105) | `4b6eaad54d7c8fa543e2547c716ad7cad809b6bf4bffec7119a4f0f9b5ffefdc` | PASS：标题、状态、正文、hash |
| BUG-20261001-019 | [Notion](https://app.notion.com/p/3eca7a41f60a8184b1e4d1d6955a6e16?pvs=204) | `ab3dbd677659498e70e79758918d6bb6d9647b877ccebb46d6dd99293e88ec56` | PASS：标题、状态、正文、hash |
| BUG-20261001-020 | [Notion](https://app.notion.com/p/3eca7a41f60a8123b0c1d3f61bad41ae?pvs=204) | `8ed44557089fdaaa5175dc09d13da6b290300db49b48aa4b673809abda3b671e` | PASS：标题、状态、正文、hash |
| BUG-20261001-021 | [Notion](https://app.notion.com/p/3eca7a41f60a8177b053fdd9bccb4a76?pvs=204) | `d2d7fac16a05c08f9fb7e5a207ec3479e31b4c2f04d3f3997b51cc10348ef664` | PASS：标题、状态、正文、hash |
| BUG-20261001-022 | [Notion](https://app.notion.com/p/3eca7a41f60a8176ac0efcb6f5d8fd66) | `2cc38ee1a81045edaed5abe6aaac41752e2b2c1cda9daa746043b6b648ae791d` | PASS：标题、状态、正文、hash |
| BUG-20261001-023 | [Notion](https://app.notion.com/p/3eca7a41f60a81a68eeff9d07a1d65b3?pvs=204) | `902440d8cd096f2a8e10954cfc7f2ae190240c751154ef9a1c4f9f68dda88638` | PASS：标题、状态、正文、hash |
| BUG-20261001-024 | [Notion](https://app.notion.com/p/3eca7a41f60a812ba295db8cdb762f0f?pvs=204) | `943e75503f9372a34a2e8737d8dca26dd2189ec54c6fc54d8c115a6efc534a11` | PASS：标题、状态、正文、hash |
| BUG-20261001-025 | [Notion](https://app.notion.com/p/3eca7a41f60a8108b060feaf6514c66f?pvs=204) | `9d510499f846ace46d0f9d2df031e586f3530e3e73aa13d8affa11762386954e` | PASS：标题、状态、正文、hash |
| BUG-20261001-026 | [Notion](https://app.notion.com/p/3eca7a41f60a81a992c0c7a258e996c2?pvs=204) | `41d4b76d88ac803a8780953ff31d75a420996fe6134b19106484f5fe08cd2bf0` | PASS：标题、状态、正文、hash |
| BUG-20261001-027 | [Notion](https://app.notion.com/p/3eca7a41f60a81649d5cefdd98df0f1d) | `9ed1cdfc68ae04db6dc99ad7e9cdb12d4729baa9fd03bc3578c5eba94053bd38` | PASS：标题、状态、正文、hash |
| BUG-20261001-028 | [Notion](https://app.notion.com/p/3eca7a41f60a8136998dd6f668ad7527?pvs=204) | `f8f97112779d918c683ae61fdd60aa2ba46fe7e1f02ad1288066765045706ff5` | PASS：标题、状态、正文、hash |
| BUG-20261001-029 | [Notion](https://app.notion.com/p/3eca7a41f60a8103810de29fae43b116) | `8921131437dbb264f086ae819564f6f81c16de0ff34629dbcc9e533fa66ee6ea` | PASS：标题、状态、正文、hash |
| BUG-20261001-030 | [Notion](https://app.notion.com/p/3eca7a41f60a81398b10fc3755e64c72?pvs=204) | `47fe8ffea3648e56bb226902879c91ee4ec620d95d7458d034fc3eead380ae25` | PASS：标题、状态、正文、hash |
| BUG-20261001-031 | [Notion](https://app.notion.com/p/3eca7a41f60a815c884bd8b0bd9052f8?pvs=204) | `57f8fe6f37ade5c9218b6af208e3878e23d5bf20cc9a3611843c44d31f2d29c2` | PASS：标题、状态、正文、hash |
| BUG-20261001-032 | [Notion](https://app.notion.com/p/3eca7a41f60a81e0a33dcd3559cd60fc) | `f71388967596b56082405bd7a41d37c98cf260aef6a2ffb30befa58ed349ad9b` | PASS：标题、状态、正文、hash |
| BUG-20261001-033 | [Notion](https://app.notion.com/p/3eca7a41f60a8111bd30d85fcbdfd84e) | `ff6d53d667642b0a068960359a3a5dcdeefca6bbb182b754dca995dfba0a2400` | PASS：标题、状态、正文、hash |
| BUG-20261001-034 | [Notion](https://app.notion.com/p/3eca7a41f60a81fd8953fafb86854419) | `0f72d4eda9f72cfa0e8514d0e4ef9211f9bff749c5b3eb461538415798da3206` | PASS：标题、状态、正文、hash |
| BUG-20261001-035 | [Notion](https://app.notion.com/p/3eca7a41f60a81c8a72ff37827536f14) | `b175a9f099b1032ceab6845b794060efc163fa6d1329bb3551c4b46d6ef24d76` | PASS：标题、状态、正文、hash |
| BUG-20261001-036 | [Notion](https://app.notion.com/p/3eca7a41f60a8184bb87d2f18c5027c3) | `aa204e2a0d81bad9a7a859b991ec4ad1d8eb8580e635d887b86854b93de528bc` | PASS：标题、状态、正文、hash |
| BUG-20261001-037 | [Notion](https://app.notion.com/p/3eca7a41f60a81219eace3a50ad7650a) | `1ec3385239975b69ef085a520b6b13edf0ffa5c1fa3c346bc0b31f31015df025` | PASS：标题、状态、正文、hash |
| BUG-20261001-038 | [Notion](https://app.notion.com/p/3eca7a41f60a8130acc8dd71ef9ee9f0?pvs=204) | `56da99a142fe1d9b88587d940ae928d29ad98c2453051e66b8afa654016b1049` | PASS：标题、状态、正文、hash |
| BUG-20261001-039 | [Notion](https://app.notion.com/p/3eca7a41f60a81d88f75c41250a02e3a) | `8303ab5b657faef66e5a8f72613774e2a87ac3f2c0dc857198e6358907d2cc61` | PASS：标题、状态、正文、hash |
| BUG-20261001-040 | [Notion](https://app.notion.com/p/3eca7a41f60a816cb646c891fa0920bd) | `e6803c8427ce5357391b735273e6fe01fd3341a6f80b691245a6f524ea54eb8c` | PASS：标题、状态、正文、hash |
| BUG-20261001-041 | [Notion](https://app.notion.com/p/3eca7a41f60a81bdb2eac9ea41c0d90c) | `f23c0b2355e69a24d823ad322969166ffd13335a0d24ec82d30e79fba4533dbc` | PASS：标题、状态、正文、hash |
| BUG-20261001-042 | [Notion](https://app.notion.com/p/3eca7a41f60a81b79cf1f107926f13be) | `8a22b4f19653e099c51b06eb4c85d6c5345348f7a75aedd1f48acfac7d9a5c0d` | PASS：标题、状态、正文、hash |

边界：本报告是 2026-10-01 UTC 的同步快照。Notion 是本地记录的镜像，不代表题目、模型输出或页面验收。根代理后续仍计划为035/036/040追加真实第二轮证据；本地 Bug 记录变化后需按新导出指纹再次增量同步。与DEV-08无关的待同步项不纳入本报告。
