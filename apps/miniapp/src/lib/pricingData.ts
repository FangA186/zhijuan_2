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
      '上传参考卷原位替换与随时预览',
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
      '学校租户共享额度池，支持按教师分配上限',
      '命题教师与独立审核教师角色分离',
      '支持全校统一试卷模板与历史版本追溯',
    ],
  },
];

export const CREDIT_PACKS: CreditPack[] = [
  { id: 'pack-50', credits: 50, price: 19, unitPrice: '¥0.38 / 点', label: '轻量补充包' },
  { id: 'pack-150', credits: 150, price: 49, unitPrice: '¥0.33 / 点', label: '期中期末热选', popular: true },
  { id: 'pack-500', credits: 500, price: 139, unitPrice: '¥0.28 / 点', label: '教研高频大包' },
];

export const CREDIT_RATES = [
  { action: '原模板上传预解析、手动改字与随时预览', cost: '永久免费', freeTag: true },
  { action: '同一确认版本重复导出 PDF / Word', cost: '永久免费', freeTag: true },
  { action: '单卷初稿生成（含原模板映射）', cost: '6 点 / 卷' },
  { action: '答案解析与评分细则包', cost: '4 点 / 卷' },
  { action: '单题 AI 微调 / 重新生成（前 3 次免费）', cost: '1 点 / 次' },
  { action: '英语听力音频合成（MP3）', cost: '2 点 / 套' },
  { action: 'PPT 教学课件生成（15 页以内）', cost: '8 点 / 份' },
];

export const PRICING_FAQS = [
  {
    q: '生成中途失败或超时会扣知卷点吗？',
    a: '不会。仅在成功产出可用内容时扣除点数；异常未成卷时自动退回账户。',
  },
  {
    q: '预览、手动改字和调整分值收费吗？',
    a: '永久免费。仅在明确发起 AI 出题、听力合成或 PPT 生成时消耗点数。',
  },
  {
    q: '网页端和小程序点数是否互通？',
    a: '绑定同一手机号或学校账号后，双端知卷点、历史试卷与课件进度自动同步。',
  },
];
