import Taro, { useDidShow } from '@tarojs/taro';
import { Input, Text, View } from '@tarojs/components';
import { useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { Icon } from '@/components/Icon';
import { WechatAuthSheet, type WechatAuthSubmitPayload } from '@/components/WechatAuthSheet';
import {
  accountFromWechatUser,
  clearAccount,
  createDemoAccount,
  readAccount,
  readAuthToken,
  saveAccount,
} from '@/lib/accountStore';
import {
  fetchWechatMe,
  logoutWechatSession,
  resolveAvatarSrc,
  updateWechatMe,
  uploadWechatAvatar,
} from '@/lib/apiAuth';
import { checkHealth, listSessions } from '@/lib/apiWorkbench';
import { getApiBaseUrl, setApiBaseUrl } from '@/lib/config';
import { ApiError } from '@/lib/http';
import { AccountProfileCard } from './AccountProfileCard';
import './index.scss';

export default function AccountPage() {
  const [account, setAccount] = useState(() => readAccount());
  const [avatarFailed, setAvatarFailed] = useState(false);
  const [tab, setTab] = useState<'papers' | 'ppts' | 'credits'>('papers');
  const [apiBase, setApiBase] = useState(() => getApiBaseUrl());
  const [connState, setConnState] = useState<'idle' | 'ok' | 'fail'>('idle');
  const [sessionCount, setSessionCount] = useState(0);
  const [editOpen, setEditOpen] = useState(false);
  const [editBusy, setEditBusy] = useState(false);
  const [editErr, setEditErr] = useState('');

  useDidShow(() => {
    setAvatarFailed(false);
    setAccount(readAccount());
    if (readAuthToken()) {
      fetchWechatMe()
        .then((res) => setAccount(saveAccount(accountFromWechatUser(res.user))))
        .catch((err) => {
          if (err instanceof ApiError && err.status === 401) {
            clearAccount();
            setAccount(null);
          }
        });
    }
    listSessions().then((r) => setSessionCount(r.items?.length || 0)).catch(() => {});
  });

  const testBackend = async () => {
    setApiBaseUrl(apiBase);
    try {
      await checkHealth();
      setConnState('ok');
      Taro.showToast({ title: '本地后端已连通', icon: 'success' });
    } catch {
      setConnState('fail');
      Taro.showToast({ title: '连接失败，请核对后端是否已启动', icon: 'none' });
    }
  };

  const handleLogout = () => {
    if (readAuthToken()) logoutWechatSession().catch(() => {});
    clearAccount();
    setAccount(null);
  };

  const handleSaveProfile = async ({ nickname, avatarPath }: WechatAuthSubmitPayload) => {
    if (editBusy) return;
    setEditErr('');
    setEditBusy(true);
    try {
      let latestUser = null;
      if (nickname) {
        const res = await updateWechatMe({ name: nickname });
        latestUser = res.user;
      }
      if (avatarPath) {
        const uploaded = await uploadWechatAvatar(avatarPath);
        latestUser = uploaded.user;
      }
      if (latestUser) {
        setAvatarFailed(false);
        setAccount(saveAccount(accountFromWechatUser(latestUser)));
      }
      setEditOpen(false);
      Taro.showToast({ title: '资料已更新', icon: 'success' });
    } catch (e) {
      setEditErr(e instanceof Error && e.message ? e.message : '保存失败，请稍后重试。');
    } finally {
      setEditBusy(false);
    }
  };

  const avatarSrc = account && !avatarFailed ? resolveAvatarSrc(account.avatarUrl) : '';
  const isWechat = account?.authProvider === 'wechat' && Boolean(readAuthToken());

  return (
    <View className="zj-page">
      <ExamPaperBg variant="subtle" />
      <NavBar title="个人中心" />

      <View className="zj-content">
        {!account ? (
          <View className="zj-card zj-acc-guest">
            <Text className="zj-acc-guest-title">个人中心</Text>
            <Text className="zj-muted">登录后可查看剩余知卷点、历史出过的试卷及制作的 PPT 课件。</Text>
            <View className="zj-btn-primary" onClick={() => Taro.navigateTo({ url: '/pages/auth/index' })}>
              <Text>前往登录 / 注册</Text>
            </View>
            <View className="zj-btn-outline" onClick={() => setAccount(saveAccount(createDemoAccount()))}>
              <Text>使用演示教师账号预览</Text>
            </View>
          </View>
        ) : (
          <AccountProfileCard
            account={account}
            avatarSrc={avatarSrc}
            isWechat={isWechat}
            sessionCount={sessionCount}
            tab={tab}
            onTabChange={setTab}
            onAvatarError={() => setAvatarFailed(true)}
            onEditProfile={() => { setEditErr(''); setEditOpen(true); }}
          />
        )}

        <View className="zj-card zj-acc-dev">
          <View className="zj-acc-dev-head">
            <Text className="zj-card-title">本地后端联调配置</Text>
            {connState !== 'idle' ? (
              <Text className={`zj-pill ${connState === 'ok' ? 'zj-pill-ok' : ''}`}>{connState === 'ok' ? '已连通' : '未连接'}</Text>
            ) : null}
          </View>
          <Input className="zj-input" value={apiBase} onInput={(e) => setApiBase(e.detail.value)} />
          <View className="zj-acc-dev-actions">
            <View className="zj-btn-outline zj-acc-dev-btn" onClick={testBackend}><Text>保存并测试连接</Text></View>
            {account ? (
              <View className="zj-btn-outline" onClick={handleLogout}>
                <Icon name="log-out" size={15} color="#1d1e20" /><Text>退出</Text>
              </View>
            ) : null}
          </View>
        </View>
      </View>

      <WechatAuthSheet
        visible={editOpen}
        mode="edit"
        initialNickname={account?.name === '微信教师' ? '' : account?.name || ''}
        initialAvatar={avatarSrc}
        submitting={editBusy}
        error={editErr}
        onClose={() => setEditOpen(false)}
        onConfirm={handleSaveProfile}
      />
    </View>
  );
}
