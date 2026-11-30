"""Resolve a source-bundle asset, including isolated supplementary groups."""
from __future__ import annotations


def read_bundle_asset(template_id: str, asset_id: str, jobs=None):
    from services.template_documents.repository import TemplateDocumentRepository
    from services.workbench.source_reference_groups import preview_assets
    from .storage import TemplateFileStore
    bundle = TemplateDocumentRepository(jobs=jobs).get_source_bundle(template_id)
    asset = next((item for item in preview_assets(bundle) if item.get("asset_id") == asset_id), None)
    return (asset, TemplateFileStore().read(asset["storage_key"])) if asset else None
