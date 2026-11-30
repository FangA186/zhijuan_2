"""Public-only native rendering with exhaustive source and content bindings."""
import copy
from io import BytesIO

from PIL import Image

from .native_manifest import source_tree, validate_manifest
from .native_model import NS, parts, q
from .native_package import sanitized, write_package
from .native_public import public_atoms
from .native_selectors import render_selector
from .native_printed_labels import question_label_map
from .native_structural_layout import preserve_source_answer_rule, keep_leaf_options_with_stem
from .native_text import clean_revision_markup, fill_paragraph, reject_unsafe_fields


def render_native_public(source, structure, manifest, questions, *, asset_resolver=None, public_context=None, question_aliases=None, selector_aliases=None, presentation_report=None, table_layout_report=None, numbering_roles=None, semantic_components=None, public_assets=None, asset_transform=None, shared_choice_bindings=None):
    """Return DOCX bytes only; admission, conversion and fit remain caller duties.

    asset_resolver is a trusted service callback returning validated PNG bytes;
    no model-supplied byte/hash assertion is treated as authority.
    """
    validate_manifest(source, structure, manifest)
    if numbering_roles is not None and not isinstance(numbering_roles, dict):
        raise ValueError('NATIVE_NUMBERING_ROLES_INVALID')
    numbered = set()
    printed_labels = question_label_map(structure)
    atoms = public_atoms(questions)
    if shared_choice_bindings:
        from .native_shared_choice_projection import compose_shared_choice_atoms
        atoms, shared = compose_shared_choice_atoms(questions,atoms,shared_choice_bindings)
        if presentation_report is not None: presentation_report['shared_choice_banks']=shared
    aliases = question_aliases or {}
    from .native_score_labels import question_scores, restore_score
    printed_scores = question_scores(questions, aliases, structure)
    if selector_aliases is not None:
        from .native_boolean_presentation import compose_boolean_options
        atoms, presentation = compose_boolean_options(questions, atoms, selector_aliases, semantic_components)
        if presentation_report is not None:
            presentation_report.update(presentation)
    from .native_components import remap_public_atoms
    atoms, reverse = remap_public_atoms(atoms, manifest, aliases, selector_aliases)
    context = public_context or {}
    if any(not key.startswith('context/') or not isinstance(value, str)
            for key, value in context.items()):
        raise ValueError('NATIVE_PUBLIC_CONTEXT_INVALID')
    from .native_render_assets import add_public_assets, ImageOccurrences
    add_public_assets(atoms, context, public_assets)
    occurrences = ImageOccurrences(source)
    atoms.update({key: ('text', value) for key, value in context.items()})
    root, paragraphs = source_tree(source)
    from .native_textboxes import textbox_mirrors, mirror_text, sanitize_textbox_ids
    mirrors = textbox_mirrors(root)
    used, replacements = set(), {}
    from services.workbench.native_requirements import answer_space_requirements
    owner_ids=set(printed_labels)|{g['id'] for g in structure.get('material_groups',[])}
    owner_ids.update(key.split('/')[0] for key in atoms if not key.startswith('context/'))
    answer_spaces=answer_space_requirements(manifest,{owner:owner for owner in owner_ids},
        {'components':semantic_components} if semantic_components is not None else None)

    def check_space(question):
        if question.get('answer_space_lines', 0) > sum(answer_spaces.get(owner, 0) for owner in reverse.get(question['local_id'], [question['local_id']])):
            raise ValueError('NATIVE_ANSWER_SPACE_UNMAPPED')
        for child in question['children']:
            check_space(child)
    for question in questions:
        check_space(question)
    section_id = manifest.get('student_section_id')
    student_section = (copy.deepcopy(paragraphs[section_id].find('w:pPr/w:sectPr', NS))
        if section_id else None)

    def consume(selector, kind):
        if selector not in atoms or selector in used or atoms[selector][0] != kind:
            raise ValueError('NATIVE_PUBLIC_BINDING_MISSING_OR_DUPLICATE')
        used.add(selector)
        return atoms[selector][1]

    def render_part(text, selector):
        from .native_section_captions import verified_writing_caption
        caption = verified_writing_caption(text, structure) if isinstance(selector,str) else None
        if caption is not None:
            consume(selector, 'text')
            return caption
        if numbering_roles is not None and isinstance(selector, str) and selector in numbering_roles:
            from .native_numbering_roles import render_numbering_role
            numbered.add(selector)
            role = numbering_roles[selector]
            rendered = render_numbering_role(text, consume(selector, 'text'), role)
            from .native_section_captions import restore_section_caption
            rendered = restore_section_caption(text,rendered,structure)
            return restore_score(text, rendered, role['label_owner_id'], printed_scores)
        rendered = render_selector(text, selector, consume, printed_labels,
                                   numbering_roles=numbering_roles, numbered=numbered)
        from .native_section_captions import restore_section_caption
        rendered = restore_section_caption(text,rendered,structure)
        from .native_public_metadata import restore_metadata
        rendered = restore_metadata(text, rendered, structure, context, selector=selector)
        owner = selector.split('/')[0] if isinstance(selector, str) else None
        if owner in {g['id'] for g in structure.get('material_groups',[])}:
            from services.workbench.native_letter_banks import restore_letter_label
            rendered = restore_letter_label(text, rendered)
        return restore_score(text, rendered, owner, printed_scores) if isinstance(selector,str) and '/prompt/' in selector else rendered

    keep_leaf_options_with_stem(root, paragraphs, manifest, questions, semantic_components, selector_aliases)
    from .native_pagination import apply_native_pagination
    pagination = apply_native_pagination(root, paragraphs, manifest, questions, semantic_components, selector_aliases)
    from .native_student_envelope import prepare_envelope, render_envelope_entry
    envelope = prepare_envelope(root, paragraphs, manifest, structure, context, presentation_report, selector_aliases)
    for entry in manifest['entries']:
        node = paragraphs[entry['paragraph_id']]
        if render_envelope_entry(entry, node, envelope, consume, numbering_roles, numbered): continue
        if node in mirrors:
            continue  # Trusted duplicate representation has no independent public atom.
        if entry['action'] == 'exclude':
            # Excluding section geometry would silently select the teacher page setup.
            node.getparent().remove(node)
            continue
        if entry['action'] == 'blank':
            if not preserve_source_answer_rule(node, entry):
                from .native_public_metadata import restore_blank_metadata
                originals = [''.join(n.text or '' for n in group) for group in parts(node)]
                metadata = [restore_blank_metadata(value, structure, context) for value in originals]
                if not originals or not any(metadata) or metadata != originals:
                    fill_paragraph(node, metadata)

            continue
        fixed = entry.get('fixed_option_labels', {})
        values = [fixed[str(index)] if str(index) in fixed else render_part(
            ''.join(item.text or '' for item in group), selector)
            for index, (group, selector) in enumerate(zip(parts(node), entry['selectors'], strict=True))]
        from .native_blank_presentation import present_response_blanks
        values = present_response_blanks(node, entry, values, semantic_components, presentation_report)
        from .native_printed_labels import source_label_prefix
        literal_prefixes = []
        for group, selector in zip(parts(node), entry['selectors'], strict=True):
            role = (numbering_roles or {}).get(selector) if isinstance(selector, str) else None
            raw = ''.join(item.text or '' for item in group)
            if role: prefix = role['source_prefix']
            elif isinstance(selector, str): prefix = source_label_prefix(raw, printed_labels.get(selector.split('/')[0]))
            else: prefix = ''
            literal_prefixes.append(prefix if '【' in prefix else '')
        fill_paragraph(node, values, literal_prefixes=literal_prefixes)
        for rid, selector in entry['images'].items():
            if isinstance(selector, list):
                from .native_option_group_render import render_option_group
                if asset_resolver is None: raise ValueError('NATIVE_TRUSTED_ASSET_RESOLVER_REQUIRED')
                data = render_option_group(source, node, rid, selector, consume, asset_resolver)
                replacements[occurrences.bind(node,rid)] = data
                continue
            block = consume(selector, 'asset')
            if asset_resolver is None:
                raise ValueError('NATIVE_TRUSTED_ASSET_RESOLVER_REQUIRED')
            data = asset_resolver(block['asset_id'], block['alt'])
            if not isinstance(data, bytes) or not data.startswith(b'\x89PNG\r\n\x1a\n'):
                raise ValueError('NATIVE_TRUSTED_PNG_REQUIRED')
            with Image.open(BytesIO(data)) as image:
                if image.format != 'PNG' or image.width * image.height > 40_000_000:
                    raise ValueError('NATIVE_IMAGE_CAPACITY_EXCEEDED')
                image.verify()
            if asset_transform is not None:
                data = asset_transform(data, block, node, rid, entry['paragraph_id'])
            replacement_id = occurrences.bind(node, rid)
            replacements[replacement_id] = data
    mirror_text(root, mirrors)
    sanitize_textbox_ids(root)
    if numbering_roles is not None and set(numbering_roles) != numbered:
        raise ValueError('NATIVE_NUMBERING_ROLES_UNMAPPED')
    if set(atoms) - set(context) != used - set(context):
        raise ValueError('NATIVE_PUBLIC_CONTENT_UNMAPPED')
    if student_section is not None:
        for boundary in root.xpath('//w:pPr/w:sectPr', namespaces=NS):
            boundary.getparent().remove(boundary)
        body = root.find('w:body', NS)
        for section in list(body.findall('w:sectPr', NS)):
            body.remove(section)
        body.append(student_section)
    from .native_table_layout import allow_table_row_growth
    table_layout = allow_table_row_growth(root)
    if semantic_components is not None and selector_aliases is not None:
        table_layout["pagination"] = pagination
    if table_layout_report is not None:
        table_layout_report.update(table_layout)
    clean_revision_markup(root)
    reject_unsafe_fields(root)
    # Header/footer may contain old questions or private material. They need their
    # own semantic binding support before this renderer can retain those parts.

    for node in root.xpath('//*[local-name()="docPr" or local-name()="cNvPr"]'):
        for key in ('name', 'descr', 'title'):
            if key in node.attrib:
                node.set(key, 'student-figure')
    package, _ = sanitized(BytesIO(source), root, replacements,
        expected_image_count=len(replacements), relationship_clones=occurrences.clones, title='学生试卷', creator='知卷原生学生卷')
    output = BytesIO()
    write_package(package, output)
    return output.getvalue()
