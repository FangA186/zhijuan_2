# Word-only draft-layout path — production wiring map

Read-only investigation for adding a **Word-only** format path to the existing
draft-first reference-layout job pipeline (student `.docx` without server PDF
conversion and without AI visual review).

- Working tree: `/Users/fangzengxing/zhijuan_spec_v1_4`, branch `main`, `HEAD=5dca92db`
  (2026-09-29), tree carries many uncommitted changes.
- **Every file marked below with `??` is currently untracked** (`git status --porcelain`),
  i.e. this whole `draft_layout` vertical is new/uncommitted WIP. Line anchors are
  valid only for this working tree.
  Untracked: `workbench_draft_layout_routes.py`, `repository_layout.py`,
  `repository_layout_continue.py`, `layout_preview.py`, `layout_worker.py`,
  `template_quality.py`, `layout_metrics.py`, `layout_review_loop.py`,
  `layout_adoption_guard.py`, `layout_state.py`, `layout_checkpoint.py`,
  `layout_review_history.py`, `layout_continuation.py`, `word_quality.py`,
  `layout_versions.py`, `paper_delivery.py`, `layout_review_inputs.py`,
  `layout_visual_review.py`, `render_template.py`, `container_binding.py`,
  `repository_read.py`, `artifact_worker.py`, `workbench_draft_delivery_routes.py`,
  `tests/test_draft_exact_fonts.py`, `tests/test_draft_template_quality.py`.
- Nothing was modified. No model/network calls were made.

---

## (a) Call chain with anchors

### A. Word reference-layout job: create → run → preview → adopt

| # | Step | Anchor |
|---|------|--------|
| 1 | UI decides Word path (`pdfReference === false`) | `apps/web/src/pages/conversation/useDraftPaper.ts:150-152` |
| 2 | Client call `prepareDraftLayout` | `apps/web/src/lib/apiDraftPaper.ts:22-24` |
| 3 | Router included | `services/api/main.py:80-81` |
| 4 | `POST /v1/workbench/sessions/{sid}/layout-jobs` (202) | `services/api/routes/workbench_draft_layout_routes.py:23-30` |
| 5 | Auth/role: whole router is localhost-only | `…/workbench_draft_layout_routes.py:9` → `services/api/routes/exam_activity_routes.py:9-12` (`request.client.host in {'127.0.0.1','::1','testclient'}` else 403) |
| 6 | Body model `LayoutRequest(ModeRequest)` + `authorize_model: StrictBool` | `…/workbench_draft_layout_routes.py:12-13`; `ModeRequest` (`extra='forbid'`, `target_version: int = Field(ge=1)`) at `services/api/routes/workbench_draft_routes.py:12-14` |
| 7 | `authorize_model is not True → 422`; `require_background(sid,'draft-layout:'+key,'message')` | `…/workbench_draft_layout_routes.py:25-28` |
| 8 | `DraftRepository().admit_layout(sid, target_version, _key(key))` | route line 29 → `services/draft_first/repository_layout.py:10-90` |
| 9 | **Input frozen** into `generation_jobs` snapshot | `repository_layout.py:46-50` (quoted in (b)) |
| 10 | Insert job + outbox row | `repository_base.py:72-76` |
| 11 | Celery beat `dispatch_generation_outbox` → outbox dispatch | `services/worker/jobs.py:170-173, 181-191, 175` |
| 12 | `run_job` reads job → `dispatch_workbench_job` | `services/worker/jobs.py:65-77` |
| 13 | `job_kind == 'draft_layout'` → `run_layout_job` | `services/worker/workbench_dispatch.py:16-19` |
| 14 | `run_layout_job`: `QUEUED → RUNNING` CAS | `services/draft_first/layout_worker.py:15-18` |
| 15 | Source read + sha256 verify | `layout_worker.py:34-36` |
| 16 | `prepare_binding` (AI mapper unless reuse/resume) | `layout_worker.py:38` → `services/draft_first/layout_preview.py:18-66` |
| 17 | `build_preview` (DOCX render + **Word & PDF quality**) | `layout_worker.py:42` → `layout_preview.py:80-98` |
| 18 | Durable checkpoint (`preview_candidate`,`render_history`) | `layout_worker.py:56-57` → `layout_checkpoint.py:7-22` |
| 19 | `skip_visual_review` branch → `PAUSED` | `layout_worker.py:58-68` |
| 20 | AI visual review loop → `COMPLETED`/`PAUSED`/`FAILED` | `layout_worker.py:69-70` → `services/draft_first/layout_review_loop.py:16-101` |
| 21 | Terminal CAS + `result` persist | `repository_layout.py:145-159` |
| 22 | Status/projection for UI | route `GET …/layout-jobs/{job_id}` (`…/workbench_draft_layout_routes.py:33-43`) and `DraftRepository().paper()` → `repository_read.py:6-48` → `layout_state.public_layout` (`layout_state.py:28-51`) |
| 23 | Preview bytes (DOCX/PDF asset) | route `GET …/layout-jobs/{job_id}/preview/{index}` (`…/workbench_draft_layout_routes.py:46-60`) |
| 24 | Adopt (`POST …/adopt`) | route lines 82-85 → `repository_layout.py:92-143` |
| 25 | Review continuation (`POST …/continue-review`) | route 69-79 → `repository_layout_continue.py:12-89` |
| 26 | Rebuild (`POST …/rebuild`) → **same `admit_layout`** | route 99-103 → `repository_layout.py:10-90` (`previous_job_id`, `allow_content_rebind`, `authorize_model`) |
| 27 | Explicit standard layout (`POST …/standard-layout`) | route 88-91 → `repository_standard_layout.py:9-42` |

### B. Adopt → confirm → artifact (final DOCX) → download

