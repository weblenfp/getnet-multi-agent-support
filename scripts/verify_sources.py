#!/usr/bin/env python3
"""Verify source_url frontmatter in the curated knowledge base."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


WAF_MARKERS = (
    "access denied",
    "attention required",
    "captcha",
    "cf-chl-",
    "cloudflare",
    "just a moment",
    " bot detection",
    "security challenge",
    "verify you are human",
    "web application firewall",
)


def parse_source_url(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError("missing frontmatter")
    frontmatter = text.split("---", 2)
    if len(frontmatter) != 3:
        raise ValueError("unterminated frontmatter")
    match = re.search(r"^source_url:\s*(\S+)\s*$", frontmatter[1], re.MULTILINE)
    if not match:
        raise ValueError("missing source_url")
    return match.group(1)


def response_body(response, limit: int = 16_384) -> str:
    return response.read(limit).decode("utf-8", errors="replace").lower()


def is_waf(status: int, headers, body: str) -> bool:
    header_text = " ".join(f"{key}: {value}" for key, value in headers.items()).lower()
    return status in {401, 403, 429, 503} and (
        any(marker in body for marker in WAF_MARKERS)
        or any(marker in header_text for marker in ("cloudflare", "akamai", "imperva", "waf"))
        or status in {429, 503}
    )


def verify(path: Path, timeout: float) -> dict[str, object]:
    result: dict[str, object] = {"file": str(path), "status": "error"}
    try:
        url = parse_source_url(path)
        result["url"] = url
    except (OSError, ValueError) as exc:
        result["error"] = str(exc)
        return result

    request = Request(url, headers={"User-Agent": "getnet-source-verifier/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response_body(response)
            result["http_status"] = response.status
            result["status"] = "waf" if is_waf(response.status, response.headers, body) else (
                "ok" if 200 <= response.status < 400 else "http_error"
            )
    except HTTPError as exc:
        body = exc.read(16_384).decode("utf-8", errors="replace").lower()
        result["http_status"] = exc.code
        result["status"] = "waf" if is_waf(exc.code, exc.headers, body) else "http_error"
        result["error"] = exc.reason
    except (OSError, URLError) as exc:
        result["error"] = str(exc.reason if isinstance(exc, URLError) else exc)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--knowledge-dir", type=Path, default=Path("data/knowledge_base"))
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args(argv)

    paths = sorted(args.knowledge_dir.glob("*.md"))
    results = [verify(path, args.timeout) for path in paths]
    for result in results:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    if not paths:
        print(json.dumps({"status": "error", "error": "no markdown sources found"}, sort_keys=True))
        return 1
    return 0 if all(result["status"] in {"ok", "waf"} for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
