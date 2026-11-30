import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

function loadTsModule(relativePath) {
  const cache = new Map();
  const load = file => {
    const full = ['.ts', '.tsx', ''].map(ext => file + ext).find(existsSync);
    if (!full) throw new Error(`Module not found: ${file}`);
    if (cache.has(full)) return cache.get(full);
    const exports = {};
    cache.set(full, exports);
    const source = readFileSync(full, 'utf8').replace(/\bimport\.meta\b/g, '({ env: {} })');
    const code = ts.transpileModule(source, {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
    }).outputText;
    new Function('require', 'exports', code)(dep => {
      if (dep.startsWith('.')) return load(resolve(dirname(full), dep));
      throw new Error(`Unexpected external dependency: ${dep}`);
    }, exports);
    return exports;
  };
  return load(resolve(relativePath));
}

const api = loadTsModule('apps/web/src/lib/apiPresentations');
const state = loadTsModule('apps/web/src/pages/presentations/presentationState');
const storage = loadTsModule('apps/web/src/pages/presentations/presentationSessionStorage');

function memoryStorage() {
  const map = new Map();
  return {
    getItem: key => (map.has(key) ? map.get(key) : null),
    setItem: (key, value) => map.set(key, String(value)),
    removeItem: key => map.delete(key),
  };
}

test('validatePresentationForm rejects blank topic, oversize inputs, and invalid slide counts', () => {
  const blank = state.validatePresentationForm({ topic: '   ', sourceText: '', slideCount: '8' });
  assert.equal(blank.valid, false);
  assert.match(blank.fieldErrors.topic, /主题/);

  const longTopic = state.validatePresentationForm({ topic: 'a'.repeat(501), sourceText: '', slideCount: '8' });
  assert.equal(longTopic.valid, false);
  assert.match(longTopic.fieldErrors.topic, /500/);

  const longSource = state.validatePresentationForm({ topic: '有效主题', sourceText: 'x'.repeat(50001), slideCount: '8' });
  assert.equal(longSource.valid, false);
  assert.match(longSource.fieldErrors.source_text, /50000/);

  for (const badSlides of ['0', '41', '6.5', '-2', 'abc', '']) {
    const res = state.validatePresentationForm({ topic: '有效主题', sourceText: '', slideCount: badSlides });
    assert.equal(res.valid, false, `expected ${badSlides} to fail`);
    assert.match(res.fieldErrors.slide_count, /1 至 40/);
  }
});

test('validatePresentationForm accepts 1 slide, 40 slides, empty sourceText, and strict payload keys', () => {
  const min = state.validatePresentationForm({ topic: '  一季度交付回顾  ', sourceText: '', slideCount: '1' });
  assert.equal(min.valid, true);
  assert.deepEqual(min.payload, {
    topic: '一季度交付回顾',
    source_text: '',
    slide_count: 1,
    authorize_model: true,
  });
  assert.equal(typeof min.payload.slide_count, 'number');
  assert.deepEqual(Object.keys(min.payload).sort(), ['authorize_model', 'slide_count', 'source_text', 'topic']);

  const max = state.validatePresentationForm({ topic: 't'.repeat(500), sourceText: '  正文  ', slideCount: '40' });
  assert.equal(max.valid, true);
  assert.equal(max.payload.slide_count, 40);
  assert.equal(max.payload.source_text, '正文');
});

test('resolvePresentationDownloadUrl targets API origin without duplicating /v1', () => {
  const resolved = api.resolvePresentationDownloadUrl(
    { job_id: '11111111-1111-1111-1111-111111111111', download_url: '/v1/presentations/jobs/11111111-1111-1111-1111-111111111111/file' },
    'http://localhost:8000/v1',
  );
  assert.equal(resolved, 'http://localhost:8000/v1/presentations/jobs/11111111-1111-1111-1111-111111111111/file');
  assert.equal(api.extractPresentationFilename('attachment; filename="demo.pptx"', 'j1'), 'demo.pptx');
  assert.equal(api.extractPresentationFilename(null, 'j1'), 'presentation-j1.pptx');
});

test('createPresentationJob sends Idempotency-Key and surfaces public errors on 409/422', async () => {
  const calls = [];
  const fetchImpl = async (url, init) => {
    calls.push({ url, init });
    if (calls.length === 1) {
      return new Response(JSON.stringify({
        job_id: 'job-1', status: 'QUEUED', created_at: '2026-11-23T00:00:00Z',
        updated_at: '2026-11-23T00:00:00Z', skill_commit: 'abc',
      }), { status: 202, headers: { 'Content-Type': 'application/json' } });
    }
    return new Response(JSON.stringify({
      error: {
        schema_version: 1, id: 'e1', code: 'VALIDATION_ERROR', category: 'validation',
        title: '输入无效', message: '部分填写内容需要调整。',
        field_errors: [{ field: 'slide_count', code: 'less_than_equal', message: '页数不能超过 40' }],
        actions: [], retryable: false, trace_id: 't1', explanation_source: 'fallback',
      },
    }), { status: 422, headers: { 'Content-Type': 'application/json' } });
  };

  const payload = { topic: '季度总结', source_text: '', slide_count: 6, authorize_model: true };
  const job = await api.createPresentationJob(payload, 'idem-key-1', { fetchImpl, baseUrl: 'http://localhost:8000/v1' });
  assert.equal(job.job_id, 'job-1');
  assert.equal(calls[0].url, 'http://localhost:8000/v1/presentations/jobs');
  assert.equal(calls[0].init.headers['Idempotency-Key'], 'idem-key-1');
  assert.equal(calls[0].init.headers['Content-Type'], 'application/json');

  await assert.rejects(
    api.createPresentationJob(payload, 'idem-key-2', { fetchImpl, baseUrl: 'http://localhost:8000/v1' }),
    err => err instanceof api.PresentationApiError && err.status === 422 && err.publicError.field_errors.length === 1,
  );
});