| Step | Anchor |
|------|--------|
| `adopt_layout` verifies job COMPLETED, **quality PASS**, **visual_review PASS**, content revision, artifact bytes, recomputed binding equality | `repository_layout.py:104-126` |
| Adoption guard (bytes ↔ candidate sha ↔ content revision) | `services/draft_first/layout_adoption_guard.py:6-16` (called at `repository_layout.py:118-119`) |
| New layout/binding revision + layout binding row (`check_result='PASS'`) | `repository_layout.py:127-138` |
| Invalidate confirmations/artifacts/proposals | `repository_layout.py:139` → `repository_base.py:78-84` |
| UI “采用此版式” button gated on `qualityPass` and `ready` | `apps/web/src/pages/conversation/DraftLayoutPanel.tsx:12-14, 48-58` |
| Finalize = adopt → confirm in one UI action | `apps/web/src/pages/conversation/finalizeAction.ts:7-24`; called from `useDraftPaper.ts:164-170`, button `FinalizeSteps.tsx:56-73` |
| `confirm` binds content/scoring/requirements/layout_version + review snapshot; supersedes old confirmations | `services/api/routes/workbench_draft_delivery_routes.py:43-47` → `services/draft_first/repository_confirmation.py:10-62` (layout version at line 59 via `layout_profile.layout_version`) |
| PDF-source-only preflight (skipped for Word strategy) | `repository_confirmation.py:29-30` → `pdf_layout_binding.py:29-39` (`if layout['preferences']['source'] != STRATEGY: return`) |
| Artifact job (`POST …/artifact-jobs`) freezes `layout_binding: selected` | `workbench_draft_delivery_routes.py:50-64` → `services/draft_first/repository_artifacts.py:13-101` (job input line 71-79) |
| Artifact rows inserted (`draft_first_artifacts`, layout/binding revisions) | `repository_artifacts.py:84-93` |
| Artifact worker renders DOCX; PDF only for `student_pdf` | `services/draft_first/artifact_worker.py:14-87, 89-113` |
| Store file + publish manifest | `artifact_worker.py:137-146` (`store.save('draft-first-'+sid, kind+ext, asset_id=artifact_id)`), `repository_artifacts.py:117-137, 147-163` |
| `paper()` exposes `download_url` only when READY + revisions match | `repository_read.py:44-48`, `_artifact_status` 49-55 |
| Download endpoint + integrity recheck | `workbench_draft_delivery_routes.py:67-82` → `repository_artifacts.py:165-174` |

---

## (b) Exact contracts / payloads

### B1. HTTP request bodies (all `extra='forbid'`)

| Endpoint | Body fields | Where read |
|---|---|---|
| `POST /sessions/{sid}/layout-jobs` | `target_version:int ≥1`, `authorize_model:StrictBool` (must be true) | routes 12-13, 24-29 |
| `GET /sessions/{sid}/layout-jobs/{job_id}` | — | routes 33-43 |
| `GET …/preview/{index}` | — | routes 46-60 |
| `POST …/continue-review` | `target_version`, `content_revision:int ≥1`, `candidate_sha256: ^[a-f0-9]{64}$`, `authorize_model:StrictBool` (must be true) | routes 63-66, 70-78 |
| `POST …/adopt` | `target_version` only | routes 82-85 |
| `POST …/standard-layout` | `target_version` only | routes 88-91 |
| `POST …/rebuild` | `target_version`, `allow_content_rebind:StrictBool=False`, `authorize_model:StrictBool=False` | routes 94-96, 100-103 |
| `POST /sessions/{sid}/artifact-jobs` | `target_version`, `reference_pdf_layout:StrictBool=False`, `confirmation_id`, `kinds:[1..6]`, `authorize_model:StrictBool` | delivery routes 25-64 |
| `GET /sessions/{sid}/draft-artifacts/{artifact_id}` | — | delivery routes 67-82 |

Every create/mutate endpoint requires header `Idempotency-Key` (`_key`, `workbench_draft_routes.py:37-41`: 422 if missing/`>200`).

### B2. Frozen layout job input (exact dict construction)

`services/draft_first/repository_layout.py:46-50`:

```python
job = {'job_id': job_id, 'exam_id': 'draft-layout:' + job_id, 'session_id': sid,
    'job_kind': 'draft_layout', 'status': 'QUEUED', 'stage': 'layout', 'version': 1,
    'created_at': now(), 'updated_at': now(), 'started_at': None, 'attempts': [], 'usage': {},
    'input': {'content': content, 'spec': spec, 'assets': assets, 'source': stored,
              'preferences': preferences, 'scoring': self._scoring(conn, sid, scoring_rev) if scoring_rev else None}}
```

Keys added afterwards (only on rebuild, `repository_layout.py:51-83`):

```python
job['repair_rounds'] = budget['repair_rounds']            # line 62
job['repair_limit'] = budget['repair_limit']              # line 63
job['input']['skip_visual_review'] = budget['skip_visual_review']   # line 64
job['input']['rebuild_after_edit_from'] = previous_job_id            # line 78
job['input']['reuse_proposal'] = copy.deepcopy(proposal)             # line 80
job['input']['reuse_visual_edits'] = copy.deepcopy(compiled_previous.get('visual_edits') or [])  # line 82
job['input']['reused_mapping_from'] = previous_job_id                # line 83
```

Known input keys consumed downstream: `content`, `spec`, `assets`, `source{storage_key,sha256,asset_id,…}`,
`preferences`, `scoring`, `skip_visual_review`, `reuse_proposal`, `reuse_visual_edits`,
`reused_mapping_from`, `rebuild_after_edit_from`, and on continuation `resume_compiled` + `continuation`.
(`prepare_binding` reads `resume_compiled`/`reuse_proposal` at `layout_preview.py:19-33`; `skip_visual_review`
at `layout_worker.py:58`; continuation payload at `repository_layout_continue.py:61-71`.)

**There is no `format` / `output_format` / `format_policy` key anywhere in this input today.**

### B3. `job.result` / `preview_candidate` / `render_history`

`preview_candidate` (`layout_checkpoint.py:7-22`) — checkpoint before review, max 200 entries:

```python
{'compiled_candidate': compiled, 'preview_candidate': current, 'render_history': history}
# current = deepcopy of ('previews','quality','candidate_sha256','review_geometry') + 'compiled'
```

Terminal `result` written by `finish_layout` (`repository_layout.py:145-159`):

- review loop (`layout_review_loop.py:41-43`):
  `{**output, 'compiled': compiled, 'visual_review': visual, 'review_audit': [...]}`
- skip-vision pause (`layout_worker.py:66-68`):
  `{**output, 'compiled': compiled, 'visual_review': visual, 'review_audit': [...]}` (with `review_pdf_bytes` popped, line 59)
