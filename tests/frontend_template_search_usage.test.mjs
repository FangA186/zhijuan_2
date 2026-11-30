import test from 'node:test';
import assert from 'node:assert/strict';
import { templateSearchUsage } from '../apps/web/src/pages/foolproof-setup/wizard/templateSearchUsage.ts';

test('actual provider numeric counters are summed without coercing metadata into costs', () => {
  const result = templateSearchUsage({ tool_calls: [
    { usage: { input_tokens: 100, output_tokens: 10, service_tier: 'standard', server_tool_use: { web_search_requests: 1 } } },
    { usage: { input_tokens: 50, output_tokens: 'unknown', cache_read_input_tokens: 0 } },
    { usage: { input_tokens: NaN, output_tokens: -1 } },
  ] });
  assert.equal(result, '输入 token 150 · 输出 token 10 · 缓存读取 token 0');
  assert.equal(templateSearchUsage({}), '');
});