test('downloadPresentationFile refuses HTTP 409 JSON and returns non-empty PPTX blob on 200', async () => {
  const errFetch = async () => new Response(
    JSON.stringify({ error: { schema_version: 1, id: 'e2', code: 'HTTP_409', category: 'conflict',
      title: '冲突', message: '演示文件校验失败', field_errors: [], actions: [],
      retryable: false, trace_id: 't2', explanation_source: 'fallback' } }),
    { status: 409, headers: { 'Content-Type': 'application/json' } },
  );
  await assert.rejects(
    api.downloadPresentationFile({ job_id: 'job-1', download_url: '/v1/presentations/jobs/job-1/file' }, { fetchImpl: errFetch }),
    err => err instanceof api.PresentationApiError && err.status === 409 && err.message.includes('校验失败'),
  );

  const okFetch = async () => new Response(new Uint8Array([0x50, 0x4b, 0x03, 0x04]), {
    status: 200,
    headers: {
      'Content-Type': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
      'Content-Disposition': 'attachment; filename="presentation-job-1.pptx"',
    },
  });
  const file = await api.downloadPresentationFile({ job_id: 'job-1', download_url: '/v1/presentations/jobs/job-1/file' }, { fetchImpl: okFetch });
  assert.equal(file.filename, 'presentation-job-1.pptx');
  assert.equal(file.blob.size, 4);
  assert.match(file.contentType, /presentationml\.presentation/);
});

test('session storage preserves pending submission and drops source_text once job_id is assigned', () => {
  const store = memoryStorage();
  const pending = {
    idempotencyKey: 'key-1',
    payload: { topic: '产品路线图', source_text: '临时参考正文', slide_count: 5, authorize_model: true },
    createdAt: '2026-11-23T09:00:00Z',
  };
  storage.savePresentationSession(store, { version: 1, pendingSubmission: pending });
  const loadedPending = storage.loadPresentationSession(store);
  assert.equal(loadedPending.pendingSubmission.idempotencyKey, 'key-1');
  assert.equal(loadedPending.pendingSubmission.payload.source_text, '临时参考正文');

  storage.savePresentationSession(store, {
    version: 1,
    activeJob: { jobId: 'job-1', topic: '产品路线图', slideCount: 5, lastStatus: 'QUEUED' },
  });
  const rawAfter = store.getItem(storage.PRESENTATION_SESSION_STORAGE_KEY);
  assert.doesNotMatch(rawAfter, /临时参考正文/);
  const loadedActive = storage.loadPresentationSession(store);
  assert.equal(loadedActive.activeJob.jobId, 'job-1');
  assert.equal(loadedActive.pendingSubmission, undefined);
});

test('status display distinguishes all 5 statuses and only polls QUEUED/RUNNING', () => {
  const labels = new Set(['QUEUED', 'RUNNING', 'COMPLETED', 'FAILED', 'RECONCILING'].map(s => state.presentationStatusDisplay(s).label));
  assert.equal(labels.size, 5);
  assert.equal(state.isPollingPresentationStatus('QUEUED'), true);
  assert.equal(state.isPollingPresentationStatus('RUNNING'), true);
  assert.equal(state.isPollingPresentationStatus('COMPLETED'), false);
  assert.equal(state.isPollingPresentationStatus('FAILED'), false);
  assert.equal(state.isPollingPresentationStatus('RECONCILING'), false);
  assert.notEqual(
    state.presentationStatusDisplay('FAILED').label,
    state.presentationStatusDisplay('RECONCILING').label,
  );
});

test('attachment order and roles are frozen into submission and restored with its key', () => {
  const values = { topic: '课程', sourceText: '', slideCount: '2' };
  const refs = [{ id: 'doc-id', role: 'requirements' }, { id: 'ppt-id', role: 'template' }];
  const { payload } = state.validatePresentationForm(values, refs);
  assert.deepEqual(payload.materials, refs);
  assert.equal(state.samePresentationPayload(payload, { ...payload, materials: [...refs].reverse() }), false);
  assert.equal(state.samePresentationPayload(payload, { ...payload, materials: [refs[0], { ...refs[1], role: 'reference' }] }), false);
  const data = JSON.stringify({ version: 1, pendingSubmission: { payload, idempotencyKey: 'same-key' } });
  const pending = storage.loadPresentationSession({ getItem: () => data }).pendingSubmission;
  assert.equal(pending.idempotencyKey, 'same-key');
  assert.equal(state.samePresentationPayload(payload, pending.payload), true);
});
