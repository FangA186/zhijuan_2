from tests.pg_ledger_fixture import new_ledger, provision_ledger, ledger_bytes, columns as pg_columns
import json
import os
import tempfile
import unittest
from itertools import count
from contextlib import closing
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.live_budget_proxy import BudgetProxy
from tools.live_budget_ledger import MAX_BODY_BYTES, RUN_NAME, RESERVE_CNY

_test_refs = count(1)


def body(**overrides):
    value = {"model": "deepseek-flash", "messages": [{"role": "user", "content": "hello"}]}
    value.update(overrides)
    if not any(message.get("role") == "system" and isinstance(message.get("content"), str)
               and "Role: " in message["content"] for message in value["messages"]):
        value["messages"] = [{"role": "system", "content": "Role: author."}, *value["messages"]]
    for message in value["messages"]:
        if message.get("role") == "system" and "Role: template_parser." in message.get("content", ""):
            message["content"] += f"\nRun-Ref: test-parser-{next(_test_refs)}"
    return json.dumps(value).encode()


def _seed_ledger(ledger: Path, calls: int, reserved_cny: int, status: str = "RESERVED") -> None:
    """Pre-populate a ledger for testing budget-status read-back."""
    provision_ledger(ledger)
    with closing(ledger.connect()) as db:
        db.execute('BEGIN')
        db.execute("UPDATE budget SET calls=%s, reserved_cny=%s WHERE name=%s", (calls, reserved_cny, RUN_NAME))
        now = "2026-09-23T00:00:00+00:00"
        for i in range(calls):
            db.execute("""INSERT INTO reservations (name, created_at, updated_at, status, reserved_cny)
                          VALUES (%s, %s, %s, %s, %s)""",
                       (RUN_NAME, now, now, status, RESERVE_CNY))
        db.execute("COMMIT")

__all__ = [name for name in globals() if not name.startswith("__")]
