# 教材卡片封面视觉对齐验收（2026-11-17）

用户反馈：材料页左侧“教材”为空时只是一块空白卡片，右侧“参考卷”有牌堆视觉，左侧也应有同类封面图形。

## 改动

- `DraftRequirementSources.tsx`：未选教材时不再渲染纯文本按钮，改为与参考卷同构的封面牌堆：两张 3:4 封面卡（后层偏移、前层白色封面 + 书本图标 + “教材库 / 选择教材”），前层整张可点击，`aria-label="选择教材"`，标题区保留“教材”与右侧箭头。
- `textbookStack.css`：补 `.wb-textbook-empty` 卡片布局、封面 hover 轻微上浮/描边过渡；复用既有 `.wb-cover-stage`/`.wb-stacked-cover` 尺寸与阴影，与右侧参考卷卡对齐。
- 已选教材状态沿用原 `SelectedTextbookCard`/`TextbookStack`，未改动；选择弹窗、`bookButton` 焦点恢复、只读/上传权限逻辑不变。

## 验证（PC 桌面 1440，按 2026-11-16 要求不跑窄屏门禁）

- 真实浏览器会话 `b93a9e52…` 材料页：`wb-textbook-empty` 1 个、封面层 2 个、`选择教材` 按钮 1 个；右侧参考卷牌堆 2 个；无横向溢出；控制台 0；失败请求 0。
- 点击封面可打开“教材与范围”弹窗（dialog_open=true），截图 `textbook-stack-dialog.png`、`textbook-stack-desktop.png`。
- 新增 `tests/frontend_textbook_card.test.mjs`（1 项）守护空卡片的牌堆/可点击/文案结构；构建通过；200 行门禁 0 超限。
- 未做：手机/平板布局（按现行要求不验收）；已选教材的封面图/翻页未重复测试。

证据：`textbook-card.json`、两张截图、`build.log`。
