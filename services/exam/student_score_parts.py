"""Answer-free subscore facts for fixed source components."""

def validate_score_parts(values):
    if not isinstance(values,list) or not 2<=len(values)<=12 or any(type(v) is not int or not 0<v<=100000 for v in values):
        raise ValueError('NATIVE_PRINTED_SCORE_PARTS_INVALID')
    return list(values)


def score_parts_match(text,values):
    from services.workbench.pdf_component_scores import printed_part_values
    return isinstance(text,str) and printed_part_values(text)==validate_score_parts(values)
