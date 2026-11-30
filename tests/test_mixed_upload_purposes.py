"""Mixed physical files are accepted only by explicit workbench structure purposes."""
import copy
import unittest
from pydantic import ValidationError
from services.api.routes.workbench_routes import UploadRequest, UploadFile
from services.template_search.storage import validate_files
from services.workbench.upload_source_purposes import (validate_purposed_files, structure_file_refs,
    validate_purpose_snapshot)
from tests.mixed_upload_fixtures import files, snapshot_case


class MixedPurposeTests(unittest.TestCase):
    def test_reversed_mixed_order_primary_pdf_and_aux_image_without_global_relaxation(self):
        items = files()[:2]
        prepared, indexes = validate_purposed_files(items, [1])
        self.assertEqual(indexes, [1])
        self.assertEqual([p['filename'] for p in prepared], [name for name, _ in items])
        with self.assertRaises(ValueError): validate_files(items)
        _, snapshot, job = snapshot_case(items, [1])
        self.assertEqual(structure_file_refs(snapshot)[0]['asset_id'], 'a1')
        self.assertEqual(snapshot['file_refs'][0]['source_purpose'], 'supplementary')
        validate_purpose_snapshot(snapshot, job)

    def test_primary_still_one_document_or_multiple_images_and_aux_can_multiple_documents(self):
        items = files()
        self.assertEqual(validate_purposed_files(items, [1])[1], [1])
        with self.assertRaises(ValueError): validate_purposed_files(items, [1, 2])
        with self.assertRaises(ValueError): validate_purposed_files(items, [0, 1])
        pictures = [items[0], ('范围2.png', items[0][1]), items[1]]
        self.assertEqual(validate_purposed_files(pictures, [1, 0])[1], [0, 1])

    def test_empty_duplicate_bool_out_of_range_and_wrong_physical_media_reject(self):
        items = files()[:2]
        for indexes in ([], [True], [-1], [2], [1, 1], ['1']):
            with self.assertRaises(ValueError): validate_purposed_files(items, indexes)
        with self.assertRaises(ValueError): validate_purposed_files([('bad.png', b'not-image'), items[1]], [1])
        body = {'target_version': 1, 'files': [UploadFile(filename='x.pdf', content_base64='eA==')]}
        for indexes in ([], [True], [1], [0, 0]):
            with self.assertRaises(ValidationError): UploadRequest(**body, structure_upload_indexes=indexes)
        self.assertIsNone(UploadRequest(**body).structure_upload_indexes)

    def test_purposes_are_bound_to_asset_sha_revision_and_original_index(self):
        _, snapshot, job = snapshot_case()
        for field, value in (('sha256', 'f' * 64), ('asset_id', 'different'), ('source_purpose', 'template'), ('upload_index', 9)):
            changed = copy.deepcopy(snapshot); changed['file_refs'][0][field] = value
            with self.assertRaises(ValueError): validate_purpose_snapshot(changed, job)
        with self.assertRaises(ValueError): validate_purpose_snapshot({**snapshot, 'source_revision': 'changed'}, job)

    def test_unpurposed_legacy_single_document_and_image_sequence_are_unchanged(self):
        items = files()
        self.assertEqual(len(validate_files([items[1]])), 1)
        self.assertEqual(len(validate_files([items[0], ('two.png', items[0][1])])), 2)
        self.assertEqual(structure_file_refs({'file_refs': [{'asset_id': 'old'}]}), [{'asset_id': 'old'}])


if __name__ == '__main__': unittest.main()
