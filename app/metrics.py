"""Thread-safe, PII-free request metrics for the API process."""
import json
import logging
from threading import Lock


class TraceMetricsHandler(logging.Handler):
    def __init__(self, metrics):
        super().__init__()
        self.metrics = metrics

    def emit(self, record):
        try:
            event = json.loads(record.getMessage())
            if event.get('event') == 'request':
                self.metrics.consume(event)
        except (TypeError, ValueError):
            return


class Metrics:
    def __init__(self):
        self._lock = Lock()
        self._total_requests = 0
        self._routes: dict[str, int] = {}
        self._handoffs = 0
        self._errors: dict[str, int] = {}
        self._latencies: list[float] = []
        self._request_ids: set[str] = set()
        self.handler = TraceMetricsHandler(self)

    def start_request(self, request_id: str) -> None:
        with self._lock:
            self._request_ids.add(request_id)

    def consume(self, event: dict) -> None:
        request_id = event.get('request_id')
        with self._lock:
            if request_id not in self._request_ids:
                return
            self._request_ids.remove(request_id)
        self.record(event.get('route', 'UNKNOWN'), bool(event.get('handoff', False)),
                    int(event.get('status_code', 500)), float(event.get('latency_ms', 0)))

    def record(self, route: str, handoff: bool, status_code: int, latency_ms: float) -> None:
        with self._lock:
            self._total_requests += 1
            self._routes[route] = self._routes.get(route, 0) + 1
            self._handoffs += int(handoff)
            if status_code >= 400:
                key = str(status_code)
                self._errors[key] = self._errors.get(key, 0) + 1
            self._latencies.append(round(latency_ms, 2))

    def snapshot(self) -> dict:
        with self._lock:
            latencies = sorted(self._latencies)
            count = len(latencies)
            p95 = latencies[max(0, (95 * count + 99) // 100 - 1)] if count else 0.0
            return {
                'total_requests': self._total_requests,
                'routes': dict(self._routes),
                'handoffs': self._handoffs,
                'handoff_rate': round(self._handoffs / self._total_requests, 4)
                if self._total_requests else 0.0,
                'errors': dict(self._errors),
                'latency_ms': {
                    'average': round(sum(latencies) / count, 2) if count else 0.0,
                    'p95': p95,
                },
            }
