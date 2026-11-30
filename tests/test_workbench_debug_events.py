import unittest
from unittest.mock import patch

from services.workbench.debug_events import debug_event_fields

JOB = {'feedback': {'debug_text': '{"header":1}', 'debug_events': [{'event': 'debug.raw'}]},
       'activity': [{'data': {'event': 'debug.raw', 'raw': {'event': 'reasoning.delta'}}}]}


class DebugEventTests(unittest.TestCase):
    def test_flags_off_hides_everything(self):
        with patch('services.workbench.debug_events._flag', return_value=False):
            self.assertEqual(debug_event_fields(JOB), {})

    def test_events_flag_returns_only_raw_events(self):
        with patch('services.workbench.debug_events._flag', side_effect=lambda name: name.endswith('RAW_EVENTS')):
            fields = debug_event_fields(JOB)
        self.assertIn('debug_events', fields)
        self.assertNotIn('debug_text', fields)

    def test_text_flag_returns_the_full_collected_text(self):
        with patch('services.workbench.debug_events._flag',
                   side_effect=lambda name: name.endswith(('RAW_EVENTS', 'RAW_TEXT'))):
            fields = debug_event_fields(JOB)
        self.assertEqual(fields['debug_text'], '{"header":1}')
        self.assertEqual(fields['debug_text_chars'], 12)


if __name__ == '__main__':
    unittest.main()
