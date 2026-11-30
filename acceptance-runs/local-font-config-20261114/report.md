# 本机字体发现与有序回退

2026-11-14，DEV-25 / FEAT-REFERENCE-LAYOUT。HEAD 5dca92db，main，保留现有未提交改动。

## 改变与范围

转换读取本机系统/WPS字体；新增将 ~/Library/Fonts 中字体文件复制到临时转换目录。原sandbox仍禁止读取HOME与网络。字体配置用accept在原字体之后加入明确宋/楷/黑回退，不修改DOCX字体声明，不伪装字体元数据。renderer提升为draft-containers-20261114.3-fonts1，新任务与旧产物区分；历史冻结产物未改。

修前宋体、楷体_GB2312、黑体、个人安装的Noto Serif CJK SC均匹配日文Hiragino Maru。修后前三者分别匹配Songti SC、Kaiti SC、Heiti SC；Noto精确读取临时目录中复制的个人字体。真实隔离LibreOffice转换PDF实际嵌入STSongti、STKaiti、STHeiti及NotoSerif。after.png已人工查看，四行清晰、无裁切。仍提示三个原字体缺失，严格模式不会把替代字体当原字体。

## 验证

- tests.log：8项定向测试PASS，含个人字体隔离复制、非字体文件排除、严格检查和PDF损坏阻断。
- probe.json、before.pdf、after.pdf：真实转换及嵌入字体证据。probe.py可复现；无模型调用。
- regression.log：28通过、3失败。baseline-regression.log使用修前字体配置与renderer复现同3项失败：2项旧mock接口不存在、1项旧模型名断言不符。非本轮引入，未修改无关逻辑或放宽断言。
- code-lines.log：200行门禁通过。
- acceptance/full-cases.yaml的字体/模板变化后审批失效要求：renderer已升版；原任务/审批未重写，完整API失效链本轮未测。
- 题目/图片/分值/学生公开投影均未修改；本轮不操作真实试卷、运行任务或发布。

## 限制与待办

SimSun安装未完成：本机标准字体目录/应用/下载与Spotlight仅找到字体描述信息，无可安装原字体；用户确认没有文件。不得把Songti SC安装冒称SimSun。取得可信字体文件后安装至用户字体目录并复验实际字体身份。

未重启现有API/worker，现有进程是否加载新代码未确认。浏览器未验证，未重建原试卷，WPS3页/PDF5页差异仍未验收。旧20261114.3报告不证明新字库版本排版通过。DEV-25保持IN_PROGRESS。

Notion总览、原DEV-25明细与补录BUG-20261016-002已写后回读，指纹已登记。finish记录门禁PASS，不等于字体安装或完整应用验收。
