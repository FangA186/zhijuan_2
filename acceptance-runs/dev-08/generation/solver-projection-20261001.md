# DEV-08 solver public projection boundary

Status: `OFFLINE_PASS`. No model call was made by this check.

The running isolated solver entry rejected newly added, public-only fields because its exact allowlist lagged `contracts/public-question.schema.json`. The gateway now accepts the six optional structural fields defined by that contract (`section_id`, `section_title`, `section_order`, `order`, `template_slot_id`, `material_group_id`), checks their declared types and bounds, and still rejects unknown keys. Recursive private-field rejection remains in place.

The pre-change Bug search matched BUG-20260925-001/002 and BUG-20261001-004. Its query/result are preserved in `solver-search-receipt.json`; the shared canonical receipt was overwritten by a concurrent DEV-08 search before this copy, so the original search timestamp is explicitly unavailable rather than reconstructed.

Command:

```bash
ZHIJUAN_SKIP_DOTENV=1 DATABASE_URL='' .venv/bin/python -m unittest tests.test_solver_public_projection tests.hermes_adapter_cases_1 tests.hermes_adapter_cases_2 tests.test_dev08_generation tests.test_dev08_generation_boundaries tests.test_blind_isolation tests.test_solver_output tests.test_review_workflow -v
```

Result: 44 tests passed. The checks verify that root and child material-group metadata matches the public schema, private rubric data and unknown fields remain rejected, and the solver response's JSON-string `derived_answer` covers exactly the public child IDs and is accepted by `question_review.blind_check`. DEV-08's offline vertical fixture still exercises the planner/author/blind/reviewer flow using a fake adapter.

Runtime status: the business readiness endpoint returned `READY` through a direct loopback client with environment proxying disabled. The solver entry and budget proxy were restarted by the parent after checking that the recorded pending reservations were historical; this report does not claim a real solver run or live generation acceptance. Astra must verify the restarted entry in the authorized live flow.
