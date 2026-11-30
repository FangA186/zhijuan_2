import assert from 'node:assert/strict';
import test from 'node:test';
import {loadMentionModule, treeNodes} from './frontend_file_mentions_harness.mjs';

const react = {useState: init => [typeof init === 'function' ? init() : init, () => {}], useRef: init => ({current: init}), useEffect() {}};
const jsx = (type, props) => typeof type === 'function' ? type(props) : {type, props};
const jsxs = jsx;
const runtime = {'react/jsx-runtime': {jsx, jsxs}};

test('paper operation panel dispatches SCORING and materializes apply', () => {
  const calls = [];
  const draft = {selected: ['q1'], busy: false,
    operate: (intent, text) => { calls.push([intent, text]); return Promise.resolve(true); },
    apply: (id, intent) => { calls.push(['apply', id, intent]); return Promise.resolve(true); }};
  const paper = {content: {revision: 1, nodes: [{node_id:'q1',number_label:'1',text:'旧'}]}, scoring: {revision: 1},
    operations: [
      {operation_id: 'op1', intent: 'MODIFY', status: 'PROPOSED', base_content_revision: 1,
        base_scoring_revision: 0, proposal: {summary: '改题干', diff: [{op: 'replace_text', node_id: 'q1', before: '旧', after: '新'}]}},
      {operation_id: 'op2', intent: 'ASK', status: 'COMPLETED', result: {answer: '答案是A', citations: ['q1']}},
    ]};
  const {PaperOperationPanel} = loadMentionModule('PaperOperationPanel', {react, ...runtime});
  const tree = PaperOperationPanel({paper, draft});
  assert.ok(treeNodes(tree, 'button').some(n => String(n.props.children).includes('提问（不修改）')));
  treeNodes(tree, 'button').find(n => String(n.props.children).includes('调整评分方案')).props.onClick();
  assert.equal(calls[0][0], 'SCORING');
  assert.match(calls[0][1], /当前试卷/);
  treeNodes(tree, 'button').find(n => String(n.props.children) === '应用修改').props.onClick();
  assert.deepEqual(calls[1], ['apply', 'op1', 'MODIFY']);
  assert.ok(JSON.stringify(tree).includes('答案是A'));
});

test('finalize panel runs review and no-score confirmation', () => {
  const calls = [];
  const draft = {busy: false, review: () => { calls.push('review'); return Promise.resolve(true); },
    confirm: (na, disp) => { calls.push(['confirm', na, disp]); return Promise.resolve(true); }};
  const paper = {content: {revision: 1}, scoring: {status: 'PROPOSED', content_revision: 1, revision: 1,
      calculation: {maximum_x100: 200, unknown_item_ids: []}},
    reviews: [], confirmations: []};
  const {CustomerFinalizePanel} = loadMentionModule('CustomerFinalizePanel', {
    react, ...runtime, './DraftArtifactPanel': {DraftArtifactPanel: 'Artifacts'},
    '../../lib/api': {api: {resolveTemplateUrl: path => path}},
  });
  const tree = CustomerFinalizePanel({paper, draft});
  treeNodes(tree, 'button').find(n => String(n.props.children).includes('运行AI质量检查')).props.onClick();
  assert.ok(calls.includes('review'));
  treeNodes(tree, 'button').find(n => String(n.props.children).includes('无分值练习卷')).props.onClick();
  assert.deepEqual(calls[1], ['confirm', true, []]);
});

test('an unscored practice paper is not displayed as a zero-point paper', () => {
  const {CustomerFinalizePanel} = loadMentionModule('CustomerFinalizePanel', {
    react, ...runtime, './DraftArtifactPanel': {DraftArtifactPanel: 'Artifacts'},
    '../../lib/api': {api: {resolveTemplateUrl: path => path}},
  });
  const tree = CustomerFinalizePanel({paper: {content: {revision: 2},
    scoring: {status: 'NOT_APPLICABLE', revision: 3, content_revision: 2,
      calculation: {maximum_x100: 0, unknown_item_ids: []}}, reviews: [], confirmations: []},
    draft: {busy: false}});
  const rendered = JSON.stringify(tree);
  assert.match(rendered, /不适用（无分值练习卷）/);
  assert.doesNotMatch(rendered, /"0分"/);
});

test('a preview for old content cannot display a current quality pass', () => {
  const {DraftLayoutPanel} = loadMentionModule('DraftLayoutPanel', {
    react, ...runtime, '../../lib/api': {api: {resolveTemplateUrl: path => path}},
  });
  const tree=DraftLayoutPanel({paper:{content:{revision:2},layout:{job:{job_id:'old-preview',content_revision:1,
    status:'COMPLETED',quality:{status:'PASS',source_pages:5,output_pages:5},previews:[]}}},
    draft:{busy:false}});
  assert.match(JSON.stringify(tree),/旧预览已过期/);
  assert.doesNotMatch(JSON.stringify(tree),/文件检查通过/);
});
