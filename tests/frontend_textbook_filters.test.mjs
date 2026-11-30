import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const { filterTextbooks, gradeKey, gradeOptions } = loadMentionModule('textbookFilters');
const book = (id,title,stage,grade,edition,term,subject) => ({id,title,dims:{zxxxd:{name:stage},...(grade?{zxxnj:{name:grade}}:{}),zxxbb:{name:edition},zxxcc:{name:term},zxxxk:{name:subject}}});
const items=[book('a','高中语文统编版选择性必修 上册','高中','','统编版','选择性必修 上册','语文'), book('b','高中数学人教版高二 下册','高中','高二','人教版','下册','数学'),book('c','初中语文统编版八年级上册','初中','八年级','统编版','上册','语文')];
test('partial keywords can match title and attributes in any order',()=>{
  assert.deepEqual(filterTextbooks(items,'上册 语文 统编', '', '').map(x=>x.id),['a','c']);
  assert.deepEqual(filterTextbooks(items,'高二 数学', '', '').map(x=>x.id),['b']);
  assert.deepEqual(filterTextbooks(items,'数学 高二', '', '').map(x=>x.id),['b']);
  assert.equal(filterTextbooks(items,'语文 高二', '', '').length,0);
});
test('grade and edition intersect and unlabelled grade is retained explicitly',()=>{
  const highUnknown=gradeKey(items[0]);
  assert.ok(gradeOptions(items).some(([key,label])=>key===highUnknown && label==='高中 · 未标年级'));
  assert.deepEqual(filterTextbooks(items,'语文',highUnknown,'统编版').map(x=>x.id),['a']);
  assert.equal(filterTextbooks(items,'语文',highUnknown,'人教版').length,0);
});

test('subject intersects grade, edition and search without guessing unknown metadata', () => {
  const grade=gradeKey(items[0]);
  assert.deepEqual(filterTextbooks(items,'上册',grade,'统编版','语文').map(x=>x.id),['a']);
  assert.deepEqual(filterTextbooks(items,'上册',grade,'统编版','数学'),[]);
  const unlabelled={id:'d',title:'教材',dims:{}};
  assert.deepEqual(filterTextbooks([unlabelled],'','','','未标学科').map(x=>x.id),['d']);
});
