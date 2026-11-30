import type { ExamPreset } from './examTextbookPresets';

export const highPresets: ExamPreset[] = [
  {
    stage: "高考", subject: "语文", label: "高考语文模板",
    description: "统编版 · 必修、选择性必修",
    books: [
      {id: "8ae7e58b-77b3-bac9-0178-1548699901fb", title: "高中语文统编版选择性必修 下册", leafCount: 52},
      {id: "5f325e4e-50ac-4bf0-948d-00e1adf9b69d", title: "高中语文统编版高一必修 上册", leafCount: 59},
      {id: "5ab21a30-f60a-42ce-a813-90b2f73966cf", title: "高中语文统编版高一必修 下册", leafCount: 43},
      {id: "fcd20fd4-1ab9-4783-bbf1-7ef3cc06bf0a", title: "高中语文统编版高二选择性必修 上册", leafCount: 26},
      {id: "ad6c02a4-2380-414f-b1c0-59e73c29d309", title: "高中语文统编版高二选择性必修 中册", leafCount: 30},
    ],
  },
  {
    stage: "高考", subject: "数学", label: "高考数学模板",
    description: "人教A版 · 必修、选择性必修",
    books: [
      {id: "85c19ef2-23a4-43b6-94dd-8c7898639b5d", title: "高中数学人教A版必修 第一册", leafCount: 68},
      {id: "e6cee4d7-9cb8-4475-b851-a1059302cd50", title: "高中数学人教A版必修 第二册", leafCount: 68},
      {id: "18153545-1540-4a4b-9ebe-d266ddf1ab18", title: "高中数学人教A版选择性必修 第一册", leafCount: 38},
      {id: "0670472a-8dc5-4cad-aeaa-d7b0afecd222", title: "高中数学人教A版选择性必修 第三册", leafCount: 49},
      {id: "fa45aaae-30d3-4132-a041-0ea0c59fa4b3", title: "高中数学人教A版选择性必修 第二册", leafCount: 24},
    ],
  },
  {
    stage: "高考", subject: "英语", label: "高考英语模板",
    description: "人教版 · 必修、选择性必修",
    books: [
      {id: "42bb696f-cb72-446f-9fd9-afed0dc50773", title: "高中英语人教版高二选择性必修 第一册", leafCount: 41},
      {id: "7dc81670-4682-4bc2-87cd-f9b843d230cb", title: "高中英语人教版高二选择性必修 第二册", leafCount: 40},
      {id: "9b661b42-54bc-48c5-9b03-21a03c78176f", title: "高中英语人教版高一必修 第一册", leafCount: 48},
      {id: "75399b4d-e3e1-4dfa-8f53-39abb8fb0a7a", title: "高中英语人教版高一必修 第三册", leafCount: 40},
      {id: "f5aa0d4b-88b5-47fb-864e-dab60d73b671", title: "高中英语人教版高一必修 第二册", leafCount: 40},
      {id: "2ffd7e2f-d83f-45b6-9a85-f6c655861f04", title: "高中英语人教版选择性必修 第三册", leafCount: 44},
      {id: "4ebdf6c8-4c90-4537-88ea-3902a6676598", title: "高中英语人教版选择性必修 第四册", leafCount: 61},
    ],
  },
  {
    stage: "高考", subject: "历史", label: "高考历史模板",
    description: "统编版 · 必修、选择性必修",
    books: [
      {id: "5640dc0b-6e9f-4d76-bafc-8b134409a11d", title: "高中历史统编版高二选择性必修1 国家制度与社会治理", leafCount: 19},
      {id: "b0eb3867-72ff-482c-b448-86ef0b74715d", title: "高中历史统编版必修 中外历史纲要（上）", leafCount: 31},
      {id: "0cd1da98-7b0a-4e95-b4df-0134b2d40e6a", title: "高中历史统编版必修 中外历史纲要（下）", leafCount: 25},
      {id: "8ae7e58b-759c-c8e1-0175-cf9e48c2017a", title: "高中历史统编版选择性必修2 经济与社会生活", leafCount: 16},
      {id: "8ae7e58b-759c-c8e1-0175-cfa2ac3701aa", title: "高中历史统编版选择性必修3 文化交流与传播", leafCount: 28},
    ],
  },
  {
    stage: "高考", subject: "政治", label: "高考政治模板",
    description: "思想政治 · 统编版 · 必修、选择性必修",
    books: [
      {id: "2e047722-7734-4890-afd7-37e9aa1ad2d8", title: "高中思想政治统编版高二必修4 哲学与文化", leafCount: 28},
      {id: "9df510c1-5ebd-4439-b20c-6a187c7509cf", title: "高中思想政治统编版高一必修1 中国特色社会主义", leafCount: 11},
      {id: "85a853ff-1ada-421f-9add-7ff884634022", title: "高中思想政治统编版高一必修2 经济与社会", leafCount: 13},
      {id: "ecb42439-2f43-4774-987d-e915e11df322", title: "高中思想政治统编版高一必修3 政治与法治", leafCount: 25},
      {id: "8ae7e58b-759c-c8e1-0175-de7400ff0342", title: "高中思想政治统编版选择性必修1 当代国际政治与经济", leafCount: 24},
      {id: "8ae7e58b-759c-c8e1-0175-de81ffda038f", title: "高中思想政治统编版选择性必修2 法律与生活", leafCount: 25},
      {id: "8ae7e58b-759c-c8e1-0175-deaa5f1d03e4", title: "高中思想政治统编版选择性必修3 逻辑与思维", leafCount: 32},
    ],
  },
  {
    stage: "高考", subject: "物理", label: "高考物理模板",
    description: "人教版 · 必修、选择性必修",
    books: [
      {id: "f85ffb75-546d-4c21-8d60-3e00e861f11f", title: "高中物理人教版高二必修 第三册", leafCount: 24},
      {id: "78ee810b-401f-4b41-9f9b-904b755901d5", title: "高中物理人教版高二选择性必修 第二册", leafCount: 20},
      {id: "12eed579-1883-4b7c-b543-3bac585a4f16", title: "高中物理人教版高一必修 第一册", leafCount: 22},
      {id: "699354bf-34e7-43d3-91a9-b14bd86dfddb", title: "高中物理人教版高一必修 第二册", leafCount: 19},
      {id: "be6f070a-0e81-11ee-baab-8c409e55d11a", title: "高中物理人教版选择性必修 第一册", leafCount: 24},
      {id: "dfb166d8-0e81-11ee-baab-8c409e55d11a", title: "高中物理人教版选择性必修 第三册", leafCount: 38},
    ],
  },
  {
    stage: "高考", subject: "化学", label: "高考化学模板",
    description: "人教版 · 必修、选择性必修",
    books: [
      {id: "614ce40d-3b75-4760-9250-55fdb63875c0", title: "高中化学人教版高二选择性必修2 物质结构与性质", leafCount: 28},
      {id: "76625bf4-a8aa-42de-a626-5c2051e6c774", title: "高中化学人教版高一必修 第一册", leafCount: 23},
      {id: "c1048b60-3971-432e-9ffe-23327fa04366", title: "高中化学人教版高一必修 第二册", leafCount: 49},
      {id: "f3c84ad7-50a6-4488-9b10-239c3806272f", title: "高中化学人教版选择性必修1 化学反应原理", leafCount: 32},
      {id: "078f7ea9-41f2-44de-a6c9-a3beb5838af4", title: "高中化学人教版选择性必修3 有机化学基础", leafCount: 37},
    ],
  },
  {
    stage: "高考", subject: "生物", label: "高考生物模板",
    description: "人教版 · 必修、选择性必修",
    books: [
      {id: "352fef83-573f-45d0-94f3-2ce725776395", title: "高中生物学人教版高二选择性必修1 稳态与调节", leafCount: 33},
      {id: "8921e92e-3963-4230-b638-924d7954afbe", title: "高中生物学人教版高二选择性必修2 生物与环境", leafCount: 35},
      {id: "35801c4f-214a-4f0f-8326-f47e46f326c3", title: "高中生物学人教版高一必修1 分子与细胞", leafCount: 42},
      {id: "75867dfe-5c7f-4dac-b594-fe1e858e3e5d", title: "高中生物学人教版高一必修2 遗传与进化", leafCount: 48},
      {id: "020c9b9c-e695-4afb-b615-99d02f1f3cf4", title: "高中生物学人教版选择性必修3 生物技术与工程", leafCount: 55},
    ],
  },
  {
    stage: "高考", subject: "地理", label: "高考地理模板",
    description: "人教版 · 必修、选择性必修",
    books: [
      {id: "1dd2eefb-e7b6-4ef0-ac84-dc4b2e48dcc2", title: "高中地理人教版高一必修 第一册", leafCount: 23},
      {id: "00500324-9635-443b-8021-1d92f27075ab", title: "高中地理人教版高一必修 第二册", leafCount: 87},
      {id: "a2ad5d87-4cdc-47ef-ade4-81ae5d589bec", title: "高中地理人教版选择性必修1 自然地理基础", leafCount: 18},
      {id: "8ae7e58b-77b3-bac9-0178-15b1690c0481", title: "高中地理人教版选择性必修2 区域发展", leafCount: 15},
      {id: "8ae7e58b-77b3-bac9-0178-15b1a1870483", title: "高中地理人教版选择性必修3 资源、环境与国家安全", leafCount: 18},
    ],
  },
];
