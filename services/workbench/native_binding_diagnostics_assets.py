"""Bounded initial choice/diagram diagnostics; no raw source or model prose."""
import math
import re
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import own_nodes, NS
from services.reference_layout.native_selectors import flatten_selectors
from .native_private_image_geometry import occurrence_geometry


def choice_and_image_diagnostics(source, structure, proposal):
    questions = {}
    def visit(question):
        questions[question['id']] = question
        for child in question.get('children', []): visit(child)
    for section in structure['sections']:
        for question in section['questions']: visit(question)
    _,paragraphs=source_tree(source)
    failures=[];actual={}
    for entry in proposal['bindings']:
        pid=entry['paragraph_id']
        if pid not in paragraphs:continue
        try:atoms=flatten_selectors(entry['selectors'])
        except ValueError:
            atoms=[atom for value in entry['selectors'] for atom in (value if isinstance(value,list) else [value]) if isinstance(atom,str)]
        atoms+=flatten_selectors(list(entry['images'].values()))
        for atom in atoms:
            parts=atom.split('/')
            if len(parts)<3 or parts[1]!='option':continue
            owner=parts[0];question=questions.get(owner)
            from .native_initial_choices import is_choice_leaf
            if question is None or not is_choice_leaf(question):
                failures.append({'code':'NATIVE_INITIAL_CHOICE_OWNER_INVALID','paragraph_id':pid,
                    **({'frozen_owner':owner,'frozen_kind':question.get('kind'),'use_prompt_not_option':not question.get('children')} if question is not None else {})})
                continue
            option=parts[2]
            if not re.fullmatch(r'[A-Da-d]',option):
                failures.append({'code':'NATIVE_INITIAL_CHOICE_ID_INVALID','paragraph_id':pid,'allowed_owner':owner,
                    'candidate_compound_id':option if re.fullmatch(r'[A-Da-d]{2,4}',option) else None,
                    'allowed_option_ids':['A','B','C','D','a','b','c','d']})
                continue
            actual.setdefault(owner,set()).add(option)
        blips=own_nodes(paragraphs[pid],'.//a:blip')
        for rid,selector in entry['images'].items():
            if isinstance(selector,list):
                from services.workbench.native_private_image_geometry import validate_display_shapes
                try: validate_display_shapes(source,[entry],proposal.get('asset_semantics',{}))
                except ValueError as exc: failures.append({'code':str(exc),'paragraph_id':pid})
                continue
            semantic=proposal.get('asset_semantics',{}).get(selector,{})
            if semantic.get('diagram_kind')!='scientific':continue
            matching=[node for node in blips if node.get('{'+NS['r']+'}embed')==rid]
            if len(matching)!=1:
                failures.append({'code':'NATIVE_IMAGE_DISPLAY_FRAME_AMBIGUOUS','paragraph_id':pid});continue
            geometry=occurrence_geometry(paragraphs[pid],matching[0],blips)
            candidate=(semantic.get('diagram_shape') or {}).get('aspect_ratio')
            expected=geometry['display_aspect_ratio']
            if type(candidate) not in (int,float) or candidate!=expected:
                safe_candidate=candidate if type(candidate) in (int,float) and math.isfinite(candidate) else None
                failures.append({'code':'NATIVE_SCIENTIFIC_DISPLAY_RATIO_CHANGED','paragraph_id':pid,
                    'relationship_id':rid,'expected_display_aspect_ratio':expected,
                    'candidate_aspect_ratio':safe_candidate,'display_extent_emu':geometry['display_extent_emu'],
                    'source_crop':geometry['source_crop'],'ratio_policy':'COPY_EXACT_TRUSTED_DISPLAY_RATIO_NOT_INTRINSIC'})
    for owner,question in questions.items():
        from .native_initial_choices import is_choice_leaf
        if not is_choice_leaf(question):continue
        letters=sorted(actual.get(owner,set()))
        if not 2<=len(letters)<=4 or letters not in [list('ABCD'[:len(letters)]),list('abcd'[:len(letters)])]:
            failures.append({'code':'NATIVE_INITIAL_CHOICE_COVERAGE_REQUIRED','allowed_owner':owner,
                'present_option_ids':letters,'required_count_range':[2,4],
                'allowed_case_policy':'CONSECUTIVE_A_TO_D_OR_a_TO_d_SOURCE_CASE'})
    return failures
