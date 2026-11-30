import React from 'react';
import { FileCheck, UserCheck, AlertTriangle, Clock } from 'lucide-react';
import { GeneratedCandidate } from '../../types/candidate';
import { AdjudicationRecord, ValidationRecord } from '../../types/validation';
import { StatusBadge } from '../../components/StatusBadge';
import { formatScoreX100 } from '../../lib/scoring';
import { MathRenderer } from '../../lib/math';
import { ruleEvidenceSummary, ruleCheckStatus, ruleCheckLabel, validationStatus } from '../../lib/validationPresentation';
import { questionScoreX100 } from '../exam-paper/paperSections';

interface ReviewChecklistProps {
  candidates: GeneratedCandidate[];
  validationRecords: Record<string, ValidationRecord>;
  adjudications: Record<string, AdjudicationRecord>;
  reviewerName: string;
  onReviewerNameChange: (name: string) => void;
  reviewReason: Record<string, string>;
  onReviewReasonChange: (localId: string, reason: string) => void;
  onAdjudicate: (localId: string, decision: 'ACCEPT' | 'REJECT') => void;
}

export const ReviewChecklist: React.FC<ReviewChecklistProps> = (props) => (
  <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-2xs space-y-5">
    <div className="flex items-center justify-between flex-wrap gap-2">
      <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
        <FileCheck className="w-5 h-5 text-indigo-600" />
        <span>题目质检清单与教师终审</span>
      </h3>
      <div className="flex items-center gap-2 text-xs">
        <span className="text-slate-500 font-medium">当前审核教师:</span>
        <input
          type="text"
          value={props.reviewerName}
          onChange={(e) => props.onReviewerNameChange(e.target.value)}
          className="border border-slate-200 rounded-lg px-2.5 py-1 text-slate-800 font-medium bg-slate-50 focus:bg-white focus:ring-2 focus:ring-indigo-500 focus:outline-hidden"
        />
      </div>
    </div>

    <div className="space-y-4">
      {props.candidates.map((cand, idx) => {
        const localId = cand.public.local_id;
        const val = props.validationRecords[localId];
        const hasValidation = Boolean(val);
        // 核心不变量：若无质检记录，严禁兜底为 PASS，必须为 PENDING
        const status: 'PASS' | 'REVIEW' | 'FAIL' | 'PENDING' = validationStatus(val);
        const adj = props.adjudications[localId];

        return (
          <div key={localId} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2">
                <span className="w-6 h-6 rounded-lg bg-indigo-50 text-indigo-700 font-bold flex items-center justify-center text-xs border border-indigo-100">
                  #{idx + 1}
                </span>
                <span className="font-bold text-sm text-slate-900">
                  题目 ID: {localId} ({formatScoreX100(questionScoreX100(cand.public))}分)
                </span>
              </div>
              <StatusBadge status={status} />
              {adj && (
                <span className="text-xs px-2.5 py-0.5 rounded-full font-bold bg-slate-100 text-slate-700 border border-slate-300 flex items-center gap-1">
                  <UserCheck className="w-3.5 h-3.5" />
                  <span>历史裁决未核验：{adj.decision} ({adj.reviewer_name})，不代表当前版本准入</span>
                </span>
              )}
            </div>

            <div className="text-xs text-slate-800 bg-white p-3.5 rounded-xl border border-slate-200 shadow-2xs leading-relaxed">
              <MathRenderer content={cand.public.prompt} />
            </div>

            {!hasValidation && (
              <div className="flex items-center gap-2 p-2.5 rounded-xl border border-slate-200 bg-slate-100/70 text-xs text-slate-600">
                <Clock className="w-4 h-4 text-slate-400 shrink-0" />
                <span>该题目尚未接收到受信服务的质检结果，处于待检测状态，暂不允许定稿发布。</span>
              </div>
            )}

            {val && val.rule_checks.some((r) => ruleCheckStatus(r) !== 'PASS') && (
              <div className="space-y-1.5 pt-1">
                {val.rule_checks
                  .filter((r) => ruleCheckStatus(r) !== 'PASS')
                  .map((r) => (
                    <div
                      key={r.rule_id}
                      className="p-2.5 rounded-xl border border-amber-200 bg-amber-50/70 text-xs text-amber-900 space-y-1"
                    >
                      <div className="font-bold flex items-center gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                        <span>{r.name} - {ruleCheckLabel(r)}</span>
                      </div>
                      <div className="text-[11px] text-amber-800">{ruleEvidenceSummary(r)}</div>
                    </div>
                  ))}
              </div>
            )}

            {status === 'REVIEW' && (
              <div className="p-3 bg-white border border-amber-300 rounded-xl space-y-2 text-xs">
                <div className="font-bold text-slate-800">受信身份与版本绑定审批尚未实现，当前不能签署准入。</div>
                <div className="flex gap-2 flex-col sm:flex-row">
                  <input
                    disabled
                    type="text"
                    value={props.reviewReason[localId] || ''}
                    onChange={(e) => props.onReviewReasonChange(localId, e.target.value)}
                    placeholder="请输入符合学情/课程范围的裁决理由..."
                    className="flex-1 border border-slate-300 rounded-lg px-3 py-1.5 text-slate-800 focus:ring-2 focus:ring-indigo-500 focus:outline-hidden"
                  />
                  <button
                    type="button"
                    disabled title="受信身份与当前题目版本绑定的审批能力尚未实现"
                    onClick={() => props.onAdjudicate(localId, 'ACCEPT')}
                    className="px-4 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-lg transition shrink-0 cursor-pointer"
                  >
                    确认准入并签名
                  </button>
                </div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  </div>
);
