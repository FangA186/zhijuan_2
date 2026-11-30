import { ArrowLeft, BookOpen, Coins, Presentation, User } from 'lucide-react';
import { useState } from 'react';
import { ThemeSwitcher } from '../../components/ThemeSwitcher';
import { createDemoPreviewAccount, readPreviewAccount, savePreviewAccount, type PreviewAccount } from '../../lib/authSession';
import {
  CREDIT_PACKS,
  CREDIT_RATES,
  PRICING_FAQS,
  PRICING_PLANS,
  type BillingCycle,
} from './pricingData';
import { PricingOrderDialog, type PricingSelection } from './PricingOrderDialog';
import { PricingPacksAndRates } from './PricingPacksAndRates';
import { PricingPlanGrid } from './PricingPlanGrid';
import '../conversation/workbenchTheme.css';
import '../conversation/workbenchEntry.css';
import './pricingPage.css';

export default function PricingEntry() {
  const [cycle, setCycle] = useState<BillingCycle>('yearly');
  const [selection, setSelection] = useState<PricingSelection | null>(null);
  const [account, setAccount] = useState<PreviewAccount | null>(() => readPreviewAccount());

  const handleConfirmPreview = (picked: PricingSelection) => {
    const base: PreviewAccount = account || createDemoPreviewAccount();
    const now = new Date();
    const stamp = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')} ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    const log = picked.kind === 'plan'
      ? {
        id: `log-${Date.now()}`,
        title: `开通${picked.plan.name}`,
        detail: `${picked.cycle === 'yearly' ? '按年订阅' : '按月订阅'} · 到账知卷点`,
        delta: picked.plan.creditsIncluded,
        createdAt: stamp,
      }
      : {
        id: `log-${Date.now()}`,
        title: `购买 ${picked.pack.credits} 点加油包`,
        detail: `${picked.pack.label} · 长期有效`,
        delta: picked.pack.credits,
        createdAt: stamp,
      };
    const next: PreviewAccount = picked.kind === 'plan'
      ? {
        ...base,
        planId: picked.plan.id,
        planLabel: picked.plan.name,
        credits: base.credits + picked.plan.creditsIncluded,
        creditLogs: [log, ...(base.creditLogs || [])],
      }
      : {
        ...base,
        credits: base.credits + picked.pack.credits,
        creditLogs: [log, ...(base.creditLogs || [])],
      };
    setAccount(savePreviewAccount(next));
  };

  return (
    <div data-workbench="draft_first_v1" className="pricing-page min-h-dvh">
      <header className="wb-topbar">
        <a href="/" className="wb-brand" aria-label="返回知卷首页">
          <BookOpen size={23} strokeWidth={1.6} aria-hidden="true" />
          <span>知卷</span>
        </a>
        <div className="wb-top-actions">
          <a className="wb-ppt-link" href="/ppt">
            <Presentation size={17} aria-hidden="true" />PPT 制作
          </a>
          <a className="wb-auth-pill" href={account ? '/account' : '/login'}>
            <User size={15} aria-hidden="true" />
            {account ? `${account.name} · ${account.credits} 点` : '登录 / 注册'}
          </a>
          <a className="wb-ppt-link" href="/">
            <ArrowLeft size={16} aria-hidden="true" />返回首页
          </a>
          <ThemeSwitcher />
        </div>
      </header>

      <main className="pricing-main">
        <div className="wb-paper-background" aria-hidden="true" />
        <div className="pricing-container">
          <section className="pricing-hero">
            <h1>清晰透明的定价方案</h1>
            <p>预览、上传预解析与手动编辑永久免费，仅在 AI 生成与音频合成时按需消耗知卷点。</p>

            <div className="pricing-hero-controls">
              {account && (
                <div className="pricing-account-strip">
                  <Coins size={15} aria-hidden="true" />
                  <span>
                    当前账号：<strong>{account.name}</strong>（{account.planLabel}）· 剩余{' '}
                    <strong>{account.credits}</strong> 知卷点
                  </span>
                </div>
              )}

              <div className="pricing-cycle-toggle" role="tablist" aria-label="计费周期">
                <button
                  type="button"
                  role="tab"
                  aria-selected={cycle === 'monthly'}
                  className={cycle === 'monthly' ? 'is-active' : ''}
                  onClick={() => setCycle('monthly')}
                >
                  按月付费
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={cycle === 'yearly'}
                  className={cycle === 'yearly' ? 'is-active' : ''}
                  onClick={() => setCycle('yearly')}
                >
                  按年付费
                  <span className="pricing-save-tag">省 20%</span>
                </button>
              </div>
            </div>
          </section>

          <PricingPlanGrid
            plans={PRICING_PLANS}
            cycle={cycle}
            currentPlanId={account?.planId}
            onSelectPlan={(plan) => setSelection({ kind: 'plan', plan, cycle })}
          />

          <PricingPacksAndRates
            packs={CREDIT_PACKS}
            rates={CREDIT_RATES}
            faqs={PRICING_FAQS}
            onSelectPack={(pack) => setSelection({ kind: 'pack', pack })}
          />
        </div>
      </main>

      {selection && (
        <PricingOrderDialog
          selection={selection}
          isSignedIn={Boolean(account)}
          onClose={() => setSelection(null)}
          onConfirmPreview={handleConfirmPreview}
        />
      )}
    </div>
  );
}
