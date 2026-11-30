"""Explicit node ownership registry for deterministic Word rendering."""
from .word_integrity import node_label, preorder_node_ids


class RenderClaims:
    """Track which rendering component owns every public node in one document."""

    def __init__(self, content):
        self.content = content
        nodes = content.get('nodes') or []
        self.by_id = {n['node_id']: n for n in nodes}
        self.expected = set(self.by_id)
        self.claimed = {}

    def claim(self, node_id, component):
        if node_id not in self.expected:
            raise ValueError('排版接管了未知节点：' + str(node_id))
        if node_id in self.claimed:
            prev = self.claimed[node_id]
            raise ValueError(f'公开节点重复排版：{node_label(self.by_id[node_id], self.by_id)}（{prev} / {component}）')
        self.claimed[node_id] = component

    def is_claimed(self, node_id):
        return node_id in self.claimed

    def assert_complete(self):
        missing = [nid for nid in preorder_node_ids(self.content) if nid not in self.claimed]
        if missing:
            labels = '、'.join(node_label(self.by_id[nid], self.by_id) for nid in missing[:6])
            raise ValueError(f'排版未接管全部公开节点（缺少 {len(missing)} 个）：{labels}')


def attach_claims(document, content):
    claims = RenderClaims(content)
    document._render_claims = claims
    return claims


def claim_node(document, node_id, component):
    claims = getattr(document, '_render_claims', None)
    if claims is not None:
        claims.claim(node_id, component)


def is_claimed(document, node_id):
    claims = getattr(document, '_render_claims', None)
    return claims.is_claimed(node_id) if claims is not None else False


def assert_claims_complete(document):
    claims = getattr(document, '_render_claims', None)
    if claims is not None:
        claims.assert_complete()
