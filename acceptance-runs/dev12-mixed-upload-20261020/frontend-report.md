# DEV-12 mixed attachment purposes — frontend development check

Status: OFFLINE_PASS; browser verification belongs to root and is not claimed here.

Each pending attachment exposes a reference-paper/supplementary purpose selector with its existing file icon and mention support. Defaults choose the first PDF/DOCX as the reference paper regardless of original index; other attachments become supplementary. An image-only batch defaults to reference pages. Choices follow File identity across reorder/removal; removing the main paper does not silently promote a supplementary document. An empty reference selection or mixed primary formats produces a visible reason and disables sending.

Purpose selection is independent of mention references. The upload wire field is `structure_upload_indexes`; API argument seven is a separate purpose DTO. Existing callers omitting the argument retain their previous payload and mutation signature. New UI sends an explicit selection. Primary grouping remains one PDF/DOCX or multiple images; supplementary files can mix supported formats. Already uploaded files have no purpose editor.

File order, mention indices and purpose indices are frozen before asynchronous fingerprinting. Purpose participates in the mutation signature, preventing reuse of an unrelated pending operation. Failed or unknown requests retain the current draft through existing send handling.

Validation: 31 targeted frontend tests PASS, including mixed PDF/image, nonzero document index, image-only defaults, identity/reorder/removal, no-primary denial, strict primary grouping, original no-purpose compatibility, seventh-argument wire JSON, selectors/permission disabling and asynchronous snapshot mutation. Existing mention, IME and reconnect checks also passed. TypeScript/Vite build PASS (existing bundle-size warning only). Logs: `frontend-tests.log`, `frontend-build.log`; search receipt: `bug-search.json`.

No browser, real API, model, database, service, ledger or commit action was performed. This report does not establish APP-E2E or final product acceptance.

## Text-only regression correction

Independent review identified that the real hook supplies an empty purpose selection even without pending files. The initial validator incorrectly treated that message as an empty upload batch. The new real-hook regression reproduced the failure before the fix (`text-only-before-failure.log`). Empty selection with no files now normalizes to omitted purpose; nonempty indices without files still reject. The hook test covers ordinary text, an uploaded-original reference, and unknown network failure retaining both draft and retry idempotency key. Updated related suite: 32 PASS; build PASS. No browser verification is claimed for this correction.

## Persisted purpose projection

Optional `source_purpose` is represented on original-file and message-reference DTOs. Supplementary original capsules/gallery show their purpose; their status reports storage only and does not inherit main-paper structure failure or claim reading. Gallery image accessible labels remain unchanged. Automatic preview prioritizes non-supplementary files, including a main DOCX at a nonzero upload index; manual supplementary previews remain available. Legacy files with no purpose retain their prior preference. Direct role-projection/attachment identity/status tests: 9 PASS (`purpose-projection-tests.log`); updated build PASS. Browser verification remains delegated to root.
