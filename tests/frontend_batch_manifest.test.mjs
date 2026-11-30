import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

const reactStub = {
  useState: init => [typeof init === 'function' ? init() : init, () => {}],
  useEffect() {},
};

const selectionFixture = {
  schema_version: 1,
  selection_hash: 'h1',
  allowed_leaf_ids: ['6:yw-4a:u1_1', '6:yw-4a:u2_1', '6:yw-4a:u3_1'],
  catalogue: {},
  textbooks: [{
    material_id: 'yw-4a',
    title: '四年级上册语文',
    dims: {},
    catalogue_hash: 'c1',
    node_ids: ['u1_1', 'u2_1', 'u3_1'],
    selected_units: [
      { node_id: 'u1', scoped_id: '6:yw-4a:u1', title: '第一单元', selection: 'all', children: [] },
      { node_id: 'u2', scoped_id: '6:yw-4a:u2', title: '第二单元', selection: 'partial',
        children: [{ node_id: 'u2_1', scoped_id: '6:yw-4a:u2_1', title: '呼风唤雨', selection: 'all', children: [] }] },
      { node_id: 'u3', scoped_id: '6:yw-4a:u3', title: '第三单元', selection: 'all', children: [] },
    ],
  }],
};

test('batch helpers flatten partial units safely, preserve textbook order and compute inheritance', () => {
  const helpers = loadMentionModule('batchDraftHelpers');
  const units = helpers.flattenPrimaryUnits(selectionFixture);
  assert.deepEqual(units.map(u => u.scope_node_ids), [['u1'], ['u2_1'], ['u3']]);

  const rows = helpers.defaultUnitRows(selectionFixture);
  assert.equal(rows.length, 3);
  const removed = helpers.syncRowsWithUnitToggle(units[1], false, rows, units);
  assert.deepEqual(removed.map(r => r.scope_summary), ['第一单元', '第三单元']);
  const restored = helpers.syncRowsWithUnitToggle(units[1], true, removed, units);
  assert.deepEqual(restored.map(r => r.scope_summary), ['第一单元', '第二单元', '第三单元']);

  const common = { target_total_score_x100: 12000, duration_minutes: 90 };
  const inherited = helpers.computeRowEffective(common, restored[0]);
  assert.equal(inherited.target_total_score_x100, 12000);
  const overridden = helpers.computeRowEffective(common, {
    ...restored[2], overrides: { row_requirements: '侧重阅读', target_total_score_x100: 8000 },
  });
  assert.equal(overridden.target_total_score_x100, 8000);
  assert.equal(helpers.formatOverridesSummary(overridden.overrides || { row_requirements: '侧重阅读', target_total_score_x100: 8000 }), '侧重阅读 · 80 分');
});

test('batch blocking reasons catch duplicate titles, missing scope and server issues', () => {
  const helpers = loadMentionModule('batchDraftHelpers');
  const rows = [
    { row_id: null, title: '单元卷', variant_label: null, scope_node_ids: ['u1'], scope_summary: '一', overrides: {}, validation_issues: [] },
    { row_id: null, title: '单元卷', variant_label: null, scope_node_ids: [], scope_summary: '', overrides: {}, validation_issues: [] },
  ];
  const reasons = helpers.batchBlockingReasons(true, 'unit_series', rows);
  assert.ok(reasons.includes('同批试卷名称不能重复'));
  assert.ok(reasons.includes('请为每张单元卷选择范围'));
  assert.deepEqual(helpers.batchBlockingReasons(false, 'unit_series', rows), []);
});

