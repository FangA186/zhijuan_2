import type { RuleCheckResult, ValidationRecord } from '../types/validation';

export function ruleEvidenceSummary(rule: RuleCheckResult): string {
  return rule.evidence_summary?.trim() || rule.detail?.trim() || rule.evidence?.trim()
    || '受信服务未提供此项检查的证据摘要。';
}

// Execution and outcome are independent; unknown or skipped checks never pass.
export function ruleCheckStatus(rule: RuleCheckResult): 'PASS' | 'FAIL' | 'REVIEW' {
  if (rule.execution_status && rule.execution_status !== 'COMPLETED') return 'REVIEW';
  return rule.status === 'PASS' || rule.status === 'FAIL' ? rule.status : 'REVIEW';
}

export function ruleCheckLabel(rule: RuleCheckResult): string {
  if (rule.execution_status === 'NOT_RUN') return '未执行';
  return ruleCheckStatus(rule) === 'FAIL' ? '严重阻断' : ruleCheckStatus(rule) === 'PASS' ? '通过' : '需审核人确认';
}

export function validationStatus(record?: ValidationRecord | null): 'PASS' | 'FAIL' | 'REVIEW' | 'PENDING' {
  if (!record) return 'PENDING';
  if (record.overall_status === 'FAIL') return 'FAIL';
  if (record.overall_status !== 'PASS' || record.answer_verification === 'NOT_RUN'
      || !record.rule_checks?.length || record.rule_checks.some(rule => ruleCheckStatus(rule) !== 'PASS')) return 'REVIEW';
  return 'PASS';
}
