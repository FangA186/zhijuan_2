# DEV-16 blocked generation feedback — development check

OFFLINE_PASS; real browser verification is root-owned and is not claimed here.

Before: workflow.stage=blocked with completed planning task fell through the normal progress card. isPlanning also read task.stage=planning without considering terminal status, producing “AI规划正在…”/“处理中”, animated stage markers and an invented 15% progress width. The observed LAYOUT_UNAVAILABLE blocker therefore appeared to be running.

After: generationProgressState gives blocked priority, then explicitly distinguishes reconciling, partial failure, failure, completion, pause/cancellation, completed planning and genuinely active task statuses. The actual blocked/completed-planning shape states that planning completed but paper generation is blocked, that no paper has been generated, and shows the trusted summary and need to handle layout/source/template binding. It has no animation, progress percentage or replan/retry button. Reconciling is static and has no resend action. Completed planning without a blocker is also static. Partial failure keeps good results and refers only to the existing separately guarded failed-slot action. Existing genuine failure action, active count progress and completed draft display remain supported.

Changed ownership: ConversationGenerationProgress.tsx; new generationProgressState.ts; frontend_generation_progress_state.test.mjs. No guidance card, textbook hook, API, worker or compiler change.

11 targeted frontend regressions PASS (actual blocked fixture, completed planning, partial failure, pause/cancel, active 3/12, completion, failure callback, no reconciling resend, existing failed-slot guard and message layout). TypeScript/Vite build PASS. Logs: generation-progress-regression.log and generation-progress-build.log. Initial DEV-16 search preceded registration and was rejected; registered task search is recorded in generation-progress-bug-search.log. Root also retains the original task search receipt.

No browser/API/model/database/service/restart/commit operation was performed. This does not resolve the underlying layout capability blocker or certify final paper generation.
