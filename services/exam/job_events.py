"""Read-only generation progress events; polling never performs model work."""
import asyncio
import json


async def stream_job_events(service, exam_id):
    previous_version = None
    while True:
        job = service.get_current_job(exam_id)
        if job is None:
            yield 'event: error\ndata: {"detail":"No generation job found"}\n\n'
            return
        if job['version'] != previous_version:
            yield f"event: init\ndata: {json.dumps(job, ensure_ascii=False)}\n\n"
            previous_version = job['version']
        if job['status'] in {'COMPLETED', 'PARTIAL_FAILED', 'CANCELLED', 'FAILED'}:
            event = 'completed' if job['status'] == 'COMPLETED' else 'cancelled' if job['status'] == 'CANCELLED' else 'failed'
            yield f"event: {event}\ndata: {json.dumps(job, ensure_ascii=False)}\n\n"
            return
        await asyncio.sleep(1)
