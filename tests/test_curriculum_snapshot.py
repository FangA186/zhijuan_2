import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from services.curriculum.repository import CurriculumRepository

class SnapshotTests(unittest.TestCase):
    def test_snapshot_does_not_fall_back_to_old_missing_tree(self):
        with TemporaryDirectory() as d:
            root=Path(d);snapshot=root/'catalogue';snapshot.mkdir();(snapshot/'trees').mkdir()
            (root/'4_trees').mkdir();(root/'4_trees'/'x.json').write_text('[{"id":"obsolete"}]')
            (root/'active_catalog.json').write_text(json.dumps({'snapshot':'catalogue','version':1}))
            for name,value in {'tags.json':{},'all_materials.json':[], '教材索引.json':[],
                               'verification.json':{'sha256_checks':'PASS','node_validation_issues':0}}.items():
                (snapshot/name).write_text(json.dumps(value))
            repo=CurriculumRepository(root)
            self.assertIsNone(repo.get_chapter_tree('x'))
            self.assertEqual(repo.covers_dir,root/'covers')

    def test_snapshot_path_cannot_escape_dataset(self):
        with TemporaryDirectory() as d:
            root=Path(d);(root/'active_catalog.json').write_text('{"snapshot":"../outside","version":1}')
            with self.assertRaisesRegex(ValueError,'INVALID_CATALOGUE_PATH'):CurriculumRepository(root)
