import Taro from '@tarojs/taro';
import { View, Text, Input } from '@tarojs/components';
import { useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { Icon } from '@/components/Icon';
import { WechatAuthSheet, type WechatAuthSubmitPayload } from '@/components/WechatAuthSheet';
import {
  accountFromWechatUser,
  defaultCreditLogs,
  saveAccount,
  saveAuthToken,
} from '@/lib/accountStore';
import { loginWithWechatCode, uploadWechatAvatar } from '@/lib/apiAuth';
import './index.scss';

export default function AuthPage() {
  const [tab, setTab] = useState<'sms' | 'password' | 'register'>('sms');
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [school, setSchool] = useState('');
  const [agreed, setAgreed] = useState(true);
  const [countdown, setCountdown] = useState(0);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [sheetErr, setSheetErr] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState('');

  const sendCode = () => {
    if (!/^1[3-9]\d{9}$/.test(phone.trim())) {
      setErr('请输入有效的 11 位手机号');
      return;
    }
    setErr('');
    setCountdown(60);
    const timer = setInterval(() => {
      setCountdown((c) => {
        if (c <= 1) { clearInterval(timer); return 0; }
        return c - 1;
      });
    }, 1000);
    Taro.showToast({ title: '验证码已发送（演示）', icon: 'none' });
  };

  const openWechatAuth = () => {
    if (!agreed) {
      setErr('请先勾选并同意用户协议与隐私保护指引');
      return;
    }
    setErr('');
    setSheetErr('');
    setSheetOpen(true);
  };

  const handleWechatConfirm = async ({ nickname, avatarPath }: WechatAuthSubmitPayload) => {
    if (submitting) return;
    setSheetErr('');
    setSubmitting(true);
    try {
      const loginRes = await Taro.login();
      if (!loginRes?.code) {
        throw new Error('未能获取微信登录凭证，请在微信环境内重试。');
      }
      const resp = await loginWithWechatCode(
        loginRes.code,
        nickname ? { nickname } : undefined,
      );
      saveAuthToken(resp.access_token);
      let finalUser = resp.user;
      if (avatarPath) {
        try {
          const uploaded = await uploadWechatAvatar(avatarPath);
          finalUser = uploaded.user;
        } catch {
          finalUser = { ...finalUser, avatar_url: avatarPath };
        }
      }
      saveAccount(accountFromWechatUser(finalUser));
      setSheetOpen(false);
      Taro.showToast({ title: '微信登录成功', icon: 'success' });
      setTimeout(() => Taro.switchTab({ url: '/pages/home/index' }), 500);
    } catch (e) {
      const msg = e instanceof Error && e.message ? e.message : '微信登录失败，请稍后重试。';
      setSheetErr(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleFormSubmit = () => {
    if (!agreed) {
      setErr('请先同意用户协议与隐私保护指引');
      return;
    }
    if (!/^1[3-9]\d{9}$/.test(phone.trim())) {
      setErr('请输入有效的 11 位手机号');
      return;
    }
    if (tab === 'register' && !name.trim()) {
      setErr('请填写教师姓名');
      return;
    }
    setErr('');
    saveAccount({
      name: tab === 'register' ? name.trim() : `教师 ${phone.slice(-4)}`,
      phone: phone.trim(),
      authProvider: 'phone',
      accountType: 'teacher',
      schoolName: school.trim() || undefined,
      stage: 'junior',
      planId: 'free',
      planLabel: '体验版',
      credits: 30,
      creditLogs: defaultCreditLogs(),
    });
    Taro.showToast({ title: tab === 'register' ? '注册成功' : '登录成功', icon: 'success' });
    setTimeout(() => Taro.switchTab({ url: '/pages/home/index' }), 500);
  };

  return (
    <View className="zj-page">
      <ExamPaperBg variant="hero" />
      <NavBar showBack transparent title="" />

      <View className="zj-content zj-auth-main">
        <View className="zj-auth-hero">
          <Icon name="doc-mark" size={44} color="#858e89" strokeWidth={1.4} />
          <Text className="zj-auth-title">欢迎使用知卷</Text>
          <Text className="zj-muted">小学 · 初中 · 高中原创命题与课件工作台</Text>
        </View>

        <View className="zj-card zj-auth-card">
          <View className="zj-btn-primary" onClick={openWechatAuth}>
            <Icon name="wechat" size={18} color="#ffffff" />
            <Text>微信一键登录</Text>
          </View>

          <Text className="zj-auth-div">或使用手机号登录 / 注册</Text>

          <View className="zj-auth-tabs">
            <Text className={`zj-auth-tab ${tab === 'sms' ? 'zj-auth-tab-on' : ''}`} onClick={() => setTab('sms')}>验证码登录</Text>
            <Text className={`zj-auth-tab ${tab === 'password' ? 'zj-auth-tab-on' : ''}`} onClick={() => setTab('password')}>密码登录</Text>
            <Text className={`zj-auth-tab ${tab === 'register' ? 'zj-auth-tab-on' : ''}`} onClick={() => setTab('register')}>新教师注册</Text>
          </View>

          {err ? <View className="zj-banner-err"><Text>{err}</Text></View> : null}

          {tab === 'register' ? (
            <>
              <Input className="zj-input" value={name} placeholder="教师姓名" onInput={(e) => setName(e.detail.value)} />
              <Input className="zj-input" value={school} placeholder="学校 / 教研组（选填）" onInput={(e) => setSchool(e.detail.value)} />
            </>
          ) : null}

          <Input className="zj-input" type="number" maxlength={11} value={phone} placeholder="11 位手机号码" onInput={(e) => setPhone(e.detail.value)} />

          <View className="zj-auth-code-row">
            <Input
              className="zj-input zj-auth-code-input"
              password={tab === 'password'}
              value={code}
              placeholder={tab === 'password' ? '登录密码' : '短信验证码'}
              onInput={(e) => setCode(e.detail.value)}
            />
            {tab !== 'password' ? (
              <View className="zj-btn-mini" onClick={sendCode}>
                <Text>{countdown > 0 ? `${countdown}s` : '获取验证码'}</Text>
              </View>
            ) : null}
          </View>

          <View className="zj-btn-outline" onClick={handleFormSubmit}>
            <Text>{tab === 'register' ? '注册并同步网页端试卷' : '登录并同步网页端试卷'}</Text>
          </View>

          <View className="zj-auth-agree" onClick={() => setAgreed((v) => !v)}>
            <View className={`zj-auth-box ${agreed ? 'zj-auth-box-on' : ''}`}>
              {agreed ? <Icon name="check" size={10} color="#ffffff" strokeWidth={2.5} /> : null}
            </View>
            <Text className="zj-muted">已阅读并同意《用户协议》与《隐私保护指引》</Text>
          </View>
        </View>
      </View>

      <WechatAuthSheet
        visible={sheetOpen}
        mode="login"
        submitting={submitting}
        error={sheetErr}
        onClose={() => setSheetOpen(false)}
        onConfirm={handleWechatConfirm}
      />
    </View>
  );
}
