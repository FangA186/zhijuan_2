import Taro, { useRouter } from '@tarojs/taro';
import { View, Text, Input } from '@tarojs/components';
import { useEffect, useRef, useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { StepNav } from '@/components/StepNav';
import { Icon } from '@/components/Icon';
import { getDraftPaper, getSession } from '@/lib/apiWorkbench';
import { getApiBaseUrl } from '@/lib/config';
import { downloadAndOpenDoc } from '@/lib/files';
import { readDraftExam } from '@/lib/sessionStore';
import type { DraftArtifact } from '@/lib/types';
import './index.scss';

export default function FinalizePage() {
  const router = useRouter();
  const draft = readDraftExam();
  const sessionId = router.params.sessionId || draft.sessionId;
  const [artifacts, setArtifacts] = useState<DraftArtifact[]>([]);
  const [audioUrl, setAudioUrl] = useState<string>('');
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1.0);
  const [pageIdx, setPageIdx] = useState(1);
  const [annotateOpen, setAnnotateOpen] = useState(false);
  const [noteText, setNoteText] = useState('');
  const audioRef = useRef<Taro.InnerAudioContext | null>(null);

  useEffect(() => {
    if (!sessionId) return;
    getDraftPaper(sessionId).then((p) => { if (p.artifacts?.length) setArtifacts(p.artifacts); }).catch(() => {});
    getSession(sessionId).then((s) => {
      if (s.listening_audio?.audio_url) setAudioUrl(s.listening_audio.audio_url);
    }).catch(() => {});
    return () => { audioRef.current?.destroy(); };
  }, [sessionId]);

  const togglePlay = () => {
    if (!audioUrl) {
      Taro.showToast({ title: '当前试卷未生成听力音频或后端未连接', icon: 'none' });
      return;
    }
    if (!audioRef.current) {
      const ctx = Taro.createInnerAudioContext();
      ctx.src = audioUrl.startsWith('http') ? audioUrl : `${getApiBaseUrl().replace(/\/v1$/, '')}${audioUrl}`;
      ctx.onEnded(() => setPlaying(false));
      audioRef.current = ctx;
    }
    if (playing) {
      audioRef.current.pause();
      setPlaying(false);
    } else {
      audioRef.current.playbackRate = speed;
      audioRef.current.play();
      setPlaying(true);
    }
  };

  const cycleSpeed = () => {
    const next = speed === 1.0 ? 1.25 : speed === 1.25 ? 0.85 : 1.0;
    setSpeed(next);
    if (audioRef.current) audioRef.current.playbackRate = next;
  };

  const openFile = async (kind: 'docx' | 'pdf') => {
    const found = artifacts.find((a) => a.download_url && a.media_type?.includes(kind === 'docx' ? 'word' : 'pdf'));
    const url = found?.download_url || (sessionId ? `/v1/workbench/sessions/${encodeURIComponent(sessionId)}/draft-word-preview?content_revision=1` : '');
    if (!url) {
      Taro.showToast({ title: '请先连接本地后端生成定稿文件', icon: 'none' });
      return;
    }
    try {
      await downloadAndOpenDoc(url, kind);
    } catch (e) {
      Taro.showToast({ title: e instanceof Error ? e.message : '打开文件失败', icon: 'none' });
    }
  };

  return (
    <View className="zj-page">
      <ExamPaperBg variant="subtle" />
      <NavBar showBack title="定稿与下载" />
      <StepNav current={4} sessionId={sessionId} />

      <View className="zj-content zj-content-dock">
        <View className="zj-card zj-fin-card">
          <View className="zj-fin-head">
            <Text className="zj-card-title">预览与修改</Text>
            <View className="zj-btn-mini" onClick={() => setAnnotateOpen((v) => !v)}>
              <Icon name="file-pen" size={13} color="#1d1e20" />
              <Text>AI 标注修改</Text>
            </View>
          </View>
          <View className="zj-fin-a4">
            <Text className="zj-fin-a4-title">{draft.title}</Text>
            <Text className="zj-muted">{`班级______  姓名______  学号______`}</Text>
            <View className="zj-fin-a4-lines">
              <Text className="zj-fin-a4-line">一、选择题（每题 3 分）</Text>
              <Text className="zj-fin-a4-line">1. 下列图形中既是轴对称又是中心对称图形的是（ ）</Text>
              <Text className="zj-fin-a4-line">2. 若抛物线 y = x² - 4x + 3 与 x 轴交于 A、B 两点…</Text>
            </View>
          </View>
          <View className="zj-fin-page-bar">
            <Text className="zj-pill" onClick={() => setPageIdx((p) => (p >= 4 ? 1 : p + 1))}>
              {`第 ${pageIdx} / 4 页 · 点击翻页`}
            </Text>
          </View>
          {annotateOpen ? (
            <View className="zj-fin-note">
              <Input
                className="zj-input"
                value={noteText}
                placeholder="输入版式或标注微调指令…"
                onInput={(e) => setNoteText(e.detail.value)}
              />
            </View>
          ) : null}
        </View>

        <View className="zj-card zj-fin-card">
          <Text className="zj-card-title">教师听力音频</Text>
          <View className="zj-audio-row">
            <View className="zj-audio-play" onClick={togglePlay}>
              <Icon name={playing ? 'pause' : 'play'} size={18} color="#ffffff" />
            </View>
            <View className="zj-audio-meta">
              <Text className="zj-audio-title">听力朗读稿音频 · MP3</Text>
              <View className="zj-audio-wave">
                {[12, 20, 14, 24, 18, 10, 22, 16, 12, 18, 14, 10].map((h, i) => (
                  <View key={i} className={`zj-wave-bar ${i < 5 ? 'zj-wave-on' : ''}`} style={{ height: `${h}px` }} />
                ))}
              </View>
              <View className="zj-audio-foot">
                <Text className="zj-muted">{playing ? '播放中' : '03:45 / 18:20'}</Text>
                <Text className="zj-pill" onClick={cycleSpeed}>{`${speed}x`}</Text>
              </View>
            </View>
          </View>
        </View>

        <View className="zj-card zj-fin-card">
          <Text className="zj-card-title">定稿文件</Text>
          <View className="zj-file-row">
            <View className="zj-file-left">
              <Icon name="doc-mark" size={18} color="#1d1e20" />
              <Text className="zj-file-name">学生卷（原模板版式）.docx</Text>
            </View>
            <View className="zj-btn-mini" onClick={() => openFile('docx')}><Text>打开 / 转发</Text></View>
          </View>
          <View className="zj-file-row">
            <View className="zj-file-left">
              <Icon name="doc-mark" size={18} color="#1d1e20" />
              <Text className="zj-file-name">教师卷（含答案与解析）.pdf</Text>
            </View>
            <View className="zj-btn-mini" onClick={() => openFile('pdf')}><Text>打开 / 转发</Text></View>
          </View>
        </View>
      </View>

      <View className="zj-dock">
        <View className="zj-btn-outline" onClick={() => Taro.navigateBack()}>
          <Text>返回编辑</Text>
        </View>
        <View className="zj-btn-primary zj-dock-grow" onClick={() => openFile('docx')}>
          <Icon name="share" size={16} color="#ffffff" />
          <Text>一键转发到微信好友</Text>
        </View>
      </View>
    </View>
  );
}
