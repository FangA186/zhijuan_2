"""Keep explicit source task types that canonical short-answer kinds cannot express."""
from services.reference_layout.native_semantics_projection import projection


def attach_task_requirements(slot, native, structure):
    def leaves(nodes):
        return [leaf for q in nodes for leaf in (leaves(q['children']) if q.get('children') else [q])]
    translations = {q['id'] for q in leaves([q for s in structure['sections'] for q in s['questions']])
                    if q['kind'] == 'translation'}
    targets = {projection(native)[source+'/prompt/0'] for source in translations
               if source+'/prompt/0' in projection(native)}
    def visit(item):
        key = item.get('template_slot_id')
        for requirement in item.get('native_content_requirements', []):
            if (key, requirement['component_path']) in targets:
                requirement['required_task'] = 'translation'
        for child in item.get('child_slots', []): visit(child)
    visit(slot)
