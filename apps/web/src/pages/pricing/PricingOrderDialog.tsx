import { CheckCircle2, X } from 'lucide-react';
import { useState } from 'react';
import type { BillingCycle, CreditPack, PricingPlan } from './pricingData';

export type PricingSelection =
  | { kind: 'plan'; plan: PricingPlan; cycle: BillingCycle }
  | { kind: 'pack'; pack: CreditPack };

interface PricingOrderDialogProps {
  selection: PricingSelection;
  isSignedIn: boolean;
  onClose: () => void;
  onConfirmPreview: (selection: PricingSelection, method: string) => void;
}

const PAY_METHODS = [
  { id: 'wechat', label: '微信支付' },
  { id: 'alipay', label: '支付宝' },
  { id: 'bank', label: '对公转账' },
];

export function PricingOrderDialog({
  selection, isSignedIn, onClose, onConfirmPreview,
}: PricingOrderDialogProps) {
  const [method, setMethod] = useState(selection.kind === 'plan' && selection.plan.id === 'school' ? 'bank' : 'wechat');
  const [confirmed, setConfirmed] = useState(false);

  const title = selection.kind === 'plan'
    ? `${selection.plan.name}（${selection.cycle === 'yearly' ? '按年' : '按月'}）`
    : `${selection.pack.credits} 知卷点加油包`;

  const amount = selection.kind === 'plan'
    ? (selection.cycle === 'yearly' ? selection.plan.yearlyMonthlyPrice * 12 : selection.plan.monthlyPrice)
    : selection.pack.price;

  const creditsDelta = selection.kind === 'plan'
    ? selection.plan.creditsIncluded
    : selection.pack.credits;

  const handleConfirm = () => {
    onConfirmPreview(selection, method);
    setConfirmed(true);
  };

  return (
    <div className="pricing-modal-backdrop" role="presentation" onClick={onClose}>
      <div
        className="pricing-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="pricing-order-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="pricing-modal-head">
          <h2 id="pricing-order-title">{confirmed ? '已更新预览额度' : '确认订阅与点数方案'}</h2>
          <button type="button" className="pricing-modal-close" aria-label="关闭" onClick={onClose}>
            <X size={18} />
          </button>
        </div>

        {confirmed ? (
          <div className="pricing-order-done">
            <span className="pricing-done-icon" aria-hidden="true"><CheckCircle2 size={26} /></span>
            <strong>{title} 已生效（前端预览）</strong>
            <p>当前账号已计入 +{creditsDelta} 知卷点，可返回工作台继续体验。</p>
            <div className="pricing-modal-actions">
              <a href="/account" className="pricing-cta is-primary">前往个人中心</a>
              <button type="button" className="pricing-cta" onClick={onClose}>留在定价页</button>
            </div>
          </div>
        ) : (
          <div className="pricing-modal-body">
            <div className="pricing-summary-box">
              <div>
                <span className="pricing-summary-label">已选方案</span>
                <strong>{title}</strong>
              </div>
              <div className="pricing-summary-right">
                <span className="pricing-summary-label">应付金额</span>
                <strong className="pricing-summary-amount">¥{amount}</strong>
              </div>
            </div>

            <div className="pricing-summary-row">
              <span>到账知卷点</span>
              <strong>+{creditsDelta} 点</strong>
            </div>

            {amount > 0 && (
              <div className="pricing-pay-group">
                <span className="pricing-summary-label">支付方式</span>
                <div className="pricing-pay-methods" role="radiogroup" aria-label="支付方式">
                  {PAY_METHODS.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      role="radio"
                      aria-checked={method === item.id}
                      className={method === item.id ? 'is-selected' : ''}
                      onClick={() => setMethod(item.id)}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {!isSignedIn && (
              <p className="pricing-login-tip">
                尚未登录，确认后将自动以演示教师账号保存预览余额，或先前往 <a href="/login">登录 / 注册</a>。
              </p>
            )}

            <div className="pricing-modal-actions">
              <button type="button" className="pricing-cta is-primary" onClick={handleConfirm}>
                {amount === 0 ? '确认免费开通' : `确认支付 ¥${amount}（预览体验）`}
              </button>
              <button type="button" className="pricing-cta" onClick={onClose}>取消</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
