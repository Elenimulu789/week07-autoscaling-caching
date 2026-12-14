"""Concurrent cache-bypassing synthetic load to exercise HPA CPU metrics."""
import argparse
import concurrent.futures
import itertools
import time
import urllib.error
import urllib.request


def hit(base_url: str, item_id: str, timeout: float) -> tuple[bool, float, str]:
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(f"{base_url.rstrip('/')}/api/data/{item_id}", timeout=timeout) as response:
            status = response.status
            cache = response.headers.get("X-Cache", "?")
        return status == 200, time.perf_counter() - start, cache
    except (urllib.error.URLError, TimeoutError) as exc:
        return False, time.perf_counter() - start, type(exc).__name__


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--seconds", type=int, default=90)
    parser.add_argument("--workers", type=int, default=32)
    parser.add_argument("--timeout", type=float, default=20)
    args = parser.parse_args()
    end = time.monotonic() + max(1, args.seconds)
    ids = itertools.count()
    good = bad = hits = misses = 0
    samples = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        while time.monotonic() < end:
            futures = [pool.submit(hit, args.url, f"load-{next(ids)}", args.timeout) for _ in range(args.workers)]
            for future in concurrent.futures.as_completed(futures):
                ok, elapsed, cache = future.result()
                good += int(ok); bad += int(not ok); samples.append(elapsed)
                hits += int(cache == "HIT"); misses += int(cache == "MISS")
                print(f"ok={ok} latency={elapsed:.3f}s cache={cache}", flush=True)
    print(f"SUMMARY successes={good} failures={bad} misses={misses} hits={hits} avg_latency={sum(samples)/len(samples):.3f}s")


if __name__ == "__main__":
    main()
