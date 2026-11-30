import { Button, Image, Input, Text, View } from '@tarojs/components';
import type { BaseEventOrig } from '@tarojs/components';
import { useEffect, useState } from 'react';
import { Icon } from './Icon';
import './WechatAuthSheet.scss';

export interface WechatAuthSubmitPayload {
  nickname: string;
  avatarPath: string;
}

interface WechatAuthSheetProps {
  visible: boolean;
  mode?: 'login' | 'edit';
  initialNickname?: string;
  initialAvatar?: string;
  submitting?: boolean;
  error?: string;
  onClose: () => void;
  onConfirm: (payload: WechatAuthSubmitPayload) => void;
}

export function WechatAuthSheet({
  visible,
  mode = 'login',
  initialNickname = '',
  initialAvatar = '',
  submitting = false,
  error = '',
  onClose,
  onConfirm,
}: WechatAuthSheetProps) {
  const [nickname, setNickname] = useState(initialNickname);
  const [avatarPreview, setAvatarPreview] = useState(initialAvatar);
  const [pickedPath, setPickedPath] = useState('');

  useEffect(() => {
    if (!visible) return;
    setNickname(initialNickname);
    setAvatarPreview(initialAvatar);
    setPickedPath('');
  }, [visible, initialNickname, initialAvatar]);

  if (!visible) return null;

  const handleChooseAvatar = (e: BaseEventOrig<{ avatarUrl?: string }>) => {
    const path = e?.detail?.avatarUrl || '';
    if (!path) return;
    setAvatarPreview(path);
    setPickedPath(path);
  };

  const handleNickChange = (e: BaseEventOrig<{ value?: string }>) => {
    const val = typeof e?.detail?.value === 'string' ? e.detail.value : '';
    setNickname(val);
  };

  const handleSubmit = () => {
    if (submitting) return;
    onConfirm({
      nickname: nickname.trim(),
      avatarPath: pickedPath,
    });
  };

  const isEdit = mode === 'edit';

  return (
    <View className="zj-wx-mask" onClick={submitting ? undefined : onClose}>
      <View className="zj-wx-sheet" onClick={(e) => e.stopPropagation()}>
        <View className="zj-wx-head">
          <View className="zj-wx-app-icon">
            <Icon name="book-open" size={16} color="#ffffff" strokeWidth={1.8} />
          </View>
          <Text className="zj-wx-app-name">知卷命题助手</Text>
          <Text className="zj-wx-app-tag">{isEdit ? '更新资料' : '申请'}</Text>
        </View>

        <Text className="zj-wx-title">
          {isEdit ? '完善你的微信头像和昵称' : '获取你的微信头像和昵称'}
        </Text>
        <Text className="zj-wx-sub">用于展示你的教师个人资料，可在个人中心随时修改。</Text>

        <View className="zj-wx-form">
          <View className="zj-wx-row">
            <Text className="zj-wx-label">头像</Text>
            <Button
              className="zj-wx-avatar-btn"
              openType="chooseAvatar"
              onChooseAvatar={handleChooseAvatar}
            >
              {avatarPreview ? (
                <Image className="zj-wx-avatar-img" src={avatarPreview} mode="aspectFill" />
              ) : (
                <View className="zj-wx-avatar-placeholder">
                  <Icon name="user" size={18} color="#8a9199" />
                </View>
              )}
              <Text className="zj-wx-pick-hint">{avatarPreview ? '更换头像' : '点击选择'}</Text>
              <Icon name="chevron-right" size={14} color="#8a9199" />
            </Button>
          </View>

          <View className="zj-wx-row zj-wx-row-last">
            <Text className="zj-wx-label">昵称</Text>
            <Input
              className="zj-wx-nick-input"
              type="nickname"
              maxlength={32}
              value={nickname}
              placeholder="点击填入微信昵称"
              onInput={handleNickChange}
              onBlur={handleNickChange}
            />
          </View>
        </View>

        {error ? (
          <View className="zj-banner-err">
            <Text>{error}</Text>
          </View>
        ) : null}

        <View className="zj-wx-actions">
          <View
            className="zj-wx-btn-cancel"
            onClick={submitting ? undefined : onClose}
          >
            <Text>{isEdit ? '取消' : '拒绝'}</Text>
          </View>
          <View
            className={`zj-wx-btn-allow ${submitting ? 'zj-wx-btn-disabled' : ''}`}
            onClick={handleSubmit}
          >
            <Text>{submitting ? '提交中…' : isEdit ? '保存资料' : '允许并登录'}</Text>
          </View>
        </View>
      </View>
    </View>
  );
}
