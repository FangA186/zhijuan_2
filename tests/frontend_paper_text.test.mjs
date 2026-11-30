import assert from 'node:assert/strict';
import test from 'node:test';
import {loadMentionModule} from './frontend_file_mentions_harness.mjs';
const {paperTextBlocks}=loadMentionModule('PaperText');
test('pipe table with or without separator keeps editable cells',()=>{
 const a=paperTextBlocks('说明\n| 时间 | 表现 |\n| --- | --- |\n| 后来 | __ |');
 assert.equal(a[0].kind,'text');assert.deepEqual(a[1].rows,[['时间','表现'],['后来','__']]);
 assert.deepEqual(paperTextBlocks('| A | B |\n| x\\|y | z |')[0].rows[1],['x|y','z']);
});
test('malformed table remains text rather than dropping cells',()=>{
 assert.equal(paperTextBlocks('| A | B |\n| C |')[0].kind,'text');
});
