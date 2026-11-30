"""Offline boundary evidence; no environment loading, network, jobs or source exam."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
import jsonschema

from reference_code.adapter_contract import RunRequest
from services.hermes_adapter.adapter import HermesDeepSeekAdapter
from services.hermes_adapter.http_adapter import HermesHttpAdapter
from services.hermes_adapter.isolation_gateway import validate_solver_run
from services.hermes_adapter.run_request import build_run_body
from services.reference_layout.native_contract import build_contract
from tools.live_budget_proxy import BudgetProxy

ROOT = Path(__file__).resolve().parents[2]


def question(block):
    return dict(local_id="probe", kind="short_answer", prompt=[block], options=[],
                score_x100=100, material_ids=[], children=[], answer_space_lines=1)


def run_probe():
    results = []

    def record(name, passed, actual):
        results.append(dict(check=name, passed=bool(passed), actual=actual))

    request = RunRequest("offline-probe", "deepseek", "approved-model-probe", "solver",
                         {"public_question": question({"type": "text", "text": "测试"})},
                         "blind_solver", "probe", "probe", 1, "", "probe")
    body = build_run_body(request)
    record("run_builder_overrides_requested_deepseek", body["provider"] == "custom:totokens",
           {key: body[key] for key in ("provider", "model_options")})
    dispatched = []

    def reject_network(request):
        dispatched.append(True)
        raise AssertionError("Network forbidden in offline probe")

    with httpx.Client(transport=httpx.MockTransport(reject_network)) as client:
        adapter = HermesHttpAdapter(base_url="http://offline.invalid", api_key="probe", client=client)
        result = adapter.run_stage(request)
    record("transport_rejects_deepseek_before_network", result.error_code == "UNSUPPORTED_PROVIDER"
           and not dispatched, result.error_code)

    class CaptureTransport:
        base_url, api_key = "http://offline.invalid", "probe"

        def run_stage(self, scoped, *args):
            return scoped

    routed = HermesDeepSeekAdapter(default_model="probe-model", transport=CaptureTransport())
    author = RunRequest(**{**request.__dict__, "role": "author"})
    captured = routed.run_stage(author)
    record("business_adapter_overrides_provider", captured.provider == "custom:totokens",
           captured.provider)
    with TemporaryDirectory() as directory:
        ledger = Path(directory) / "must-not-be-created.sqlite"
        proxy = BudgetProxy(ledger, "probe", "probe", forward=reject_network)
        status, _ = proxy.prepare("/v1/chat/completions", "Bearer probe", b"{}")
        record("current_proxy_has_no_chat_completions", status == 404 and not ledger.exists(), status)
    deepseek_body = {**body, "provider": "deepseek", "model": "approved-model-probe"}
    with patch.dict("os.environ", {"HERMES_SOLVER_MODEL_ID": "approved-model-probe"}):
        try:
            validate_solver_run(deepseek_body)
        except ValueError as error:
            record("solver_rejects_deepseek_route", str(error) == "invalid model route", str(error))
        else:
            record("solver_rejects_deepseek_route", False, "unexpected acceptance")
    schema = json.loads((ROOT / "contracts/public-question.schema.json").read_text())
    validator = jsonschema.Draft202012Validator(schema)
    for name, block, expected in (
        ("text", {"type": "text", "text": "合成测试"}, True),
        ("table", {"type": "table", "headers": ["列"], "rows": [["值"]]}, True),
        ("ruby", {"type": "ruby", "text": "字", "pinyin": "zì"}, False),
        ("rich_text", {"type": "text", "text": "字", "bold": True}, False),
        ("native_mind_map", {"type": "diagram", "spec": {"kind": "mind_map"}}, False),
    ):
        accepted = not list(validator.iter_errors(question(block)))
        record(f"public_schema_{name}", accepted == expected, {"accepted": accepted})
    native, _ = build_contract({"slots": [], "source_sha256": "synthetic-no-source"})
    candidate_shape = {"public": question({"type": "text", "text": "测试"}), "private": {}}
    record("candidate_cannot_feed_native_filler", bool(list(
        jsonschema.Draft202012Validator(native).iter_errors(candidate_shape))),
        {"native_required": native["required"], "candidate_keys": list(candidate_shape)})
    provider_source = (ROOT / "vendor/hermes-agent/hermes_cli/providers.py").read_text()
    record("pinned_hermes_declares_deepseek_base_override",
           '"deepseek": HermesOverlay(base_url_env_var="DEEPSEEK_BASE_URL")' in provider_source,
           "static source declaration; runtime route not exercised")
    return dict(scope="OFFLINE_CONTRACT_ONLY", production_ready=False, network_calls=len(dispatched),
                source_exam_read=False, checks=results, passed=all(item["passed"] for item in results))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Use a new evidence file")
    result = run_probe()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(dict(passed=result["passed"], checks=len(result["checks"]), network_calls=0)))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
