# Week 07: Redis Cache-Aside and Kubernetes Autoscaling

FastAPI serves a deliberately expensive data endpoint, Redis holds shared cached results with a 60-second TTL, and Kubernetes HPA scales the app Deployment from 2 to 6 pods based on CPU. Redis is external to the app pods, so every replica shares the same cache.

## Architecture

```mermaid
flowchart LR
  L[Load generator / client] --> S[Kubernetes Service]
  S --> A[FastAPI replicas, 2–6]
  A -->|get / set with TTL| R[(Shared Redis)]
  H[HPA: CPU target 50%] --> A
```

Cache-aside flow: GET Redis key → on hit return JSON with `X-Cache: HIT` → on miss run the expensive function, write JSON with `EX 60`, and return `X-Cache: MISS`. The load tool uses a new ID for each request so cached responses do not hide CPU demand during the scaling demonstration.

## Prerequisites

- Docker Desktop with Kubernetes support, or Minikube and `kubectl`
- Python 3.11+ for the load script and tests
- `curl` and `redis-cli` (or use `kubectl exec` for Redis commands)

## Local cache demo with Docker Compose

```bash
docker compose up --build
```

In another terminal:

```bash
curl -i http://127.0.0.1:8000/api/data/demo
curl -i http://127.0.0.1:8000/api/data/demo
docker compose exec redis redis-cli GET demo:data:demo
docker compose exec redis redis-cli TTL demo:data:demo
```

The first response should show `X-Cache: MISS`, the second `X-Cache: HIT`, and TTL should be positive and count down. The first request waits about 0.5 seconds plus CPU work; a hit avoids that work.

## Minikube HPA demo

The Kubernetes path below demonstrates actual replica scaling. It sets CPU requests (required for utilization-based HPA), limits, readiness/liveness probes, a 50% CPU target, and a 60-second scale-down stabilization window.

```bash
minikube start --cpus=4 --memory=6g
minikube addons enable metrics-server
minikube image build -t cache-app:local .
kubectl apply -f k8s/redis.yaml
kubectl apply -f k8s/app.yaml
kubectl rollout status deployment/redis
kubectl rollout status deployment/cache-app
kubectl get hpa,pods
```

Open a service tunnel in its own terminal:

```bash
minikube service cache-app --url
```

Use the printed URL for `APP_URL` below. Verify cache miss/hit and Redis state:

```bash
curl -i "$APP_URL/api/data/demo"
curl -i "$APP_URL/api/data/demo"
kubectl exec deployment/redis -- redis-cli GET demo:data:demo
kubectl exec deployment/redis -- redis-cli TTL demo:data:demo
```

For multiple different IDs, the keys look like `demo:data:load-0`. Watch metrics and replicas during load:

```bash
kubectl get hpa -w
# In another terminal:
kubectl get pods -l app=cache-app -w
```

Run load from this project directory using the service URL printed by Minikube:

```bash
python load_test.py --url "$APP_URL" --seconds 90 --workers 32
```

After load stops, keep watching `kubectl get hpa,pods`; scale-down is intentionally delayed by 60 seconds. Metrics-server can take a short time to report initial CPU values. If HPA says `<unknown>`, inspect `kubectl top pods`, `kubectl describe hpa cache-app`, and confirm resource requests are present.

Clean up:

```bash
kubectl delete -f k8s/app.yaml
kubectl delete -f k8s/redis.yaml
minikube stop
```

## Test suite

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest -v
```

Tests use a fake Redis to check miss then hit, TTL configuration, input bounds, and cache error handling without needing Docker or a live Redis server.

## AI disclosure and audit

See [`ai_prompt_log.md`](ai_prompt_log.md) for the initial prompt, the retained draft, the CPU-request flaw found during review, and the correction in the final manifest. This implementation uses a shared Redis service, explicit `EX` TTL, CPU request/limit fields, and HPA stabilization behavior. Verify the effective pod count and HPA metrics in your own Minikube environment and write the observed values in your submission; they depend on available CPU and metrics startup timing.

Use [`VIDEO_SCRIPT.md`](VIDEO_SCRIPT.md) as a timed narration guide. It includes screen actions, the commands to show, and placeholders for values you must report from your own run.

## Limitations

The Redis deployment is ephemeral for a classroom demonstration; data is lost if its pod is recreated. Do not use this setup as a production deployment without persistence, authentication/network policy, resource sizing, monitoring, and secret management. The HPA scales on CPU; cache hits reduce expensive work and can reduce scaling pressure, while unique-ID misses exercise scaling.
