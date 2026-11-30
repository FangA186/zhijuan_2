import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

const reactStub = {
  useState: init => [typeof init === 'function' ? init() : init, () => {}],
  useEffect() {},
};

test('paperListToManifest maps 3 parallel, unit_series and mixed_groups accurately', () => {
  const { paperListToManifest, paperListDiffersFromManifest } = loadMentionModule('paperListToManifest');
  const sel8 = { schema_version: 1, selection_hash: 'h8', allowed_leaf_ids: ['c3', 'c4'], catalogue: {}, textbooks: [{ material_id: 'yw-8a', title: '八年级上册数学', dims: {}, catalogue_hash: 'k8', node_ids: ['c3', 'c4'], selected_units: [] }] };
  const sel7 = { schema_version: 1, selection_hash: 'h7', allowed_leaf_ids: ['c1'], catalogue: {}, textbooks: [{ material_id: 'yw-7a', title: '七年级上册数学', dims: {}, catalogue_hash: 'k7', node_ids: ['c1'], selected_units: [] }] };

  const parallel3 = paperListToManifest([{
    group_id: 'g1', owner_id: 't', position: 0, mode: 'parallel', paper_count: 3, title: '八年级上册数学',
    curriculum_selection: sel8, unit_node_ids: ['c3', 'c4'],
    unit_summaries: [{ node_id: 'c3', title: '第3章' }, { node_id: 'c4', title: '第4章' }],
    reference_file: null, attachments: [], prompt_text: '三张卷难度相近', group_settings: {}, updated_at: '1',
  }]);
  assert.equal(parallel3.mode, 'parallel_ab');
  assert.deepEqual(parallel3.rows.map(r => r.title), ['八年级上册数学 第 1 卷', '八年级上册数学 第 2 卷', '八年级上册数学 第 3 卷']);
  assert.deepEqual(parallel3.rows.map(r => r.variant_label), ['A', 'B', 'C']);

  const mixed = paperListToManifest([
    {
      group_id: 'g8', owner_id: 't', position: 0, mode: 'parallel', paper_count: 2, title: '八年级上册数学',
      curriculum_selection: sel8, unit_node_ids: ['c3', 'c4'],
      unit_summaries: [{ node_id: 'c3', title: '第3章' }, { node_id: 'c4', title: '第4章' }],
      reference_file: null, attachments: [], prompt_text: '难度相近', group_settings: {}, updated_at: '1',
    },
    {
      group_id: 'g7', owner_id: 't', position: 1, mode: 'single', paper_count: 1, title: '七年级上册数学',
      curriculum_selection: sel7, unit_node_ids: ['c1'], unit_summaries: [{ node_id: 'c1', title: '上册整册' }],
      reference_file: null, attachments: [], prompt_text: '侧重基础运算', group_settings: {}, updated_at: '1',
    },
  ]);
  assert.equal(mixed.mode, 'mixed_groups');
  assert.equal(mixed.rows.length, 3);
  assert.equal(mixed.rows[2].curriculum_selection.textbooks[0].material_id, 'yw-7a');
  assert.equal(paperListDiffersFromManifest([
    {
      group_id: 'g8', owner_id: 't', position: 0, mode: 'parallel', paper_count: 4, title: '八年级上册数学',
      curriculum_selection: sel8, unit_node_ids: ['c3', 'c4'], unit_summaries: [], reference_file: null, attachments: [], prompt_text: '', group_settings: {}, updated_at: '2',
    },
  ], mixed.rows), true);
});

