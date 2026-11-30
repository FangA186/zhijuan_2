import { ChevronDown, Coins } from 'lucide-react';
import { useState } from 'react';
import type { CreditPack, CreditRateRow, PricingFaqItem } from './pricingData';

interface PricingPacksAndRatesProps {
  packs: CreditPack[];
  rates: CreditRateRow[];
  faqs: PricingFaqItem[];
  onSelectPack: (pack: CreditPack) => void;
}

export function PricingPacksAndRates({
  packs, rates, faqs, onSelectPack,
}: PricingPacksAndRatesProps) {
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  return (
    <>
      <section className="pricing-section" aria-labelledby="pricing-packs-heading">
        <div className="pricing-section-head">
          <div>
            <h2 id="pricing-packs-heading">按需知卷点加油包</h2>
            <p>长期有效，适合期中期末集中出卷或临时增补点数，与订阅套餐自动叠加。</p>
          </div>
          <span className="pricing-note-pill">
            <Coins size={14} aria-hidden="true" /> 优先消耗先到期额度
          </span>
        </div>

        <div className="pricing-packs-grid">
          {packs.map((pack) => (
            <div key={pack.id} className={`pricing-pack-card ${pack.popular ? 'is-popular' : ''}`}>
              <div className="pricing-pack-top">
                <span className="pricing-pack-label">{pack.label}</span>
                {pack.popular && <span className="pricing-badge is-sage">热选</span>}
              </div>
              <div className="pricing-pack-main">
                <strong>{pack.credits} 点</strong>
                <span>{pack.unitPrice}</span>
              </div>
              <div className="pricing-pack-foot">
                <span className="pricing-pack-price">¥{pack.price}</span>
                <button
                  type="button"
                  className="pricing-pack-btn"
                  onClick={() => onSelectPack(pack)}
                >
                  立即补充
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="pricing-section" aria-labelledby="pricing-rates-heading">
        <div className="pricing-section-head">
          <div>
            <h2 id="pricing-rates-heading">知卷点消耗标准</h2>
            <p>所有操作按实际交付计费，系统故障或未成功生成不扣点。</p>
          </div>
        </div>

        <div className="pricing-table-wrap">
          <table className="pricing-table">
            <thead>
              <tr>
                <th>功能动作</th>
                <th>适用说明</th>
                <th className="is-right">消耗标准</th>
              </tr>
            </thead>
            <tbody>
              {rates.map((row) => (
                <tr key={row.action}>
                  <td className="pricing-table-action">{row.action}</td>
                  <td className="pricing-table-scope">{row.scope}</td>
                  <td className="is-right">
                    <span className={row.freeTag ? 'pricing-free-pill' : 'pricing-cost-value'}>
                      {row.cost}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="pricing-section" aria-labelledby="pricing-faq-heading">
        <div className="pricing-section-head">
          <div>
            <h2 id="pricing-faq-heading">常见问题</h2>
          </div>
        </div>

        <div className="pricing-faq-list">
          {faqs.map((item, idx) => {
            const expanded = openFaq === idx;
            return (
              <div key={item.q} className={`pricing-faq-item ${expanded ? 'is-open' : ''}`}>
                <button
                  type="button"
                  className="pricing-faq-trigger"
                  aria-expanded={expanded}
                  onClick={() => setOpenFaq(expanded ? null : idx)}
                >
                  <span>{item.q}</span>
                  <ChevronDown size={16} aria-hidden="true" />
                </button>
                {expanded && <p className="pricing-faq-answer">{item.a}</p>}
              </div>
            );
          })}
        </div>
      </section>
    </>
  );
}
