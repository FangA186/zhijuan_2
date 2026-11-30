import test from 'node:test';
import assert from 'node:assert/strict';
import { blocksNewTemplateSearch, isDefinitiveSearchRejection } from '../apps/web/src/pages/foolproof-setup/wizard/templateSearchStatus.ts';

test('active and unknown search outcomes cannot start another paid search', () => {
  for (const status of ['QUEUED', 'RUNNING', 'RECONCILING', 'UNKNOWN']) {
    assert.equal(blocksNewTemplateSearch(status), true, `${status} must remain blocked`);
  }
});

test('a confirmed terminal search result allows a new round', () => {
  for (const status of ['COMPLETED', 'NO_RESULTS', 'TIMED_OUT', 'FAILED', 'CANCELLED']) {
    assert.equal(blocksNewTemplateSearch(status), false, `${status} is a known result`);
  }
});

test('definitive client rejection is separate from unknown execution outcomes', () => {
  for (const status of [400, 401, 403, 422, 429]) assert.equal(isDefinitiveSearchRejection(status), true);
  for (const status of [408, 500, 502]) assert.equal(isDefinitiveSearchRejection(status), false);
  assert.equal(isDefinitiveSearchRejection(undefined), false);
});

test('only the typed search-not-ready 503 is known to be pre-admission', () => {
  assert.equal(isDefinitiveSearchRejection(503, 'SEARCH_NOT_READY'), true);
  assert.equal(isDefinitiveSearchRejection(503, undefined, '检索提供商尚未配置'), true);
  assert.equal(isDefinitiveSearchRejection(503, undefined, '模板服务暂不可用，请保留当前选择并稍后读取状态'), false);
});
