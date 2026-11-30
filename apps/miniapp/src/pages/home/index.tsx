import Taro, { useDidShow } from '@tarojs/taro';
import { View, Text } from '@tarojs/components';
import { useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { Icon } from '@/components/Icon';
import { createSession, listSessions } from '@/lib/apiWorkbench';
import { pickCameraOrAlbum, pickWechatFiles } from '@/lib/files';
import { readAccount, type MiniAccount } from '@/lib/accountStore';
import { saveDraftExam } from '@/lib/sessionStore';
import type { SessionSummary } from '@/lib/types';
import './index.scss';

export default function HomePage() {
  const [account, setAccount] = useState<MiniAccount | null>(() => readAccount());
  const [recent, setRecent] = useState<SessionSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [hint, setHint] = useState('');

  useDidShow(() => {
    setAccount(readAccount());
    listSessions()
      .then((res) => {
        setHint('');
        if (res.items?.length) setRecent(res.items[0]);
      })
      .catch(() => {
        // Offline local preview mode stays usable without error noise on homepage
      });
  });

  const handleStart = async () => {
    if (busy) return;
    setBusy(true);
    setHint('');
    try {
      const snap = await createSession();
      saveDraftExam({ sessionId: snap.session_id, version: snap.version, pickedFiles: [] });
      Taro.navigateTo({ url: `/pages/exam/prepare/index?sessionId=${encodeURIComponent(snap.session_id)}` });
    } catch {
      saveDraftExam({ sessionId: '', version: 1 });
      setHint('本地后端未连接，已进入界面预览流程');
      Taro.navigateTo({ url: '/pages/exam/prepare/index' });
    } finally {
      setBusy(false);
    }
  };

  const handleQuickPick = async (mode: 'wechat' | 'camera') => {
    const picked = mode === 'wechat' ? await pickWechatFiles(3) : await pickCameraOrAlbum(3);
    if (!picked.length) return;
    saveDraftExam({ pickedFiles: picked });
    Taro.navigateTo({ url: '/pages/exam/prepare/index' });
  };

  const openRecent = () => {
    if (!recent) return;
    saveDraftExam({ sessionId: recent.session_id, version: recent.version, title: recent.title });
    Taro.navigateTo({
      url: `/pages/exam/prepare/index?sessionId=${encodeURIComponent(recent.session_id)}`,
    });
  };

  return (
    <View className="zj-page zj-home-page">
      <ExamPaperBg variant="hero" />
      <NavBar
        transparent
        leftSlot={
          <View className="zj-home-brand">
            <Icon name="book-open" size={20} color="#1d1e20" strokeWidth={1.7} />
            <Text className="zj-home-brand-txt">知卷</Text>
          </View>
        }
        rightSlot={
          <View
            className="zj-home-account-pill"
            onClick={() => (account ? Taro.switchTab({ url: '/pages/account/index' }) : Taro.navigateTo({ url: '/pages/auth/index' }))}
          >
            <Icon name="user" size={14} color="#1d1e20" />
            <Text className="zj-home-account-txt">
              {account ? `${account.name} · ${account.credits} 点` : '登录 / 注册'}
            </Text>
          </View>
        }
      />

      <View className="zj-home-main">
        <View className="zj-home-hero">
          <View className="zj-home-mark">
            <Icon name="doc-mark" size={50} color="#858e89" strokeWidth={1.35} />
          </View>
          <Text className="zj-home-h1">新建试卷</Text>
          <Text className="zj-home-sub">选择材料，写下要求。</Text>
          <View
            className={`zj-btn-primary zj-home-cta ${busy ? 'zj-btn-primary-disabled' : ''}`}
            onClick={handleStart}
          >
            <Text>{busy ? '正在创建…' : '开始出卷'}</Text>
            <Icon name="arrow-right" size={16} color="#ffffff" />
          </View>
          {hint ? <Text className="zj-home-hint">{hint}</Text> : null}
        </View>

        <View className="zj-home-lower">
          <View className="zj-home-quick-row">
            <View className="zj-card zj-home-quick-card" onClick={() => handleQuickPick('wechat')}>
              <Icon name="wechat" size={22} color="#1d1e20" />
              <Text className="zj-home-quick-title">微信聊天选卷</Text>
            </View>
            <View className="zj-card zj-home-quick-card" onClick={() => handleQuickPick('camera')}>
              <Icon name="camera" size={22} color="#1d1e20" />
              <Text className="zj-home-quick-title">拍照上传</Text>
            </View>
          </View>

          <View
            className="zj-card zj-home-recent"
            onClick={recent ? openRecent : () => Taro.switchTab({ url: '/pages/history/index' })}
          >
            <View className="zj-home-recent-top">
              <Text className="zj-pill">继续上次</Text>
              <Text className="zj-muted">{recent ? recent.updated_at.slice(0, 10) : '查看历史'}</Text>
            </View>
            <View className="zj-home-recent-row">
              <Text className="zj-home-recent-title">
                {recent ? recent.title : '九年级数学期中模拟卷（示例）'}
              </Text>
              <Icon name="arrow-right" size={16} color="#666d75" />
            </View>
          </View>
        </View>
      </View>
    </View>
  );
}
