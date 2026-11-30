import { after, test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const rootDir = join(dirname(fileURLToPath(import.meta.url)), '..');
const webRoot = join(rootDir, 'apps/web');
const requireWeb = createRequire(join(webRoot, 'package.json'));
const { createServer } = await import(requireWeb.resolve('vite'));
const React = requireWeb('react');
const { renderToStaticMarkup } = requireWeb('react-dom/server');
const vite = await createServer({ root: webRoot, server: { middlewareMode: true, hmr: false }, appType: 'custom' });
after(() => vite.close());

const { makeStudentPrintCandidates, buildIsolatedPrintHtml, printIsolatedElement, attemptIsolatedPrint } = await vite.ssrLoadModule('/src/lib/printIsolation.ts');
const { ExportPreview } = await vite.ssrLoadModule('/src/components/ExportPreview.tsx');
const { ExamPaperPrintView } = await vite.ssrLoadModule('/src/pages/exam-paper/ExamPaperPrintView.tsx');
const { candidateHasAssets } = await vite.ssrLoadModule('/src/components/exportSupport.ts');
const { ExamEditorQuestionList } = await vite.ssrLoadModule('/src/pages/exam-editor/ExamEditorQuestionList.tsx');
const render = (component, props) => renderToStaticMarkup(React.createElement(component, props));

const candidate = () => ({
  public: { local_id: 'mg_reading', kind: 'material_group', prompt: [{ type: 'text', text: '共享材料题面' }],
    options: [], children: [{ local_id: 'child_1', kind: 'short_answer', prompt: [{ type: 'text', text: '子题题面' }],
      options: [], children: [], score_x100: 300, material_ids: [], answer_space_lines: 2 }],
    score_x100: 0, material_ids: [], answer_space_lines: 0 },
  private: { answers: [{ local_question_id: 'child_1', answer_text: 'PRIVATE_REFERENCE_ANSWER',
    solution: [{ type: 'text', text: 'PRIVATE_EXPLANATION' }], rubric: [{ description: 'PRIVATE_RUBRIC' }] }] },
});

test('student print candidates use the public projection and carry no private answer payload', () => {
  const [projected] = makeStudentPrintCandidates([candidate()]);
  assert.deepEqual(projected.private.answers, []);
  assert.equal(projected.public.children[0].local_id, 'child_1');
  assert.doesNotMatch(JSON.stringify(projected), /PRIVATE_REFERENCE_ANSWER|PRIVATE_EXPLANATION|PRIVATE_RUBRIC/);
});

test('public projection removes unexpected private keys at every level and preserves section and child order', () => {
  const source = candidate();
  source.edit_revision = 'PRIVATE_REVISION';
  source.public.private = 'PRIVATE_ROOT';
  source.public.prompt[0].answer = 'PRIVATE_BLOCK';
  const child = source.public.children[0];
  Object.assign(child, { order: 7, section_id: 'reading', section_title: '阅读', section_order: 2,
    template_slot_id: 'reading-7', material_group_id: 'mg_reading', private: 'PRIVATE_CHILD' });
  child.options = [{ id: 'opt_A', content: [{ type: 'text', text: '公开选项', answer: 'PRIVATE_OPTION_BLOCK' }],
    answer: 'PRIVATE_OPTION' }];
  const [projected] = makeStudentPrintCandidates([source]);
  assert.doesNotMatch(JSON.stringify(projected), /PRIVATE_/);
  assert.equal(projected.public.children[0].order, 7);
  assert.equal(projected.public.children[0].material_group_id, 'mg_reading');
  assert.equal(projected.public.children[0].section_id, 'reading');
  projected.public.children[0].options[0].content[0].text = 'changed';
  assert.equal(child.options[0].content[0].text, '公开选项');
});

test('canonical teacher solution assets trigger the shared print gate', () => {
  const source = candidate();
  source.private.answers[0].solution = [{ type: 'asset', asset_id: 'a'.repeat(64), alt: '答案图' }];
  assert.equal(candidateHasAssets(source), true);
});

test('missing checks never display a PASS or ready badge in the editor list', () => {
  const html = render(ExamEditorQuestionList, { spec: { sections: [] }, candidates: [candidate()],
    validationRecords: {}, currentId: 'mg_reading', onSelect: () => {} });
  assert.doesNotMatch(html, /已就绪/);
  assert.match(html, /检查未知或已失效/);
});

test('student preview tree contains no answer while teacher preview retains it', () => {
  const leaf = { public: { local_id: 'q1', kind: 'short_answer', prompt: [{ type: 'text', text: '题面内容' }],
    options: [], children: [], score_x100: 300, material_ids: [], answer_space_lines: 2 },
    private: { answers: [{ local_question_id: 'q1', answer_text: 'PRIVATE_REFERENCE_ANSWER',
      explanation: [{ type: 'text', text: 'PRIVATE_EXPLANATION' }], scoring_rubric: [{ criterion: 'PRIVATE_RUBRIC' }] }] } };
  const props = { spec: { title: '隔离测试卷', total_score_x100: 300, duration_minutes: 30, sections: [] }, candidates: [leaf] };
  const student = render(ExportPreview, { ...props, exportType: 'student_pdf' });
  const teacher = render(ExportPreview, { ...props, exportType: 'teacher_pdf' });
  assert.match(student, /data-exam-print-root="export"/);
  assert.match(student, /题面内容/);
  assert.doesNotMatch(student, /PRIVATE_REFERENCE_ANSWER|PRIVATE_EXPLANATION|PRIVATE_RUBRIC/);
  assert.match(teacher, /PRIVATE_REFERENCE_ANSWER/);
});

test('direct student paper root also receives only projected candidates', () => {
  const leaf = { public: { local_id: 'q1', kind: 'single_choice', prompt: [{ type: 'text', text: '学生题面' }],
    options: [], children: [], score_x100: 300, material_ids: [], answer_space_lines: 0 },
    private: { answers: [{ local_question_id: 'q1', answer_text: 'PRIVATE_DIRECT_ANSWER' }] } };
  const emptySectionProps = { multipleChoicePartialScoreX100: 0, singleChoiceQuestions: [leaf], multipleChoiceQuestions: [],
    fillBlankQuestions: [], solutionQuestions: [], singleChoiceTotal: 3, multipleChoiceTotal: 0, fillBlankTotal: 0,
    solutionTotal: 0, viewMode: 'student', checkLabel: () => 'PRIVATE_CHECK_STATUS', getSafeAnswerText: () => '' };
  const html = render(ExamPaperPrintView, { spec: { title: '直接打印', total_score_x100: 300, duration_minutes: 30,
    grade_label: '高一', subject_label: '语文', sections: [] }, candidates: [leaf], viewMode: 'student',
    onViewModeChange: () => {}, onPrint: () => {}, paperTitle: '直接打印', onPaperTitleChange: () => {},
    totalScore: '3', isExportOpen: false, onExportOpenChange: () => {}, sectionProps: emptySectionProps });
  assert.match(html, /data-exam-print-root="paper"/);
  assert.match(html, /学生题面/);
  assert.doesNotMatch(html, /PRIVATE_DIRECT_ANSWER|PRIVATE_CHECK_STATUS/);
  assert.match(html, /本地草稿/);
  assert.doesNotMatch(html, /第\s*1\s*页|全卷完/);
});

test('isolated print document serializes only the chosen root and rejects a missing root', async () => {
  const documentRef = { baseURI: 'https://local.test/app/', querySelectorAll: () => [] };
  const root = { outerHTML: '<section>ONLY_SELECTED_PAPER</section>', ownerDocument: documentRef,
    querySelectorAll: () => [], cloneNode: () => ({ outerHTML: '<section>ONLY_SELECTED_PAPER</section>',
      ownerDocument: documentRef, querySelectorAll: () => [] }) };
  const html = buildIsolatedPrintHtml(root, { title: '打印 & 草稿', paperSize: 'A3', fontSizePt: 12, documentRef });
  assert.match(html, /<title>打印 &amp; 草稿<\/title>/);
  assert.match(html, /@page\{size:A3 portrait/);
  assert.match(html, /ONLY_SELECTED_PAPER/);
  assert.doesNotMatch(html, /BACKGROUND_APP|PRIVATE_REFERENCE_ANSWER/);
  await assert.rejects(printIsolatedElement(null, { title: 'missing', documentRef }), /找不到可打印的试卷内容/);
});

test('blocked or unavailable print windows never fall back to printing the app page', async () => {
  let queried = false;
  const blockedDoc = { querySelector: () => { queried = true; throw new Error('should not query'); } };
  assert.equal(await attemptIsolatedPrint('#paper', { title: 'asset paper' }, '含图试卷暂不支持打印', blockedDoc), '含图试卷暂不支持打印');
  assert.equal(queried, false);
  const frame = { style: {}, setAttribute() {}, remove() {}, contentDocument: null, contentWindow: null };
  const brokenDoc = { body: { appendChild() {} }, createElement: () => frame, baseURI: 'https://local.test/' };
  await assert.rejects(printIsolatedElement({ ownerDocument: brokenDoc }, { title: 'no frame', documentRef: brokenDoc }), /隔离打印窗口/);
});

test('isolated frame waits for its styles and fonts before invoking print', async () => {
  const events = [];
  const sourceDoc = { baseURI: 'https://local.test/', querySelectorAll: () => [] };
  const cssLink = { sheet: null, addEventListener(name, callback) { this[name] = callback; } };
  const frameDoc = { ...sourceDoc, querySelectorAll: selector => selector.includes('stylesheet') ? [cssLink] : [],
    fonts: { ready: Promise.resolve() }, open() {},
    write(html) { assert.match(html, /ONLY_THIS_PAPER/); events.push('write'); }, close() { events.push('close'); } };
  const frameWindow = { addEventListener() {}, focus() {}, print() { events.push('print'); } };
  const frame = { title: '', style: {}, setAttribute() {}, remove() {}, contentDocument: frameDoc, contentWindow: frameWindow };
  const documentRef = { ...sourceDoc, body: { appendChild() {} }, createElement: () => frame };
  const root = { outerHTML: '<section>ONLY_THIS_PAPER</section>', ownerDocument: sourceDoc,
    querySelectorAll: () => [], cloneNode: () => ({ outerHTML: '<section>ONLY_THIS_PAPER</section>',
      ownerDocument: sourceDoc, querySelectorAll: () => [] }) };
  const pending = printIsolatedElement(root, { title: 'safe', documentRef });
  queueMicrotask(() => { cssLink.sheet = {}; events.push('css-ready'); cssLink.load(); });
  await pending;
  assert.deepEqual(events, ['write', 'close', 'css-ready', 'print']);
});

test('stylesheet failures, font failures and bounded font waits stop printing and remove the frame', async t => {
  const nativeTimer = globalThis.setTimeout;
  t.mock.method(globalThis, 'setTimeout', callback => nativeTimer(callback, 5));
  for (const failure of ['stylesheet', 'font-error', 'font-timeout']) {
    let printed = false;
    let removed = false;
    const link = { sheet: null, addEventListener(name, callback) { if (name === 'error') queueMicrotask(callback); } };
    const sourceDoc = { baseURI: 'https://local.test/', querySelectorAll: () => [] };
    const frameDoc = { ...sourceDoc, open() {}, write() {}, close() {},
      querySelectorAll: () => failure === 'stylesheet' ? [link] : [],
      fonts: { ready: failure === 'font-timeout' ? new Promise(() => {}) : Promise.resolve(),
        *[Symbol.iterator]() { if (failure === 'font-error') yield { status: 'error' }; } } };
    const frame = { style: {}, setAttribute() {}, remove() { removed = true; }, contentDocument: frameDoc,
      contentWindow: { print() { printed = true; }, focus() {}, addEventListener() {} } };
    const documentRef = { ...sourceDoc, body: { appendChild() {} }, createElement: () => frame };
    const root = { outerHTML: '<section>paper</section>', ownerDocument: sourceDoc, querySelectorAll: () => [],
      cloneNode: () => ({ outerHTML: '<section>paper</section>', ownerDocument: sourceDoc, querySelectorAll: () => [] }) };
    await assert.rejects(printIsolatedElement(root, { title: failure, documentRef }), /加载失败|加载超时/);
    assert.equal(printed, false);
    assert.equal(removed, true);
  }
});
