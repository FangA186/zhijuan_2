"""Command-line bootstrap for the local provider budget proxy."""
from __future__ import annotations

import argparse
import os
from tools.live_budget_database import configured_ledger
from http.server import ThreadingHTTPServer
from pathlib import Path

try:
    from tools.live_budget_ledger import RUN_NAME
except ModuleNotFoundError:
    from live_budget_ledger import RUN_NAME


def run_proxy_server(proxy_type, handler_factory) -> None:
    parser = argparse.ArgumentParser(description="Local GPT Responses gateway with request accounting")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8650)
    args = parser.parse_args()
    proxy = proxy_type(configured_ledger(), os.getenv("ZHIJUAN_BUDGET_PROXY_TOKEN", ""),
                       os.getenv("ZHIJUAN_GPT_RELAY_API_KEY", ""))
    server = ThreadingHTTPServer((args.bind, args.port), handler_factory(proxy))
    print(f"{RUN_NAME} budget proxy listening on {args.bind}:{args.port}", flush=True)
    server.serve_forever()
