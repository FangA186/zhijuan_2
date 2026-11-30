import type { ExamPreset } from './examTextbookPresets';

export const primaryPresets: ExamPreset[] = [
  {
    stage: "小升初", subject: "语文", label: "小升初语文模板",
    description: "统编版 · 五、六年级",
    books: [
      {id: "4d2e2415-46d3-47f4-8393-30707820123c", title: "小学语文统编版六年级上册", leafCount: 57},
      {id: "46fcb680-0486-4d3c-8d25-073bdf922c8e", title: "小学语文统编版六年级下册", leafCount: 60},
      {id: "edbd7846-7206-42ec-8be5-f690e9d873aa", title: "小学语文统编版五年级上册", leafCount: 54},
      {id: "117306e1-40c4-4106-bebb-b01a34927951", title: "小学语文统编版五年级下册", leafCount: 57},
    ],
  },
  {
    stage: "小升初", subject: "数学", label: "小升初数学模板",
    description: "人教版 · 五、六年级",
    books: [
      {id: "948ac1e5-1586-4ca7-b0d5-14f6e52583b9", title: "小学数学人教版六年级上册", leafCount: 38},
      {id: "b7084be4-6fec-4073-86bc-9a2eafed88e0", title: "小学数学人教版六年级下册", leafCount: 44},
      {id: "39d25324-a03d-4c79-94ca-1d45f3282f65", title: "小学数学人教版五年级上册", leafCount: 45},
      {id: "f4184328-83db-4a43-8dab-bb9df75597a6", title: "小学数学人教版五年级下册", leafCount: 35},
    ],
  },
  {
    stage: "小升初", subject: "英语", label: "小升初英语模板",
    description: "人教版（主编：吴欣） · 五、六年级",
    books: [
      {id: "3dd0836b-749b-fe34-588c-29e553010f49", title: "小学英语人教版（PEP）（三年级起点）（主编：吴欣）六年级上册", leafCount: 20},
      {id: "638a0cc9-69a5-4369-8472-69148c719583", title: "小学英语人教版（PEP）（三年级起点）（主编：吴欣）六年级下册", leafCount: 20},
      {id: "755ed193-6bd9-b5a4-7022-df5ccfd38a1f", title: "小学英语人教版（PEP）（三年级起点）（主编：吴欣）五年级上册", leafCount: 20},
      {id: "f76bb763-3652-46b0-8674-0d4e529ecc55", title: "小学英语人教版（PEP）（三年级起点）（主编：吴欣）五年级下册", leafCount: 23},
    ],
  },
  {
    stage: "小升初", subject: "历史", label: "小升初历史模板",
    description: "道德与法治 · 古代文明、近现代历史",
    books: [
      {id: "ace2e6c4-7e1e-44b2-8941-1997d65da4f0", title: "小学道德与法治统编版六年级下册", leafCount: 2, unitIds: ["e898f8ce-de32-3ef5-9203-edd1f8126b53"]},
      {id: "15b6e6e6-2c1b-4d29-bf40-77b1770208ef", title: "小学道德与法治统编版五年级下册", leafCount: 6, unitIds: ["9d2319f2-0303-38c3-b9f7-9ed763ec9cea"]},
    ],
  },
  {
    stage: "小升初", subject: "政治", label: "小升初政治模板",
    description: "道德与法治 · 统编版 · 五、六年级",
    books: [
      {id: "675929d6-df3f-4bb7-a730-2e3dea509d16", title: "小学道德与法治统编版六年级上册", leafCount: 9},
      {id: "ace2e6c4-7e1e-44b2-8941-1997d65da4f0", title: "小学道德与法治统编版六年级下册", leafCount: 10},
      {id: "5d49d413-2502-4e5e-8af0-dad7ca59d533", title: "小学道德与法治统编版五年级上册", leafCount: 10},
      {id: "15b6e6e6-2c1b-4d29-bf40-77b1770208ef", title: "小学道德与法治统编版五年级下册", leafCount: 12},
    ],
  },
  {
    stage: "小升初", subject: "物理", label: "小升初物理模板",
    description: "科学 · 光、热、计量时间与能量",
    books: [
      {id: "8ae7e58b-7545-a17f-0175-731767bd02d6", title: "小学科学教科版六年级上册", leafCount: 7, unitIds: ["9118f16f-d7b7-30cd-8e17-f730f7bc37be"]},
      {id: "8ae7e58b-7545-a17f-0175-73172b7a02d4", title: "小学科学教科版五年级上册", leafCount: 14, unitIds: ["27050814-c009-3371-8cc3-7a4980355fe0", "d9632547-6343-3a1c-9e58-c577e1604e7e"]},
      {id: "8ae7e58b-77b3-bac9-0178-0f686984008c", title: "小学科学教科版五年级下册", leafCount: 7, unitIds: ["04feca1f-6832-39e2-9798-c4219fd47891"]},
    ],
  },
  {
    stage: "小升初", subject: "化学", label: "小升初化学模板",
    description: "科学 · 物质的变化",
    books: [
      {id: "ff808081-8214-b259-0182-15140b3a006e", title: "小学科学教科版六年级下册", leafCount: 7, unitIds: ["1126a0d7-b9fc-3994-8614-3a746526374a"]},
    ],
  },
  {
    stage: "小升初", subject: "生物", label: "小升初生物模板",
    description: "科学 · 生物与环境、生物的多样性",
    books: [
      {id: "ff808081-8214-b259-0182-15140b3a006e", title: "小学科学教科版六年级下册", leafCount: 7, unitIds: ["1685ca1e-4708-3842-b15a-d51c3faa09e3"]},
      {id: "8ae7e58b-77b3-bac9-0178-0f686984008c", title: "小学科学教科版五年级下册", leafCount: 8, unitIds: ["c4de7f33-2edf-30e1-a429-bb7cccdd0809"]},
    ],
  },
  {
    stage: "小升初", subject: "地理", label: "小升初地理模板",
    description: "科学 · 地球运动与地表变化",
    books: [
      {id: "8ae7e58b-7545-a17f-0175-731767bd02d6", title: "小学科学教科版六年级上册", leafCount: 7, unitIds: ["4d599eb8-7300-33e3-8ab8-8da4e01b6d27"]},
      {id: "8ae7e58b-7545-a17f-0175-73172b7a02d4", title: "小学科学教科版五年级上册", leafCount: 7, unitIds: ["544b4ad3-6eb1-36e3-a133-57e1dea43219"]},
    ],
  },
];
