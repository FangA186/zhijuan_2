import Taro from '@tarojs/taro';
import { Image, Text, View } from '@tarojs/components';
import { Icon } from '@/components/Icon';
import { maskPhone, type MiniAccount } from '@/lib/accountStore';

interface AccountProfileCardProps {
  account: MiniAccount;
  avatarSrc: string;
  isWechat: boolean;
  sessionCount: number;
  tab: 'papers' | 'ppts' | 'credits';
  onTabChange: (tab: 'papers' | 'ppts' | 'credits') => void;
  onAvatarError: () => void;
  onEditProfile: () => void;
}

function accountSubtitle(account: MiniAccount): string {
  const org = account.schoolName || '个人教师';
  const suffix = account.authProvider === 'wechat' && !account.phone ? '微信已登录' : maskPhone(account.phone);
  return `${org} · ${suffix}`;
}

export function AccountProfileCard({
  account,
  avatarSrc,
  isWechat,
  sessionCount,
  tab,
  onTabChange,
  onAvatarError,
  onEditProfile,
}: AccountProfileCardProps) {
  return (
    <>
      <View className="zj-card zj-acc-head">
        <View className="zj-acc-profile" onClick={isWechat ? onEditProfile : undefined}>
          <View className="zj-acc-avatar">
            {avatarSrc ? (
              <Image className="zj-acc-avatar-img" src={avatarSrc} mode="aspectFill" onError={onAvatarError} />
            ) : (
              <Text className="zj-acc-avatar-txt">{account.name.slice(0, 1)}</Text>
            )}
          </View>
          <View className="zj-acc-info">
            <View className="zj-acc-name-row">
              <Text className="zj-card-title">{account.name}</Text>
              <Text className="zj-pill">{account.planLabel}</Text>
            </View>
            <Text className="zj-muted">{accountSubtitle(account)}</Text>
          </View>
          {isWechat ? <Text className="zj-acc-edit">改资料</Text> : null}
        </View>
        <View className="zj-acc-stats">
          <View className="zj-acc-stat">
            <Text className="zj-acc-num">{account.credits}</Text>
            <Text className="zj-muted">剩余知卷点</Text>
          </View>
          <View className="zj-acc-stat">
            <Text className="zj-acc-num">{sessionCount || 3}</Text>
            <Text className="zj-muted">历史试卷</Text>
          </View>
          <View className="zj-btn-mini" onClick={() => Taro.navigateTo({ url: '/pages/pricing/index' })}>
            <Icon name="credit-card" size={13} color="#1d1e20" />
            <Text>定价方案</Text>
          </View>
        </View>
      </View>

      <View className="zj-card zj-acc-work">
        <View className="zj-acc-tabs">
          <Text className={`zj-acc-tab ${tab === 'papers' ? 'zj-acc-tab-on' : ''}`} onClick={() => onTabChange('papers')}>出过的试卷</Text>
          <Text className={`zj-acc-tab ${tab === 'ppts' ? 'zj-acc-tab-on' : ''}`} onClick={() => onTabChange('ppts')}>制作过的 PPT</Text>
          <Text className={`zj-acc-tab ${tab === 'credits' ? 'zj-acc-tab-on' : ''}`} onClick={() => onTabChange('credits')}>点数变动</Text>
        </View>
        {tab === 'papers' ? (
          <View className="zj-acc-list">
            <View className="zj-acc-row" onClick={() => Taro.switchTab({ url: '/pages/history/index' })}>
              <Text className="zj-acc-row-title">前往「历史试卷」查看全部会话</Text>
              <Icon name="chevron-right" size={15} color="#666d75" />
            </View>
          </View>
        ) : null}
        {tab === 'ppts' ? (
          <View className="zj-acc-list">
            <View className="zj-acc-row" onClick={() => Taro.switchTab({ url: '/pages/ppt/index' })}>
              <Text className="zj-acc-row-title">前往「PPT 制作」查看课件任务</Text>
              <Icon name="chevron-right" size={15} color="#666d75" />
            </View>
          </View>
        ) : null}
        {tab === 'credits' ? (
          <View className="zj-acc-list">
            {account.creditLogs.map((log) => (
              <View key={log.id} className="zj-acc-row">
                <View>
                  <Text className="zj-acc-row-title">{log.title}</Text>
                  <Text className="zj-muted">{log.createdAt}</Text>
                </View>
                <Text className="zj-acc-delta">{log.delta > 0 ? `+${log.delta}` : String(log.delta)}</Text>
              </View>
            ))}
          </View>
        ) : null}
      </View>
    </>
  );
}
