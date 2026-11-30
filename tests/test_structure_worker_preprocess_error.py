import unittest

from services.workbench.structure_worker import preprocess_error


class PreprocessErrorTests(unittest.TestCase):
    def test_missing_reason_keeps_base_message(self):
        self.assertEqual(preprocess_error({'complete': False, 'errors': []}),
                         '原件隔离预处理未能确认完整性；未调用模型')

    def test_first_trusted_reason_is_surfaced(self):
        bundle = {'complete': False, 'errors': [
            {'code': 'SOURCE_PREPROCESS_FAILED', 'file_index': 1,
             'message': '原卷含外部链接资源，请先将图片等资源嵌入文档'}]}
        message = preprocess_error(bundle)
        self.assertIn('原卷含外部链接资源', message)
        self.assertTrue(message.startswith('原件隔离预处理未能确认完整性'))

    def test_blank_and_malformed_entries_are_ignored(self):
        bundle = {'complete': False, 'errors': [
            {'code': 'EMPTY', 'message': ''}, 'not-a-dict', {'code': 'NO_MESSAGE'},
            {'message': 'DOCX缺少正文'}]}
        self.assertTrue(preprocess_error(bundle).endswith('：DOCX缺少正文'))


if __name__ == '__main__':
    unittest.main()
