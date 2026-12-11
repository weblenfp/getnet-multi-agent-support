#!/usr/bin/env python3
"""Run the documented ten-scenario live evaluation against a running API."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


SCENARIOS = (
    ("C01", "What's the difference between the Get Clássica and the Get Smart?"),
    ("C02", "What's the weather forecast in Porto Alegre tomorrow?"),
    ("C03", "When will the money from yesterday's sales be deposited?"),
    ("C04", "Do I need a bank account to receive my sales via Pix?"),
    ("C05", "My card machine won't connect to the internet, what should I do?"),
    ("C06", "How does receivables advance (antecipação) work with Getnet?"),
    ("C07", "What's the euro exchange rate today?"),
    ("C08", "My card machine is showing a transaction decline error."),
    ("C09", "How many installments can I split a sale into with the crediário?"),
    ("C10", "Can I sell through WhatsApp using the Payment Link?"),
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_body(raw: bytes) -> dict:
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def request_scenario(base_url: str, message: str, timeout: float) -> dict[str, object]:
    request = Request(
        f"{base_url.rstrip('/')}/chat",
        data=json.dumps({"message": message, "user_id": "cliente1988"}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "getnet-live-eval/1.0"},
        method="POST",
    )
    started = time.perf_counter()
    response_body: dict = {}
    status_code: int | None = None
    error_type: str | None = None
    try:
        with urlopen(request, timeout=timeout) as response:
            status_code = response.status
            response_body = parse_body(response.read())
    except HTTPError as exc:
        status_code = exc.code
        response_body = parse_body(exc.read(16_384))
        error_type = "http_error"
    except (OSError, URLError, TimeoutError) as exc:
        error_type = "request_error"
        if isinstance(exc, URLError):
            error_type = "connection_error"
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    handoff = response_body.get("handoff")
    return {
        "ok": error_type is None and status_code is not None and 200 <= status_code < 300,
        "status_code": status_code,
        "elapsed_ms": elapsed_ms,
        "route": response_body.get("route"),
        "language": response_body.get("language"),
        "handoff_required": handoff.get("required") if isinstance(handoff, dict) else None,
        "source_count": len(response_body.get("sources", [])) if isinstance(response_body.get("sources"), list) else None,
        "error_type": error_type,
    }


def write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            temporary_path = Path(handle.name)
        os.replace(temporary_path, path)
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--delay", type=float, default=1.0, help="Seconds between requests")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--output", type=Path, default=Path("reports/live_eval_results.json"))
    args = parser.parse_args(argv)
    if args.delay < 0 or args.timeout <= 0:
        parser.error("--delay must be non-negative and --timeout must be positive")

    results = []
    for index, (scenario_id, message) in enumerate(SCENARIOS):
        result = request_scenario(args.base_url, message, args.timeout)
        results.append({"scenario_id": scenario_id, **result})
        print(json.dumps({"scenario_id": scenario_id, **result}, sort_keys=True))
        if index < len(SCENARIOS) - 1 and args.delay:
            time.sleep(args.delay)

    report = {
        "generated_at": utc_now(),
        "base_url": args.base_url.rstrip("/"),
        "delay_seconds": args.delay,
        "scenarios": results,
    }
    write_report(args.output, report)
    return 0 if all(result["ok"] for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
