import { Plus, Trash2 } from 'lucide-react';
import type { StyleItem, StyleMix } from '../../types/draftSetup';

const COLORS = ['#20262b', '#606a71', '#9aa3a9', '#d5dadd'];

function point(percent: number, radius = 50) {
  const rad = percent * 3.6 * Math.PI / 180;
  return {x: 50 + radius * Math.sin(rad), y: 50 - radius * Math.cos(rad)};
}

function slicePath(start: number, end: number) {
  const from = point(start), to = point(end);
  return `M 50 50 L ${from.x.toFixed(2)} ${from.y.toFixed(2)} A 50 50 0 0 1 ${to.x.toFixed(2)} ${to.y.toFixed(2)} Z`;
}

function pieBackground(items: StyleItem[]) {
  if (!items.length) return 'conic-gradient(#e2e7e5 0% 100%)';
  let start = 0;
  const stops = items.map((item, index) => {
    const from = start;
    start += item.percent;
    return `${COLORS[index % COLORS.length]} ${from}% ${start}%`;
  });
  return `conic-gradient(${stops.join(', ')}, #e2e7e5 ${start}% 100%)`;
}

export function StyleSuggestionPanel({styles, total, invalid, disabled, onChange}: {
  styles: StyleMix; total: number; invalid: boolean; disabled: boolean;
  onChange: (styles: StyleMix) => void;
}) {
  const update = (index: number, patch: Partial<StyleItem>) =>
    onChange({...styles, items: styles.items.map((item, i) => i === index ? {...item, ...patch} : item)});
  return <section className="six-suggestion" aria-label="AI 建议">
    <h3>AI 建议</h3>
    <div className="six-suggestion-grid">
      <div className="six-pie-wrap">
        <div className="six-style-pie" style={{background: pieBackground(styles.items)}} aria-hidden="true">
          <svg className="six-pie-hover" viewBox="0 0 100 100">
            {styles.items.map((item, index) => {
              const start = styles.items.slice(0, index).reduce((sum, before) => sum + before.percent, 0);
              return <path key={item.style} className="six-pie-slice" data-slice={index}
                d={slicePath(start, Math.min(100, start + item.percent))} />;
            })}
          </svg>
          {styles.items.map((item, index) => {
            const middle = styles.items.slice(0, index).reduce((sum, before) => sum + before.percent, 0) + item.percent / 2;
            const position = point(middle, 35);
            return <span key={item.style} className="six-pie-label" data-index={index}
              data-tone={index < 2 ? 'dark' : 'light'}
              style={{left: `${position.x}%`, top: `${position.y}%`}}>{item.percent}</span>;
          })}
        </div>
        <p className="six-pie-total" role="status">合计 {total}%</p>
      </div>
      <div className="six-suggestion-rows">
        {styles.items.map((item, index) => <div className="six-style-row" key={item.style}
          onMouseEnter={event => event.currentTarget.closest('.six-suggestion')?.setAttribute('data-hover', String(index))}
          onMouseLeave={event => event.currentTarget.closest('.six-suggestion')?.removeAttribute('data-hover')}>
          <span className="six-style-swatch" style={{background: COLORS[index % COLORS.length]}} aria-hidden="true" />
          <input aria-label={`风格${index + 1}名称`} maxLength={40} disabled={disabled}
            value={item.label || item.style} onChange={event => update(index, {label: event.target.value})} />
          <span className="six-style-percent"><input aria-label={`风格${index + 1}占比`} type="number" min={1} max={100}
            disabled={disabled} value={item.percent}
            onChange={event => update(index, {percent: Number(event.target.value)})} /><span aria-hidden="true">%</span></span>
          <button type="button" className="six-style-remove" aria-label={`移除风格${index + 1}`}
            disabled={disabled || styles.items.length <= 1}
            onClick={() => onChange({...styles, items: styles.items.filter((_, i) => i !== index)})}><Trash2 size={16} /></button>
        </div>)}
        {!styles.items.length && <p className="six-style-empty">尚未生成风格建议</p>}
        <div className="six-suggestion-actions">
          <button type="button" aria-label="添加风格" disabled={disabled || styles.items.length >= 8}
            onClick={() => onChange({...styles, items: [...styles.items, {
              style: 'custom_' + Math.random().toString(36).slice(2, 10), label: '', description: '', percent: 10,
            }]})}><Plus size={15} />添加风格</button>
          {invalid && <span className="six-suggestion-error" role="alert">名称需唯一，比例为 1–100 的整数且合计不超过 100%</span>}
        </div>
      </div>
    </div>
  </section>;
}