test('StepOneModeBar, MultiPaperCardsView and PaperListDrawer render controls cleanly', () => {
  const { StepOneModeBar } = loadMentionModule('StepOneModeBar', {
    react: reactStub, './paperList.css': {},
  });
  const bar = StepOneModeBar({ mode: 'multi', totalPapers: 3, maxPapers: 12, disabled: false, onModeChange: () => {} });
  const barTxt = JSON.stringify(bar);
  assert.ok(barTxt.includes('单张试卷'));
  assert.ok(barTxt.includes('多张试卷'));
  assert.ok(!barTxt.includes('平行卷'));
  assert.ok(barTxt.includes('共 3 张试卷'));

  const { MultiPaperCardsView } = loadMentionModule('MultiPaperCardsView', {
    react: reactStub, './paperList.css': {},
    '../../lib/api': { api: { resolveTemplateUrl: p => p } },
    'lucide-react': { BookOpen: 'BookOpen', FileText: 'FileText', Pencil: 'Pencil', Plus: 'Plus', Trash2: 'Trash2' },
  });
  const emptyView = MultiPaperCardsView({
    groups: [], remainingPapers: 12, busy: false,
    onAdd: () => {}, onEdit: () => {}, onUpdate: async () => true, onDelete: () => {},
  });
  assert.ok(JSON.stringify(emptyView).includes('添加试卷'));

  const updates = [];
  const populated = MultiPaperCardsView({
    groups: [{
      group_id: 'g1', owner_id: 't', position: 0, mode: 'single', paper_count: 1, title: '七年级上册地理',
      curriculum_selection: null, unit_node_ids: ['u1', 'u2'],
      unit_summaries: [{ node_id: 'u1', title: '第一章' }, { node_id: 'u2', title: '第二章' }],
      reference_file: { name: '期中参考.docx' }, attachments: [], prompt_text: '', group_settings: {}, updated_at: '1',
    }],
    remainingPapers: 11, busy: false,
    onAdd: () => {}, onEdit: () => {}, onUpdate: async (id, p) => { updates.push([id, p.mode, p.paper_count]); return true; }, onDelete: () => {},
  });
  const popTxt = JSON.stringify(populated);
  assert.ok(popTxt.includes('继续添加试卷'));
  assert.ok(popTxt.includes('分单元出卷'));
  assert.ok(popTxt.includes('七年级上册地理') && popTxt.includes('出多张试卷'));
  assert.ok(popTxt.includes('期中参考.docx'));
  const checkboxes = treeNodes(populated, 'input').filter(i => i.props.type === 'checkbox');
  assert.equal(checkboxes.length, 2);
  checkboxes[0].props.onChange();
  checkboxes[1].props.onChange();
  assert.deepEqual(updates, [['g1', 'unit_series', 2], ['g1', 'parallel', 2]]);

  const { PaperListDrawer } = loadMentionModule('PaperListDrawer', {
    react: reactStub,
    './paperList.css': {},
    'lucide-react': { ArrowRight: 'ArrowRight', Pencil: 'Pencil', Trash2: 'Trash2', X: 'X' },
  });
  const drawer = PaperListDrawer({
    open: true, totalPapers: 3, hasUnsavedForm: true, undoGroup: null, busy: false,
    groups: [
      { group_id: 'g1', owner_id: 't', position: 0, mode: 'parallel', paper_count: 2, title: '八年级上册数学', curriculum_selection: null, unit_node_ids: [], unit_summaries: [{ node_id: 'c3', title: '第3章' }], reference_file: null, attachments: [], prompt_text: '难度相近', group_settings: {}, updated_at: '1' },
      { group_id: 'g2', owner_id: 't', position: 1, mode: 'single', paper_count: 1, title: '七年级上册数学', curriculum_selection: null, unit_node_ids: [], unit_summaries: [{ node_id: 'c1', title: '整册' }], reference_file: null, attachments: [], prompt_text: '', group_settings: {}, updated_at: '1' },
    ],
    onEdit: () => {}, onDelete: () => {}, onUndo: () => {}, onClose: () => {}, onProceed: () => {},
  });
  const txt = JSON.stringify(drawer);
  assert.ok(txt.includes('试卷清单'));
  assert.ok(txt.includes('组 · 共'));
  assert.ok(txt.includes('去考试设置'));
  assert.ok(txt.includes('未加入内容存为草稿'));
  assert.ok(treeNodes(drawer, 'button').length >= 6);
});

