import time
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

HTTP_ACTIVE_CONNECTIONS = Gauge(
    "http_active_connections",
    "Active in-flight HTTP connections",
)


def normalize_path(request: Request) -> str:
    """Use matched FastAPI route template to avoid high-cardinality metric labels."""
    route = request.scope.get("route")
    if route is not None and hasattr(route, "path"):
        return str(route.path)
    return request.url.path


async def prometheus_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Record request count, latency histogram, and in-flight connection gauge."""
    if request.url.path == "/metrics":
        return await call_next(request)

    method = request.method
    HTTP_ACTIVE_CONNECTIONS.inc()
    start_time = time.perf_counter()
    status_code = "500"

    try:
        response = await call_next(request)
        status_code = str(response.status_code)
        return response
    finally:
        duration = time.perf_counter() - start_time
        path_label = normalize_path(request)
        HTTP_REQUESTS_TOTAL.labels(method=method, path=path_label, status=status_code).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(method=method, path=path_label).observe(duration)
        HTTP_ACTIVE_CONNECTIONS.dec()


def metrics_response() -> Response:
    """Return Prometheus exposition format payload."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
