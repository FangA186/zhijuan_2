import { DifficultyField } from './DifficultyField';
import { ConversationRegionField } from './ConversationRegionField';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import type { GuidanceFields as Values } from './guidanceFacts';

const PURPOSE_OPTIONS = [
  { value: '', label: '请选择' }, { value: 'diagnosis', label: '诊断' },
  { value: 'formal', label: '正式考试' }, { value: 'practice', label: '练习' }, { value: 'review', label: '复习' },
];

type VisibleField = 'title' | 'region' | 'scope' | 'duration_minutes' | 'total_score' | 'purpose';
const labels: Record<VisibleField, string> = {
  title: '试卷标题', region: '目标省市', scope: '本次考查范围', duration_minutes: '考试时长（分钟）',
  total_score: '总分（分）', purpose: '考试用途',
};
const visibleFields: VisibleField[] = ['title', 'region', 'scope', 'duration_minutes', 'total_score', 'purpose'];
export function GuidanceFields({ values, update, hideScope = false, draft = false, disabled = false }: { hideScope?: boolean; draft?: boolean; disabled?: boolean; values: Values; update: (key: keyof Values, value: string) => void }) {
  return <div className="mt-4 grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
    {visibleFields.filter(key=>(!hideScope || key!=='scope') && (!draft || key!=='total_score')).map(key => key === 'region' ? <ConversationRegionField key={key} value={values.region} onChange={value => update('region', value)} /> : <label key={key} className={key === 'title' || key === 'scope' ? 'sm:col-span-2' : ''}>
      <span className="mb-1 block font-medium text-zinc-700">{labels[key]}</span>
      {key === 'purpose' ? <WorkbenchSelect ariaLabel={labels[key]} value={values[key]} disabled={disabled}
        options={PURPOSE_OPTIONS} onChange={value => update(key, value)} />
        : <input aria-label={labels[key]} value={values[key]} placeholder="请输入" type={key === 'duration_minutes' || key === 'total_score' ? 'number' : 'text'} min="1" maxLength={key === 'title' ? 100 : undefined} onChange={e => update(key, e.target.value)} className="w-full rounded-lg border p-2" />}
    </label>)}
    {draft && <DifficultyField values={values} update={update} disabled={disabled}/> }
  </div>;
}
