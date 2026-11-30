import { View, Text, Picker } from '@tarojs/components';
import { useState } from 'react';
import { Icon } from '@/components/Icon';

const STAGES = ['小学', '初中', '高中'];
const SUBJECTS = ['数学', '语文', '英语', '物理', '化学', '生物', '历史', '地理', '道德与法治'];
const TEXTBOOKS = [
  '人教版 数学 九年级上',
  '人教版 数学 八年级下',
  '人教版 语文 九年级上',
  '人教版 英语 八年级上',
  '人教版 物理 九年级全一册',
];
const CHAPTERS = ['第21-23章', '第1-3单元', '期中前全范围', '全册综合'];

interface TextbookModalProps {
  visible: boolean;
  stageLabel: string;
  subjectLabel: string;
  textbookTitle: string;
  chaptersLabel: string;
  onConfirm: (next: {
    stageLabel: string;
    subjectLabel: string;
    textbookTitle: string;
    chaptersLabel: string;
  }) => void;
  onClose: () => void;
}

export function TextbookModal({
  visible,
  stageLabel,
  subjectLabel,
  textbookTitle,
  chaptersLabel,
  onConfirm,
  onClose,
}: TextbookModalProps) {
  const [stageIdx, setStageIdx] = useState(() => Math.max(0, STAGES.findIndex((s) => stageLabel.includes(s))));
  const [subIdx, setSubIdx] = useState(() => Math.max(0, SUBJECTS.indexOf(subjectLabel)));
  const [bookIdx, setBookIdx] = useState(() => Math.max(0, TEXTBOOKS.indexOf(textbookTitle)));
  const [chapIdx, setChapIdx] = useState(() => Math.max(0, CHAPTERS.indexOf(chaptersLabel)));

  if (!visible) return null;

  return (
    <View className="zj-modal-mask" onClick={onClose}>
      <View className="zj-modal-sheet" onClick={(e) => e.stopPropagation()}>
        <View className="zj-modal-head">
          <Text className="zj-card-title">选择教材与范围</Text>
          <View onClick={onClose}>
            <Icon name="close" size={18} color="#666d75" />
          </View>
        </View>

        <View className="zj-modal-body">
          <View className="zj-modal-field">
            <Text className="zj-muted">学段</Text>
            <Picker mode="selector" range={STAGES} value={stageIdx} onChange={(e) => setStageIdx(Number(e.detail.value))}>
              <View className="zj-input zj-picker-row">
                <Text>{STAGES[stageIdx]}</Text>
                <Icon name="chevron-right" size={15} color="#666d75" />
              </View>
            </Picker>
          </View>

          <View className="zj-modal-field">
            <Text className="zj-muted">学科</Text>
            <Picker mode="selector" range={SUBJECTS} value={subIdx} onChange={(e) => setSubIdx(Number(e.detail.value))}>
              <View className="zj-input zj-picker-row">
                <Text>{SUBJECTS[subIdx]}</Text>
                <Icon name="chevron-right" size={15} color="#666d75" />
              </View>
            </Picker>
          </View>

          <View className="zj-modal-field">
            <Text className="zj-muted">教材版本</Text>
            <Picker mode="selector" range={TEXTBOOKS} value={bookIdx} onChange={(e) => setBookIdx(Number(e.detail.value))}>
              <View className="zj-input zj-picker-row">
                <Text>{TEXTBOOKS[bookIdx]}</Text>
                <Icon name="chevron-right" size={15} color="#666d75" />
              </View>
            </Picker>
          </View>

          <View className="zj-modal-field">
            <Text className="zj-muted">考查范围</Text>
            <Picker mode="selector" range={CHAPTERS} value={chapIdx} onChange={(e) => setChapIdx(Number(e.detail.value))}>
              <View className="zj-input zj-picker-row">
                <Text>{CHAPTERS[chapIdx]}</Text>
                <Icon name="chevron-right" size={15} color="#666d75" />
              </View>
            </Picker>
          </View>
        </View>

        <View
          className="zj-btn-primary"
          onClick={() => {
            const st = STAGES[stageIdx];
            onConfirm({
              stageLabel: st === '初中' ? '初中九年级' : st === '高中' ? '高一' : '小学五年级',
              subjectLabel: SUBJECTS[subIdx],
              textbookTitle: TEXTBOOKS[bookIdx],
              chaptersLabel: CHAPTERS[chapIdx],
            });
            onClose();
          }}
        >
          <Text>确认范围</Text>
        </View>
      </View>
    </View>
  );
}
