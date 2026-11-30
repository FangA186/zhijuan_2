# Native production core integration checkpoint

2026-10-17: OFFLINE component validation only. No Hermes invocation, database change,
certificate, LOCKED state, webpage acceptance, PDF fit result or production completion.

New reusable production modules: native_manifest, native_public, native_render.
They do not import acceptance artifacts, source-specific native_model.analyze,
native_contract, old authored slots, source SHA allowlists or fixed question counts.
They reuse only OOXML namespace/inline grouping, native_text run rebuilding and
native_package reachable-part sanitization. Existing six-figure experiment keeps
its default count; new production renderer supplies its actual replacement count.

Input bindings must come from the private parser plus trusted source validation.
`native_source_inventory` lists existing xml-pN, inline text part counts, embedded
rIds and section anchors, without inventing page coordinates. The proposal schema
is contracts/native-template-bindings-v1.schema.json. `compile_native_manifest`
checks exhaustive source coverage and source/structure/node fingerprints; output
is a manifest, explicitly not an admission certificate. Atom selectors expose only
validated PublicQuestion prompt, options, table headers/cells and asset references.
Every atom is consumed exactly once. No arbitrary dict path can access private.

Positive test replaces old question and removes a separate private answer source
paragraph while retaining editable Word content. Negative tests reject changed
source/structure, missing source coverage, duplicate or missing public atoms,
private payload, and incomplete image binding. Seven tests pass in tests.log.
Fixture is synthetic and is not the current grade-three upload or final acceptance.

Remaining integration work: parser-produced semantic bindings, stable author
component identities, public header/material/section selectors, trusted image
producer/registry/PNG resolver, source-native header binding, capacity/PDF fit,
automatic system admission and same real webpage task. Current core explicitly
rejects unknown block types, unsupported objects, unresolved inline/image mappings,
unmapped requested answer space, unbound headers and ambiguous section boundaries.
It does not remove pictures or convert assets/tables silently to text. Public-only
student render now suppresses teacher listening-script artifacts; full mode retains
legacy behavior. Complete current grade-three Word is NOT verified.

## Extended checkpoint

23 offline tests now pass, including existing counting-rod regressions, 10-node
horizontal map/alt bounds, typed public diagram integrity, and actual native image
replacement from a trusted pinyin PNG. Public diagrams use deterministic PNG,
server metadata holding spec/renderer/hash/alt, and readable public alt; no arbitrary
SVG or network execution. CJK font availability and per-character glyph checks fail
closed. PNGs pinyin.png, mind-map.png and dialogue.png were visually inspected;
first map arrow direction was corrected before final rerender.

The actual authorized source was inventoried and rendered with the production core
into real-source-fixture.docx (139 synthetic public atoms, no prior author fixture).
This tests native package handling, not teaching quality or generation. Existing
source student section geometry was explicitly selected by its existing xml-p141
anchor for this isolated source probe; no production code contains that anchor,
source hash, body index, question count or rId constants. Source header VML geometry
is bounded and rebuilt using fresh generic binding-strip/student-field text; old
header text/IDs/relationships are discarded. Footer fields are freshly rebuilt.
All paragraph section boundaries are removed and the selected student section
becomes the sole body geometry, so teacher section layout cannot override it.
source-inventory.json and source-capability.json record this mechanical capability.
No PDF or webpage acceptance is claimed for this fixture.

Final APIs: render_native_public(source, structure, manifest, questions,
asset_resolver=load_native_diagram_png, public_context=whitelisted context,
question_aliases={source_question_id:generated_local_id}) -> DOCX bytes.
Native generated-paper branch requires independent DRAFT_ONLY_READY system record,
manifest/capability/renderer fingerprints, and produces REVIEW/accepted=false draft
report. The existing actual DOCX-to-PDF converter is used; unverified visual fit is
never promoted to FIT. Full generation mode remains compatible.

Latest combined suite: **25 tests PASS** in tests.log. The native_generated boundary
unit test injects a one-page PDF for the converter only to verify review reporting;
this explicitly is not an actual converter/PDF-fit claim. Capability/renderer and
publication flag tampering are rejected. `check_code_lines.py`: zero maintained
files exceed 200 lines. Actual diagram samples were inspected with the image viewer;
CJK glyph checks reject missing characters rather than using DejaVu fallback boxes.
