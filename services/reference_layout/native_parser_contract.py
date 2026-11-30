"""Private parser constraints for native semantic proposals (not author prompts)."""

PARSER_BINDING_RULES = """Return NativeTemplateSemanticBindingsV1 only.
Use only paragraph_id and image relationship IDs in native_source_inventory.
Do not invent source IDs, page coordinates, bounding boxes, section geometry,
image relationships, paragraph splits or inline text part counts.
Classify every source paragraph with text/image exactly once: replace for public
content to regenerate; blank for a genuine student response region; exclude for
private answer/solution content. Unknown/ambiguous ownership must fail parsing,
never classify it as a harmless fixed label. Every retained image needs an explicit
public semantic selector; no original source image is reused as generated content.

selectors has one entry per existing inline text part, in source order. A selector
addresses an author component, not an old source phrase or run index:
<local_id>/prompt/<block_index>, <local_id>/option/<option_id>/<block_index>,
<local_id>/prompt/<block_index>/header/<column>, or
<local_id>/prompt/<block_index>/cell/<row>/<column>.
Table example: q19/prompt/0/header/0 and q19/prompt/0/cell/1/0.
For source A/B options sharing one text part, use one ordered selector array
such as [q4/option/A/0, q4/option/B/0]; keep all actual source option labels.
There is no /table alias. Always include the existing target block index; never guess it.
For a single combined grade and subject heading with no separator, use
context/grade_subject_label; it derives only from confirmed public metadata.
Use separate grade_label/subject_label selectors for separate text parts.
Use null only when that inline text part is intentionally blank. Images maps each
existing source rId to a public asset block selector. Do not put answers or source
wording inside selectors. The trusted service must bind stable generated local_id,
option_id and block order before rendering; your proposal alone grants no authority.

For genuine answer-space blank paragraphs provide answer_space_for=<local_id>.
If multiple section geometries exist, student_section_id must cite the existing
paragraph containing the end of the student section. Do not select an answer
section or guess a boundary. Header content, unsupported objects, unresolved assets,
missing public components or capacity ambiguity remain explicit unsupported cases.
Never emit a LOCKED status, reviewer signature, PASS, accepted flag or certificate.
"""
