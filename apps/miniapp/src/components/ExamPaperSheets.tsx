import { View, Text, Image } from '@tarojs/components';
import { svgToDataUri } from './Icon';

function svgUri(body: string, viewBox = '0 0 88 66'): string {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${viewBox}" fill="none" stroke="#5a6066" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
  return svgToDataUri(svg);
}

const TRIANGLE_URI = svgUri(
  '<polygon points="40,8 12,56 76,56"/><line x1="40" y1="8" x2="40" y2="56" stroke-dasharray="3 2"/><polyline points="40,50 46,50 46,56"/><text x="38" y="8" fill="#5a6066" stroke="none" font-size="8">A</text><text x="4" y="60" fill="#5a6066" stroke="none" font-size="8">B</text><text x="78" y="60" fill="#5a6066" stroke="none" font-size="8">C</text>',
);

const CIRCLE_URI = svgUri(
  '<line x1="8" y1="36" x2="80" y2="36"/><line x1="42" y1="6" x2="42" y2="62"/><circle cx="42" cy="36" r="18"/><line x1="42" y1="36" x2="55" y2="23"/><text x="45" y="13" fill="#5a6066" stroke="none" font-size="8">y</text><text x="73" y="45" fill="#5a6066" stroke="none" font-size="8">x</text>',
);

const CIRCUIT_URI = svgUri(
  '<rect x="14" y="12" width="80" height="32"/><rect x="42" y="6" width="24" height="10" fill="#fcfcfa"/><text x="49" y="14" fill="#5a6066" stroke="none" font-size="8">R</text><circle cx="28" cy="44" r="7" fill="#fcfcfa"/><text x="25" y="47" fill="#5a6066" stroke="none" font-size="8">A</text>',
  '0 0 110 54',
);

function BindingMargin() {
  return (
    <View className="zj-sheet-binding">
      <View className="zj-sheet-binding-line" />
      <Text className="zj-sheet-binding-text">密封线内不要答题</Text>
      <View className="zj-sheet-binding-line" />
    </View>
  );
}

function SheetHeader({ term, title }: { term?: string; title: string }) {
  return (
    <View className="zj-sheet-header">
      {term ? <Text className="zj-sheet-term">{term}</Text> : null}
      <Text className="zj-sheet-title">{title}</Text>
      <Text className="zj-sheet-meta">班级_____ 姓名_____ 学号_____</Text>
    </View>
  );
}

export function MathGeoSheet() {
  return (
    <View className="zj-sheet-row">
      <BindingMargin />
      <View className="zj-sheet-body">
        <SheetHeader term="2026学年期中测试" title="数学试卷" />
        <Text className="zj-sheet-sec">一、选择题</Text>
        <View className="zj-sheet-figs">
          <Image src={TRIANGLE_URI} mode="aspectFit" className="zj-sheet-fig" />
          <Image src={CIRCLE_URI} mode="aspectFit" className="zj-sheet-fig" />
        </View>
        <Text className="zj-sheet-sec">二、填空题</Text>
        <Text className="zj-sheet-line">1. △ABC 中 AD⊥BC，AB=10，BD=6，则 AD=____。</Text>
        <Text className="zj-sheet-line">2. 圆 O 半径为 5，弦长 AB=8，圆心距为____。</Text>
      </View>
    </View>
  );
}

export function ChineseEssaySheet({ withHeader = true }: { withHeader?: boolean }) {
  return (
    <View className="zj-sheet-row">
      <BindingMargin />
      <View className="zj-sheet-body">
        {withHeader ? (
          <>
            <SheetHeader title="语文试卷" />
            <Text className="zj-sheet-sec">一、阅读与写作，按要求完成题目。</Text>
          </>
        ) : null}
        <View className="zj-sheet-essay-box">
          {withHeader ? <Text className="zj-sheet-essay-label">作文格</Text> : null}
          <View className="zj-sheet-essay-grid" />
        </View>
      </View>
    </View>
  );
}

export function EnglishPaperSheet() {
  return (
    <View className="zj-sheet-row">
      <BindingMargin />
      <View className="zj-sheet-body">
        <SheetHeader title="英语试卷" />
        <View className="zj-sheet-score">
          <Text>题号 一 二 三 总分</Text>
        </View>
        <Text className="zj-sheet-sec">一、选择题</Text>
        <Text className="zj-sheet-line">A. Storm  B. Cloud  C. Bright  D. Clear</Text>
        <Text className="zj-sheet-sec">二、填空题</Text>
        <Text className="zj-sheet-line">1. She has studied English ____ five years.</Text>
        <Text className="zj-sheet-line">2. It is important ____ us to keep learning.</Text>
      </View>
    </View>
  );
}

export function PhysicsPaperSheet() {
  return (
    <View className="zj-sheet-row">
      <BindingMargin />
      <View className="zj-sheet-body">
        <SheetHeader title="物理试卷" />
        <Text className="zj-sheet-sec">一、选择题</Text>
        <Image src={CIRCUIT_URI} mode="aspectFit" className="zj-sheet-fig-wide" />
        <Text className="zj-sheet-line">1. 关于力与运动的关系，下列说法正确的是 (   )</Text>
      </View>
    </View>
  );
}