- render failure (`layout_worker.py:50-52`):
  `{'compiled': compiled, 'previews': [], 'quality': {'status': 'FAIL'}, 'visual_review': visual}`
- crash/exception (`layout_worker.py:77-83`): previous `preview_candidate` + `visual_review.status ∈ {UNKNOWN,BLOCKED}` + `review_audit`

`output` from `build_preview` (`layout_preview.py:95-98`):

```python
{'compiled': compiled, 'previews': previews, 'quality': quality,
 'review_geometry': page_metrics(pdf),
 'candidate_sha256': previews[0]['sha256'],
 'review_pdf_bytes': {'source': source_pdf, 'output': pdf}}
```

`previews[i]` is the `TemplateFileStore.save()` record (`services/template_search/storage.py:136-175`):
`{'asset_id','storage_key','filename','media_type','size','sha256'}`; `storage_key = f"{template_id}/{asset_id}{ext}"`
→ here `draft-layout-{sid}/{uuid}.docx` and `…/{uuid}.pdf` (`layout_preview.py:85,90`).

`quality` from `check_template_output` (`template_quality.py:103-107`):

```python
{'status': 'FAIL' if issues else 'PASS', 'issues': [...], 'source_pages': source_pages,
 'output_pages': len(pdf.pages), 'page_count_format': 'pdf', 'reference_mode': reference_mode,
 'warnings': [...], 'expected_images': images, 'output_images': image_count,
 'missing_word_nodes': [...], 'missing_pdf_nodes': [...], 'geometry_preserved': geometry,
 'fidelity_policy': 'major_layout_v1', 'visual_review': 'REQUIRED', 'wps_review': 'REQUIRED'}
```

`visual_review` (`layout_review_state.py:31-48`, statuses at line 2):

```python
{'status': one of ('PENDING','RUNNING','REVIEW','PASS','PAUSED','BLOCKED','UNKNOWN'),
 'applied_repair_rounds': int 0..50, 'issues': [...≤80], 'candidate_sha256': 64-hex|None,
 'content_revision': int ≥1, 'usage': {prompt_tokens, completion_tokens, total_tokens, runs},
 'can_continue': bool, 'blocked_reason': str|None}
```

`compiled` (container binding) (`container_binding.py:16-77`): `{schema_version, renderer(=RENDERER_VERSION),
font_profile_version, content_revision, proposal, content_hash, typography, [visual_edits, node_format,
header_format,] binding_hash}`; `binding_hash` at line 75.

### B4. Public status projection (`paper()['layout']`)

`layout_state.public_layout` (`layout_state.py:28-51`):

```python
result['job'] = {'rebuild_available': status=='COMPLETED' or (status=='FAILED' and compiled_candidate/candidate),
  'quality': quality, 'renderer_current': compiled.renderer == RENDERER_VERSION and quality is not None,
  'job_id', 'status', 'error', 'content_revision',
  'visual_review': result.visual_review or job.visual_review,
  'candidate_sha256',
  'previews': [{'format': 'pdf' if media_type=='application/pdf' else 'docx', 'url': …/preview/{i}} …]}
```

`result['selected']` = `{layout_revision, binding_revision, content_revision, source_job_id, strategy, stale}`
from `selected_layout` (`layout_state.py:5-12`).

### B5. Layout binding row (adoption)

`repository_layout.py:127-138` inserts into `draft_first_layout_bindings`:
`(session_id, revision=binding_rev, layout_revision, content_revision, structure_version=1,
template_hashes={source_sha256, layout_hash}, strategy='reference_major_layout_v1',
mapping={prepared_from_job_id, compiled, preferences, source}, check_result='PASS',
render_assets=previews jsonb, binding_hash=compiled.binding_hash)` and bumps
`draft_first_sessions.layout_revision/binding_revision`.

### B6. Artifact / download contracts

`admit_artifacts` job input (`repository_artifacts.py:71-79`):
`{content, scoring, spec, assets, layout: layout_fingerprint, render_policies, font_profile_version,
 layout_binding: selected_layout, confirmation_id, kinds}`.

Artifact row (`repository_artifacts.py:87-93`): `artifact_id, session_id, job_id, kind, audience, status,
content_revision, scoring_revision, confirmation_id, layout_revision, layout_hash, binding_revision, binding_hash`.

Download guard (`repository_artifacts.py:165-174`): artifact `status=='READY'` **and**
`(content_revision, scoring_revision) == session's` **and** `artifact.binding_revision == session.binding_revision`;
then bytes + `byte_length` + `sha256` recheck in the route (`workbench_draft_delivery_routes.py:74-82`).

Frontend consumes `paper.artifacts[].download_url` (`apps/web/src/lib/draftPreviewState.ts:21-22`,
`finalizeState.ts:36-39`, `ConversationFiles.tsx:84`).

---

## (c) PDF dependency map — everything reachable from `build_preview`

`build_preview` (`layout_preview.py:80-98`) — the **only** place a Word layout preview is produced:

1. `render_template_docx(source, compiled, content, spec, None, assets, store, confirmed=False)`
   — `layout_preview.py:81-82`; pure python-docx, **no PDF**.
2. `assert_word_output(source, docx, content)` — `layout_preview.py:83-84` → `services/draft_first/word_quality.py:10-35`.
   **Pure DOCX** (zip/OOXML): blank spaces, text coverage, bookmarks, image count, `geometry_signature`,
   fixed line spacing, authored answer spaces. This is the ready-made Word-only gate.
3. `store.save(…, 'layout-preview.docx', docx)` — line 85.
4. **`pdf_from_docx(docx, font_warnings=warnings)`** — line 88 → `services/draft_first/docx_helpers.py:172-180`
   → `services/template_documents/source_conversion.docx_to_pdf` (`source_conversion.py:137-167`):
   LibreOffice `soffice` headless subprocess in an isolated profile (`_soffice` at `source_conversion.py:83-87`,
   `subprocess.run` at line 160), `pdf_frame_spacing` pre-pass, 90s timeout, optional `font_requirements` probe.
