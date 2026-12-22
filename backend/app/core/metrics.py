"""Phase 11 Observability: Request Latency Percentiles (avg/p95/p99), Error Rates, AI & DB Health Metrics."""

from collections import defaultdict, deque
import math
from threading import Lock
import time
from typing import Any


_LOCK = Lock()
_STARTED_AT = time.time()
_ROUTE_LATENCIES_MS: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=1000))
_ROUTE_COUNTS: dict[str, int] = defaultdict(int)
_ROUTE_ERRORS: dict[str, int] = defaultdict(int)
_AI_CALLS: dict[str, int] = defaultdict(int)
_AI_FAILURES: dict[str, int] = defaultdict(int)
_AI_LATENCIES_MS: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=500))


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(math.ceil((pct / 100.0) * len(sorted_vals))) - 1))
    return round(sorted_vals[idx], 2)


def record_request_metric(*, method: str, path: str, status_code: int, duration_ms: float) -> None:
    key = f"{method} {path}"
    with _LOCK:
        _ROUTE_COUNTS[key] += 1
        if status_code >= 500:
            _ROUTE_ERRORS[key] += 1
        _ROUTE_LATENCIES_MS[key].append(duration_ms)


def record_ai_metric(*, agent_key: str, duration_ms: float, success: bool) -> None:
    with _LOCK:
        _AI_CALLS[agent_key] += 1
        if not success:
            _AI_FAILURES[agent_key] += 1
        _AI_LATENCIES_MS[agent_key].append(duration_ms)


def get_metrics_snapshot() -> dict[str, Any]:
    with _LOCK:
        total_req = sum(_ROUTE_COUNTS.values())
        total_err = sum(_ROUTE_ERRORS.values())
        all_lat = sorted(v for dq in _ROUTE_LATENCIES_MS.values() for v in dq)
        routes_summary = []
        for k, cnt in sorted(_ROUTE_COUNTS.items(), key=lambda x: x[1], reverse=True)[:25]:
            vals = sorted(_ROUTE_LATENCIES_MS[k])
            routes_summary.append(
                {
                    "route": k,
                    "requests": cnt,
                    "server_errors": _ROUTE_ERRORS.get(k, 0),
                    "avg_ms": round(sum(vals) / len(vals), 2) if vals else 0.0,
                    "p95_ms": _percentile(vals, 95.0),
                    "p99_ms": _percentile(vals, 99.0),
                }
            )
        ai_summary = []
        for ak, cnt in sorted(_AI_CALLS.items()):
            vals = sorted(_AI_LATENCIES_MS[ak])
            ai_summary.append(
                {
                    "agent": ak,
                    "runs": cnt,
                    "failures": _AI_FAILURES.get(ak, 0),
                    "avg_ms": round(sum(vals) / len(vals), 2) if vals else 0.0,
                    "p95_ms": _percentile(vals, 95.0),
                }
            )
    return {
        "uptime_seconds": round(time.time() - _STARTED_AT, 1),
        "total_requests": total_req,
        "total_server_errors": total_err,
        "overall_avg_ms": round(sum(all_lat) / len(all_lat), 2) if all_lat else 0.0,
        "overall_p95_ms": _percentile(all_lat, 95.0),
        "overall_p99_ms": _percentile(all_lat, 99.0),
        "top_routes": routes_summary,
        "ai_agents": ai_summary,
    }


def clear_metrics() -> None:
    with _LOCK:
        _ROUTE_LATENCIES_MS.clear()
        _ROUTE_COUNTS.clear()
        _ROUTE_ERRORS.clear()
        _AI_CALLS.clear()
        _AI_FAILURES.clear()
        _AI_LATENCIES_MS.clear()
