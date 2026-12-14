# AI Prompt and Architecture Audit

## Initial prompt

> Act as a senior cloud scalability architect. Build a Python FastAPI application with `/api/data/{id}` using Redis Cache-Aside. On hit return `X-Cache: HIT`; on miss run an expensive operation, store JSON in shared Redis for 60 seconds, and return `X-Cache: MISS`. Add health/readiness endpoints, Docker Compose for the local cache demo, Kubernetes Redis and app manifests, and an HPA from 2 to 6 replicas targeting 50% CPU. Include CPU requests/limits, probes, scale-down stabilization, a concurrent unique-key load script, automated tests with fake Redis, exact setup commands, and an audit log. Do not claim actual scaling without observed metrics.

## Initial-output audit and correction

The first generated Kubernetes draft is preserved in [`audit/initial-ai-draft.yaml`](audit/initial-ai-draft.yaml). Although the prompt requested CPU requests and limits, the generated app Deployment omitted the `resources` block while the HPA targeted CPU utilization at 50%. This is a concrete configuration flaw: utilization-based HPA needs a CPU request to calculate each container's CPU usage as a percentage of its request. Without it, CPU utilization can be unavailable and scaling may not work as intended.

I corrected the Deployment in [`k8s/app.yaml`](k8s/app.yaml) by adding `requests.cpu: 100m` and `limits.cpu: 500m` (and corresponding memory values). I also audited the HPA behavior and added a 60-second scale-down stabilization window with a bounded scale-down policy. Compare the initial draft and final manifest during the video.

## Audit checklist

| Failure mode in an AI first draft | Check/correction |
|---|---|
| Process-local Python dictionary used as cache | Cache goes through the shared Redis service; every pod uses `redis` service DNS. |
| Redis entries have no expiration | Miss writes use `SET ... EX 60`; the README checks the remaining TTL. |
| HPA has no resource requests | App and Redis containers define CPU and memory requests/limits; the app HPA uses CPU utilization. |
| HPA reacts too quickly on scale-down | `behavior.scaleDown.stabilizationWindowSeconds` is 60 seconds with a bounded scale-down policy. |
| Load test repeatedly hits the same key | Load script generates unique IDs so requests remain cache misses during the scaling test. |
| “Autoscaling works” is asserted without evidence | README requires watching `kubectl get hpa,pods`, checking `kubectl top`, and recording real observed replicas. |

## Verification notes

The automated app tests use a fake Redis client and validate response headers, shared cached payload behavior, and TTL value. HPA performance is environment-dependent and must be demonstrated on Minikube with metrics-server enabled. The manifest declares the scaling policy; it does not guarantee a specific scale-up count on every laptop.
