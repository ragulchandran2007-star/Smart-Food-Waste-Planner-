"""
Light concurrent load test (50 concurrent users) against forecast and planner endpoints.
"""
import time
from concurrent.futures import ThreadPoolExecutor
import httpx
import numpy as np


def run_load_test(base_url: str = "http://127.0.0.1:8000", concurrency: int = 50):
    endpoints = [
        "/api/v1/ml/forecasts?target_date=2026-12-08",
        "/api/v1/planner/plans?plan_date=2026-12-09",
    ]
    with httpx.Client(base_url=base_url, timeout=15.0) as client:
        # Warm-up
        for ep in endpoints:
            client.get(ep)

        def hit(i: int):
            ep = endpoints[i % len(endpoints)]
            t0 = time.perf_counter()
            r = client.get(ep)
            dt_ms = (time.perf_counter() - t0) * 1000.0
            return r.status_code, dt_ms

        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            results = list(pool.map(hit, range(concurrency)))

    statuses = [s for s, _ in results]
    latencies = [ms for _, ms in results]
    ok_count = sum(1 for s in statuses if s == 200)
    p50 = float(np.percentile(latencies, 50))
    p95 = float(np.percentile(latencies, 95))
    p99 = float(np.percentile(latencies, 99))
    print(f"Load Test (n={concurrency}): {ok_count}/{concurrency} HTTP 200 | p50={p50:.1f}ms | p95={p95:.1f}ms | p99={p99:.1f}ms")
    assert ok_count == concurrency
    assert p95 < 500.0, f"p95 latency {p95:.1f}ms exceeded 500ms budget!"


if __name__ == "__main__":
    run_load_test()