test('BatchManifestSection renders prefill banner and read-only multi-paper table', () => {
  const { BatchManifestSection } = loadMentionModule('BatchManifestSection', {
    react: reactStub,
    './batchManifest.css': {},
  });
  let applied = false;
  const prefillTree = BatchManifestSection({
    batch: {
      enabled: false,
      prefill: { confidence: 'high', mode: 'unit_series', common_requirements: null, rows: [{}, {}, {}, {}] },
      prefillDismissed: false,
      applyPrefill: () => { applied = true; },
      dismissPrefill: () => {},
    },
    snapshot: { curriculum_selection: selectionFixture },
    baseTitle: '语文测试',
    commonTotalScore: '100',
    onCommonTotalScore: () => {},
    commonValues: {},
    disabled: false,
  });
  const applyBtn = treeNodes(prefillTree, 'button').find(n => String(n.props.children).includes('应用多卷清单'));
  assert.ok(applyBtn);
  applyBtn.props.onClick();
  assert.equal(applied, true);

  const tableTree = BatchManifestSection({
    batch: {
      enabled: true, mode: 'unit_series', manifest: null, prefill: null, prefillDismissed: false, error: '',
      rows: [
        { row_id: 'r1', title: '第一单元练习卷', variant_label: null, scope_node_ids: ['u1'], scope_summary: '第一单元', overrides: {}, validation_issues: [] },
        { row_id: 'r2', title: '第三单元练习卷', variant_label: null, scope_node_ids: ['u3'], scope_summary: '第三单元', overrides: { row_requirements: '侧重阅读' }, validation_issues: [] },
      ],
      switchMode: () => {}, toggleUnit: () => {}, addRow: () => {}, removeRow: () => {}, updateRow: () => {},
    },
    snapshot: { curriculum_selection: selectionFixture },
    baseTitle: '语文测试',
    commonTotalScore: '100',
    onCommonTotalScore: () => {},
    commonValues: { target_total_score_x100: 10000 },
    disabled: true,
  });
  const buttons = treeNodes(tableTree, 'button');
  assert.ok(buttons.every(b => b.props.disabled === true));
  assert.ok(JSON.stringify(tableTree).includes('侧重阅读'));
});

test('AIGenerationStage renders disabled batch summary instead of single-paper start when manifest active', () => {
  const { AIGenerationStage } = loadMentionModule('AIGenerationStage', {
    react: reactStub,
    './StyleSuggestionPanel': { StyleSuggestionPanel: 'StylePanel' },
    './DraftTaskStatus': { DraftTaskStatus: 'TaskStatus' },
    './BatchRunPanel': { BatchRunPanel: 'BatchRunPanel' },
    '../../vendor/react-bits/SpotlightCard': { default: 'Card' },
  });
  const { BatchGenerationSummary } = loadMentionModule('BatchGenerationSummary', {
    react: reactStub,
    './BatchRunPanel': { BatchRunPanel: 'BatchRunPanel' },
  });
  const stageEl = AIGenerationStage({
    draft: { readOnly: false, busy: false, error: '', paper: { setup: { setup_id: 's1', values: {} }, spec: {} } },
    snapshot: { session_id: 'sid', execution_runtime: { ready: true } },
    batch: {
      enabled: true,
      manifest: {
        mode: 'unit_series',
        manifest_revision: 1,
        ready_for_generation: true,
        stale: false,
        stale_reason: null,
        common_values: { title: '语文练习', target_total_score_x100: 10000, duration_minutes: 90 },
        rows: [
          { row_id: '1', title: '第一单元练习卷', scope_summary: '第一单元', overrides: {} },
          { row_id: '2', title: '第二单元练习卷', scope_summary: '第二单元', overrides: {} },
          { row_id: '3', title: '第三单元练习卷', scope_summary: '第三单元', overrides: { row_requirements: '侧重阅读' } },
          { row_id: '4', title: '第四单元练习卷', scope_summary: '第四单元', overrides: {} },
        ],
      },
    },
    batchRun: { latest: null, busy: false, error: '', start: async () => true },
    onBack: () => {},
  });
  assert.equal(stageEl.type.name, 'BatchGenerationSummary');
  const tree = BatchGenerationSummary(stageEl.props);
  const btn = treeNodes(tree, 'button').find(n => JSON.stringify(n.props.children).includes('生成') && JSON.stringify(n.props.children).includes('套试卷'));
  assert.ok(btn);
  assert.equal(btn.props.disabled, false);
  assert.ok(JSON.stringify(tree).includes('侧重阅读'));
});

test('BatchReviewDeliveryPanel renders A/B comparison controls and role-separated ZIP buttons', () => {
  const { BatchReviewDeliveryPanel } = loadMentionModule('BatchReviewDeliveryPanel', {
    react: reactStub,
    '../../lib/api': { api: {} },
  });
  const tree = BatchReviewDeliveryPanel({
    run: {
      run_id: 'brun_1', mode: 'parallel_ab', updated_at: '2026-11-24T00:00:00Z',
      counts: { total: 2, drafted: 2, finalized: 1, completed: 2, failed: 0, reconciling: 0 },
    },
    readOnly: false,
    onOpenSession: () => {},
  });
  const btns = treeNodes(tree, 'button').map(b => JSON.stringify(b.props.children));
  assert.ok(btns.some(t => t.includes('检查初稿重题与结构')));
  assert.ok(btns.some(t => t.includes('检查评分分布')));
  assert.ok(btns.some(t => t.includes('下载学生卷 ZIP')));
  assert.ok(btns.some(t => t.includes('下载教师资料 ZIP')));
});
