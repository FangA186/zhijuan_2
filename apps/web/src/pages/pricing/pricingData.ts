export type BillingCycle = 'monthly' | 'yearly';

export interface PricingPlan {
  id: 'free' | 'pro' | 'school';
  name: string;
  tagline: string;
  badge?: string;
  highlighted?: boolean;
  monthlyPrice: number;
  yearlyMonthlyPrice: number;
  creditsIncluded: number;
  creditsLabel: string;
  ctaLabel: string;
  features: string[];
}

export interface CreditPack {
  id: string;
  credits: number;
  price: number;
  unitPrice: string;
  label: string;
  popular?: boolean;
}

export interface CreditRateRow {
  action: string;
  scope: string;
  cost: string;
  freeTag?: boolean;
}

export interface PricingFaqItem {
  q: string;
  a: string;
}

export const PRICING_PLANS: PricingPlan[] = [
  {
    id: 'free',
    name: '体验版',
    tagline: '适合日常随堂练习与初次体验原位出卷',
    monthlyPrice: 0,
    yearlyMonthlyPrice: 0,
    creditsIncluded: 30,
    creditsLabel: '注册一次性赠送 30 点',
    ctaLabel: '免费开始使用',
    features: [
      '上传参考卷原位替换与 Word 随时预览',
      '可完整体验约 3 套原创试卷生成',
      '每卷包含前 3 次免费 AI 局部微调',
      '学生卷 / 教师卷与评分细则同源导出',
    ],
  },
  {
    id: 'pro',
    name: '专业教师版',
    tagline: '适合高频命题教师、班主任与备课组核心成员',
    badge: '最受欢迎',
    highlighted: true,
    monthlyPrice: 49,
    yearlyMonthlyPrice: 39,
    creditsIncluded: 200,
    creditsLabel: '每月 200 点 · 约 20 套完整试卷',
    ctaLabel: '开通专业教师版',
    features: [
      '包含体验版全部能力，优先生成队列',
      '每卷包含前 5 次免费 AI 局部微调',
      '支持平行 A/B 卷与单元系列多卷批次',
      '支持英语听力 MP3 合成与 PPT 课件生成',
      '支持 AI 视觉版式复核与 Word 精修',
    ],
  },
  {
    id: 'school',
    name: '学校 / 教研组版',
    tagline: '面向中小学教研组与培训机构的共享额度与协同审核',
    badge: '机构专属',
    monthlyPrice: 399,
    yearlyMonthlyPrice: 319,
    creditsIncluded: 2000,
    creditsLabel: '每月 2,000 点 · 10 席位共享额度池',
    ctaLabel: '开通教研组方案',
    features: [
      '学校租户共享额度池，支持按教师分配月度上限',
      '命题教师与独立审核教师角色分离',
      '支持全校统一试卷模板与历史版本追溯',
      '提供对公转账、增值税专用发票与专属顾问',
    ],
  },
];

export const CREDIT_PACKS: CreditPack[] = [
  { id: 'pack-50', credits: 50, price: 19, unitPrice: '¥0.38 / 点', label: '轻量补充包' },
  { id: 'pack-150', credits: 150, price: 49, unitPrice: '¥0.33 / 点', label: '期中期末热选', popular: true },
  { id: 'pack-500', credits: 500, price: 139, unitPrice: '¥0.28 / 点', label: '教研高频大包' },
];

export const CREDIT_RATES: CreditRateRow[] = [
  { action: '原模板上传预解析、手动改字与随时预览', scope: '工作台编辑与 Word 原位预览', cost: '永久免费', freeTag: true },
  { action: '同一确认版本重复导出 PDF / Word', scope: '学生卷与教师卷下载', cost: '永久免费', freeTag: true },
  { action: '单卷初稿生成', scope: '原创命题 + 原模板映射', cost: '6 点 / 卷' },
  { action: '答案解析与评分细则包', scope: '独立盲解 + 评分点 + 整卷审查', cost: '4 点 / 卷' },
  { action: '多卷批次子卷（A/B 卷 / 单元套卷）', scope: '共享蓝图免费，按成功子卷计费', cost: '5 点 / 卷' },
  { action: '单题 AI 微调 / 重新生成', scope: '每卷前 3 次免费（专业版前 5 次）', cost: '1 点 / 次' },
  { action: 'AI 视觉版式复核 / Word 精修', scope: '可选增值版式优化', cost: '2 点 / 次' },
  { action: '英语听力音频合成（MP3）', scope: '多音色分节合成，片段命中缓存不重算', cost: '2 点 / 套' },
  { action: 'PPT 教学课件生成', scope: '15 页以内标准演示文稿', cost: '8 点 / 份' },
];

export const PRICING_FAQS: PricingFaqItem[] = [
  {
    q: '如果生成中途报错或超时失败，会扣我的知卷点吗？',
    a: '不会。每次生成前系统仅冻结对应点数；若因系统或模型异常未产出可用试卷，冻结的点数会自动原路退回账户。',
  },
  {
    q: '预览和手动修改题目、调整分值收费吗？',
    a: '永久免费。只有在明确点击 AI 生成初稿、生成答案解析、合成听力音频或制作 PPT 等任务时才消耗知卷点。',
  },
  {
    q: '同时拥有月度套餐点数和加油包时，优先扣哪一个？',
    a: '系统自动按到期时间优先消耗快过期的赠点或月度配额，长期有效的按需加油包留在最后使用，避免浪费。',
  },
  {
    q: '学校和教研组如何统一采购、管理席位与开票？',
    a: '开通学校版后，教研组管理员可统一管理教师席位与月度额度上限，支持对公银行转账并开具增值税发票。',
  },
];
