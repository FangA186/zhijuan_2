import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const { reconcileUploadPurposes: reconcile, uploadPurposeReason: reason, freezeUploadPurpose: freeze } = loadMentionModule('uploadPurposeSelection');
const pdf = { name: 'paper.pdf' }, doc = { name: 'other.docx' }, png = { name: 'scope.png' }, jpg = { name: 'page.jpg' };
test('mixed defaults select first document even at nonzero original index; pure images remain pages', () => {
  const choices = reconcile([png, pdf, doc], new Map());
  assert.equal(choices.get(pdf).purpose, 'template');
  assert.equal(choices.get(png).purpose, 'supplementary');
  assert.equal(choices.get(doc).purpose, 'supplementary');
  assert.equal(reason([png, pdf, doc], [1]), '');
  assert.deepEqual([...reconcile([png, jpg], new Map()).values()].map(x => x.purpose), ['template', 'template']);
});
test('identity survives reorder/removal and explicit choices are never silently reset', () => {
  let choices = reconcile([png], new Map());
  choices = reconcile([png, pdf], choices);
  assert.equal(choices.get(png).purpose, 'supplementary');
  choices.set(png, { purpose: 'template', explicit: true });
  choices.set(pdf, { purpose: 'supplementary', explicit: true });
  choices = reconcile([pdf, png], choices);
  assert.equal(choices.get(png).purpose, 'template');
  choices = reconcile([pdf], choices);
  assert.equal(choices.get(pdf).purpose, 'supplementary');
  assert.match(reason([pdf], []), /请至少选择一份参考卷/);
});
test('primary groups remain strict and purpose snapshot does not alias editable index arrays', () => {
  assert.match(reason([pdf, png], [0, 1]), /仅支持/);
  for (const indexes of [[true], [-1], [2], [0, 0]]) assert.ok(reason([pdf, png], indexes));
  const indexes = [1]; const frozen = freeze([png, pdf], { structure_upload_indexes: indexes });
  indexes[0] = 0; assert.deepEqual(frozen.structure_upload_indexes, [1]);
  assert.deepEqual(freeze([], { structure_upload_indexes: [] }), {});
  assert.throws(() => freeze([], { structure_upload_indexes: [0] }));
  assert.deepEqual(freeze([pdf, png]), {}); // Strict legacy caller remains untouched.
  assert.throws(() => freeze([pdf], { structure_upload_indexes: [] }));
});

test('instruction documents never become the reference paper when an exam paper exists', () => {
  const paper = { name: '长郡中学2026-2027学年高二上学期开学语文试题_解析版_(1).docx' };
  const brief = { name: '试卷说明.docx' };
  for (const order of [[brief, paper], [paper, brief]]) {
    const choices = reconcile(order, new Map());
    assert.equal(choices.get(paper).purpose, 'template');
    assert.equal(choices.get(brief).purpose, 'supplementary');
  }
  const exam = { name: '2026年云南省初中学业水平考试试卷.pdf' };
  const outline = { name: '考试大纲与命题要求.docx' };
  assert.equal(reconcile([outline, exam], new Map()).get(exam).purpose, 'template');
  assert.equal(reconcile([brief], new Map()).get(brief).purpose, 'template');
});

test('approved web supplement keeps its purpose when the teacher adds an untitled reference later', () => {
  const web = {name:'公开资料-政策通知.docx'}, paper = {name:'语文.pdf'};
  const choices = reconcile([web,paper],new Map([[web,{purpose:'supplementary',explicit:true}]]));
  assert.equal(choices.get(web).purpose,'supplementary');
  assert.equal(choices.get(paper).purpose,'template');
});
