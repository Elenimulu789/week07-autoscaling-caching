# Week 07 Video Walkthrough Script

**Target length:** about 6 minutes. Record your screen and webcam together. Keep the terminal text large enough to read. Replace every bracketed note with what your own run actually shows; do not claim a scale-up, latency, or test result you did not observe.

## 0:00–1:20 | Architecture and AI audit

**On screen:** Open the README architecture diagram, then show `audit/initial-ai-draft.yaml` and the corrected `k8s/app.yaml` side by side.

**Say:**

“Hi, I’m Eleni. This project demonstrates a small web service that uses Redis for shared caching and Kubernetes Horizontal Pod Autoscaling to respond to increased CPU demand. The client sends requests to the Kubernetes Service, which routes them to FastAPI replicas. Those replicas all use the same Redis service, so cached values are available across replicas.

“I used an AI-generated Kubernetes draft as a starting point and audited it before applying it. I found that the first Deployment draft did not set CPU resource requests. CPU-based HPA calculates utilization against the requested CPU, so the autoscaler cannot make a reliable utilization decision without that setting. In the final manifest I added a CPU request of 100 millicores and a 500-millicore limit. I also set a 60-second scale-down stabilization window to reduce rapid scale-down during short traffic dips.”

## 1:20–2:50 | Cache miss, hit, and TTL

**On screen:** Show a terminal with the Minikube service URL set in `APP_URL`. Run these two commands one after the other:

```bash
curl -i "$APP_URL/api/data/demo"
curl -i "$APP_URL/api/data/demo"
```

Then inspect Redis:

```bash
kubectl exec deployment/redis -- redis-cli GET demo:data:demo
kubectl exec deployment/redis -- redis-cli TTL demo:data:demo
```

**Say:**

“The endpoint uses the cache-aside pattern. The first request looks for the key in Redis. Since this is a new ID, it runs the simulated expensive operation, stores the result with a 60-second expiration, and returns `X-Cache: MISS`. The second request uses the same ID, so it returns the cached result with `X-Cache: HIT` and avoids repeating that work.

“Here Redis shows the stored value, and the TTL command shows the remaining lifetime in seconds. The observed miss latency was [state the time you observed], and the hit latency was [state the time you observed].”

## 2:50–4:50 | Load test and autoscaling

**On screen:** Show the baseline with:

```bash
kubectl get hpa cache-app
kubectl get pods -l app=cache-app
```

In separate terminals, start watchers:

```bash
kubectl get hpa cache-app -w
```

```bash
kubectl get pods -l app=cache-app -w
```

Run the load generator:

```bash
python load_test.py --url "$APP_URL" --seconds 90 --workers 32
```

**Say:**

“The app starts with two replicas. The HPA targets average CPU utilization at 50 percent and can scale the Deployment up to six replicas. The load script sends requests with unique IDs so most requests are cache misses and create CPU work instead of repeatedly hitting one warm key.

“I’m watching the HPA’s CPU reading and the pod count while the requests run. In this run, the HPA reported [state the displayed CPU value or say it remained unavailable], and the Deployment changed from [starting replica count] to [highest observed replica count] replicas. The exact result depends on available CPU and when metrics-server reports metrics.”

## 4:50–5:40 | Scale down and QA

**On screen:** After the load finishes, continue showing the HPA and pod watchers. Then show the test command:

```bash
pytest -v
```

**Say:**

“After the load stops, the HPA keeps its current capacity through the configured 60-second scale-down stabilization window, then can reduce replicas toward the two-pod minimum. My test suite checks cache miss and hit headers, the TTL passed to Redis, rejection of oversized IDs, and handling of a Redis read failure. The tests reported [state the actual result].”

## 5:40–6:20 | Takeaways and limitations

**On screen:** Return to the architecture diagram or README limitations section.

**Say:**

“My main takeaway is that caching and auto-scaling solve different parts of the load problem. A shared cache reduces repeated computation across replicas, while an autoscaler adds compute capacity when demand still drives CPU usage up. The Redis instance in this demo is intentionally ephemeral, and the setup is for learning. A production system would need decisions about cache persistence, authentication, network controls, monitoring, and resource sizing.

“That concludes my Week 07 caching and auto-scaling demonstration.”

## Recording checklist

- [ ] Webcam and screen are visible together; audio is clear.
- [ ] Show the initial AI draft and the corrected CPU request in the final manifest.
- [ ] Show actual `X-Cache` headers and positive, decreasing Redis TTL.
- [ ] Show live HPA metrics and pod counts; narrate only the values actually observed.
- [ ] Show the actual test output.
- [ ] Keep the finished video between 5 and 7 minutes; upload it as unlisted or public as required.
