import test from 'node:test';
import assert from 'node:assert/strict';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';
const catalog = { data_version: '2023', provinces: [
  { code: '360000', name: '江西省', cities: [{ code: '361100', name: '上饶市' }] },
  { code: '340000', name: '安徽省', cities: [{ code: '340100', name: '合肥市' }] },
] };
const { resolveRegionLabel } = loadMentionModule('regionSelection');
test('full city labels hydrate trusted selections; province-only and unknown labels cannot be complete', () => {
  assert.deepEqual(resolveRegionLabel(catalog, '江西省上饶市'), { province: '360000', city: '361100' });
  assert.deepEqual(resolveRegionLabel(catalog, '江西省'), { province: '360000', city: '' });
  assert.deepEqual(resolveRegionLabel(catalog, '不存在'), { province: '', city: '' });
});
function harness(api, initial = '') {
  const changes = [];
  const props = { value: initial, onChange(value) { changes.push(value); props.value = value; } };
  let slots = [], cursor = 0, effects = [];
  const react = {
    useState(init) { const i = cursor++; if (!(i in slots)) slots[i] = typeof init === 'function' ? init() : init;
      return [slots[i], next => { slots[i] = typeof next === 'function' ? next(slots[i]) : next; }]; },
    useEffect(fn, deps) { const i = cursor++; if (!slots[i] || deps.some((x,j) => x !== slots[i].deps[j])) {
      slots[i]?.cleanup?.(); const state = { deps }; slots[i] = state; effects.push(() => { state.cleanup = fn(); }); } },
  };
  const { ConversationRegionField } = loadMentionModule('ConversationRegionField', {
    react, '../../lib/api': { api: { getRegions: api } },
    '../foolproof-setup/wizard/RegionSelectors': { RegionPair: 'RegionPair' }, './regionSelection': { resolveRegionLabel },
  });
  const render = () => { cursor = 0; const tree = ConversationRegionField(props); effects.splice(0).forEach(fn => fn()); return tree; };
  const settle = async () => { for (let i = 0; i < 8; i++) { render(); await Promise.resolve(); } return render(); };
  return { render, settle, find: (tree, type) => treeNodes(tree, type)[0], changes, props,
    pair: () => treeNodes(render(), 'RegionPair')[0].props };

}
test('province change clears city and blocks incomplete input; city selection sends the full existing contract label', async () => {
  const h = harness(async () => catalog); await h.settle(); await h.settle();
  assert.equal(h.pair().city, ''); h.pair().onProvince('360000');
  assert.equal(h.props.value, ''); assert.equal(h.pair().province, '360000');
  h.pair().onCity('361100'); assert.equal(h.props.value, '江西省上饶市');
  await h.settle(); h.pair().onProvince('340000');
  assert.equal(h.props.value, ''); assert.equal(h.pair().city, '');
  h.pair().onCity('361100'); assert.equal(h.props.value, ''); // Reject former province's city.
  h.pair().onCity('340100'); assert.equal(h.props.value, '安徽省合肥市');
});
test('existing full region rehydrates and failed catalog loads expose retry', async () => {
  const existing = harness(async () => catalog, '江西省上饶市'); await existing.settle(); await existing.settle();
  assert.equal(existing.pair().province, '360000'); assert.equal(existing.pair().city, '361100');
  let fail = true;
  const h = harness(async () => { if (fail) throw Error('offline'); return catalog; });
  let tree = await h.settle(); assert.match(JSON.stringify(tree), /读取失败/);
  fail = false; h.find(tree, 'button').props.onClick(); await h.settle(); await h.settle();
  assert.equal(h.pair().catalog.data_version, '2023');
});
test('the requirement form renders a region selector instead of a manual province-city text box', () => {
  const { GuidanceFields } = loadMentionModule('GuidanceFields', { './ConversationRegionField': { ConversationRegionField: 'RegionField' } });
  const tree = GuidanceFields({ values: {}, update() {} });
  assert.equal(treeNodes(tree, 'RegionField').length, 1);
  assert.equal(treeNodes(tree, 'input').filter(node => node.props['aria-label'] === '目标省市').length, 0);
});
