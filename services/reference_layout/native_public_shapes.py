"""Exact direct-component closure for a public node; children are checked separately."""


def direct_component_paths(node):
    result = set()
    def visit(blocks, prefix):
        for i, block in enumerate(blocks):
            path = f'{prefix}/{i}'
            if block['type'] in {'text', 'asset'}: result.add(path)
            elif block['type'] == 'table':
                result.update(f'{path}/header/{c}' for c, _ in enumerate(block.get('headers', [])))
                result.update(f'{path}/cell/{r}/{c}' for r, row in enumerate(block['rows']) for c, _ in enumerate(row))
            else: raise ValueError('NATIVE_PUBLIC_BLOCK_UNSUPPORTED')
    visit(node.get('prompt', []), 'prompt')
    for option in node.get('options', []): visit(option['content'], 'option/' + option['id'])
    return result


def component_differences(node, slot):
    if 'native_content_requirements' not in slot: return set(), set()
    expected = {r['component_path'] for r in slot['native_content_requirements']}
    actual = direct_component_paths(node)
    return expected-actual, actual-expected
