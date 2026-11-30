import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const appRequire = createRequire(new URL('../apps/web/package.json', import.meta.url));

function transpileAndEval(filePath, moduleExports) {
  const source = readFileSync(new URL(filePath, import.meta.url), 'utf8');
  const code = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
  }).outputText;
  new Function('require', 'exports', code)(name => {
    if (name === 'react') {
      return {
        useState: init => [typeof init === 'function' ? init() : init, () => {}],
        useEffect: () => {},
        useRef: initial => ({ current: initial }),
      };
    }
    if (name === 'lucide-react') {
      return new Proxy({}, { get: () => () => null });
    }
    if (name.includes('useTextbookSelection')) return { useTextbookSelection: () => ({ chosen: { id: 'selected-book' }, items: null, loading: false }) };
    if (name.includes('ConversationRegionField')) return { ConversationRegionField: () => null };
    if (name.includes('InlineTextbookSelector')) return { InlineTextbookSelector: () => null };
    if (name.includes('requirementsForm')) return transpileAndEval('../apps/web/src/pages/conversation/requirementsForm.ts', {});
    if (name.includes('SelectedScopeTree')) return { SelectedScopeTree: () => null };
    if (name.includes('RequirementsReview')) return { RequirementsReview: () => null };
    if (name.includes('guidancePlanReuse')) return transpileAndEval('../apps/web/src/pages/conversation/guidancePlanReuse.ts', {});
    if (name === './difficultyLevels') return transpileAndEval('../apps/web/src/pages/conversation/difficultyLevels.ts', {});
    if (name === './DifficultyField') return { DifficultyField: () => null };
    if (name.includes('guidanceFacts')) return transpileAndEval('../apps/web/src/pages/conversation/guidanceFacts.ts', {});
    if (name.includes('GuidanceFields')) return transpileAndEval('../apps/web/src/pages/conversation/GuidanceFields.tsx', {});
    if (name.includes('guidanceLabels')) {
      return transpileAndEval('../apps/web/src/pages/conversation/guidanceLabels.ts', {});
    }
    return appRequire(name);
  }, moduleExports);
  return moduleExports;
}

const renderText = node => {
  if (node == null || typeof node === 'boolean') return '';
  if (typeof node !== 'object') return String(node);
  if (Array.isArray(node)) return node.map(renderText).join('');
  return renderText(node.props?.children);
};

const hasClass = (node, className) => {
  if (!node || typeof node !== 'object') return false;
  if (typeof node.props?.className === 'string' && node.props.className.includes(className)) return true;
  const children = Array.isArray(node.props?.children) ? node.props.children : [node.props?.children];
  return children.some(c => hasClass(c, className));
};

test('ConversationAgentSteps renders question and command steps matching image 2 style', () => {
  const exports = {};
  transpileAndEval('../apps/web/src/pages/conversation/ConversationAgentSteps.tsx', exports);
  const steps = [
    { id: 'q1', type: 'question', label: '已询问 1 个问题', details: '请确认教材与年级' },
    { id: 'c1', type: 'command', label: '已读取文件运行了命令', details: ['已读取原卷 14 页', '提取了 6 大题 40 小问'] },
  ];
  const tree = exports.ConversationAgentSteps({ steps });
  const text = renderText(tree);
  assert.match(text, /已询问 1 个问题/);
  assert.match(text, /已读取文件运行了命令/);
  assert.match(text, /请确认教材与年级/);
  assert.match(text, /已读取原卷 14 页/);
  assert.ok(hasClass(tree, 'size-morph-grid'), 'must contain size-morph-grid class for animation');
});

