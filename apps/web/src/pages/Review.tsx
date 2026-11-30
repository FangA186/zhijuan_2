import { validationStatus } from '../lib/validationPresentation';
import React, { useEffect, useState } from 'react';
import { Send } from 'lucide-react';
import { GeneratedCandidate } from '../types/candidate';
import { AdjudicationRecord, ValidationRecord } from '../types/validation';
import { ExamSpec } from '../types/spec';
import { api } from '../lib/api';
import { formatScoreX100, validateScoreBalance } from '../lib/scoring';
import { ReviewChecklist } from './review/ReviewChecklist';
import { ReviewIntegrity } from './review/ReviewIntegrity';

interface ReviewProps {
  onPublishSuccess: () => void;
  spec: ExamSpec;
}

export const Review: React.FC<ReviewProps> = ({ spec }) => {
  const [candidates, setCandidates] = useState<GeneratedCandidate[]>([]);
  const [validationRecords, setValidationRecords] = useState<Record<string, ValidationRecord>>({});
  const [adjudications, setAdjudications] = useState<Record<string, AdjudicationRecord>>({});
  const [reviewReason, setReviewReason] = useState<Record<string, string>>({});
  const [reviewerName, setReviewerName] = useState('张老师 (学科带头人)');
  const [publishError, setPublishError] = useState<string | null>(null);
  const formalApprovalBlockedReason = '受信身份、题目版本绑定的审批与发布能力尚未实现，当前不能签署准入或正式定稿。';

  useEffect(() => { void loadData(); }, []);
  const loadData = async () => {
    setCandidates(await api.getCandidates());
    setValidationRecords(await api.getValidationRecords());
    setAdjudications(await api.getAdjudications());
  };

  let passCount = 0;
  let reviewCount = 0;
  let failCount = 0;
  let pendingCount = 0;

  candidates.forEach((candidate) => {
    const localId = candidate.public.local_id;
    const val = validationRecords[localId];
    // 核心不变量：若缺失检查记录，严禁兜底为 PASS，必须为 PENDING
    const status = validationStatus(val);

    if (status === 'FAIL') failCount++;
    else if (status === 'REVIEW') reviewCount++;
    else if (status === 'PASS') passCount++;
    else pendingCount++;
  });

  const scoreBalance = validateScoreBalance(spec.sections, spec.total_score_x100);
  const checksComplete = candidates.length > 0 && failCount === 0 && reviewCount === 0 && pendingCount === 0 && scoreBalance.isBalanced;
  const canPublish = false;

  const handleAdjudicate = () => {
    setPublishError(formalApprovalBlockedReason);
  };

  const handlePublish = () => {
    setPublishError(formalApprovalBlockedReason);
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 animate-in fade-in duration-200">
      <header className="bg-white p-6 rounded-3xl border border-slate-200 shadow-2xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-purple-50 text-purple-700 border border-purple-200">
              审核与定稿发布
            </span>
            <h1 className="text-xl font-bold text-slate-900">试卷智能质检与教师终审</h1>
          </div>
          <p className="text-xs text-slate-500">
            查看受信服务的检查与待复核项；历史裁决未绑定当前题目版本，不能替代当前检查或准入。
          </p>
        </div>
        <div className="flex flex-col items-end gap-1 shrink-0">
          <button
            type="button"
            onClick={handlePublish}
            disabled={!canPublish} title={formalApprovalBlockedReason}
            className={`px-6 py-2.5 rounded-xl font-bold text-xs flex items-center gap-2 shadow-xs transition cursor-pointer ${
              canPublish
                ? 'bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 text-white shadow-indigo-500/20'
                : 'bg-slate-100 text-slate-400 cursor-not-allowed border border-slate-200'
            }`}
          >
            <Send className="w-3.5 h-3.5" />
            <span>正式审核通过并定稿（未开放）</span>
          </button>
          <span className="text-[11px] text-amber-700 max-w-sm">{formalApprovalBlockedReason}</span>
          {!checksComplete && (
            <span className="text-[11px] text-amber-600 font-medium">
              {pendingCount > 0 ? `有 ${pendingCount} 道题质检中/未质检` : failCount > 0 ? `有 ${failCount} 道题质检不通过` : reviewCount > 0 ? `有 ${reviewCount} 道题需教师复核` : '分值未平衡或试卷为空'}
            </span>
          )}
          {publishError && <span className="text-xs text-rose-500 font-medium">{publishError}</span>}
        </div>
      </header>

      {/* 4 项关键质检指标 */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <MetricCard label="总题量" value={`${candidates.length} 道`} note={`满分 ${formatScoreX100(spec.total_score_x100)} 分`} />
        <MetricCard label="智能质检通过" value={`${passCount} 道`} note="满足课标与考查标准" tone="emerald" />
        <MetricCard label="待人工复核" value={`${reviewCount} 道`} note="需教师确认与签署" tone={reviewCount > 0 ? 'amber' : 'slate'} />
        <MetricCard label="需调整/未质检" value={`${failCount + pendingCount} 道`} note={pendingCount > 0 ? `含 ${pendingCount} 道未出质检` : '存在争议需修订'} tone={failCount + pendingCount > 0 ? 'rose' : 'slate'} />
      </div>

      <ReviewIntegrity />

      <ReviewChecklist
        candidates={candidates}
        validationRecords={validationRecords}
        adjudications={adjudications}
        reviewerName={reviewerName}
        onReviewerNameChange={setReviewerName}
        reviewReason={reviewReason}
        onReviewReasonChange={(id, reason) => setReviewReason((curr) => ({ ...curr, [id]: reason }))}
        onAdjudicate={handleAdjudicate}
      />
    </div>
  );
};

const MetricCard: React.FC<{ label: string; value: string; note: string; tone?: 'slate' | 'emerald' | 'amber' | 'rose' }> = ({
  label, value, note, tone = 'slate',
}) => {
  const toneClasses = {
    slate: 'text-slate-900 border-slate-200',
    emerald: 'text-emerald-700 border-emerald-200 bg-emerald-50/30',
    amber: 'text-amber-700 border-amber-200 bg-amber-50/30',
    rose: 'text-rose-700 border-rose-200 bg-rose-50/30',
  };

  return (
    <div className={`bg-white p-4 sm:p-5 rounded-2xl border shadow-2xs ${toneClasses[tone]}`}>
      <div className="text-xs text-slate-500 font-medium">{label}</div>
      <div className="text-2xl font-bold mt-1 tracking-tight">{value}</div>
      <div className="text-[11px] mt-0.5 text-slate-500">{note}</div>
    </div>
  );
};
