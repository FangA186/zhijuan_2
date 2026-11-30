import Taro, { useRouter } from '@tarojs/taro';
import { View, Text, Input, Textarea, Picker } from '@tarojs/components';
import { useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { StepNav } from '@/components/StepNav';
import { Icon } from '@/components/Icon';
import { saveExamSettings } from '@/lib/apiWorkbench';
import { readDraftExam, saveDraftExam } from '@/lib/sessionStore';
import './index.scss';

const DURATIONS = [60, 90, 120];
const REGIONS = ['通用（全国）', '北京', '上海', '浙江', '广东', '江苏', '山东', '四川'];
const DIFFICULTIES = [
  { key: 'easy' as const, label: '基础', ratio: [70, 25, 5] },
  { key: 'medium' as const, label: '中等', ratio: [50, 30, 20] },
  { key: 'hard' as const, label: '拔高', ratio: [30, 40, 30] },
];

export default function SettingsPage() {
  const router = useRouter();
  const initial = readDraftExam();
  const sessionId = router.params.sessionId || initial.sessionId;
  const [title, setTitle] = useState(initial.title);
  const [regionIdx, setRegionIdx] = useState(() => Math.max(0, REGIONS.indexOf(initial.region)));
  const [duration, setDuration] = useState(initial.durationMinutes || 120);
  const [diff, setDiff] = useState<'easy' | 'medium' | 'hard'>(
    initial.difficultyLevel === 'custom' ? 'medium' : initial.difficultyLevel,
  );
  const [delivery, setDelivery] = useState<'separate' | 'inline'>(initial.deliveryMode);
  const [stylePref, setStylePref] = useState(initial.stylePreference);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const ratio = DIFFICULTIES.find((d) => d.key === diff)?.ratio || [50, 30, 20];

  const handleSave = async () => {
    if (busy) return;
    if (!title.trim()) {
      setErr('请填写试卷标题');
      return;
    }
    setErr('');
    const region = REGIONS[regionIdx];
    saveDraftExam({
      title: title.trim(),
      region,
      durationMinutes: duration,
      difficultyLevel: diff,
      deliveryMode: delivery,
      stylePreference: stylePref.trim(),
    });
    if (!sessionId) {
      Taro.navigateTo({ url: '/pages/exam/generate/index' });
      return;
    }
    setBusy(true);
    try {
      const paper = await saveExamSettings(sessionId, initial.version, {
        title: title.trim(),
        region,
        duration_minutes: duration,
        difficulty_level: diff,
        difficulty_distribution: { basic: ratio[0], medium: ratio[1], advanced: ratio[2] },
        paper_delivery: { mode: delivery },
        style_preference: stylePref.trim(),
      });
      saveDraftExam({ version: paper.version, setupId: paper.setup?.setup_id });
      Taro.navigateTo({ url: `/pages/exam/generate/index?sessionId=${encodeURIComponent(sessionId)}` });
    } catch (e) {
      setErr(e instanceof Error ? e.message : '保存设置失败，请稍后重试');
    } finally {
      setBusy(false);
    }
  };

  return (
    <View className="zj-page">
      <ExamPaperBg variant="subtle" />
      <NavBar showBack title="考试设置" />
      <StepNav current={1} sessionId={sessionId} />

      <View className="zj-content zj-content-dock">
        {err ? <View className="zj-banner-err"><Text>{err}</Text></View> : null}

        <View className="zj-card zj-set-card">
          <Text className="zj-card-title">基本信息</Text>
          <View className="zj-set-row">
            <Text className="zj-set-label">试卷标题</Text>
            <Input className="zj-input" value={title} onInput={(e) => setTitle(e.detail.value)} />
          </View>
          <View className="zj-set-pair">
            <View className="zj-set-chip-box">
              <Text className="zj-muted">学段年级</Text>
              <Text className="zj-set-val">{initial.stageLabel}</Text>
            </View>
            <View className="zj-set-chip-box">
              <Text className="zj-muted">学科</Text>
              <Text className="zj-set-val">{initial.subjectLabel}</Text>
            </View>
          </View>
          <View className="zj-set-row">
            <Text className="zj-set-label">地区</Text>
            <Picker mode="selector" range={REGIONS} value={regionIdx} onChange={(e) => setRegionIdx(Number(e.detail.value))}>
              <View className="zj-input zj-set-picker">
                <Text>{REGIONS[regionIdx]}</Text>
                <Icon name="chevron-right" size={15} color="#666d75" />
              </View>
            </Picker>
          </View>
        </View>

        <View className="zj-card zj-set-card">
          <Text className="zj-card-title">时长、难度与作答方式</Text>
          <View className="zj-set-row">
            <Text className="zj-set-label">考试时长</Text>
            <View className="zj-chip-row">
              {DURATIONS.map((m) => (
                <View key={m} className={`zj-chip ${duration === m ? 'zj-chip-active' : ''}`} onClick={() => setDuration(m)}>
                  <Text>{m} 分钟</Text>
                </View>
              ))}
            </View>
          </View>

          <View className="zj-set-row">
            <Text className="zj-set-label">试卷难度</Text>
            <View className="zj-chip-row">
              {DIFFICULTIES.map((d) => (
                <View key={d.key} className={`zj-chip ${diff === d.key ? 'zj-chip-active' : ''}`} onClick={() => setDiff(d.key)}>
                  <Text>{d.label}</Text>
                </View>
              ))}
            </View>
            <View className="zj-ratio-bar">
              <View className="zj-ratio-easy" style={{ width: `${ratio[0]}%` }} />
              <View className="zj-ratio-mid" style={{ width: `${ratio[1]}%` }} />
              <View className="zj-ratio-hard" style={{ width: `${ratio[2]}%` }} />
            </View>
            <Text className="zj-muted">基础 {ratio[0]}% · 中档 {ratio[1]}% · 困难 {ratio[2]}%</Text>
          </View>

          <View className="zj-set-row">
            <Text className="zj-set-label">作答方式</Text>
            <View className="zj-chip-row">
              <View className={`zj-chip ${delivery === 'separate' ? 'zj-chip-active' : ''}`} onClick={() => setDelivery('separate')}>
                <Text>卷卡分离</Text>
              </View>
              <View className={`zj-chip ${delivery === 'inline' ? 'zj-chip-active' : ''}`} onClick={() => setDelivery('inline')}>
                <Text>卷面直接作答</Text>
              </View>
            </View>
          </View>
        </View>

        <View className="zj-card zj-set-card">
          <Text className="zj-card-title">出题偏好（选填）</Text>
          <Textarea
            className="zj-textarea"
            value={stylePref}
            placeholder="例如：注重几何直观与生活建模，避免偏题怪题。"
            onInput={(e) => setStylePref(e.detail.value)}
          />
        </View>
      </View>

      <View className="zj-dock">
        <View className="zj-btn-outline" onClick={() => Taro.navigateBack()}>
          <Icon name="arrow-left" size={16} color="#1d1e20" />
          <Text>上一步</Text>
        </View>
        <View className={`zj-btn-primary zj-dock-grow ${busy ? 'zj-btn-primary-disabled' : ''}`} onClick={handleSave}>
          <Text>{busy ? '正在保存…' : '保存设置，下一步'}</Text>
          <Icon name="arrow-right" size={16} color="#ffffff" />
        </View>
      </View>
    </View>
  );
}
