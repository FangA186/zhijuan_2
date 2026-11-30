"""Prevent standard rendering from claiming a reference-template final export."""


def assert_standard_final(spec):
    prefs = spec.get('layout_preferences') or {}
    if prefs.get('source') == 'reference_major_layout_v1' and not prefs.get('binding_hash'):
        raise ValueError('参考版式尚未完成内容绑定；可继续编辑和标准初稿预览，不能生成参考版式定稿')
    if prefs.get('layout_status') in {'UNKNOWN', 'UNSUPPORTED', 'READ_FAILED', 'NOT_DETERMINED', 'PARTIAL'}:
        raise ValueError('版式尚未确定；请恢复参考来源或明确选择标准版式')
