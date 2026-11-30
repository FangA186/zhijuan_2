import { useEffect, useState } from 'react';
import type { DraftPaper } from '../../types/draftPaper';
import type { useDraftPaper } from './useDraftPaper';

type Mode = 'source' | 'custom' | 'blank';

const options: { mode: Mode; label: string; hint: string }[] = [
  { mode: 'source', label: '沿用原卷署名', hint: '仅作来源参考，不自动认定其为新题作者' },
  { mode: 'custom', label: '填写新署名', hint: '1–40 个中英文、数字或常用符号字符' },
  { mode: 'blank', label: '留空', hint: '卷头显示“命题人：________”占位' },
];

export function PaperHeaderPanel({ paper, draft }: { paper: DraftPaper; draft: ReturnType<typeof useDraftPaper> }) {
  const author = paper.spec?.paper_header?.author;
  const [mode, setMode] = useState<Mode | null>(null);
  const [name, setName] = useState('');
  const [message, setMessage] = useState('');
  useEffect(() => {
    const saved = author?.mode === 'source' || author?.mode === 'custom' || author?.mode === 'blank' ? author.mode : null;
    setMode(saved);
    setName(author?.mode === 'custom' ? author.name || '' : '');
  }, [author?.mode, author?.name, paper.content?.revision]);
  const readOnly = draft.readOnly || !paper.content;
  const needsName = mode === 'custom' && !name.trim();
  const savedState = author?.mode ? `当前：${author.mode === 'source' ? '沿用原卷署名'
    : author.mode === 'custom' ? `命题人：${author.name || ''}` : '留空'}` : '当前：尚未选择（卷头显示占位）';
  const save = async () => {
    if (!mode) return;
    setMessage('');
    const ok = await draft.savePaperHeader(mode, mode === 'custom' ? name.trim() : null);
    setMessage(ok ? '署名已保存；旧Word预览已过期，请重新“打印预览”生成新文件。' : '');
  };
  return <section className="space-y-4" aria-label="卷头署名设置">
    <div>
      <h2 className="text-lg font-semibold">卷头署名</h2>
      <p className="text-sm text-zinc-600" role="status">{savedState}</p>
    </div>
    <fieldset disabled={readOnly || draft.busy} className="space-y-2">
      {options.map(option => <label key={option.mode} className="flex items-start gap-2 rounded-lg border border-zinc-300 p-3">
        <input type="radio" name="paper-header-author" value={option.mode} checked={mode === option.mode}
          onChange={() => setMode(option.mode)} className="mt-1" />
        <span><strong className="block">{option.label}</strong>
          <span className="text-sm text-zinc-600">{option.hint}</span></span>
      </label>)}
      {mode === 'custom' && <label className="block"><span className="text-sm font-medium">新署名</span>
        <input value={name} onChange={event => setName(event.target.value)} maxLength={40}
          placeholder="例如：陆良一中 陈燕文" className="mt-1 w-full rounded border px-3 py-2"
          aria-label="新署名" /></label>}
    </fieldset>
    {readOnly && <p className="text-sm" role="status">{draft.readOnly ? '当前角色只读，署名由教师设置。' : '请先生成试卷内容，再设置卷头署名。'}</p>}
    {draft.error && <p className="text-sm text-red-700" role="alert">{draft.error}</p>}
    {message && <p className="text-sm" role="status">{message}</p>}
    <button type="button" onClick={() => void save()} disabled={readOnly || draft.busy || !mode || needsName}
      className="min-h-11 rounded-lg bg-zinc-900 px-4 py-2 text-white disabled:cursor-not-allowed disabled:opacity-50">
      {draft.busy ? '正在保存…' : '保存署名'}
    </button>
  </section>;
}
