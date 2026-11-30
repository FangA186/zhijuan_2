import Taro from '@tarojs/taro';
import { View, Text } from '@tarojs/components';
import { useMemo, useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { Icon } from '@/components/Icon';
import { createDemoAccount, readAccount, saveAccount } from '@/lib/accountStore';
import { CREDIT_PACKS, CREDIT_RATES, PRICING_FAQS, PRICING_PLANS, type BillingCycle } from '@/lib/pricingData';
import './index.scss';

export default function PricingPage() {
  const [cycle, setCycle] = useState<BillingCycle>('yearly');
  const [account, setAccount] = useState(() => readAccount());
  const isIos = useMemo(() => {
    try {
      return Taro.getDeviceInfo().platform === 'ios';
    } catch {
      return false;
    }
  }, []);

  const handlePreviewOrder = (label: string, credits: number, planId?: 'free' | 'pro' | 'school', planLabel?: string) => {
    if (isIos) {
      Taro.showModal({
        title: '开通指引',
        content: '受平台规则限制，iOS 端暂不支持直接购买虚拟点数，请前往知卷网页版或联系学校教研管理员开通。',
        showCancel: false,
      });
      return;
    }
    const base = account || createDemoAccount();
    const now = new Date();
    const stamp = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')} ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    const next = saveAccount({
      ...base,
      ...(planId ? { planId, planLabel } : {}),
      credits: base.credits + credits,
      creditLogs: [{ id: `log-${Date.now()}`, title: label, detail: '本地体验记录', delta: credits, createdAt: stamp }, ...base.creditLogs],
    });
    setAccount(next);
    Taro.showToast({ title: `已添加 ${credits} 知卷点`, icon: 'success' });
  };

  return (
    <View className="zj-page">
      <ExamPaperBg variant="subtle" />
      <NavBar showBack title="定价方案" />

      <View className="zj-content">
        <View className="zj-price-hero">
          <Text className="zj-price-h1">清晰透明的定价方案</Text>
          <Text className="zj-muted">预览、上传预解析与手动编辑永久免费，仅在 AI 生成与音频合成时按需消耗知卷点。</Text>
          {account ? (
            <Text className="zj-pill">{`${account.name}（${account.planLabel}）· 剩余 ${account.credits} 点`}</Text>
          ) : null}
        </View>

        <View className="zj-seg zj-price-seg">
          <View className={`zj-seg-item ${cycle === 'monthly' ? 'zj-seg-active' : ''}`} onClick={() => setCycle('monthly')}>
            <Text>按月付费</Text>
          </View>
          <View className={`zj-seg-item ${cycle === 'yearly' ? 'zj-seg-active' : ''}`} onClick={() => setCycle('yearly')}>
            <Text>按年付费 · 省 20%</Text>
          </View>
        </View>

        {PRICING_PLANS.map((plan) => {
          const price = cycle === 'yearly' ? plan.yearlyMonthlyPrice : plan.monthlyPrice;
          return (
            <View key={plan.id} className={`zj-card zj-plan-card ${plan.highlighted ? 'zj-plan-hot' : ''}`}>
              <View className="zj-plan-head">
                <View>
                  <Text className="zj-card-title">{plan.name}</Text>
                  <Text className="zj-muted zj-plan-tag">{plan.tagline}</Text>
                </View>
                <Text className="zj-plan-price">{price === 0 ? '免费' : `¥${price}/月`}</Text>
              </View>
              <View className="zj-plan-feats">
                {plan.features.map((f) => (
                  <View key={f} className="zj-plan-feat">
                    <Icon name="check" size={13} color="#1d1e20" />
                    <Text className="zj-plan-feat-txt">{f}</Text>
                  </View>
                ))}
              </View>
              <View
                className={plan.highlighted ? 'zj-btn-primary' : 'zj-btn-outline'}
                onClick={() => handlePreviewOrder(`开通${plan.name}`, plan.creditsIncluded, plan.id, plan.name)}
              >
                <Text>{isIos && price > 0 ? '网页端开通' : plan.ctaLabel}</Text>
              </View>
            </View>
          );
        })}

        <View className="zj-card zj-price-block">
          <Text className="zj-card-title">知卷点加油包</Text>
          <View className="zj-pack-row">
            {CREDIT_PACKS.map((pack) => (
              <View key={pack.id} className="zj-pack-item" onClick={() => handlePreviewOrder(`购买 ${pack.credits} 点加油包`, pack.credits)}>
                <Text className="zj-pack-pts">{`${pack.credits} 点`}</Text>
                <Text className="zj-pack-price">{isIos ? pack.label : `¥${pack.price}`}</Text>
              </View>
            ))}
          </View>
        </View>

        <View className="zj-card zj-price-block">
          <Text className="zj-card-title">点数消耗说明</Text>
          {CREDIT_RATES.map((r) => (
            <View key={r.action} className="zj-rate-row">
              <Text className="zj-rate-name">{r.action}</Text>
              <Text className={`zj-pill ${r.freeTag ? 'zj-pill-ok' : ''}`}>{r.cost}</Text>
            </View>
          ))}
        </View>

        <View className="zj-card zj-price-block">
          <Text className="zj-card-title">常见问题</Text>
          {PRICING_FAQS.map((f) => (
            <View key={f.q} className="zj-faq-item">
              <Text className="zj-faq-q">{f.q}</Text>
              <Text className="zj-muted">{f.a}</Text>
            </View>
          ))}
        </View>
      </View>
    </View>
  );
}
