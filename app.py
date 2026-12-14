"""FastAPI cache-aside demo with shared Redis state and explicit TTL."""
from __future__ import annotations
import asyncio
import hashlib
import json
import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, Response
from redis.asyncio import Redis

CACHE_TTL_SECONDS = max(1, int(os.getenv("CACHE_TTL_SECONDS", "60")))
COMPUTE_ROUNDS = max(1000, int(os.getenv("COMPUTE_ROUNDS", "150000")))


async def expensive_operation(item_id: str) -> dict:
    """Simulated expensive lookup plus CPU work for meaningful HPA load."""
    await asyncio.sleep(0.5)
    digest = item_id.encode()
    for _ in range(COMPUTE_ROUNDS):
        digest = hashlib.sha256(digest).digest()
    return {"id": item_id, "result": digest.hex(), "computed_at": time.time()}


@asynccontextmanager
async def lifespan(app: FastAPI):
    url = os.getenv("REDIS_URL")
    redis_client = Redis.from_url(url, decode_responses=True) if url else None
    app.state.redis = redis_client
    if redis_client:
        await redis_client.ping()
    yield
    if redis_client:
        await redis_client.aclose()


app = FastAPI(title="Cache Aside + Autoscaling Demo", lifespan=lifespan)


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.get("/readyz")
async def readyz(request: Request):
    client = request.app.state.redis
    if client is None:
        return {"status": "ready", "cache": "disabled"}
    try:
        await client.ping()
        return {"status": "ready", "cache": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Cache unavailable") from exc


@app.get("/api/data/{item_id}")
async def get_data(item_id: str, request: Request, response: Response):
    if len(item_id) > 128:
        raise HTTPException(status_code=400, detail="id must be at most 128 characters")
    client = request.app.state.redis
    if client is None:
        result = await expensive_operation(item_id)
        response.headers["X-Cache"] = "BYPASS"
        return result
    key = f"demo:data:{item_id}"
    try:
        cached = await client.get(key)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Cache unavailable") from exc
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return json.loads(cached)
    result = await expensive_operation(item_id)
    try:
        await client.set(key, json.dumps(result), ex=CACHE_TTL_SECONDS)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Cache write failed") from exc
    response.headers["X-Cache"] = "MISS"
    return result
