from datetime import datetime, timedelta, timezone
import unittest
from services.workbench.native_binding_deadline import execution_window
from services.workbench.structure_deadline import LocalAdmissionExpired


class BindingDeadlineTests(unittest.TestCase):
    def test_admitted_queue_wait_does_not_consume_execution_window(self):
        now = datetime(2026, 10, 24, tzinfo=timezone.utc)
        job = {'deadline_utc': (now + timedelta(minutes=2)).isoformat()}
        window = execution_window(job, now)
        self.assertEqual(window['original_deadline_utc'], job['deadline_utc'])
        self.assertEqual(datetime.fromisoformat(window['deadline_utc']) - now, timedelta(minutes=12))
        self.assertEqual(job, {'deadline_utc': (now + timedelta(minutes=2)).isoformat()})

    def test_expired_or_naive_admission_fails_before_model(self):
        now = datetime(2026, 10, 24, tzinfo=timezone.utc)
        for value in [now.isoformat(), (now - timedelta(seconds=1)).isoformat(), '2026-10-24T00:00:00']:
            with self.assertRaises(LocalAdmissionExpired):
                execution_window({'deadline_utc': value}, now)


if __name__ == '__main__': unittest.main()
