# Inline sent-file references — frontend development check

OFFLINE_PASS for the narrow rendering behavior; browser verification and full integration build are pending root's shared DTO/progress component integration.

Sent message text is split only against that message's real reference metadata, using original mention_name (name fallback), exact longest-first matching and React text nodes. Multiple occurrences remain in their original sentence positions. Literal @ text has no binding without a real reference. Same-name references to distinct asset IDs are ambiguous and remain ordinary text with separate trailing file chips. Non-mentioned attachments render once as trailing inline chips, without duplicate large cards or galleries.

Preview resolves only a READY original file with exact current snapshot identity/session/exam. URLs come from registered file metadata, never text/reference payload URLs. Available chips open the existing preview modal and download entry; unavailable/foreign files are visibly disabled. Displaying an original mention filename does not replace the trusted URL or asset identity.

Visible role labels and engine badges are removed, with article accessibility names retained. User message bubbles contain text/files only; completed execution results move to separate left nodes. Pending analysis mounts root's ConversationAnalysisProgress once. Export/history callbacks and existing assistant guidance/native/reference-layout/generation/file controls are preserved.

7 targeted tests PASS: exact original names, repeated/longest names, literal/ambiguous references, unmentioned attachments, trusted identity, modal dispatch, safe text rendering, user-only pending state, no duplicate attachments, left execution placement and retained business callbacks. Logs: inline-files-tests.log. Files remain below 200 physical lines. No API/model/database/browser/service/commit action performed.
