import { useEffect, useState } from 'react';
import { api } from '../../lib/api';
import type {
  BatchComparison, BatchDeliveryArtifact, BatchDeliveryOverview, BatchRun, BatchZipSelection,
} from '../../types/batchRun';

const VERDICT_LABELS: Record<string, string> = { PASS: '通过', REVIEW: '待复核', FAIL: '不通过' };
const ARTIFACT_LABELS: Record<string, string> = {
  student_docx: '学生卷 Word',
  student_pdf: '学生卷 PDF',
  answer_sheet_docx: '独立答题卡 Word',
  answer_sheet_pdf: '独立答题卡 PDF',
  teacher_answers_docx: '参考答案 Word',
  teacher_answers_pdf: '参考答案 PDF',
};

function triggerBlobDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function BatchReviewDeliveryPanel({ run, readOnly, onOpenSession }: {
  run: BatchRun;
  readOnly: boolean;
  onOpenSession: (sessionId: string) => void;
}) {
  const [comparisons, setComparisons] = useState<BatchComparison[]>([]);
  const [delivery, setDelivery] = useState<BatchDeliveryOverview | null>(null);
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const supportsParallelCmp = run.mode === 'parallel_ab' || run.mode === 'mixed_groups';
  const refresh = async () => {
    try {
      const [del, cmp] = await Promise.all([
        api.getBatchDelivery(run.run_id),
        supportsParallelCmp ? api.listBatchComparisons(run.run_id) : Promise.resolve({ items: [] }),
      ]);
      setDelivery(del);
      setComparisons(cmp.items);
      setSelected(prev => {
        const next: Record<string, boolean> = {};
        for (const item of del.items) {
          for (const art of item.artifacts) {
            if (art.status === 'READY') {
              const key = `${item.item_id}:${art.artifact_id}`;
              next[key] = key in prev ? prev[key] : true;
            }
          }
        }
        return next;
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : '加载审阅与交付信息失败');
    }
  };

  useEffect(() => { void refresh(); }, [run.run_id, run.updated_at]);

  const handleCompare = async (stage: 'draft' | 'scoring') => {
    setBusy(true);
    setError('');
    try {
      await api.runBatchComparison(run.run_id, stage);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : '跨卷检查失败');
    } finally {
      setBusy(false);
    }
  };

  const collectSelections = (audience: 'student' | 'teacher'): BatchZipSelection[] => {
    const out: BatchZipSelection[] = [];
    for (const item of delivery?.items || []) {
      for (const art of item.artifacts) {
        if (art.status === 'READY' && art.audience === audience && selected[`${item.item_id}:${art.artifact_id}`]) {
          out.push({ item_id: item.item_id, artifact_id: art.artifact_id, confirmation_id: art.confirmation_id });
        }
      }
    }
    return out;
  };

  const handleDownload = async (audience: 'student' | 'teacher') => {
    const items = collectSelections(audience);
    if (!items.length) return;
    setBusy(true);
    setError('');
    try {
      const { blob, filename } = await api.downloadBatchZip(run.run_id, audience, items);
      triggerBlobDownload(blob, filename);
    } catch (e) {
      setError(e instanceof Error ? e.message : '打包下载失败');
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  const latestDraft = comparisons.find(c => c.stage === 'draft') || null;
  const latestScoring = comparisons.find(c => c.stage === 'scoring') || null;
  const studentSel = collectSelections('student');
  const teacherSel = collectSelections('teacher');

  const toggleArt = (itemId: string, art: BatchDeliveryArtifact) => {
    const key = `${itemId}:${art.artifact_id}`;
    setSelected(prev => ({ ...prev, [key]: !prev[key] }));
  };

  return <div className="batch-review-wrap">
    {supportsParallelCmp && <section className="six-exam-summary">
      <div className="batch-run-head">
        <h3>平行卷一致性检查</h3>
        <div className="batch-run-actions">
          <button type="button" disabled={readOnly || busy || run.counts.drafted < 2} onClick={() => handleCompare('draft')}>
            检查初稿重题与结构
          </button>
          <button type="button" disabled={readOnly || busy || run.counts.drafted < 2} onClick={() => handleCompare('scoring')}>
            检查评分分布
          </button>
        </div>
      </div>
      <div className="batch-cmp-badges">
        <span>初稿检查：{latestDraft ? `${VERDICT_LABELS[latestDraft.status] || latestDraft.status}${latestDraft.stale ? '（已过期）' : ''}` : '未检查'}</span>
        <span>评分检查：{latestScoring ? `${VERDICT_LABELS[latestScoring.status] || latestScoring.status}${latestScoring.stale ? '（已过期）' : ''}` : '未检查'}</span>
      </div>
      {[latestDraft, latestScoring].filter((c): c is BatchComparison => Boolean(c && c.findings.length)).map(cmp => (
        <ul key={cmp.comparison_id} className="batch-findings-list">
          {cmp.findings.map((f, i) => <li key={`${cmp.comparison_id}-${i}`} className="batch-finding-item">
            <span>
              <strong>[{VERDICT_LABELS[f.severity] || f.severity}]</strong> {f.reason}
            </span>
            <button type="button" onClick={() => onOpenSession(f.child_session_id)}>打开受影响卷</button>
          </li>)}
        </ul>
      ))}
    </section>}

    <section className="six-exam-summary">
      <div className="batch-run-head">
        <h3>批量确认与打包下载</h3>
        <div className="batch-run-actions">
          <button type="button" className="six-primary" disabled={busy || !studentSel.length} onClick={() => handleDownload('student')}>
            下载学生卷 ZIP（{studentSel.length}）
          </button>
          <button type="button" disabled={busy || !teacherSel.length} onClick={() => handleDownload('teacher')}>
            下载教师资料 ZIP（{teacherSel.length}）
          </button>
        </div>
      </div>
      <table className="batch-table">
        <thead><tr><th>#</th><th>卷名</th><th>确认状态</th><th>已就绪文件</th><th>操作</th></tr></thead>
        <tbody>
          {(delivery?.items || []).map((item, idx) => {
            const readyArts = item.artifacts.filter(a => a.status === 'READY');
            return <tr key={item.item_id}>
              <td>{idx + 1}</td>
              <td><strong>{item.title}</strong></td>
              <td>{item.confirmed ? '已确认' : '待确认'}</td>
              <td>
                {readyArts.length ? <div className="batch-art-checks">
                  {readyArts.map(art => {
                    const key = `${item.item_id}:${art.artifact_id}`;
                    return <label key={art.artifact_id} className="batch-unit-chip">
                      <input type="checkbox" checked={Boolean(selected[key])} onChange={() => toggleArt(item.item_id, art)} />
                      <span>{ARTIFACT_LABELS[art.kind] || art.kind}</span>
                    </label>;
                  })}
                </div> : <span className="batch-muted">待确认并生成文件</span>}
              </td>
              <td className="batch-row-actions">
                <button type="button" onClick={() => onOpenSession(item.child_session_id)}>前往该卷</button>
              </td>
            </tr>;
          })}
        </tbody>
      </table>
      {error && <p role="alert" className="draft-error">{error}</p>}
    </section>
  </div>;
}
