from datetime import datetime,timedelta,timezone
import pytest
from services.workbench.completion_execution_window import execution_window


def fixture():
    now=datetime(2026,10,26,12,tzinfo=timezone.utc)
    return now,{'status':'QUEUED','created_at':(now-timedelta(minutes=30)).isoformat(),
        'deadline_utc':(now-timedelta(minutes=20)).isoformat(),'queue_deadline_utc':(now+timedelta(hours=23,minutes=30)).isoformat(),'max_calls':1}


def test_queue_wait_does_not_consume_bounded_execution_time():
    now,job=fixture();result=execution_window(job,now)
    assert result['original_deadline_utc']==job['deadline_utc']
    assert datetime.fromisoformat(result['deadline_utc'])==now+timedelta(minutes=10)


def test_started_unknown_expired_and_excess_queue_windows_never_extend():
    for change in [{'status':'RECONCILING'},{'hermes_run_id':'run_old'},{'usage':{'total_tokens':10}},
                   {'started_at':'earlier'},{'queue_deadline_utc':'2026-10-26T11:00:00+00:00'},
                   {'queue_deadline_utc':'2026-10-28T12:00:00+00:00'}]:
        now,job=fixture()
        with pytest.raises(ValueError):execution_window({**job,**change},now)
    assert execution_window({'status':'RECONCILING','deadline_utc':'old'})=={}
