import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const exports = {};
const source = readFileSync(new URL('../apps/web/src/pages/conversation/messageSteps.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
} }).outputText;
new Function('require', 'exports', code)(name => name === './attachmentStatus'
  ? { attachmentStatus: () => '结构提取失败' } : { referenceLayoutStatus: () => '版式待核对' }, exports);

test('failed upload reports saved-source state without fabricated analysis or requirement checks', () => {
  const steps = exports.buildMessageSteps({ files: [{ kind: 'original', name: 'source.pdf', status: 'READY' }],
    structure: null, guidance: { stage: 'blocked' }, task: { status: 'FAILED' } }, 'last', 'last');
  assert.equal(steps.length, 1);
  assert.equal(steps[0].details, '结构提取失败');
  assert.doesNotMatch(JSON.stringify(steps), /已结合教师配置|0 个大题|完成分析/);
  assert.deepEqual(exports.buildMessageSteps({}, 'old', 'last'), []);
});
test('state disclosure never uses a success title or checkmark for unverified steps', () => {
  const source = readFileSync(new URL('../apps/web/src/pages/conversation/ConversationAgentSteps.tsx', import.meta.url), 'utf8');
  assert.match(source, /当前处理状态/);
  assert.doesNotMatch(source, /已完成分析|CheckCircle2|个执行步骤/);
});
