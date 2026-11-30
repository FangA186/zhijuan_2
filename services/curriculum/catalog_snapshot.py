"""Resolve an explicitly installed catalogue snapshot; never mix failed trees with old data."""
import json
from pathlib import Path


def configure_snapshot(repo):
    pointer=repo.data_dir/'active_catalog.json'
    if not pointer.is_file(): return
    config=json.loads(pointer.read_text())
    root=(repo.data_dir/config['snapshot']).resolve()
    if not root.is_relative_to(repo.data_dir.resolve()): raise ValueError('INVALID_CATALOGUE_PATH')
    for name in ('tags.json','all_materials.json','教材索引.json','verification.json'):
        if not (root/name).is_file(): raise ValueError('CATALOGUE_SNAPSHOT_INCOMPLETE')
    check=json.loads((root/'verification.json').read_text())
    if check.get('sha256_checks')!='PASS' or check.get('node_validation_issues')!=0:
        raise ValueError('CATALOGUE_SNAPSHOT_UNVERIFIED')
    repo.tags_file=root/'tags.json';repo.mats_file=root/'all_materials.json';repo.trees_dir=root/'trees'
    repo.catalogue_version=config['version']
    repo.catalogue_index={r['material_id']:r for r in json.loads((root/'教材索引.json').read_text())}


def attach_catalogue_metadata(repo, material):
    row=getattr(repo,'catalogue_index',{}).get(material['id'])
    if row:
        material={**material,'catalogue_version':repo.catalogue_version,
                  'chapter_status':row['status'],'chapter_count':row['chapter_count']}
    return material
