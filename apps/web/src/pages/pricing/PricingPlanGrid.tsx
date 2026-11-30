import { Check } from 'lucide-react';
import type { BillingCycle, PricingPlan } from './pricingData';

interface PricingPlanGridProps {
  plans: PricingPlan[];
  cycle: BillingCycle;
  currentPlanId?: PricingPlan['id'];
  onSelectPlan: (plan: PricingPlan) => void;
}

export function PricingPlanGrid({
  plans, cycle, currentPlanId, onSelectPlan,
}: PricingPlanGridProps) {
  return (
    <section className="pricing-grid" aria-label="订阅套餐方案">
      {plans.map((plan) => {
        const displayPrice = cycle === 'yearly' ? plan.yearlyMonthlyPrice : plan.monthlyPrice;
        const yearlyTotal = plan.yearlyMonthlyPrice * 12;
        const isCurrent = currentPlanId === plan.id;

        return (
          <article
            key={plan.id}
            className={`pricing-card ${plan.highlighted ? 'is-highlighted' : ''}`}
          >
            <div className="pricing-card-head">
              <div className="pricing-card-title-row">
                <h2>{plan.name}</h2>
                {plan.badge && (
                  <span className={`pricing-badge ${plan.highlighted ? 'is-sage' : ''}`}>
                    {plan.badge}
                  </span>
                )}
              </div>
              <p className="pricing-tagline">{plan.tagline}</p>
            </div>

            <div className="pricing-price-block">
              <div className="pricing-amount-row">
                <span className="pricing-currency">¥</span>
                <strong className="pricing-amount">{displayPrice}</strong>
                <span className="pricing-unit">/ 月</span>
              </div>
              <p className="pricing-billing-note">
                {plan.monthlyPrice === 0
                  ? '永久免费使用基础工作台'
                  : cycle === 'yearly'
                    ? `按年一次性计费 ¥${yearlyTotal} / 年`
                    : '按月灵活续费，随时可切换'}
              </p>
              <div className="pricing-credits-pill">{plan.creditsLabel}</div>
            </div>

            <button
              type="button"
              className={`pricing-cta ${plan.highlighted ? 'is-primary' : ''}`}
              onClick={() => onSelectPlan(plan)}
            >
              {isCurrent ? '当前所在方案 · 续费或升级' : plan.ctaLabel}
            </button>

            <ul className="pricing-feature-list">
              {plan.features.map((feat) => (
                <li key={feat}>
                  <Check size={15} className="pricing-check" aria-hidden="true" />
                  <span>{feat}</span>
                </li>
              ))}
            </ul>
          </article>
        );
      })}
    </section>
  );
}
