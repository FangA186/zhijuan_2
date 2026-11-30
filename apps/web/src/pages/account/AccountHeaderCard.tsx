import { ArrowUpRight, Building2, Coins, LogOut, Phone, Sparkles } from 'lucide-react';
import { maskPhone, type PreviewAccount } from '../../lib/authSession';
import { STAGE_LABELS } from './accountData';

interface AccountHeaderCardProps {
  account: PreviewAccount;
  paperCount: number;
  pptCount: number;
  onSignOut: () => void;
  onOpenCreditsTab: () => void;
}

export function AccountHeaderCard({
  account, paperCount, pptCount, onSignOut, onOpenCreditsTab,
}: AccountHeaderCardProps) {
  const initial = account.name.trim().slice(0, 1) || '教';

  return (
    <section className="acc-overview" aria-label="账号与点数概览">
      <div className="acc-profile-card">
        <div className="acc-profile-top">
          <div className="acc-avatar" aria-hidden="true">{initial}</div>
          <div className="acc-profile-meta">
            <div className="acc-name-row">
              <h1>{account.name}</h1>
              <span className="acc-plan-badge">
                <Sparkles size={12} aria-hidden="true" />
                {account.planLabel}
              </span>
            </div>
            <div className="acc-info-list">
              <span>
                <Phone size={13} aria-hidden="true" />
                {maskPhone(account.phone)}
              </span>
              {account.schoolName && (
                <span>
                  <Building2 size={13} aria-hidden="true" />
                  {account.schoolName}
                </span>
              )}
              <span className="acc-stage-chip">{STAGE_LABELS[account.stage]}</span>
            </div>
          </div>
          <button type="button" className="acc-signout-btn" onClick={onSignOut}>
            <LogOut size={14} aria-hidden="true" />
            退出登录
          </button>
        </div>

        <div className="acc-stats-strip">
          <div className="acc-stat-cell">
            <span className="acc-stat-label">已出试卷</span>
            <strong>{paperCount}</strong>
          </div>
          <div className="acc-stat-divider" aria-hidden="true" />
          <div className="acc-stat-cell">
            <span className="acc-stat-label">制作 PPT</span>
            <strong>{pptCount}</strong>
          </div>
          <div className="acc-stat-divider" aria-hidden="true" />
          <div className="acc-stat-cell">
            <span className="acc-stat-label">账号身份</span>
            <strong>{account.accountType === 'school' ? '学校教研组' : '个人教师'}</strong>
          </div>
        </div>
      </div>

      <div className="acc-credits-card">
        <div className="acc-credits-head">
          <span className="acc-credits-title">
            <Coins size={15} aria-hidden="true" />
            当前剩余知卷点
          </span>
          <button type="button" className="acc-link-btn" onClick={onOpenCreditsTab}>
            查看变动记录
          </button>
        </div>

        <div className="acc-credits-value-row">
          <strong className="acc-credits-number">{account.credits}</strong>
          <span className="acc-credits-unit">点</span>
        </div>

        <p className="acc-credits-sub">
          预览与手动编辑永久免费 · 约可再生成 {Math.floor(account.credits / 10)} 套完整试卷
        </p>

        <div className="acc-credits-actions">
          <a href="/pricing" className="acc-primary-btn">
            补充点数 / 升级方案
            <ArrowUpRight size={15} aria-hidden="true" />
          </a>
        </div>
      </div>
    </section>
  );
}
