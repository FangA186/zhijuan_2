import { svgToDataUri } from '@/components/Icon';

export const PARABOLA_URI = svgToDataUri(
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 120" fill="none" stroke="#1d1e20" stroke-width="1.5"><line x1="20" y1="78" x2="165" y2="78"/><line x1="48" y1="12" x2="48" y2="112"/><path d="M58 18 Q98 128 138 18" stroke-width="1.8"/><text x="155" y="90" fill="#1d1e20" stroke="none" font-size="11">x</text><text x="53" y="20" fill="#1d1e20" stroke="none" font-size="11">y</text><text x="36" y="89" fill="#1d1e20" stroke="none" font-size="10">O</text><text x="64" y="73" fill="#1d1e20" stroke="none" font-size="10">A(1,0)</text><text x="116" y="73" fill="#1d1e20" stroke="none" font-size="10">B(3,0)</text><text x="82" y="108" fill="#1d1e20" stroke="none" font-size="10">(2,-1)</text></svg>',
);

export interface SampleQuestionItem {
  id: string;
  section: string;
  label: string;
  score: string;
  stem: string;
  options?: string[];
  hasDiagram?: boolean;
}

export const SAMPLE_EDIT_PAPER: SampleQuestionItem[] = [
  {
    id: 'q1',
    section: '一、选择题',
    label: '1',
    score: '3分',
    stem: '下列图形中，既是轴对称图形又是中心对称图形的是（ ）',
    options: ['A. 等边三角形', 'B. 平行四边形', 'C. 圆', 'D. 正五边形'],
  },
  {
    id: 'q11',
    section: '二、填空题',
    label: '11',
    score: '3分',
    stem: '若关于 x 的一元二次方程 x² - 4x + k = 0 有两个相等的实数根，则 k = ______。',
  },
  {
    id: 'q17',
    section: '三、解答题',
    label: '17',
    score: '8分',
    stem: '已知抛物线 y = x² - 4x + 3 与 x 轴交于 A、B 两点，求顶点坐标及 △PAB 面积最大值。',
    hasDiagram: true,
  },
  {
    id: 'q18',
    section: '三、解答题',
    label: '18',
    score: '10分',
    stem: '如图，AB 是 ⊙O 的直径，点 C 在 ⊙O 上，过点 C 作切线交 AB 延长线于点 D，求证：∠BCD = ∠A。',
  },
];