test('ConversationGuidanceCard distinguishes supported vs adapting question types and has fluid animations', () => {
  const exports = {};
  transpileAndEval('../apps/web/src/pages/conversation/ConversationGuidanceCard.tsx', exports);
  const guidance = {
    stage: 'ready_for_input',
    status_label: '已解析',
    initial_intent: true,
    missing_fields: [],
    blocking_reasons: [],
    template_summary: {
      title: '道德与法治质量调研',
      total_score_x100: 10000,
      duration_minutes: 90,
      section_count: 6,
      question_count: 40,
      question_types: ['单项选择题', '判断说明题', '连线题', '看图描述题', '材料分析题'],
    },
  };
  const tree = exports.ConversationGuidanceCard({ guidance, busy: false, onSubmit: () => {} });
  const text = renderText(tree);
  assert.match(text, /完善这份试卷的要求/);
  assert.match(text, /已识别题型：/);
  assert.match(text, /单项选择题/);
  assert.match(text, /材料分析题/);
  assert.match(text, /未提供／待确认/);
});

const findButton = node => {
  if (!node || typeof node !== 'object') return null;
  if (node.type === 'button' && renderText(node).includes('理解并整理要求')) return node;
  const children = Array.isArray(node.props?.children) ? node.props.children : [node.props?.children];
  return children.map(findButton).find(Boolean);
};

test('guidance shows advisory review items without preventing teacher submission', () => {
  const { ConversationGuidanceCard } = transpileAndEval('../apps/web/src/pages/conversation/ConversationGuidanceCard.tsx', {});
  const submissions = [];
  const guidance = { stage: 'ready_for_input', known_values: { subject_label: '语文', grade_label: '三年级', textbook: '统编版', module: '上册', region: '北京市', taught_scope: { topics: ['第一单元'] }, duration_minutes: 60, total_score_x100: 10000, purpose: 'practice' },
    template_summary: { title: '纠错4' },
    blocking_reasons: ['第1题题型待确认', '第12题小问分值待确认'] };
  const tree = ConversationGuidanceCard({ guidance, onSubmit: () => {}, onInterpret: (...args) => submissions.push(args), onConfirmInterpretation: () => {} });
  assert.match(renderText(tree), /第12题小问分值待确认/);
  assert.match(renderText(tree), /查看需要核对的内容/);
  const button = findButton(tree);
  assert.equal(button.props.disabled, false);
  button.props.onClick();
  assert.equal(submissions.length, 1);
  assert.equal(submissions[0][0].title, '纠错4');
  const clear = ConversationGuidanceCard({ guidance: { ...guidance, blocking_reasons: [] }, onSubmit: () => {}, onInterpret: (...args) => submissions.push(args), onConfirmInterpretation: () => {} });
  assert.equal(findButton(clear).props.disabled, false);
  findButton(clear).props.onClick();
  assert.equal(submissions.length, 2);
});

test('guidance title is editable and empty titles cannot be submitted', () => {
  const { ConversationGuidanceCard } = transpileAndEval('../apps/web/src/pages/conversation/ConversationGuidanceCard.tsx', {});
  const submissions = [];
  const guidance = { stage: 'ready_for_input', blocking_reasons: [], template_summary: { title: '原卷标题' } };
  const tree = ConversationGuidanceCard({ guidance, onSubmit: () => {}, onInterpret: (...args) => submissions.push(args), onConfirmInterpretation: () => {} });
  const findTitle = node => {
    if (!node || typeof node !== 'object') return null;
    if (typeof node.type === 'function') return findTitle(node.type(node.props));
    if (node.type === 'input' && node.props['aria-label'] === '试卷标题') return node;
    const children = Array.isArray(node.props?.children) ? node.props.children : [node.props?.children];
    return children.map(findTitle).find(Boolean);
  };
  const input = findTitle(tree);
  assert.equal(input.props.value, '原卷标题');
  assert.equal(input.props.maxLength, 100);
  assert.equal(typeof input.props.onChange, 'function');
  const empty = ConversationGuidanceCard({ guidance: { ...guidance, template_summary: { title: ' ' } },
    onSubmit: () => {}, onInterpret: (...args) => submissions.push(args), onConfirmInterpretation: () => {} });
  assert.equal(findButton(empty).props.disabled, true);
  findButton(empty).props.onClick();
  assert.equal(submissions.length, 0);
});
