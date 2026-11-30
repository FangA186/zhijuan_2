import Taro, { useRouter } from '@tarojs/taro';
import { View, Text, ScrollView, Image } from '@tarojs/components';
import { useEffect, useMemo, useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { getDraftPaper, sendPaperOperation } from '@/lib/apiWorkbench';
import { readDraftExam } from '@/lib/sessionStore';
import type { DraftPaper } from '@/lib/types';
import { AiEditDrawer } from './AiEditDrawer';
import { PARABOLA_URI, SAMPLE_EDIT_PAPER } from './samplePaper';
import './index.scss';

export default function EditPage() {
  const router = useRouter();
  const draft = readDraftExam();
  const sessionId = router.params.sessionId || draft.sessionId;
  const [paper, setPaper] = useState<DraftPaper | null>(null);
  const [selectedId, setSelectedId] = useState('q17');
  const [wholePaper, setWholePaper] = useState(false);
  const [instruction, setInstruction] = useState('把第(2)问改成结合拱桥实际情境的建模题');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  useEffect(() => {
    if (!sessionId) return;
    getDraftPaper(sessionId)
      .then((res) => {
        setPaper(res);
        const firstQ = res.content?.nodes.find((n) => n.kind === 'question');
        if (firstQ) setSelectedId(firstQ.node_id);
      })
      .catch(() => {});
  }, [sessionId]);

  const liveQuestions = useMemo(
    () => (paper?.content?.nodes || []).filter((n) => n.kind === 'question'),
    [paper],
  );
  const useLive = liveQuestions.length > 0;
  const rev = paper?.content?.revision || 2;
  const selectedLabel = wholePaper
    ? '整卷'
    : useLive
      ? liveQuestions.find((q) => q.node_id === selectedId)?.number_label || '当前题'
      : `第 ${SAMPLE_EDIT_PAPER.find((q) => q.id === selectedId)?.label || '17'} 题`;

  const handleModify = async () => {
    if (busy || !instruction.trim()) return;
    if (!sessionId || !paper?.content) {
      Taro.showToast({ title: '界面预览态：连接本地后端后可实时改题', icon: 'none' });
      return;
    }
    setBusy(true);
    setErr('');
    try {
      const next = await sendPaperOperation(
        sessionId,
        paper.version,
        paper.content.revision,
        wholePaper ? [] : [selectedId],
        instruction.trim(),
      );
      setPaper(next);
      Taro.showToast({ title: '修改指令已提交', icon: 'success' });
    } catch (e) {
      setErr(e instanceof Error ? e.message : '提交修改失败');
    } finally {
      setBusy(false);
    }
  };

  return (
    <View className="zj-page">
      <ExamPaperBg variant="subtle" />
      <NavBar showBack title="初稿编辑" rightSlot={<Text className="zj-pill">{`v${rev}`}</Text>} />

      <ScrollView scrollX className="zj-outline-bar" enableFlex>
        <View className="zj-outline-row">
          {(useLive
            ? liveQuestions.map((q) => ({ id: q.node_id, label: `第${q.number_label || '?'}题` }))
            : SAMPLE_EDIT_PAPER.map((q) => ({ id: q.id, label: `第${q.label}题` }))
          ).map((item) => {
            const active = !wholePaper && selectedId === item.id;
            return (
              <View
                key={item.id}
                className={`zj-outline-chip ${active ? 'zj-outline-active' : ''}`}
                onClick={() => { setWholePaper(false); setSelectedId(item.id); }}
              >
                <Text>{item.label}</Text>
              </View>
            );
          })}
        </View>
      </ScrollView>

      <View className="zj-content zj-edit-content">
        {err ? <View className="zj-banner-err"><Text>{err}</Text></View> : null}
        <View className="zj-card zj-paper-sheet">
          <View className="zj-paper-head">
            <Text className="zj-paper-title">{paper?.content?.title || draft.title}</Text>
            <Text className="zj-muted">{`${draft.durationMinutes} 分钟 · ${useLive ? '在线初稿' : '本地预览样例'}`}</Text>
          </View>

          {useLive
            ? liveQuestions.map((q) => {
                const active = !wholePaper && selectedId === q.node_id;
                return (
                  <View
                    key={q.node_id}
                    className={`zj-q-block ${active ? 'zj-q-selected' : ''}`}
                    onClick={() => { setWholePaper(false); setSelectedId(q.node_id); }}
                  >
                    {active ? <Text className="zj-q-tag">已选中</Text> : null}
                    <Text className="zj-q-text">{`${q.number_label || ''} ${q.text}`}</Text>
                  </View>
                );
              })
            : SAMPLE_EDIT_PAPER.map((q) => {
                const active = !wholePaper && selectedId === q.id;
                return (
                  <View
                    key={q.id}
                    className={`zj-q-block ${active ? 'zj-q-selected' : ''}`}
                    onClick={() => { setWholePaper(false); setSelectedId(q.id); }}
                  >
                    {active ? <Text className="zj-q-tag">{`已选中 · ${q.score}`}</Text> : null}
                    <Text className="zj-q-sec">{q.section}</Text>
                    <Text className="zj-q-text">{`${q.label}. ${q.stem}`}</Text>
                    {q.options ? (
                      <View className="zj-q-opts">
                        {q.options.map((opt) => <Text key={opt} className="zj-q-opt">{opt}</Text>)}
                      </View>
                    ) : null}
                    {q.hasDiagram ? (
                      <Image src={PARABOLA_URI} mode="aspectFit" className="zj-q-diagram" />
                    ) : null}
                  </View>
                );
              })}
        </View>
      </View>

      <AiEditDrawer
        selectedLabel={selectedLabel}
        wholePaper={wholePaper}
        instruction={instruction}
        busy={busy}
        sessionId={sessionId}
        onToggleWhole={() => setWholePaper((v) => !v)}
        onChangeInstruction={setInstruction}
        onModify={handleModify}
      />
    </View>
  );
}
