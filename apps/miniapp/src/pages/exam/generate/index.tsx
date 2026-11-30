import Taro, { useRouter } from '@tarojs/taro';
import { View, Text } from '@tarojs/components';
import { useEffect, useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { StepNav } from '@/components/StepNav';
import { Icon } from '@/components/Icon';
import { getDraftPaper, getSession, startPreparedGenerate } from '@/lib/apiWorkbench';
import { readDraftExam } from '@/lib/sessionStore';
import './index.scss';

const STAGES = ['规划题型结构与考点蓝图', '生成选择题与填空题', '生成解答题与配图', '独立解题校验与完整度复核'];

export default function GeneratePage() {
  const router = useRouter();
  const draft = readDraftExam();
  const sessionId = router.params.sessionId || draft.sessionId;
  const [status, setStatus] = useState<'IDLE' | 'RUNNING' | 'COMPLETED' | 'FAILED'>('IDLE');
  const [progress, setProgress] = useState(0);
  const [notifyOn, setNotifyOn] = useState(false);
  const [err, setErr] = useState('');

  useEffect(() => {
    if (!sessionId || status !== 'RUNNING') return;
    const timer = setInterval(async () => {
      try {
        const snap = await getSession(sessionId);
        const t = snap.task;
        if (t?.progress != null) setProgress(Math.min(100, Math.max(12, Math.round(t.progress))));
        if (t?.status === 'COMPLETED') {
          setStatus('COMPLETED');
          setProgress(100);
        } else if (t?.status === 'FAILED') {
          setStatus('FAILED');
          setErr(t.error || '出题任务未完成，请核对后重试');
        } else {
          const paper = await getDraftPaper(sessionId);
          if (paper.content?.nodes?.length) {
            setStatus('COMPLETED');
            setProgress(100);
          }
        }
      } catch {
        // Keep polling while server busy
      }
    }, 2500);
    return () => clearInterval(timer);
  }, [sessionId, status]);

  const handleStart = async () => {
    setErr('');
    if (!sessionId || !draft.setupId) {
      setErr('当前处于界面预览态（未连接本地后端或未创建会话），可直接前往初稿编辑查看界面。');
      return;
    }
    setStatus('RUNNING');
    setProgress(18);
    try {
      await startPreparedGenerate(sessionId, draft.version, draft.setupId);
    } catch (e) {
      setStatus('FAILED');
      setErr(e instanceof Error ? e.message : '无法启动出题任务');
    }
  };

  const toggleNotify = () => {
    setNotifyOn((prev) => !prev);
    Taro.showToast({
      title: notifyOn ? '已关闭完成提醒' : '已开启完成后提醒',
      icon: 'none',
    });
  };

  const activeStage = progress >= 95 ? 4 : progress >= 70 ? 2 : progress >= 40 ? 1 : status === 'RUNNING' ? 0 : -1;

  return (
    <View className="zj-page">
      <ExamPaperBg variant="subtle" />
      <NavBar showBack title="AI 出题" />
      <StepNav current={2} sessionId={sessionId} />

      <View className="zj-content zj-content-dock">
        {err ? <View className="zj-banner-err"><Text>{err}</Text></View> : null}

        <View className="zj-card zj-gen-card">
          <View className="zj-gen-head">
            <Text className="zj-card-title">本次出题信息</Text>
            <Text className="zj-pill">{draft.deliveryMode === 'separate' ? '卷卡分离' : '卷面作答'}</Text>
          </View>
          <Text className="zj-gen-title">{draft.title}</Text>
          <View className="zj-gen-grid">
            <View className="zj-gen-cell">
              <Text className="zj-muted">教材范围</Text>
              <Text className="zj-gen-val">{draft.textbookTitle}</Text>
            </View>
            <View className="zj-gen-cell">
              <Text className="zj-muted">考试时长</Text>
              <Text className="zj-gen-val">{draft.durationMinutes} 分钟</Text>
            </View>
          </View>
        </View>

        <View className="zj-card zj-gen-card">
          <View className="zj-gen-head">
            <Text className="zj-card-title">
              {status === 'COMPLETED' ? '初稿已就绪' : status === 'RUNNING' ? '正在生成试卷初稿…' : '准备就绪'}
            </Text>
            <Text className="zj-gen-pct">{progress}%</Text>
          </View>
          <View className="zj-gen-track">
            <View className="zj-gen-fill" style={{ width: `${progress}%` }} />
          </View>
          <View className="zj-gen-stages">
            {STAGES.map((label, idx) => {
              const done = status === 'COMPLETED' || idx < activeStage;
              const cur = status === 'RUNNING' && idx === activeStage;
              return (
                <View key={label} className="zj-gen-stage-row">
                  <View className={`zj-gen-dot ${done ? 'zj-gen-dot-done' : cur ? 'zj-gen-dot-cur' : ''}`}>
                    {done ? <Icon name="check" size={10} color="#ffffff" strokeWidth={2.5} /> : null}
                  </View>
                  <Text className={`zj-gen-stage-txt ${cur || done ? 'zj-gen-stage-txt-on' : ''}`}>{label}</Text>
                </View>
              );
            })}
          </View>
        </View>

        <View className="zj-card zj-gen-notify">
          <View className="zj-gen-notify-left">
            <Icon name="bell" size={18} color="#1d1e20" />
            <View>
              <Text className="zj-gen-notify-title">出题耗时约 2-3 分钟，可切出微信</Text>
              <Text className="zj-muted">完成后发送服务通知</Text>
            </View>
          </View>
          <View className={`zj-btn-mini ${notifyOn ? 'zj-pill-dark' : ''}`} onClick={toggleNotify}>
            <Text>{notifyOn ? '已开启' : '开启提醒'}</Text>
          </View>
        </View>
      </View>

      <View className="zj-dock">
        <View className="zj-btn-outline" onClick={() => Taro.navigateBack()}>
          <Icon name="arrow-left" size={16} color="#1d1e20" />
          <Text>修改设置</Text>
        </View>
        {status === 'COMPLETED' ? (
          <View
            className="zj-btn-primary zj-dock-grow"
            onClick={() => Taro.navigateTo({ url: `/pages/exam/edit/index?sessionId=${encodeURIComponent(sessionId || '')}` })}
          >
            <Text>进入初稿编辑</Text>
            <Icon name="arrow-right" size={16} color="#ffffff" />
          </View>
        ) : (
          <View className="zj-btn-primary zj-dock-grow" onClick={status === 'RUNNING' ? () => Taro.navigateTo({ url: `/pages/exam/edit/index?sessionId=${encodeURIComponent(sessionId || '')}` }) : handleStart}>
            <Text>{status === 'RUNNING' ? '查看初稿预览' : '开始出题'}</Text>
            <Icon name="arrow-right" size={16} color="#ffffff" />
          </View>
        )}
      </View>
    </View>
  );
}
