import assert from 'node:assert/strict';
import test from 'node:test';
import {loadMentionModule as loadRaw, treeNodes} from './frontend_file_mentions_harness.mjs';

const loadMentionModule=(name,overrides={})=>loadRaw(name,{'./DraftRequirementsBrief':{DraftRequirementsBrief:'Brief'},'./PaperSetupOptions':{PaperSetupOptions:'PaperSetupOptions'},'./usePaperSetup':{usePaperSetup:()=>({values:{},blocked:[],delivery:{mode:'separate'}})},'./BatchManifestSection':{BatchManifestSection:'Batch'},'./PaperListContext':{usePaperListContext:()=>null},'../../components/WorkbenchSelect':{WorkbenchSelect:'WorkbenchSelect'},...overrides});

const react = {useState: init => [typeof init === 'function' ? init() : init, () => {}], useRef: init => ({current: init}), useEffect() {}};

test('draft guidance hides total score and submits four fields without score', () => {
  let sent;
  const draft = {enabled: true, busy: false, error: '', paper: {spec: {scoring_intent: null}, content: null},
    generate: values => { sent = values; return Promise.resolve(true); }};
  const {DraftGuidanceCard} = loadMentionModule('DraftGuidanceCard', {
    react,
    './GuidanceFields': {GuidanceFields: 'Fields'},
    './SelectedScopeTree': {SelectedScopeTree: 'ScopeTree'},
  });
  const selection = {selection_hash: 'frozen', textbooks: [{material_id: 'a', title: 'Book A', node_ids: ['x'], selected_units: []}], allowed_leaf_ids: ['a:x']};
  const snapshot = {curriculum_selection: selection, spec: {}, guidance: {known_values: {title: 'T', region_label: '北京市', duration_minutes: 60, purpose: 'formal'}}};
  const tree = DraftGuidanceCard({snapshot, draft, onEditTextbook() {}, onGenerated() {}});
  assert.equal(treeNodes(tree, 'Fields')[0].props.draft, true);
  const generate = treeNodes(tree, 'button').find(node => String(node.props.children).includes('生成试卷初稿'));
  assert.ok(generate, 'has generate button');
  assert.equal(generate.props.disabled, false);
  generate.props.onClick();
  assert.equal(sent.material_id, 'a');
  assert.equal(sent.curriculum_selection_hash, 'frozen');
  assert.equal('total_score_x100' in sent, false);
});

test('draft guidance offers enable entry before generation', () => {
  let enabled = false;
  const draft = {enabled: false, busy: false, error: '', paper: null,
    enable: () => { enabled = true; return Promise.resolve(true); }};
  const {DraftGuidanceCard} = loadMentionModule('DraftGuidanceCard', {
    react,
    './GuidanceFields': {GuidanceFields: 'Fields'},
    './SelectedScopeTree': {SelectedScopeTree: 'ScopeTree'},
  });
  const snapshot = {curriculum_selection: null, spec: {}, guidance: {known_values: {}}};
  const tree = DraftGuidanceCard({snapshot, draft, onEditTextbook() {}, onGenerated() {}});
  const button = treeNodes(tree, 'button').find(node => String(node.props.children).includes('使用先初稿流程'));
  assert.ok(button);
  button.props.onClick();
  assert.equal(enabled, true);
});

test('GuidanceFields draft hides total score field', () => {
  const {GuidanceFields} = loadMentionModule('GuidanceFields', {
    react,
    './ConversationRegionField': {ConversationRegionField: ({onChange}) => ({type: 'input', props: {onChange}})},
  });
  const values = {title: '', region: '', scope: '', duration_minutes: '', total_score: '', purpose: ''};
  const tree = GuidanceFields({values, update() {}, draft: true});
  const labels = treeNodes(tree, 'input').map(node => node.props['aria-label']);
  assert.ok(!labels.includes('总分（分）'));
  assert.ok(labels.includes('试卷标题'));
});

test('late reference facts hydrate untouched fields without overwriting teacher edits', () => {
  const {mergeDraftGuidanceValues} = loadMentionModule('DraftGuidanceCard', {react, './GuidanceFields': {GuidanceFields:'Fields'}, './SelectedScopeTree': {SelectedScopeTree:'Tree'}});
  const current={title:'老师的新标题',duration_minutes:'',region:'陕西省宝鸡市',purpose:'review',scope:'',total_score:''};
  const next={...current,title:'原卷标题',duration_minutes:'90',region:'',total_score:'100'};
  const result=mergeDraftGuidanceValues(current,next,new Set(['title','region']));
  assert.equal(result.title,'老师的新标题');assert.equal(result.region,'陕西省宝鸡市');
  assert.equal(result.duration_minutes,'90');
});

test('unresolved reference question count requires an explicit choice before generation', () => {
  const {DraftGuidanceCard}=loadMentionModule('DraftGuidanceCard',{react,'./GuidanceFields':{GuidanceFields:'Fields'},'./SelectedScopeTree':{SelectedScopeTree:'ScopeTree'},'../../components/WorkbenchSelect':{WorkbenchSelect:'WorkbenchSelect'}});
  const snapshot = {session_id:'s',curriculum_selection:{textbooks:[{material_id:'m',selected_units:[],node_ids:[]}],allowed_leaf_ids:[]},
    structure:{unresolved:[{field:'q30.kind',reason:'第30题正文缺失，无法确定题型'}]},
    guidance:{known_values:{title:'试卷',region:{province_code:'320000',city_code:'320100'},duration_minutes:120,purpose:'formal'}}};
  const tree=DraftGuidanceCard({snapshot,draft:{enabled:true,readOnly:false,busy:false,paper:{spec:{}}},onEditTextbook(){},onGenerated(){}});
  const button=treeNodes(tree,'button').find(n=>String(n.props.children).includes('生成试卷初稿'));
  assert.equal(button.props.disabled,true);
  assert.ok(treeNodes(tree,'WorkbenchSelect').some(n=>n.props.ariaLabel==='参考卷题量处理'));
});

test('blank layout template is an explicit choice distinct from source question counts', () => {
  const {DraftGuidanceCard}=loadMentionModule('DraftGuidanceCard',{react,'./GuidanceFields':{GuidanceFields:'Fields'},'./SelectedScopeTree':{SelectedScopeTree:'ScopeTree'},'../../components/WorkbenchSelect':{WorkbenchSelect:'WorkbenchSelect'}});
  const snapshot={session_id:'blank',curriculum_selection:{textbooks:[],allowed_leaf_ids:[]},guidance:{known_values:{}}};
  const tree=DraftGuidanceCard({snapshot,draft:{enabled:true,readOnly:false,busy:false,paper:null},onEditTextbook(){},onGenerated(){}});
  const select=treeNodes(tree,'WorkbenchSelect').find(n=>n.props.ariaLabel==='参考文件用途');
  assert.ok(select);
  assert.ok(select.props.options.some(o=>o.value==='layout_only'));
  assert.equal(select.props.value,'questions');
});
