import Taro, { useRouter } from '@tarojs/taro';
import { View, Text, Textarea } from '@tarojs/components';
import { useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { StepNav } from '@/components/StepNav';
import { Icon } from '@/components/Icon';
import { pickCameraOrAlbum, pickWechatFiles, readFileBase64, type LocalPickedFile } from '@/lib/files';
import { saveRequirements, uploadSessionFiles } from '@/lib/apiWorkbench';
import { readDraftExam, saveDraftExam } from '@/lib/sessionStore';
import { TextbookModal } from './TextbookModal';
import './index.scss';

export default function PreparePage() {
  const router = useRouter();
  const initial = readDraftExam();
  const sessionId = router.params.sessionId || initial.sessionId;
  const [batchMode, setBatchMode] = useState<'single' | 'multi'>(initial.batchMode || 'single');
  const [book, setBook] = useState({
    stageLabel: initial.stageLabel,
    subjectLabel: initial.subjectLabel,
    textbookTitle: initial.textbookTitle,
    chaptersLabel: initial.chaptersLabel,
  });
  const [files, setFiles] = useState<LocalPickedFile[]>(initial.pickedFiles || []);
  const [reqText, setReqText] = useState(initial.requirements);
  const [bookModal, setBookModal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const addFiles = async (source: 'wechat' | 'camera') => {
    const picked = source === 'wechat' ? await pickWechatFiles(3) : await pickCameraOrAlbum(3);
    if (!picked.length) return;
    const next = [...files, ...picked].slice(0, 5);
    setFiles(next);
    saveDraftExam({ pickedFiles: next });
  };

  const removeFile = (idx: number) => {
    const next = files.filter((_, i) => i !== idx);
    setFiles(next);
    saveDraftExam({ pickedFiles: next });
  };

  const goSettings = async (skipApi: boolean) => {
    if (busy) return;
    setErr('');
    saveDraftExam({ ...book, requirements: reqText, pickedFiles: files, batchMode });
    if (skipApi || !sessionId) {
      Taro.navigateTo({ url: `/pages/exam/settings/index?sessionId=${encodeURIComponent(sessionId || '')}` });
      return;
    }
    setBusy(true);
    try {
      let ver = initial.version;
      if (files.length) {
        const payload = files.map((f) => ({ filename: f.name, content_base64: readFileBase64(f.path) }));
        const uploaded = await uploadSessionFiles(sessionId, ver, payload, reqText);
        ver = uploaded.version;
      } else if (reqText.trim()) {
        const saved = await saveRequirements(sessionId, ver, reqText);
        ver = saved.version;
      }
      saveDraftExam({ version: ver });
      Taro.navigateTo({ url: `/pages/exam/settings/index?sessionId=${encodeURIComponent(sessionId)}` });
    } catch (e) {
      setErr(e instanceof Error ? e.message : '提交材料失败，可先手动填写设置');
    } finally {
      setBusy(false);
    }
  };

  return (
    <View className="zj-page">
      <ExamPaperBg variant="subtle" />
      <NavBar showBack title="准备材料" />
      <StepNav current={0} sessionId={sessionId} />

      <View className="zj-content zj-content-dock">
        {err ? <View className="zj-banner-err"><Text>{err}</Text></View> : null}

        <View className="zj-seg zj-prep-seg">
          <View className={`zj-seg-item ${batchMode === 'single' ? 'zj-seg-active' : ''}`} onClick={() => setBatchMode('single')}>
            <Text>单卷出题</Text>
          </View>
          <View className={`zj-seg-item ${batchMode === 'multi' ? 'zj-seg-active' : ''}`} onClick={() => setBatchMode('multi')}>
            <Text>批量多卷</Text>
          </View>
        </View>

        <View className="zj-deck-row">
          <View className="zj-deck-wrap">
            <View className="zj-deck-back" />
            <View className="zj-card zj-deck-card">
              <Text className="zj-card-title">教材与范围</Text>
              <View className="zj-book-box">
                <View className="zj-book-cover">
                  <Text className="zj-book-cover-sub">{book.subjectLabel}</Text>
                  <Text className="zj-book-cover-main">{book.stageLabel}</Text>
                </View>
                <View className="zj-book-meta">
                  <Text className="zj-book-name">{book.textbookTitle}</Text>
                  <Text className="zj-muted">{book.chaptersLabel}</Text>
                </View>
              </View>
              <View className="zj-btn-mini" onClick={() => setBookModal(true)}>
                <Text>更换</Text>
              </View>
            </View>
          </View>

          <View className="zj-deck-wrap">
            <View className="zj-deck-back" />
            <View className="zj-card zj-deck-card">
              <Text className="zj-card-title">参考卷</Text>
              {files.length ? (
                <View className="zj-file-list">
                  {files.map((f, idx) => (
                    <View key={`${f.name}-${idx}`} className="zj-file-chip">
                      <Icon name="doc-mark" size={14} color="#1d1e20" />
                      <Text className="zj-file-chip-name">{f.name}</Text>
                      <View onClick={() => removeFile(idx)}>
                        <Icon name="close" size={13} color="#666d75" />
                      </View>
                    </View>
                  ))}
                </View>
              ) : (
                <Text className="zj-muted zj-file-empty">可选，保留原卷结构</Text>
              )}
              <View className="zj-ref-actions">
                <View className="zj-btn-mini" onClick={() => addFiles('wechat')}>
                  <Icon name="wechat" size={13} color="#1d1e20" />
                  <Text>微信选卷</Text>
                </View>
                <View className="zj-btn-mini" onClick={() => addFiles('camera')}>
                  <Icon name="camera" size={13} color="#1d1e20" />
                  <Text>拍照</Text>
                </View>
              </View>
            </View>
          </View>
        </View>

        <View className="zj-card zj-req-card">
          <Text className="zj-card-title">命题要求</Text>
          <Textarea
            className="zj-textarea"
            value={reqText}
            maxlength={4000}
            placeholder="写下考查重点、题量或难度要求…"
            onInput={(e) => setReqText(e.detail.value)}
          />
          <View className="zj-req-attach" onClick={() => addFiles('wechat')}>
            <Icon name="paperclip" size={15} color="#1d1e20" />
            <Text className="zj-req-attach-txt">添加补充资料</Text>
          </View>
        </View>
      </View>

      <View className="zj-dock">
        <View className="zj-btn-outline" onClick={() => goSettings(true)}>
          <Text>手动填写设置</Text>
        </View>
        <View
          className={`zj-btn-primary zj-dock-grow ${busy ? 'zj-btn-primary-disabled' : ''}`}
          onClick={() => goSettings(false)}
        >
          <Text>{busy ? '正在提交…' : '下一步'}</Text>
          <Icon name="arrow-right" size={16} color="#ffffff" />
        </View>
      </View>

      <TextbookModal
        visible={bookModal}
        stageLabel={book.stageLabel}
        subjectLabel={book.subjectLabel}
        textbookTitle={book.textbookTitle}
        chaptersLabel={book.chaptersLabel}
        onConfirm={(next) => {
          setBook(next);
          saveDraftExam(next);
        }}
        onClose={() => setBookModal(false)}
      />
    </View>
  );
}
