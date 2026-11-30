import './paperList.css';

export type StepOneTabMode = 'single' | 'multi';

export function StepOneModeBar({ mode, totalPapers, maxPapers, disabled, onModeChange }: {
  mode: StepOneTabMode;
  totalPapers: number;
  maxPapers: number;
  disabled: boolean;
  onModeChange: (next: StepOneTabMode) => void;
}) {
  return <div className="pl-mode-bar" role="region" aria-label="出卷数量模式">
    <div className="pl-mode-left">
      <div className="pl-seg" role="radiogroup" aria-label="选择单张或多张试卷">
        <button type="button" role="radio" aria-checked={mode === 'single'} disabled={disabled}
          className={`pl-seg-btn${mode === 'single' ? ' is-active' : ''}`}
          onClick={() => onModeChange('single')}>单张试卷</button>
        <button type="button" role="radio" aria-checked={mode === 'multi'} disabled={disabled}
          className={`pl-seg-btn${mode === 'multi' ? ' is-active' : ''}`}
          onClick={() => onModeChange('multi')}>多张试卷</button>
      </div>
    </div>
    {mode === 'multi' && (
      <span className="pl-total-pill">
        {totalPapers > 0 ? `共 ${totalPapers} 张试卷（上限 ${maxPapers} 张）` : `最多可出 ${maxPapers} 张试卷`}
      </span>
    )}
  </div>;
}
