import { CheckCircle2, FileText, Layers, Sparkles } from 'lucide-react';

const HIGHLIGHTS = [
  {
    icon: FileText,
    title: '保留原卷版式',
    desc: '上传参考卷后在原模板上原位替换题目，不破坏原有卷头与表格。',
  },
  {
    icon: Sparkles,
    title: '先初稿，后定稿',
    desc: '随时预览与点选微调，确认题面满意后再生成答案与评分细则。',
  },
  {
    icon: Layers,
    title: '多卷与课件协同',
    desc: '支持平行 A/B 卷、单元套卷、英语听力音频与教学 PPT 一站产出。',
  },
];

export function AuthVisualAside({ mode }: { mode: 'login' | 'register' }) {
  return (
    <aside className="auth-aside" aria-label="知卷产品简介">
      <div className="auth-aside-top">
        <div className="auth-aside-emblem" aria-hidden="true">
          <svg
            width="44"
            height="52"
            viewBox="0 0 72 86"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.75"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M17 5H46L62 21V76Q62 81 57 81H17Q12 81 12 76V10Q12 5 17 5Z" />
            <path d="M46 5V21H62" />
            <path d="M24 37H50" />
            <path d="M24 48H50" />
            <path d="M24 59H40" />
          </svg>
        </div>
        <span className="auth-aside-badge">小学 · 初中 · 高中全学段</span>
        <h2>{mode === 'login' ? '回到你的命题工作台' : '开启高效原创命题'}</h2>
        <p className="auth-aside-lead">
          面向一线教师与教研组的 AI 原创出卷工具，预览与手动编辑永久免费。
        </p>
      </div>

      <ul className="auth-feature-list">
        {HIGHLIGHTS.map((item) => {
          const Icon = item.icon;
          return (
            <li key={item.title} className="auth-feature-item">
              <span className="auth-feature-icon" aria-hidden="true">
                <Icon size={16} strokeWidth={1.8} />
              </span>
              <div>
                <strong>{item.title}</strong>
                <p>{item.desc}</p>
              </div>
            </li>
          );
        })}
      </ul>

      <div className="auth-aside-footer">
        <CheckCircle2 size={15} aria-hidden="true" />
        <span>新注册即赠 30 知卷点，可完整体验 3 套原创试卷</span>
      </div>
    </aside>
  );
}
