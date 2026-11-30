# Empty-tail bounded repair — development check

New source-derived scope and AI-output validator only; no proposal adoption, model call, database write, or service action.

- `derive_empty_part_scope(source, structure, previous)` returns a digest-bound scope or `None`. All fresh diagnostics must be the two supported empty-part/response-blank codes; truncated or unrelated failures refuse admission. Scalar tails must be unique response-blank roles and removal must leave dense indices.
- `validate_scoped_repair(new, previous, scope)` permits only mandatory nulling of scoped text selectors and deletion of their corresponding roles. Other fields, images, answer spaces, actions, hashes, section, asset semantics and role metadata must remain identical. Keyed arrays may reorder; duplicates refuse validation. Caller must rederive the scope from frozen source and structure.
- Three targeted tests pass, covering exact removal/no mutation, collateral changes and scope tampering, unrelated/truncated diagnostics, sparse/non-tail paths, duplicate roles, and empty/whitespace text nodes. See `tests.log`.

Live persisted candidate `58bb62ec-0cae-446e-9a2f-ce91da20eb1e` was read without mutation. Fresh diagnostics have two failures at `xml-p86`, part 1, selector `q15/option/C/1`; both describe the same slot under the existing stripped-text diagnostic. The material-order diagnostic is gone. Exact XML inspection **corrected the initial zero-character interpretation**: the group contains two w:t nodes with respectively one and five ASCII spaces (U+0020). Therefore the approved zero-character-only predicate correctly returns `None` for this actual candidate. Root was informed immediately; these layout spaces are not silently admitted as zero characters.

Root explicitly approved permitting w:t nodes only when every `.text` is `None` or `''`. Three tests pass with two zero-character nodes as a positive fixture; ASCII space, NBSP, zero-width space and underscore all refuse scope derivation.

This is an offline development check, not final business acceptance.
