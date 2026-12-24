from collections import deque
from threading import Lock
from time import perf_counter

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.schemas.stats import Latency, Stats


class RequestStats:
    def __init__(self, window: int = 1000) -> None:
        self._lock = Lock()
        self._times: deque[float] = deque(maxlen=window)
        self._total = self._client_errors = self._server_errors = 0

    def record(self, status: int, elapsed_ms: float) -> None:
        with self._lock:
            self._total += 1
            self._client_errors += int(400 <= status < 500)
            self._server_errors += int(500 <= status < 600)
            self._times.append(elapsed_ms)

    def snapshot(self) -> Stats:
        with self._lock:
            times = list(self._times)
            total = self._total
            client_errors = self._client_errors
            server_errors = self._server_errors
        times.sort()

        def percentile(q: float) -> float | None:
            if not times:
                return None
            # Линейная интерполяция между соседними наблюдениями.
            position = (len(times) - 1) * q
            left = int(position)
            right = min(left + 1, len(times) - 1)
            return round(
                times[left] + (times[right] - times[left]) * (position - left), 3
            )

        return Stats(
            total_requests=total,
            client_errors=client_errors,
            server_errors=server_errors,
            response_time_ms=Latency(
                samples=len(times),
                p50=percentile(0.5),
                p95=percentile(0.95),
                p99=percentile(0.99),
            ),
        )


class StatsMiddleware:
    def __init__(self, app: ASGIApp, stats: RequestStats) -> None:
        self.app = app
        self.stats = stats

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"].rstrip("/") in {
            "/stats",
            "/health",
            "/docs",
            "/docs/oauth2-redirect",
            "/redoc",
            "/openapi.json",
        }:
            await self.app(scope, receive, send)
            return

        start = perf_counter()
        status = 500
        recorded = False

        async def track(message: Message) -> None:
            nonlocal status, recorded
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                self.stats.record(status, (perf_counter() - start) * 1000)
                recorded = True

        try:
            await self.app(scope, receive, track)
        except Exception:
            if not recorded:
                self.stats.record(500, (perf_counter() - start) * 1000)
            raise
