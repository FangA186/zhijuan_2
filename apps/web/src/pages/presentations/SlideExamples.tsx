import './slideExamples.css';

export const examples = [
  { id: 'moon', category: '科学课件', title: '月亮为什么会变样？',
    description: '月球绕地球运行时，我们看到的受光部分会改变。', caption: '从上弦月到满月，再到下弦月' },
  { id: 'report', category: '工作汇报', title: '一季度交付回顾',
    description: '三个月共交付 45 个项目，3 月比 1 月多完成 6 个。', caption: '项目交付数 · 示例数据' },
  { id: 'product', category: '产品介绍', title: '拾页 · 阅读笔记',
    description: '阅读时留下摘录，写下想法，再按主题回看。', caption: '摘录与想法 · 产品概念' },
] as const;

export type Example = typeof examples[number];

function MoonPhases() {
  return <div className="slide-phases">
    {['上弦月', '满月', '下弦月'].map((phase, i) => <div key={phase}>
      <svg viewBox="0 0 64 64" aria-hidden="true">
        <circle cx="32" cy="32" r="29" fill="#434953" />
        {i === 1 ? <circle cx="32" cy="32" r="29" fill="#f4ddb3" />
          : <path d={i === 0 ? 'M32 3a29 29 0 0 1 0 58Z' : 'M32 3a29 29 0 0 0 0 58Z'} fill="#f4ddb3" />}
      </svg>
      <span>{phase}</span>
    </div>)}
  </div>;
}

function DeliveryChart() {
  return <div className="slide-bars">{[12, 15, 18].map((count, index) =>
    <div key={count}><span>{index + 1} 月</span>
      <i style={{ width: count * 3.4 + '%' }} /><strong>{count}</strong>
    </div>)}</div>;
}

export function SlideExample({ example }: { example: Example }) {
  return <div className={'slide-frame slide-' + example.id}>
    <div className="slide-paper">
      <span className="slide-caption">{example.caption}</span>
      <strong className="slide-title">{example.title}</strong>
      {example.id === 'moon' ? <MoonPhases /> : example.id === 'report' ? <DeliveryChart />
        : <blockquote className="slide-quote">“读到这一页，我想起……”<small>我的阅读手记</small></blockquote>}
    </div>
  </div>;
}
