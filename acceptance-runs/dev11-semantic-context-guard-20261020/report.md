# DEV-11 public/context partition preservation — 2026-10-20

## Result

31 targeted offline tests PASS in tests.log, including six new context-partition tests. Code-line gate and diff check PASS. No model call, service restart, live database write, real proposal edit/adoption or Git commit was performed.

before.log preserves the meaningful failure: the full semantic compiler accepted a synthetic v1 grouped public rating atom changed to unused context/title while its component role disappeared; the new rejection assertion failed with “ValueError not raised.” After the guard change, the same full-compiler case raises NATIVE_SEMANTIC_CONTEXT_PARTITION_CHANGED.

## Narrow change

For each existing source text part, flatten its old and proposed selector atoms, retain the existing total-atom-count guard, and require its context selectors to remain exactly equal. Equal total counts plus equal context identities preserve the count of public noncontext atoms. Context cannot be introduced, removed, changed or moved to another part. Existing context owners stay unchanged; grouped public question/material owners may still be rebound.

The compiler's previous expected-public set was derived from the proposed selectors after excluding context. Grouped source owners were allowed to change selectors. Those two rules together permitted a public component to become context without violating closure. The new guard closes that specific route without changing roles, atom-count rules, source actions, images or any output schema.

Tests cover the full-compiler exploit, legitimate v1→v2 compilation, original record/proposal immutability, existing context identity and per-part location, valid mixed context plus merged A/B option selector parts with owner rebinding, and retained composite-atom count rejection.

No rating/table-cell rule was changed. The actual c1 proposal did not change its context partition; this repair does not replace its separate student-section and missing-role corrections. Root coordinates Bug/Notion/decision/impact records and final business acceptance. Independent reconciliation review passed; reviewer separately ran all six new tests PASS and found no blocking issue.

## Runtime surface

Only services/workbench/native_semantic_guard.py and the new tests/test_native_semantic_context_guard.py were changed for this repair. The runtime guard runs in the application compiler; no new budget-container helper or mount is introduced. Deployment/reload and all real proposal/visual acceptance remain root responsibilities.
