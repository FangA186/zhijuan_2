# 许可边界

本轮联网读取官方PyPI元数据及项目许可文件，原文保存在同目录。仅完成本地POC准入信息采集，不代替产品商用审核。

- PaddleOCR 3.7.0、PaddlePaddle 3.3.1、PaddleX 3.7.2：已安装包元数据为Apache 2.0；保留现有权重，不因框架许可直接认定每个权重许可。既有12个模型的逐项权重归属待实际引擎运行清单核对。
- Docling 2.139.0：MIT；包与`docling-slim`分层分发，默认安装引入torch、RapidOCR等运行依赖。这些必要依赖不作为新增候选选型。模型未下载，本轮不能认定其权重许可已经核实。
- Typst 0.15.1：Apache 2.0。官方arm64发布资产digest已获取，将本地计算比对；字体遵循各字体自身许可，此次使用系统已有字体，不新分发字体。
- MinerU 4.0.12：`LicenseRef-MinerU-Open-Source-License`，不能记为纯Apache。在线服务需显著注明使用MinerU；合并关联方MAU超过1亿或月收入超过2000万美元需另行许可。代码许可原文见`MinerU-LICENSE.txt`。默认本地模型、外部依赖及下载权重各有单独许可；本轮不下载权重，不声称完成权重商用准入。

参考：

- https://pypi.org/pypi/docling/2.139.0/json
- https://pypi.org/pypi/mineru/4.0.12/json
- https://github.com/docling-project/docling/blob/v2.139.0/LICENSE
- https://github.com/opendatalab/MinerU/blob/master/LICENSE.md
- https://github.com/typst/typst/blob/v0.15.1/LICENSE
