# Desktop Acceptance Report — Preview Annotation Binding for Continuation Paragraphs & Document Blocks

- **Date**: 2026-11-23
- **Environment**: Local Vite dev server (`http://localhost:3000`) + FastAPI (`http://127.0.0.1:8000`)
- **Viewport**: Desktop Chrome `1280×800`
- **Session**: `f296c788-16c6-5ecf-afec-5c9e44f8504c`
- **Paid Model Calls Triggered**: 0

## Root Cause
Each multi-line draft node (e.g. `q1`, `q2`, `q3`–`q7`, `q9`, `q10`, `q10_ans`) only writes its unique Word bookmark (`w:bookmarkStart`) on its first paragraph (`<p>`). `PreviewAnnotationLayer` previously only attached `data-annotation-nodes` to `anchor.closest('p')`, leaving all continuation lines (like `（1）__________ （2）__________`) and unbookmarked document blocks (like the exam title) without hover outlines or node bindings.

## Fix
- Added [previewAnnotationBind.ts](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/pages/conversation/previewAnnotationBind.ts) to propagate owning `node_id`s to continuation paragraphs whose normalized text belongs to the preceding bookmarked node (plus multi-row `answer_space` blanks), and mark remaining visible leaf/direct-text paragraphs (e.g., exam title, metadata) as `data-annotation-block="document"`.
- Updated [PreviewAnnotationLayer.tsx](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/pages/conversation/PreviewAnnotationLayer.tsx), [usePreviewAnnotations.ts](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/pages/conversation/usePreviewAnnotations.ts), and [previewAnnotations.css](file:///Users/fangzengxing/zhijuan_spec_v1_4/apps/web/src/pages/conversation/previewAnnotations.css) to highlight and capture both content and document targets cleanly (defaulting unbound document targets to `scope: 'document'`).

## Verification Summary
- Changed file line counts: `previewAnnotationBind.ts` (107), `PreviewAnnotationLayer.tsx` (80), `usePreviewAnnotations.ts` (38), `previewAnnotations.css` (32) — all well within the 200-line limit. *(Note: repo-wide `check_code_lines.py` flagged an unrelated untracked file `apps/web/src/pages/presentations/usePresentationJob.ts` at 201 lines; untouched.)*
- `cd apps/web && npm run build`: PASS.
- Desktop Chrome `1280×800` verification: PASS (`0` console errors, `0` page errors, `0` API failures):
  - `（1）__________` binds to `["q1"]`, shows green dashed hover outline, and clicking creates a valid `content` annotation without unbound warning.
  - `（5）__________` binds to `["q2"]`; `q3` sub-sentences bind to `["q3"]`; `q4` word rows bind to `["q4"]`.
  - Exam title `四年级上册语文第一、二、三、四单元练习卷` shows dashed hover outline, defaults to `scope: 'document'`, and quotes cleanly without leaking floating 密封线 text.

## Evidence
- `acceptance-runs/annotation-continuation-20261123/hover_blank_line_1280x800.png`
- `acceptance-runs/annotation-continuation-20261123/clicked_blank_line_1280x800.png`
