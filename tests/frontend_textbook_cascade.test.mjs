import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const { cascadeOptions, changeFilter, filterCatalogue } = loadMentionModule('textbookCascade');
const book=(id,stage,grade,subject,edition,term,version)=>({id,title:id,dims:Object.fromEntries(['zxxxd','zxxnj','zxxxk','zxxbb','zxxcc','zxxxjjc'].map((k,i)=>[k,{name:[stage,grade,subject,edition,term,version][i]}]))});
const items=[book('a','初中','八年级','语文','统编版','上册','新教材'),book('b','初中','八年级','语文','统编版','上册','旧教材'),book('c','高中','','数学','人教A版','必修 第一册','')];
test('all six dimensions intersect without inferring missing year or new-old',()=>{
 assert.deepEqual(filterCatalogue(items,{zxxxd:'初中',zxxnj:'八年级',zxxxk:'语文',zxxbb:'统编版',zxxcc:'上册',zxxxjjc:'新教材'},'').map(x=>x.id),['a']);
 assert.deepEqual(filterCatalogue(items,{zxxxd:'高中',zxxnj:'__missing__',zxxxjjc:'__missing__'},'数学').map(x=>x.id),['c']);
});
test('downstream choices follow upstream and changing stage clears downstream',()=>{
 assert.deepEqual(cascadeOptions(items,{zxxxd:'高中'},1),['__missing__']);
 assert.deepEqual(cascadeOptions(items,{zxxxd:'初中',zxxnj:'八年级'},2),['语文']);
 assert.deepEqual(changeFilter({zxxxd:'初中',zxxnj:'八年级',zxxxk:'语文'},0,'高中'),{zxxxd:'高中',zxxnj:'',zxxxk:'',zxxbb:'',zxxcc:'',zxxxjjc:''});
});
test('multiple source tags in a dimension remain searchable',()=>{
 const multi={...items[0],tag_list:[{tag_dimension_id:'zxxcc',tag_name:'上册'},{tag_dimension_id:'zxxcc',tag_name:'下册'}]};
 assert.equal(filterCatalogue([multi],{zxxcc:'下册'},'').length,1);
});