5. **`source_reference_pdf(source)`** — `layout_preview.py:89` → `template_quality.py:110-113`
   → `apply_font_profile(source)` (`template_fonts.py:10`) + **`pdf_from_docx`** (second conversion).
6. `check_template_output(source, docx, content, source_pdf, pdf, reference_mode=…)` — `layout_preview.py:91-93`
   → `template_quality.py:48-107`. Its PDF dependencies:
   - `PdfReader(BytesIO(output_pdf))` line 56; `pdf_body_text` lines 59-61 → `pdf_reading_order.body_text`
     (`pdf_reading_order.py:35`) → text extraction + `PdfReader`;
   - `PdfReader(BytesIO(source_pdf)).pages` line 71;
   - `page_count_allowed(source_pages, len(pdf.pages), 'major_layout_v1')` lines 75-76 → `reference_layout/fidelity_policy.py:15`;
   - Word-only parts also inside it: `geometry_signature` (36-45), bookmarks (79-81), image count (72-73),
     `assert_blank_spaces` (83-87), `validate_authored_answer_spaces` (88-93).
7. `page_metrics(pdf)` — `layout_preview.py:94-96` → `layout_metrics.py:6-21` → `reference_layout/pdf_bbox.extract_pdf_bbox`
   (`pdf_bbox.py:44`) — PDF-only measured geometry.
8. `review_paths` (`layout_preview.py:69-77`) returns material paths (source DOCX + non-PDF previews); no conversion.

Then, outside `build_preview`:

- `layout_review_loop.reviewed_layout` (`layout_review_loop.py:16-101`) needs both PDFs
  (`review_layout_loop.py:25-26, 98-99`) → `review_layout_pages` (`layout_visual_review.py:45`) →
  `review_plans`/`_page_count` (`layout_review_inputs.py:14-22, 25`) use `PdfReader`;
  `build_vision_inputs` (`layout_review_inputs.py:71`) rasterizes with `pypdfium2`.
  On every repair round it calls `build_preview` again (line 92) → 2 more LibreOffice conversions per round.
- `artifact_worker` (`artifact_worker.py:52-61`): for `student_pdf` with a compiled binding it does
  `pdf_from_docx(content)` + `source_reference_pdf(source)` + `check_template_output` and requires
  `quality['status'] == 'PASS'` (lines 55-60). For `student_docx` it only runs `assert_word_output` (48-50)
  and **never converts to PDF** (line 61).
- `artifact_worker` teacher kinds / generic PDF kinds: `pdf_from_docx` at lines 83.
- `template_quality.source_reference_pdf` is also used by `tests/test_draft_template_quality.py`.

Conclusion: `student_docx` generation is already PDF-free. What forces PDF + AI review is
**only the layout job** (`build_preview` + `reviewed_layout`) and, for `student_pdf`, the artifact worker.

### Quality/status computation points

| Gate | Anchor | Effect |
|---|---|---|
| `check_template_output` → `quality.status` | `template_quality.py:48-107` | FAIL if any issue; `visual_review/wps_review` hard-coded `'REQUIRED'` (107) |
| `assert_word_output` raises ValueError → render failure | `word_quality.py:10-35`; used `layout_preview.py:83-84`, `artifact_worker.py:48-50` | FAILED job, no preview |
| Review-loop PASS requires mechanical PASS | `layout_review_loop.py:73-78` | AI cannot upgrade mechanical FAIL |
| Adopt requires quality PASS | `repository_layout.py:108-109` | blocks adopt |
| Adopt requires visual_review PASS | `repository_layout.py:110-111` | blocks adopt |
| `assert_reviewed_artifact` | `layout_adoption_guard.py:6-16` | bytes/sha/revision binding only (no PASS check itself) |
| `student_pdf` artifact requires quality PASS | `artifact_worker.py:52-60` | blocks `student_pdf` only |
| Binding row `check_result='PASS'` literal | `repository_layout.py:136` | persisted claim |
| Frontend `referenceReady` requires quality PASS **and** visual PASS | `finalizeState.ts:20-21` | blocks finalize UI |
| Frontend adopt button requires `qualityPass` | `DraftLayoutPanel.tsx:12, 54` | blocks adopt button |

---

## (d) Idempotency / reuse / resume matrix

| Surface | Command id | `request_hash` composition | Anchor |
|---|---|---|---|
| Create/rebuild layout job | `'draft-layout:'+sid+':'+key` | `hash([sid, version, previous_job_id, allow_content_rebind, authorize_model])` | `repository_layout.py:11-12` |
| Adopt | `'draft-layout-adopt:'+sid+':'+key` | `hash([sid, version, job_id])` | `repository_layout.py:93-94` |
| Continue review | `'draft-layout-continue:'+sid+':'+key` | `hash([sid, version, previous_job_id, content_revision, candidate_sha256, True])` | `repository_layout_continue.py:16-18` |
| Standard layout | `'draft-standard-layout:'+sid+':'+key` | `hash([sid, version, 'standard_draft_v1'])` | `repository_standard_layout.py:10-11` |
| Artifacts | `'draft-artifacts:'+sid+':'+key` | `hash([sid, version, request])` | `repository_artifacts.py:17-18` |
| Confirm | `'draft-confirm:'+sid+':'+key` | `hash([sid, version, request])` | `repository_confirmation.py:11-12` |

Storage: `workbench_commands` row keyed by `command_id`; replay with a different hash raises
`WorkbenchConflict('幂等键已用于不同初稿请求')` (`repository_base.py:22-33`).

`services/workbench/layout_jobs.py` `LayoutJobRepository.admit` (line 18) is a **different** pipeline
(PDF/image `reference_layout` extraction): `request_hash = sha256(json([session_id, template_id,
source_sha256]))` (line 19), replay keyed on `job.request_key` (lines 28-32; line 50+).
Requeue: `requeue_local_reconciling` (76-90) handles `reference_layout` only; global reconcile wires it in
`services/worker/reconciliation.py:5-17`. **No equivalent requeue exists for `draft_layout`.**

Resume / recovery facts:

- `prepare_binding` short-circuits on `input['resume_compiled']` (`layout_preview.py:19-27`) and
  `input['reuse_proposal']` (28-33) — both bypass the AI mapper.
