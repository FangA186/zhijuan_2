import assert from 'node:assert/strict';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const exports = loadMentionModule('guidanceFacts');
const facts = exports.guidanceFacts({ known_values: { title: 'legacy', difficulty_level: 'medium' } }, { values: { title: 'AI title', target_total_score_x100: 8000 } });
assert.equal(facts.title, 'AI title');
assert.equal(facts.total_score, '80');
assert.equal(facts.difficulty_level, '');
assert.equal(exports.guidanceFacts(null, { values: {} }).difficulty_level, '');
assert.equal(exports.guidanceFacts(null, { values: { title: null } }).title, '');
console.log('PASS: material understanding values take priority and unknown fields remain empty');

assert.equal(exports.guidanceFacts({known_values:{title:"old",duration_minutes:120}},{values:{title:null,duration_minutes:null}}).title, "");
assert.equal(exports.guidanceFacts({duration_sources:{conflict:true}},{values:{duration_minutes:150}}).duration_minutes,"150");

const saved=exports.guidanceFacts({known_values:{region_label:'浙江省杭州市'}},{values:{title:'AI',duration_minutes:null}},{title:'Teacher',duration_minutes:90,region:{province_code:'330000',city_code:'330100'}});
assert.equal(saved.title,'Teacher');assert.equal(saved.duration_minutes,'90');assert.equal(saved.region,'浙江省杭州市');

const ratio = {basic:70,medium:20,advanced:10};
const parsed = {values:{difficulty_level:'custom',difficulty_distribution:ratio}};
assert.equal(exports.guidanceFacts(null,{values:{}},undefined,{}).difficulty_level,'');
assert.equal(exports.guidanceFacts(null,parsed,undefined,{}).difficulty_basic,'70');
assert.equal(exports.guidanceFacts(null,parsed,{difficulty_level:'hard'}).difficulty_level,'hard');
