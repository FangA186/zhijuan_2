import test from 'node:test';
import assert from 'node:assert/strict';
import { canonicalSections } from '../apps/web/src/lib/scoring.ts';

test('confirmed uneven material group preserves original section identity and every item score', () => {
  const section = { id: 'sec_1', title: '古诗文阅读', question_type: 'material_group', count: 4,
    item_scores_x100: [100, 200, 100, 200], score_each_x100: 100, total_score_x100: 600, topics: [] };
  assert.deepEqual(canonicalSections([section], true), [section]);
  assert.equal(canonicalSections([section]).length, 4, 'legacy unbound behavior remains explicit');
  assert.throws(() => canonicalSections([section, section], true), /编号重复/);
  assert.throws(() => canonicalSections([{ ...section, total_score_x100: 500 }], true), /之和/);
});
