from __future__ import annotations

from dataclasses import dataclass
import socket
import time

import httpx

from pulsewatch.config import TargetConfig

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
}


@dataclass
class CheckResult:
    ok: bool
    latency_ms: float
    detail: str


def check_target(target: TargetConfig, timeout_seconds: float) -> CheckResult:
    start = time.perf_counter()
    try:
        if target.type == "tcp":
            if not target.host or not target.port:
                return CheckResult(False, 0.0, "missing host or port for tcp target")
            with socket.create_connection((target.host, target.port), timeout=timeout_seconds):
                elapsed = (time.perf_counter() - start) * 1000
                return CheckResult(True, elapsed, f"tcp://{target.host}:{target.port} reachable")

        if not target.url:
            return CheckResult(False, 0.0, "missing url for http target")

        with httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=True,
            headers=_DEFAULT_HEADERS,
            trust_env=True,
        ) as client:
            resp = client.get(target.url)

        elapsed = (time.perf_counter() - start) * 1000
        if resp.status_code != target.expected_status:
            return CheckResult(
                False,
                elapsed,
                f"status {resp.status_code} != expected {target.expected_status}",
            )
        if target.contains and target.contains not in resp.text:
            return CheckResult(
                False,
                elapsed,
                f"missing expected text {target.contains!r}",
            )
        return CheckResult(True, elapsed, f"HTTP {resp.status_code}")
    except Exception as exc:
        elapsed = (time.perf_counter() - start) * 1000
        err_text = " ".join(str(exc).split())
        if len(err_text) > 180:
            err_text = err_text[:177] + "..."
        detail = f"{type(exc).__name__}: {err_text}" if err_text else type(exc).__name__
        return CheckResult(False, elapsed, detail)