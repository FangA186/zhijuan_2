import type { DurationSources } from '../../types/durationSources';

export function DurationChoices({facts, value, disabled, onSelect}: {
  facts?: DurationSources; value: string; disabled: boolean; onSelect: (value: string) => void;
}) {
  if (!facts?.conflict) return null;
  return <section aria-label="选择考试时长" className="duration-choices">
    <h3>材料中有多个考试时长</h3>
    <p>请选择本次采用的时长，也可以点击上方时长手动修改。</p>
    <div className="brief-choice-list">
      {facts.candidates.map(candidate => <button key={candidate.minutes} type="button"
        disabled={disabled} aria-pressed={value === String(candidate.minutes)}
        onClick={() => onSelect(String(candidate.minutes))}>
        <strong>{candidate.minutes} 分钟</strong>
        {candidate.sources.map((source, index) => <span key={source.source_id + index}>
          {source.label} · {source.quote}
        </span>)}
      </button>)}
    </div>
    {value && <p role="status">本次采用 {value} 分钟</p>}
  </section>;
}