- Continuation clones `previous['input']`, pops `reuse_proposal`/`resume_compiled`/`skip_visual_review`,
  sets `resume_compiled` + `continuation` (`repository_layout_continue.py:61-71`). Any *other* frozen key
  (including a future `format`) is copied **automatically**, but the popped keys show format-related
  policy fields are treated as per-request, so a format flag must be decided deliberately here.
- Rebuild re-enters `admit_layout` and **rebuilds `job['input']` from scratch** (lines 49-50) before applying
  the rebuild branch; a new key must be written at line 49-50 (or explicitly from `previous['input']`) or
  rebuild silently falls back to the default format. `rebuild_binding` (`layout_continuation.py:8-19`)
  returns only `{repair_rounds, repair_limit, skip_visual_review}`.
- Refresh recovery = `_assert_idle` (`repository_base.py:43-50`) raising while QUEUED/RUNNING/RECONCILING;
  UI reads latest job from `public_layout` (newest `draft_layout` snapshot by `created_at`).
- Anti-reset guards keyed on **content + source sha only**:
  `assert_fresh_admission` (`layout_review_history.py:23-34`) and `assert_latest_review` (37-49).
  A Word-only admission sharing the same content/source as an existing PDF job would be rejected
  (“已有版式复核记录…不能新建”) or treated as a stale older job. **`format` must join these predicates.**
- `rebuild_binding` accepts only status `COMPLETED`/`FAILED` (lines 12-13) → a `RECONCILING`/`PAUSED`
  draft layout cannot be rebuilt; only `continue-review` (PAUSED) moves it forward.

---

## (e) Existing “format” / word-vs-pdf concepts in the pipeline

Grep scope: `services/draft_first/{layout_*,template_quality,word_quality,paper_delivery,artifact_worker,repository_layout*}.py`,
layout/delivery routes, `services/worker/*.py`, frontend `apiDraftPaper.ts`/`DraftLayoutPanel.tsx`/`finalizeState.ts`.

| Concept | Meaning | Anchor |
|---|---|---|
| `previews[].format ∈ {'pdf','docx'}` | derived from `media_type`, display/link label only | `workbench_draft_layout_routes.py:41-43`; `layout_state.py:48-50`; `finalizeState.ts` test fixture |
| `quality.page_count_format = 'pdf'` | declares page count came from server PDF | `template_quality.py:104` |
| `quality.visual_review='REQUIRED'`, `quality.wps_review='REQUIRED'` | hard-coded policy markers | `template_quality.py:107` |
| `reference_mode ∈ {'questions','layout_only'}` | from `spec.content_outline.reference_content_mode`; selects page-count policy | `template_quality.py:48-50,75-78`; source `services/draft_first/input.py:159`; read at `layout_preview.py:91-92`, `artifact_worker.py:56-57` |
| `skip_visual_review: bool` | **closest existing “no AI review” lever**; today only set internally by `rebuild_binding` when `authorize_model is not True`; pauses job instead of completing | `layout_continuation.py:19`; `repository_layout.py:64`; `layout_worker.py:58-68`; tests `test_layout_rebuild_gate.py`, `test_layout_visual_chain.py::NoModelRebuild` |
| `reference_pdf_layout: bool` | opt-in for the **PDF-source** artifact path | `workbench_draft_delivery_routes.py:26,61-62`; `repository_artifacts.py:35-40`; `apps/web/…/apiDraftPaper.ts:91-95` |
| `reference_pdf_major_v1` / `reference_major_layout_v1` / `standard_draft_v1` | layout strategy strings (`spec.layout_preferences.source`) | `pdf_layout_binding.py:29-39`; `layout_profile.py:140-163`; `finalizeState.ts:10-13,25-30`; `layout_admission.py:4-9` |
| `pipe.if pdfReference` (frontend) | PDF/image source → `reference-layout` artifact path, otherwise Word `layout-jobs` | `useDraftPaper.ts:150-152` |
| `render_policies.student` | `standard_draft_v2_compact` or the selected strategy string | `repository_artifacts.py:67-69` |
| `paper_delivery.mode ∈ {'separate','combined'}` | question-card delivery, **unrelated to output format** | `paper_delivery.py:11-13` |
| `content['format']`, `node['format']` | **document/node typography** — must NOT be overloaded as output format | `validation.py:108`; `formatting.py:16-18`; `layout_metrics.py:24-30` (`current_document_format`) |
| `template_parse.output_mode='structure_only'` | unrelated job kind (structure parsing) | `services/worker/workbench_dispatch.py:32` |
| source diagnostics `UNSUPPORTED / READ_FAILED / UNKNOWN` | Word-source availability states | `input.py:10-40`; `repository_layout.py:30-33`; `layout_profile.py:157-162` |

**No `output_format`, `word_only`, or `pdf_required` identifier exists today.**

---

## (f) Minimal change plan (no implementation here)

Recommended shape: one explicit, frozen `output_format` on the layout job
(`'word'` vs `'word_pdf'`), defaulting to `'word_pdf'` so existing PDF/AI behaviour is unchanged,
plus a separate *quality provenance* marker so a Word-only `REVIEW` can never be mistaken for a
full PDF review `PASS`.

### C1. Requests + idempotency (API surface)

| # | File / function | Change | Risk / tradeoff |
|---|---|---|---|
| 1 | `services/api/routes/workbench_draft_layout_routes.py` `LayoutRequest` (12-13), `RebuildRequest` (94-96) | add `output_format: Literal['word','word_pdf'] = 'word_pdf'` (must be declared: `ModeRequest` is `extra='forbid'`), pass to `admit_layout` | Old clients unchanged (default). Adding a field changes no existing command hash until the key is included in `request_hash`. |
| 2 | `repository_layout.admit_layout` (10-27), signature + `request_hash` (12) + frozen `input` (49-50) | insert `'format'` into `input` and into `hash([...])` | **Required for idempotency correctness**: same `Idempotency-Key` with a different format would otherwise replay the wrong job. Also enables format-aware rebuild. |
| 3 | `repository_layout_continue.continue_layout_review` (12-18, 61-71) | optional: carry `format` in `hash` + keep `previous['input']` copy (already automatic) | Without it a Word-only job's continuation could be keyed as if PDF. |
| 4 | `repository_layout.adopt_layout` (92-94) | include `format` in `request_hash` | Otherwise an adopt replay across formats is accepted. |

