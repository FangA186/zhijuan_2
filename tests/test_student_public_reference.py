from unittest import TestCase
from services.exam.student_generation_input import author_slot
from services.exam.student_public_reference import atomic_masses


class StudentPublicReferenceTests(TestCase):
    def test_parsed_public_reference_only_no_source_prose(self):
        clean = author_slot({'kind':'short_answer','public_atomic_masses':[{'element':'C','mass':'12.0'}],
                             'source_text':'PRIVATE_SOURCE','contact_sheets':['PRIVATE_PIXELS']})
        self.assertEqual(clean, {'kind':'short_answer','public_atomic_masses':[{'element':'C','mass':'12'}]})

    def test_arbitrary_source_payloads_and_non_numeric_mass_reject(self):
        for value in ([{'element':'C','mass':'12','source':'private'}],
                      [{'element':'C','mass':'answer'}], [{'element':'fake','mass':'12'}],
                      [{'element':'H','mass':'NaN'}], [{'element':'H','mass':'1'},{'element':'H','mass':'1'}]):
            with self.assertRaises(ValueError): atomic_masses(value)
