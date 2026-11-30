import Taro from '@tarojs/taro';
import { View, Text } from '@tarojs/components';
import { Icon, type IconName } from './Icon';
import './StepNav.scss';

const STEPS: { label: string; icon: IconName; url: string }[] = [
  { label: '材料', icon: 'book-open', url: '/pages/exam/prepare/index' },
  { label: '设置', icon: 'sliders', url: '/pages/exam/settings/index' },
  { label: '出题', icon: 'sparkles', url: '/pages/exam/generate/index' },
  { label: '编辑', icon: 'file-pen', url: '/pages/exam/edit/index' },
  { label: '下载', icon: 'download', url: '/pages/exam/finalize/index' },
];

interface StepNavProps {
  current: number;
  sessionId?: string;
}

export function StepNav({ current, sessionId }: StepNavProps) {
  const go = (idx: number, url: string) => {
    if (idx === current) return;
    const target = sessionId ? `${url}?sessionId=${encodeURIComponent(sessionId)}` : url;
    Taro.redirectTo({ url: target });
  };

  return (
    <View className="zj-step-nav">
      {STEPS.map((step, idx) => {
        const active = idx === current;
        const done = idx < current;
        const color = active ? '#1d1e20' : done ? '#24272b' : '#8a9199';
        return (
          <View
            key={step.label}
            className={`zj-step-item ${active ? 'zj-step-active' : ''}`}
            onClick={() => go(idx, step.url)}
          >
            <View className="zj-step-icon-wrap">
              <Icon name={step.icon} size={17} color={color} strokeWidth={active ? 2 : 1.6} />
              {done ? (
                <View className="zj-step-check">
                  <Icon name="check" size={8} color="#ffffff" strokeWidth={2.5} />
                </View>
              ) : null}
            </View>
            <Text className={`zj-step-label ${active ? 'zj-step-label-active' : ''}`}>
              {step.label}
            </Text>
          </View>
        );
      })}
    </View>
  );
}
