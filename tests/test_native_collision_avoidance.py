"""The user-authorized exception is bound to one frozen paper and empty flow only."""
import unittest
from lxml import etree as ET
from services.reference_layout.native_model import q
from services.reference_layout.native_collision_avoidance import (
    SOURCE,MANIFEST,apply_authorized_avoidance,_remove_padding)


class AuthorizedAvoidanceTests(unittest.TestCase):
    def test_other_source_is_not_modified(self):
        result,report=apply_authorized_avoidance(b'other',b'candidate',{'source_sha256':'other'}, {})
        self.assertEqual(result,b'candidate')
        self.assertEqual(report['status'],'NOT_APPLICABLE')

    def test_target_identity_without_actual_source_hash_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'FROZEN_BINDING_REQUIRED'):
            apply_authorized_avoidance(b'not-target-source',b'candidate',{'source_sha256':SOURCE,'manifest_digest':MANIFEST},{'status':'APPLIED','source_sha256':SOURCE})

    def test_only_exact_synthetic_blank_run_can_be_reclaimed(self):
        paragraph=ET.Element(q('p'));run=ET.SubElement(paragraph,q('r'))
        ET.SubElement(run,q('t')).text='Public question text'
        for _ in range(4):ET.SubElement(run,q('br'))
        with self.assertRaisesRegex(ValueError,'PADDING_IDENTITY_REQUIRED'):_remove_padding(paragraph,4)
        clean=ET.SubElement(paragraph,q('r'))
        for _ in range(4):ET.SubElement(clean,q('br'))
        _remove_padding(paragraph,4)
        self.assertEqual(len(clean.findall(q('br'))),3)
        self.assertEqual(run.find(q('t')).text,'Public question text')