### C2. Worker / preview branch

| # | File / function | Change | Risk / tradeoff |
|---|---|---|---|
| 5 | `layout_preview.build_preview` (80-98) | branch on `data.get('format')`: Word-only returns `previews=[docx]`, `quality` from **`assert_word_output` + a Word-only quality dict** (no `pdf`) and `review_geometry={'status':'UNAVAILABLE'}`; skip lines 88-90, 91-93, 94-96. Keep `candidate_sha256 = previews[0]['sha256']` | Single choke point; lowest risk. Must keep the `quality` key set the UI expects (`issues`,`warnings`,`source_pages`,`output_pages`) so `DraftLayoutPanel.tsx:34-39` and `finalizeState.ts:52` do not crash. |
| 6 | new small helper (e.g. `services/draft_first/word_quality.py` extension or `template_quality.check_word_output`) | Word-only quality dict: reuse `assert_word_output` checks, `status='REVIEW'` (never `PASS`), `page_count_format=None`, `visual_review='REQUIRED_FOR_PDF'`, explicit `checks='word_only'` | Reuses the already-passing structural gate; avoids new PDF-free logic. Risk: `quality.status` is consumed as binary PASS/FAIL in several places — adding `REVIEW` is already a known status elsewhere (`layout_adoption_guard` history, `quality='REVIEW'` in `tests/frontend_finalize_workflow.test.mjs:20`). |
| 7 | `layout_worker.run_layout_job` (56-70) | after checkpoint, if `format=='word'`: skip `reviewed_layout`; persist `visual_review = build_visual_review(status='REVIEW', can_continue=True?, candidate_sha256=…, blocked_reason='Word-only 路径未做 PDF/AI 视觉复核')`; `finish_layout(job,'COMPLETED',None,result)` (or `'PAUSED'` if a human is expected to opt in) | Choosing `COMPLETED`+REVIEW keeps the artifact path open; choosing `PAUSED` reuses existing continue-review UX and forces an explicit AI/PDF upgrade. Tradeoff: `PAUSED` blocks adopt until someone authorises model spend — defeats “no AI review required”. Recommend `COMPLETED` + `quality.status='REVIEW'`. |
| 8 | `layout_review_loop.reviewed_layout` (73-78) | no change; Word-only must never enter it | Guard is at the call site (#7). |
| 9 | `layout_checkpoint.render_checkpoint` (7-22) | include `format`/quality provenance if resume must survive crash | `preview_candidate` currently copies only previews/quality/candidate_sha/geometry/compiled; `format` lives in `input` so it survives automatically — do not duplicate. |

### C3. Adoption / finalize gates (the real blockers)

| # | File / function | Change | Risk / tradeoff |
|---|---|---|---|
| 10 | `repository_layout.adopt_layout` (108-111) | allow Word-only: `quality.status ∈ {'PASS','REVIEW'}` when `job['input'].get('format')=='word'`, and `visual_review.status` `'PASS'` **or** `'REVIEW'` with `quality.checks=='word_only'`. Keep the bytes/`candidate_sha256`/content-revision/`binding_hash` equality checks (112-126) untouched | This is where the safety contract lives. Anything relaxed must be **format-scoped and provenance-scoped**, never a global PASS downgrade. |
| 11 | `layout_adoption_guard.assert_reviewed_artifact` (6-16) | no change (it only binds bytes↔review↔revision); optionally assert `review['format']` matches `job['input']['format']` | Extra binding prevents a PDF review being reused for a Word-only candidate with identical bytes. |
| 12 | `repository_layout.py:136` binding row `check_result='PASS'` | write real evidence, e.g. `'WORD_REVIEW'` vs `'PASS'` (column has a check constraint — verify `database/` before changing) | Downstream readers of `check_result` must be found; today only written, tests read via `UPDATE ... check_result='FAIL'` (`tests/integration/test_draft_layout_postgres.py:76-77`). |
| 13 | `apps/web/.../finalizeState.ts:20-21, 34-35, 52` | accept `quality.status==='REVIEW'` when job format is word; adjust `referenceReady` / `layoutReason` copy | Otherwise the finalize step and “采用此版式” stay disabled even though the backend allows adoption. |
| 14 | `apps/web/.../DraftLayoutPanel.tsx:12, 34-39, 54` | label the quality card as “Word 结构检查（未做 PDF/视觉复核）”; enable adopt under the new rule | UI honesty requirement: PASS wording must not imply PDF/visual review. |
| 15 | `apps/web/.../finalizeState.ts:8` `FINAL_KINDS` (docx+pdf for every group) | **Word-only downloads never satisfy `allReady`** unless the path still produces `student_pdf`; decide: keep PDF only for `student_pdf` artifacts (current `artifact_worker` already supports docx-without-pdf), or filter `_pdf` kinds for word-only sessions | This is the largest UX/logic change; `require_pdf_previews` is already strategy-scoped so `reference_major_layout_v1` is unaffected on the backend, but the frontend download gate is not. |
| 16 | `apps/web/.../apiDraftPaper.ts:22-24` (+ `useDraftPaper.ts:151`) | pass `output_format`, e.g. from a UI toggle or a session-level value | Keep default `word_pdf` for existing flows. |

### C4. Ensure the format participates in guards/resume

| # | File | Change |
|---|---|---|
| 17 | `layout_review_history.assert_fresh_admission` (23-34) / `assert_latest_review` (37-49) | add `AND snapshot->'input'->>'format' = %s` (or filter by format when the new format differs) so the same content/source can be admitted once per format, and old-format jobs cannot reset the new format's review budget. |
| 18 | `layout_continuation.rebuild_binding` (8-19) | return/inherit the format (or read it from `previous['input']`), so a rebuild never silently flips to `word_pdf` and spends model tokens. |
| 19 | `layout_state.public_layout` (39-50) | expose `format` and keep `renderer_current` logic (RENDERER_VERSION unchanged); optionally surface `quality.checks`. |
| 20 | `services/worker/reconciliation.py:5-17` | if Word-only jobs must self-heal, add a requeue for `draft_layout` `RECONCILING` (today only `reference_layout` is requeued). Out of scope if recovery stays user-driven. |

Non-goals / do not touch: `container_binding` (`binding_hash` semantics), `render_template_docx`,
`layout_versions.RENDERER_VERSION`, `pdf_layout_binding.require_pdf_previews` (already strategy-scoped),
`word_quality` checks themselves.

Validation harness already present: `acceptance-runs/word-inplace-20261114/fixtures/`
(`before-word-inplace.docx`, `content.json`, `proposal.json`, `spec.json`, `preferences.json`,
`assets.json`, `scoring.json`) — enough to run `compile_container_binding` + `render_template_docx` +
`assert_word_output` offline without LibreOffice.

---

## (g) Test inventory

Test files that construct/fake these paths (`.venv/bin/python`, no DB, no model):

| Test file | Test functions | How it fakes | Run status |
|---|---|---|---|
| `tests/test_draft_layout_worker.py` | `test_unknown_never_retries_or_publishes_success`, `test_timeout_is_retained_as_unknown_not_reissued`, `test_known_renderer_failure_does_not_spend_another_model_call`, `test_known_post_model_io_failure_is_not_unknown_and_keeps_valid_mapping` | fake `Jobs`/`Drafts` (`finish_layout`), `SimpleNamespace` runtime, `patch('…layout_worker.DraftRepository')`, `TemplateFileStore.read`, `patch('…layout_worker._build_preview')` | **4 tests PASS** |
| `tests/test_layout_rebuild_gate.py` | 7 functions (`test_budget_is_inherited_instead_of_restarted`, `test_unauthorized_rebuild_never_calls_the_model`, `test_authorized_rebuild_reviews_with_the_inherited_budget`, `test_manual_continuation_keeps_its_own_limit`, `test_review_state_wins_over_top_level_rounds`, `test_unknown_or_foreign_job_is_refused`, `test_missing_budget_defaults_to_the_auto_cap`) | pure dict fixtures into `rebuild_binding` | **PASS** |
| `tests/test_layout_continuation.py` | 3 functions | pure dict fixtures into `continuation_binding` | **PASS** |
| `tests/test_layout_adoption_guard.py` | `test_only_current_review_and_bytes_can_be_adopted` | `SimpleNamespace(read=…)` store, hand-built job | **PASS** |
| `tests/test_layout_checkpoint.py` | `test_applied_candidate_and_previews_survive_before_final_review` | pure dict | **PASS** |
| `tests/test_layout_metrics.py` | `test_footer_clearance_is_measured_not_inferred`, `test_only_public_format_and_measured_geometry_enter_context` | `patch('…layout_metrics.extract_pdf_bbox')`; no real PDF | **PASS** |
| `tests/test_layout_visual_chain.py` | `Chain.test_dispatch_uses_enclosing_job_and_really_calls_runtime`, `Chain.test_full_chain_finishes_with_the_current_job_version`, `NoModelRebuild.test_unauthorized_rebuild_reuses_mapping_and_pauses_without_a_call` | fake `Jobs`/`StrictDrafts` CAS, `Runtime` returning fixed payloads, patched `_page_count` + `build_vision_inputs`, patched `_prepare_binding`/`_build_preview` | **PASS** |
| `tests/test_layout_review_loop.py` | `test_two_applied_repairs_then_persistent_pause_without_a_third_edit`, `test_ai_pass_cannot_override_mechanical_fail`, `test_final_pass_completes_only_after_an_actual_review`, `test_paused_job_at_gate_refuses_another_automatic_repair`, `test_review_without_allowed_edits_stops_instead_of_spending_again`, `test_unknown_result_is_reconciled_once_and_not_reissued` | fake `Jobs`/`Drafts`, patched `_page_count`/`build_vision_inputs`/`build_preview` | **PASS** |
| `tests/test_layout_completion_edges.py` | 4 functions | patched `_page_count`/`build_vision_inputs`, `Chain` fixtures | **PASS** |
| `tests/test_layout_independent_acceptance.py` | `test_all_round_audits_survive_final_pass`, `test_fresh_admission_cannot_reset_paused_same_content_budget` | `MagicMock` conn for SQL boundary; `DraftLayoutMixin` bound to fake dsn; patches `input._reference_docx`, `layout_structure`, `validate_layout_source`, `build_layout_preferences`, `TemplateFileStore` | **PASS** |
| `tests/test_layout_visual_review_flow.py` | 8 functions (`Plans.*`, `Review.*`) | patched `_page_count` + `build_vision_inputs` | **PASS** |
| `tests/test_draft_layout_route_permissions.py` | `test_remote_clients_cannot_prepare_read_adopt_or_download_private_layout` | `TestClient(app, client=('203.0.113.10',…))` → asserts 403 for all 7 layout routes | **PASS** |
| `tests/test_draft_template_quality.py` | `test_complete_content_passes_mechanical_but_requires_visual_review`, `test_missing_current_text_and_picture_fail_closed`, `test_changed_geometry_is_not_accepted_as_same_template`, `test_label_only_answer_area_cannot_pass_text_coverage_gate`, `test_layout_only_expansion_keeps_content_and_geometry_checks` | **real** `pdf_from_docx` (local LibreOffice, isolated temp dirs) | **PASS** (13.9 s) — **pins `visual_review == 'REQUIRED'`** (line 31-35) |
| `tests/test_draft_exact_fonts.py` | 5 functions | mocks; two encode the **target** Word-only design | **2 of 5 currently FAIL** (see below) |
| `tests/integration/test_draft_layout_postgres.py` | `test_reference_adopt_confirm_export_restore_has_distinct_immutable_versions`, `test_explicit_standard_selection_changes_only_layout_and_expires_confirmation`, `test_edit_and_question_count_change_rebind_in_existing_section`, `test_late_artifact_cannot_restore_stale_download_or_overwrite_new_revision` | real Postgres **isolated DSN** (`os.environ['ZHIJUAN_DRAFT_FIRST_TEST_DSN']`); inserts a `COMPLETED` layout job with `quality PASS` + `visual_review PASS` | **not run** — `ZHIJUAN_DRAFT_FIRST_TEST_DSN`/`DATABASE_URL` unset in this shell (would mutate a test DB) |
| `tests/integration/test_layout_review_postgres.py` | `test_continue_double_click_history_and_stale_candidate`, `test_new_key_cannot_reset_existing_review_budget`, `test_cancelled_worker_cannot_apply_late_result` | same, real transactions; the second literally admits with key `'other-format'` and expects `WorkbenchConflict('不能新建')` | **not run** (same reason) |
| `tests/frontend_draft_layout.test.mjs` | `reference layout summary…`, `standard layout is labelled…`, `unreadable reference never becomes selected standard layout`, etc. | Node fixtures of `spec.layout_preferences` | not executed here (no frontend test runner used) |
| `tests/frontend_finalize_workflow.test.mjs` | finalize state machine | fixtures `{quality:{status:'PASS'},visual_review:{status:'PASS'},previews:[{format:'docx',…}]}`; a case sets `quality={status:'REVIEW',issues:[…]}` (line 20) | not executed here |

### Currently failing (read-only run)

`tests/test_draft_exact_fonts.py` — 2 errors:

1. `ExactFonts.test_missing_server_fonts_leave_downloadable_word_and_review`
   → `AttributeError: <module 'services.draft_first.layout_worker'> does not have the attribute 'render_template_docx'`
   (it patches `layout_worker.render_template_docx` / `layout_worker.pdf_from_docx`, but those live in
   `layout_preview.py`; it also expects `result['quality']['status']=='REVIEW'`,
   `previews == ['layout-preview.docx']`, `quality.output_pages is None` — i.e. **exactly the Word-only
   contract this task targets**, written against a superseded module layout).
2. `ExactFonts.test_word_artifact_saves_even_when_pdf_font_check_fails`
   → `KeyError: 'job_id'` / `'spec'` while driving `run_artifact_job` with a Mock job
   (the artifact job contract grew `job_id`/`input.spec`/`answer_template` requirements).

Both are untracked WIP tests whose intent matches the requested feature; they will need rewiring
(not deletion) when the Word-only path is implemented.

---

## (h) What would block a Word-only path

1. **Adoption requires PDF-quality PASS + AI-visual PASS** — `repository_layout.py:108-111`.
   Until both are format-scoped, no Word-only candidate can be adopted, so no final `student_docx`
   can be generated (artifacts only accept adopted `selected_layout`, `repository_artifacts.py:41-44`).
2. **Frontend finalize gate** — `finalizeState.ts:20-21, 28-35` requires `quality.status==='PASS'`
   and `visual_review.status==='PASS'`; adopt button also gated at `DraftLayoutPanel.tsx:54`.
3. **“PASS” honesty** — `check_template_output` hard-codes `visual_review:'REQUIRED'`,
   `wps_review:'REQUIRED'` (`template_quality.py:107`) and `tests/test_draft_template_quality.py:31-35`
   asserts it. A Word-only PASS therefore must not reuse `check_template_output`; a distinct
   `REVIEW`/`WORD_REVIEW` provenance is required (AGENTS.md: PASS/FAIL/REVIEW must be produced by
   the trusted service and bound to versions; failure/timeout must not default to pass).
4. **Download completeness gate** — `FINAL_KINDS` (`finalizeState.ts:8`) contains `*_docx` **and**
   `*_pdf`; `allReady` (line 39) requires every kind READY. A Word-only session that never builds
   `student_pdf` can never show “可下载”. Backend is fine (`artifact_worker` only requires quality PASS
   for `student_pdf`, line 52-60), but the UI/`kinds` selection must change or keep a `student_pdf` option.
5. **No format field in frozen input / idempotency** — `repository_layout.py:12, 49-50`,
   `repository_layout_continue.py:17-18`, adopt `repository_layout.py:94`. Without it, replay,
   rebuild and continuation collapse the two formats into one another.
6. **Anti-reset SQL keyed on content+source only** — `layout_review_history.py:23-34, 37-49`.
   A Word-only attempt on the same content/source as an existing job raises “不能新建/不能重置轮次”,
   and an older-format job can be mistaken for the latest review.
7. **Crash/resume** — no `draft_layout` requeue in `worker/reconciliation.py:5-17`
   (only `reference_layout`); `rebuild_binding` rejects `RECONCILING` (`layout_continuation.py:12-13`).
   A Word-only job that crashes mid-render stays `RECONCILING` until a user action.
8. **PDF-only measured geometry** — `review_geometry`/`page_metrics` (`layout_metrics.py:6-21`) and
   `change`-related quality fields (`output_pages`, `page_count_format`) become `None`/`UNAVAILABLE`;
   any consumer assuming them (frontend `DraftLayoutPanel.tsx:35` prints `参考卷 X 页，新卷 Y 页`)
   must handle the Word-only shape.
9. **Renderer identity** — `layout_state.py:41` requires `compiled.renderer == RENDERER_VERSION`;
   Word-only does not change `RENDERER_VERSION`, so `renderer_current` stays true (no blocker, but
   `quality.checks` is the only place to tell the two review levels apart).
10. **Untracked WIP** — all files are `??`; any edit risk includes touching files another teammate is
    creating concurrently. Write scopes must be claimed before implementing.

---

## Verification log (read-only)

```
.venv/bin/python -m unittest tests.test_layout_adoption_guard tests.test_layout_rebuild_gate \
  tests.test_layout_continuation tests.test_layout_checkpoint tests.test_layout_metrics \
  tests.test_draft_layout_worker -v                      → Ran 18 tests, OK
.venv/bin/python -m unittest tests.test_layout_review_loop tests.test_layout_visual_chain \
  tests.test_layout_completion_edges tests.test_layout_independent_acceptance \
  tests.test_layout_visual_review_flow -v                → Ran 25 tests, OK
.venv/bin/python -m unittest tests.test_draft_layout_route_permissions -v → Ran 1 test, OK
.venv/bin/python -m unittest tests.test_draft_template_quality -v       → Ran 5 tests, OK
.venv/bin/python -m unittest tests.test_draft_exact_fonts -v            → Ran 5 tests, FAILED (errors=2)
```

No model calls, no network calls; the only external process is local headless LibreOffice inside
`test_draft_template_quality` (isolated temp dir, no writes outside the test tmpdir).
