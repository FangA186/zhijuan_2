import test from 'node:test';
import assert from 'node:assert/strict';
import { setupHarness } from './frontend_setup_harness.mjs';

function clock(t) {
  const set = globalThis.setTimeout, clear = globalThis.clearTimeout;
  const tasks = new Map(); let id = 0;
  globalThis.setTimeout = (fn, ms) => { tasks.set(++id, { fn, ms }); return id; };
  globalThis.clearTimeout = key => tasks.delete(key);
  t.after(() => { globalThis.setTimeout = set; globalThis.clearTimeout = clear; });
  return { tasks, async tick(h) { const due = [...tasks.values()]; tasks.clear(); for (const task of due) await task.fn(); await h.settle(); } };
}
function planner(api) {
  return setupHarness('pages/foolproof-setup/usePlanner.ts', 'usePlanner', { '../../lib/api': { api } }, {
    spec: { revision: 1 }, setPreview() {}, setPreviewSpec() {},
  });
}
const job = (status, version = 1) => ({ job_id: 'job', status, version });

test('historical terminal jobs and missing jobs are read once, then polling stops', async t => {
  const c = clock(t);
  for (const status of ['COMPLETED', 'FAILED', 'CANCELLED', null]) {
    let reads = 0;
    const h = planner({ async getPlanning() { reads++; return status ? job(status) : null; } });
    await h.settle(); await c.tick(h);
    assert.equal(reads, 1); assert.equal(c.tasks.size, 0);
  }
});
test('active jobs keep polling and stop on completion', async t => {
  const c = clock(t); let reads = 0;
  const h = planner({ async getPlanning() { return job(++reads === 1 ? 'RUNNING' : 'COMPLETED', reads); } });
  await h.settle(); assert.equal(c.tasks.size, 1);
  await c.tick(h); assert.equal(reads, 2); assert.equal(c.tasks.size, 0);
});
test('a new explicit planning start resumes polling after a previous terminal job', async t => {
  const c = clock(t); let status = 'COMPLETED', reads = 0, starts = 0;
  const h = planner({ async getPlanning() { reads++; return job(status); }, async startPlanning() { starts++; status = 'QUEUED'; return job(status); } });
  await h.settle(); assert.equal(c.tasks.size, 0);
  await h.render().beginPlanning({ revision: 2 }); await h.settle();
  assert.equal(starts, 1); assert.equal(reads, 2); assert.equal(c.tasks.size, 1);
  status = 'COMPLETED'; await c.tick(h); assert.equal(c.tasks.size, 0);
});
test('read failures back off and stop after five attempts without starting AI', async t => {
  const c = clock(t); let reads = 0;
  const h = planner({ async getPlanning() { reads++; throw Error('offline'); }, async startPlanning() { assert.fail('read-only recovery must not start AI'); } });
  await h.settle(); assert.equal([...c.tasks.values()][0].ms, 3000);
  for (let i = 0; i < 5; i++) await c.tick(h);
  assert.equal(reads, 5); assert.equal(c.tasks.size, 0);
  assert.match(h.render().planningError, /暂停查询/);
  assert.equal(h.render().planningBusy, true, 'unknown task state must not permit a new paid start');
});
test('a late response from a previous polling cycle cannot replace a newly started job', async t => {
  const c = clock(t); let resolve, reads = 0;
  const h = planner({ getPlanning() { reads++; return reads === 1 ? new Promise(r => { resolve = r; }) : Promise.resolve(job('RUNNING', 2)); }, async startPlanning() { return job('QUEUED', 2); } });
  await h.settle(); await h.render().beginPlanning({ revision: 2 }); await h.settle();
  resolve(job('COMPLETED', 1)); await Promise.resolve();
  assert.equal(h.render().planning.status, 'RUNNING'); assert.equal(c.tasks.size, 1);
});
