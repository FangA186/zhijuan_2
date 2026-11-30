"""Persist trusted capability limits without accepting native bindings for unsupported sources."""
import copy
from .native_parser_capability import parser_native_capability

CAPABILITY_FIELD = '原生版式与配图'
CAPABILITY_REASON = ('原卷含旧式内嵌对象、矢量图或较多配图，本次仅提取试卷结构；'
    '原图已保留，完整图片理解和原生保真排版仍须核对，不能视为绑定或排版通过。')


def annotate_structure_capability(structure, bundle):
    capability = parser_native_capability(bundle)
    if capability['mode'] != 'STRUCTURE_ONLY':
        return structure, None
    if structure.get('native_binding_proposal') is not None:
        raise ValueError('NATIVE_BINDING_UNSUPPORTED_FOR_SOURCE')
    result = copy.deepcopy(structure)
    item = {'field': CAPABILITY_FIELD, 'reason': CAPABILITY_REASON}
    if item not in result.get('unresolved', []):
        result.setdefault('unresolved', []).append(item)
    return result, capability
