"""Content identity for listening-audio jobs; never derived from model prose."""
from __future__ import annotations

import hashlib
import json

from .options import identity as _option_identity


def options_identity(options):
    return _option_identity(options)


def request_hash(*, session_id, generation_job_id, options, narration):
    payload = {"session_id": session_id, "generation_job_id": generation_job_id,
               "options": options_identity(options), "narration": narration or {}}
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def content_key(*, generation_job_id, script_slots, options, narration):
    payload = {"generation_job_id": generation_job_id, "script_slots": script_slots,
               "options": options_identity(options), "narration": narration or {}}
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
