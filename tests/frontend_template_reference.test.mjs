import test from 'node:test';
import assert from 'node:assert/strict';
import { canonicalTemplateReference } from '../apps/web/src/lib/templateReference.ts';

test('spec wire carries immutable reference fields without UI confirmation flags', () => {
  const source = { template_id: 'template', template_version: 4, structure_version: 4,
    confirmation_id: 'confirmed', target_region: { province_code: '310000', city_code: '310100' },
    acknowledge_region_difference: false, source_completeness_acknowledged: true, curriculum: {} };
  assert.deepEqual(Object.keys(canonicalTemplateReference(source)).sort(),
    ['template_id', 'template_version', 'structure_version', 'confirmation_id', 'target_region'].sort());
  assert.equal(source.source_completeness_acknowledged, true);
  assert.equal(canonicalTemplateReference(source).template_version, 4);
  assert.equal(canonicalTemplateReference(null), null);
});