test('gradeBatchHelpers groups high school textbooks by zxxcc module order and junior high by zxxnj grade', () => {
  const { resolveBatchGroups, bookMetaText } = loadMentionModule('gradeBatchHelpers');
  const books = [
    { id: 'hs-xb1', title: '高中数学选择性必修第一册', chapter_status: 'OK', chapter_count: 20, dims: { zxxxd: { name: '高中' }, zxxxk: { name: '数学' }, zxxcc: { name: '选择性必修 第一册' }, zxxbb: { name: '人教A版' }, zxxxjjc: { name: '新教材' } } },
    { id: 'hs-bx2', title: '高中数学必修第二册', chapter_status: 'OK', chapter_count: 18, dims: { zxxxd: { name: '高中' }, zxxxk: { name: '数学' }, zxxcc: { name: '必修 第二册' }, zxxbb: { name: '人教A版' }, zxxxjjc: { name: '新教材' } } },
    { id: 'hs-bx1', title: '高中数学必修第一册', chapter_status: 'OK', chapter_count: 16, dims: { zxxxd: { name: '高中' }, zxxxk: { name: '数学' }, zxxcc: { name: '必修 第一册' }, zxxbb: { name: '人教A版' }, zxxxjjc: { name: '新教材' } } },
    { id: 'jh-7a', title: '初中数学七年级上册', chapter_status: 'OK', chapter_count: 12, dims: { zxxxd: { name: '初中' }, zxxxk: { name: '数学' }, zxxnj: { name: '七年级' }, zxxcc: { name: '上册' }, zxxbb: { name: '人教版' } } },
    { id: 'jh-8a', title: '初中数学八年级上册', chapter_status: 'OK', chapter_count: 14, dims: { zxxxd: { name: '初中' }, zxxxk: { name: '数学' }, zxxnj: { name: '八年级' }, zxxcc: { name: '上册' }, zxxbb: { name: '人教版' } } },
  ];
  const hs = resolveBatchGroups(books, { stage: '高中', subject: '数学', term: '上册', edition: '' });
  assert.equal(hs.hasGrades, false);
  assert.equal(hs.groupDim, 'zxxcc');
  assert.deepEqual(hs.groups, ['必修 第一册', '必修 第二册', '选择性必修 第一册']);
  assert.equal(hs.pool.length, 3);
  assert.equal(bookMetaText(books[0]), '人教A版 · 新教材 · 20 个目录节点');

  const jh = resolveBatchGroups(books, { stage: '初中', subject: '数学', term: '上册', edition: '' });
  assert.equal(jh.hasGrades, true);
  assert.equal(jh.groupDim, 'zxxnj');
  assert.deepEqual(jh.groups, ['七年级', '八年级']);
});

test('WorkbenchSelect renders custom combobox and triggers onChange without native select', () => {
  let stateOpen = false;
  let active = -1;
  let style = {};
  let slot = 0;
  const reactMock = {
    useId: () => 'wb-select-1',
    useRef: v => ({ current: v }),
    useCallback: fn => fn,
    useEffect() {},
    useState(init) {
      const idx = slot++;
      if (idx === 0) return [stateOpen, v => { stateOpen = typeof v === 'function' ? v(stateOpen) : v; }];
      if (idx === 1) return [active, v => { active = typeof v === 'function' ? v(active) : v; }];
      return [style, v => { style = typeof v === 'function' ? v(style) : v; }];
    },
  };
  const { WorkbenchSelect } = loadMentionModule('../../components/WorkbenchSelect', { react: reactMock });
  const picked = [];
  const render = () => { slot = 0; return WorkbenchSelect({
    ariaLabel: '筛选学段', value: '初中',
    options: [{ value: '初中', label: '初中' }, { value: '高中', label: '高中' }],
    onChange: v => picked.push(v),
  }); };
  let tree = render();
  assert.equal(treeNodes(tree, 'select').length, 0);
  const trigger = treeNodes(tree, 'button').find(b => b.props.role === 'combobox');
  assert.equal(trigger.props['aria-label'], '筛选学段');
  trigger.props.onClick();
  tree = render();
  const options = treeNodes(tree, 'button').filter(b => b.props.role === 'option');
  assert.equal(options.length, 2);
  options[1].props.onClick();
  assert.deepEqual(picked, ['高中']);
});
