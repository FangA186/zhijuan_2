import Taro from '@tarojs/taro';
import { View, Text, Textarea } from '@tarojs/components';
import { Icon } from '@/components/Icon';

const QUICK_CMDS = ['降低难度', '更换生活情境', '同考点重出'];

interface AiEditDrawerProps {
  selectedLabel: string;
  wholePaper: boolean;
  instruction: string;
  busy: boolean;
  sessionId: string;
  onToggleWhole: () => void;
  onChangeInstruction: (val: string) => void;
  onModify: () => void;
}

export function AiEditDrawer({
  selectedLabel,
  wholePaper,
  instruction,
  busy,
  sessionId,
  onToggleWhole,
  onChangeInstruction,
  onModify,
}: AiEditDrawerProps) {
  return (
    <View className="zj-ai-drawer">
      <View className="zj-ai-handle" />
      <View className="zj-ai-head">
        <View className="zj-ai-title-row">
          <Icon name="sparkles" size={16} color="#1d1e20" />
          <Text className="zj-card-title">{`AI 改卷 · ${selectedLabel}`}</Text>
        </View>
        <Text className="zj-ai-toggle" onClick={onToggleWhole}>
          {wholePaper ? '按题点改' : '改为整卷'}
        </Text>
      </View>

      <View className="zj-ai-chips">
        {QUICK_CMDS.map((cmd) => (
          <View key={cmd} className="zj-ai-chip" onClick={() => onChangeInstruction(cmd)}>
            <Text>{cmd}</Text>
          </View>
        ))}
      </View>

      <View className="zj-ai-input-row">
        <Textarea
          className="zj-ai-input"
          value={instruction}
          autoHeight
          placeholder="输入修改要求…"
          onInput={(e) => onChangeInstruction(e.detail.value)}
        />
        <View className={`zj-btn-primary zj-ai-send ${busy ? 'zj-btn-primary-disabled' : ''}`} onClick={onModify}>
          <Text>{busy ? '修改中' : '立即修改'}</Text>
        </View>
      </View>

      <View
        className="zj-ai-next"
        onClick={() => Taro.navigateTo({ url: `/pages/exam/finalize/index?sessionId=${encodeURIComponent(sessionId || '')}` })}
      >
        <Text>题目确认，去定稿下载</Text>
        <Icon name="arrow-right" size={15} color="#1d1e20" />
      </View>
    </View>
  );
}
