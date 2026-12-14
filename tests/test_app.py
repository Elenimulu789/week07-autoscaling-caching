import json
from fastapi.testclient import TestClient
import app as service

class FakeRedis:
    def __init__(self): self.data = {}; self.ttls = {}
    async def get(self, key): return self.data.get(key)
    async def set(self, key, value, ex): self.data[key] = value; self.ttls[key] = ex
    async def ping(self): return True

def test_cache_miss_then_hit_and_ttl(monkeypatch):
    fake = FakeRedis()
    async def operation(item_id): return {"id": item_id, "result": "test"}
    monkeypatch.setattr(service, "expensive_operation", operation)
    with TestClient(service.app) as client:
        client.app.state.redis = fake
        miss = client.get("/api/data/abc")
        hit = client.get("/api/data/abc")
    assert miss.headers["x-cache"] == "MISS"
    assert hit.headers["x-cache"] == "HIT"
    assert miss.json() == hit.json()
    assert fake.ttls["demo:data:abc"] == service.CACHE_TTL_SECONDS

def test_long_ids_rejected():
    with TestClient(service.app) as client:
        client.app.state.redis = FakeRedis()
        response = client.get("/api/data/" + "x" * 129)
    assert response.status_code == 400

def test_cache_backend_failure_is_not_silently_reported_as_hit():
    class Broken(FakeRedis):
        async def get(self, key): raise RuntimeError("redis down")
    with TestClient(service.app) as client:
        client.app.state.redis = Broken()
        response = client.get("/api/data/abc")
    assert response.status_code == 503
