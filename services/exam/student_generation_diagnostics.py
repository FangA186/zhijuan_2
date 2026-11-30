"""Trusted finite drawing errors for model repair; never echo arbitrary exception text."""
DRAWING_ERRORS = {
    'Invalid scientific points': 'DIAGRAM_POINTS_LINE_ARROW_NEED_EXACTLY_TWO_PAIRS_OF_X_Y_POLYLINE_NEEDS_2_TO_40_PAIRS',
    'Invalid scientific point': 'DIAGRAM_POINT_EACH_ITEM_MUST_BE_EXACTLY_TWO_NUMBERS_X_Y_NOT_FOUR',
    'Scientific label ink outside canvas': 'DIAGRAM_LABEL_FULL_GLYPH_BOUNDS_MUST_FIT_CANVAS_SHORTEN_OR_MOVE_TEXT',
    'Scientific panel ink bounds overlap': 'DIAGRAM_PANEL_INK_BOUNDS_MUST_NOT_OVERLAP_SEPARATE_ALL_PANELS',
    'Public diagram font cannot render requested character': 'DIAGRAM_LABEL_HAS_UNSUPPORTED_GLYPH_USE_SUPPORTED_CHARACTERS',
    'Public diagram font unavailable for requested characters': 'DIAGRAM_LABEL_HAS_UNSUPPORTED_GLYPH_USE_SUPPORTED_CHARACTERS',
    'Invalid scientific primitive fields': 'DIAGRAM_PRIMITIVE_FIELDS_MUST_MATCH_TYPE_EXACTLY',
    'Zero length scientific segment': 'DIAGRAM_SEGMENT_ENDPOINTS_MUST_DIFFER',
    'Missing scientific panel': 'DIAGRAM_EVERY_DECLARED_PANEL_NEEDS_VISIBLE_ELEMENTS',
}


def public_generation_error(exc):
    code = getattr(exc, 'diagnostic_code', None)
    if isinstance(code, str) and len(code) <= 180:
        return code
    return DRAWING_ERRORS.get(str(exc), 'STUDENT_STRUCTURE_INVALID')
