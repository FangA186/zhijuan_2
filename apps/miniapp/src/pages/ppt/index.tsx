import Taro from '@tarojs/taro';
import { View, Text, Input, Textarea } from '@tarojs/components';
import { useEffect, useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { Icon } from '@/components/Icon';
import { createPresentationJob, getPresentationJob } from '@/lib/apiPpt';
import { downloadAndOpenDoc, pickWechatFiles, type LocalPickedFile } from '@/lib/files';
import type { PresentationJob } from '@/lib/types';
import './index.scss';

const SLIDE_COUNTS = [12, 16, 20];

export default function PptPage() {
  const [topic, setTopic] = useState('二次函数的图像与性质（公开课）');
  const [sourceText, setSourceText] = useState('1. 复习一次函数图像特征\n2. 列表描点画 y=ax²\n3. 归纳开口方向与对称轴\n4. 课堂例题与小结');
  const [slideCount, setSlideCount] = useState(12);
  const [refs, setRefs] = useState<LocalPickedFile[]>([]);
  const [job, setJob] = useState<PresentationJob | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  useEffect(() => {
    if (!job || (job.status !== 'QUEUED' && job.status !== 'RUNNING')) return;
    const timer = setInterval(async () => {
      try {
        const next = await getPresentationJob(job.job_id);
        setJob(next);
      } catch {
        // keep polling
      }
    }, 2500);
    return () => clearInterval(timer);
  }, [job?.job_id, job?.status]);

  const addRef = async () => {
    const picked = await pickWechatFiles(2);
    if (picked.length) setRefs((prev) => [...prev, ...picked].slice(0, 4));
  };

  const handleSubmit = async () => {
    if (busy || !topic.trim()) return;
    setBusy(true);
    setErr('');
    try {
      const created = await createPresentationJob({
        topic: topic.trim(),
        source_text: sourceText.trim(),
        slide_count: slideCount,
      });
      setJob(created);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'PPT 服务暂未连接，请先在个人中心确认本地后端地址');
    } finally {
      setBusy(false);
    }
  };

  const openPptx = async () => {
    if (!job) return;
    const url = job.download_url || `/v1/presentations/jobs/${encodeURIComponent(job.job_id)}/file`;
    try {
      await downloadAndOpenDoc(url, 'pptx');
    } catch (e) {
      Taro.showToast({ title: e instanceof Error ? e.message : '打开失败', icon: 'none' });
    }
  };

  return (
    <View className="zj-page">
      <ExamPaperBg variant="subtle" />
      <NavBar title="PPT 制作" />

      <View className="zj-content">
        <View className="zj-ppt-hero">
          <Text className="zj-ppt-sub">输入主题，粘贴正文或从微信添加参考资料。</Text>
        </View>

        {err ? <View className="zj-banner-err"><Text>{err}</Text></View> : null}

        <View className="zj-card zj-ppt-card">
          <View className="zj-ppt-field">
            <Text className="zj-muted">课件主题</Text>
            <Input className="zj-input" value={topic} onInput={(e) => setTopic(e.detail.value)} />
          </View>

          <View className="zj-ppt-field">
            <Text className="zj-muted">教学提纲或正文</Text>
            <Textarea className="zj-textarea" value={sourceText} onInput={(e) => setSourceText(e.detail.value)} />
          </View>

          <View className="zj-ppt-field">
            <Text className="zj-muted">目标页数</Text>
            <View className="zj-ppt-counts">
              {SLIDE_COUNTS.map((n) => (
                <View key={n} className={`zj-ppt-count ${slideCount === n ? 'zj-ppt-count-on' : ''}`} onClick={() => setSlideCount(n)}>
                  <Text>{`${n} 页`}</Text>
                </View>
              ))}
            </View>
          </View>

          {refs.length ? (
            <View className="zj-ppt-refs">
              {refs.map((r, i) => (
                <View key={i} className="zj-pill">
                  <Text>{r.name}</Text>
                </View>
              ))}
            </View>
          ) : null}

          <View className="zj-ppt-attach-row">
            <View className="zj-btn-outline zj-ppt-attach-btn" onClick={addRef}>
              <Icon name="wechat" size={15} color="#1d1e20" />
              <Text>微信添加资料</Text>
            </View>
            <View className="zj-btn-outline zj-ppt-attach-btn" onClick={addRef}>
              <Icon name="layers" size={15} color="#1d1e20" />
              <Text>添加版式模板</Text>
            </View>
          </View>

          <View className={`zj-btn-primary ${busy ? 'zj-btn-primary-disabled' : ''}`} onClick={handleSubmit}>
            <Icon name="presentation" size={16} color="#ffffff" />
            <Text>{busy ? '正在提交…' : '开始生成 PPT'}</Text>
          </View>
        </View>

        <View className="zj-card zj-ppt-job">
          <Text className="zj-card-title">最近课件任务</Text>
          <View className="zj-ppt-job-row">
            <View className="zj-ppt-job-info">
              <Text className="zj-ppt-job-name">
                {job ? `${job.topic || topic}.pptx` : '初中物理·浮力复习课.pptx（样例）'}
              </Text>
              <Text className="zj-muted">{job ? `状态：${job.status}` : '已完成 · 15 页'}</Text>
            </View>
            <View className="zj-btn-mini" onClick={job ? openPptx : () => Taro.showToast({ title: '提交生成后可打开真实课件', icon: 'none' })}>
              <Text>打开 / 转发</Text>
            </View>
          </View>
        </View>
      </View>
    </View>
  );
}
