"""JSON Schema definitions for the 8 word_layout MCP tools."""

TOOL_DEFINITIONS = [
    {
        'name': 'inspect_document_map',
        'description': '查看当前 Word 试卷的块地图（block_id、区域 zone、字号/缩进/行距/keepNext/断栏状态与页面分栏几何）。',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'scope': {'type': 'string', 'enum': ['ALL', 'HEADER_FRAME', 'GENERATED_NODE', 'FROZEN_TEMPLATE']},
                'block_ids': {'type': 'array', 'items': {'type': 'string'}},
            },
            'additionalProperties': False,
        },
    },
    {
        'name': 'render_preview_pages',
        'description': '将当前 working.docx 真实渲染为页面图片并返回各栏填满度遥测告警，供视觉复核使用。',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'pages': {'type': 'array', 'items': {'type': 'integer', 'minimum': 1}, 'maxItems': 8},
            },
            'additionalProperties': False,
        },
    },
    {
        'name': 'copy_style_from_block',
        'description': '从指定参照块（如原模板题目或标题块）复制字体/字号/缩进/间距/对齐到目标块，不改动文字与书签。',
        'inputSchema': {
            'type': 'object',
            'required': ['source_block_id', 'target_block_ids'],
            'properties': {
                'source_block_id': {'type': 'string'},
                'target_block_ids': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1},
                'properties': {
                    'type': 'array',
                    'items': {'type': 'string', 'enum': ['font', 'size', 'bold', 'indent', 'spacing', 'alignment', 'pStyle']},
                },
            },
            'additionalProperties': False,
        },
    },
    {
        'name': 'update_paragraph_layout',
        'description': '调整非冻结段落的缩进、段前/段后间距、倍行距、对齐、字号或加粗；不修改文字，也不允许图片段使用固定行距。',
        'inputSchema': {
            'type': 'object',
            'required': ['target_block_ids'],
            'properties': {
                'target_block_ids': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1},
                'left_pt': {'type': 'number', 'minimum': 0, 'maximum': 180},
                'first_line_pt': {'type': 'number', 'minimum': 0, 'maximum': 90},
                'first_line_chars': {'type': 'number', 'minimum': 0, 'maximum': 8},
                'space_before_pt': {'type': 'number', 'minimum': 0, 'maximum': 60},
                'space_after_pt': {'type': 'number', 'minimum': 0, 'maximum': 60},
                'line_spacing': {'type': 'number', 'minimum': 0.9, 'maximum': 2.5},
                'alignment': {'type': 'string', 'enum': ['left', 'center', 'right', 'both', 'distribute']},
                'font_size_pt': {'type': 'number', 'minimum': 7.5, 'maximum': 28},
                'bold': {'type': 'boolean'},
            },
            'additionalProperties': False,
        },
    },
    {
        'name': 'update_flow_and_breaks',
        'description': '设置或取消段尾同页(keep_next)、段中不分页(keep_lines)、段前分页(page_break_before)或清除冗余断栏符。',
        'inputSchema': {
            'type': 'object',
            'required': ['target_block_ids'],
            'properties': {
                'target_block_ids': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1},
                'keep_next': {'type': 'boolean'},
                'keep_lines': {'type': 'boolean'},
                'page_break_before': {'type': 'boolean'},
                'remove_column_breaks': {'type': 'boolean'},
            },
            'additionalProperties': False,
        },
    },
    {
        'name': 'adjust_answer_spaces',
        'description': '调整作答区空白括号宽度（全角空格个数）或空白横线行高，不改变任何题干文字。',
        'inputSchema': {
            'type': 'object',
            'required': ['target_block_ids'],
            'properties': {
                'target_block_ids': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1},
                'bracket_width_chars': {'type': 'integer', 'minimum': 2, 'maximum': 24},
                'line_height_pt': {'type': 'number', 'minimum': 12, 'maximum': 48},
            },
            'additionalProperties': False,
        },
    },
    {
        'name': 'update_table_and_margin_box',
        'description': '调整非冻结表格列宽比例/行高，或卷头浮动框/密封线的页面坐标（毫米）。',
        'inputSchema': {
            'type': 'object',
            'required': ['target_block_id'],
            'properties': {
                'target_block_id': {'type': 'string'},
                'col_widths_pct': {'type': 'array', 'items': {'type': 'number'}},
                'row_height_pt': {'type': 'number', 'minimum': 10, 'maximum': 120},
                'anchor_offset_x_mm': {'type': 'number', 'minimum': 0, 'maximum': 380},
                'anchor_offset_y_mm': {'type': 'number', 'minimum': 0, 'maximum': 380},
            },
            'additionalProperties': False,
        },
    },
    {
        'name': 'commit_layout_candidate',
        'description': '运行四维 OOXML 完整性、冻结原模板不变性、零私有泄露与包校验；全部通过后原子提交为最终候选版本。',
        'inputSchema': {
            'type': 'object',
            'required': ['summary'],
            'properties': {
                'summary': {'type': 'string', 'minLength': 1, 'maxLength': 400},
            },
            'additionalProperties': False,
        },
    },
]
