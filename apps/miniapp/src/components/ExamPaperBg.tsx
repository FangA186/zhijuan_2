import { View } from '@tarojs/components';
import { ChineseEssaySheet, EnglishPaperSheet, MathGeoSheet, PhysicsPaperSheet } from './ExamPaperSheets';
import './ExamPaperBg.scss';

export function ExamPaperBg({ variant = 'subtle' }: { variant?: 'hero' | 'subtle' }) {
  return (
    <View className={`zj-exam-bg zj-exam-bg-${variant}`}>
      <View className="zj-sheet zj-sheet-tl">
        <MathGeoSheet />
      </View>
      <View className="zj-sheet zj-sheet-tr">
        <EnglishPaperSheet />
      </View>
      <View className="zj-sheet zj-sheet-ml">
        <ChineseEssaySheet />
      </View>
      <View className="zj-sheet zj-sheet-mr">
        <ChineseEssaySheet withHeader={false} />
      </View>
      <View className="zj-sheet zj-sheet-br">
        <PhysicsPaperSheet />
      </View>
      <View className={`zj-exam-veil zj-exam-veil-${variant}`} />
    </View>
  );
}
