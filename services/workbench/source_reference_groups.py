"""Explicit reference/preview lookup over isolated supplementary extraction groups."""


def reference_groups(bundle):
    if not isinstance(bundle, dict):
        return []
    groups = [bundle]
    supplementary = bundle.get('supplementary') or {}
    if supplementary.get('schema_version') == 1:
        groups.extend(group for group in supplementary.get('groups', [])
                      if isinstance(group, dict) and group.get('source_purpose') == 'supplementary')
    return groups


def reference_group(bundle, asset_id):
    matches = [group for group in reference_groups(bundle) if any(
        asset.get('role') == 'original' and asset.get('asset_id') == asset_id for asset in group.get('assets', []))]
    if len(matches) != 1:
        raise ValueError('引用文件的解析用途来源不唯一')
    return matches[0]


def preview_assets(bundle):
    return [asset for group in reference_groups(bundle) for asset in group.get('assets', [])]


def preview_pages(bundle):
    return [page for group in reference_groups(bundle)
            for page in (group.get('preview_pages', []) if group.get('source_purpose') == 'supplementary' else group.get('pages', []))]
