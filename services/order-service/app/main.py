"""
NetPulse — Order Service
Handles order creation and retrieval.
Validates users by calling the user-service over the Docker network.
"""

import time
import os
from collections import deque
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from uuid import uuid4
from datetime import datetime, timezone
import httpx

app = FastAPI(
    title="NetPulse Order Service",
    version="1.0.0",
    description="Manages orders for the NetPulse platform.",
)

USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://user-service:8000")

# ---------------------------------------------------------------------------
# In-memory store
# ---------------------------------------------------------------------------
orders_db: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class OrderCreate(BaseModel):
    user_id: str
    product: str
    quantity: int = 1


class OrderResponse(BaseModel):
    id: str
    user_id: str
    product: str
    quantity: int
    status: str
    created_at: str


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------

latency_store = deque(maxlen=1000)
request_timestamps = deque(maxlen=10000)
error_timestamps = deque(maxlen=10000)

@app.middleware("http")
async def collect_metrics(request: Request, call_next):
    now = time.perf_counter()
    request_timestamps.append(now)
    
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    
    latency_store.append(duration_ms)
    
    if response.status_code >= 400:
        error_timestamps.append(now)
    
    return response



# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/metrics", tags=["infra"])
async def metrics():
    total_requests = len(latency_store)
    if total_requests == 0:
        return {"avg_latency_ms": 0, "p95_latency_ms": 0, "p99_latency_ms": 0}

    latencies = sorted(list(latency_store))
    p95_index = int(len(latencies) * 0.95) - 1
    p99_index = int(len(latencies) * 0.99) - 1

    now = time.perf_counter()
    window = 60.0

    # Count requests that happened within the last 60 seconds
    recent_requests = sum(1 for t in request_timestamps if now - t <= window)
    recent_errors = sum(1 for t in error_timestamps if now - t <= window)

    rps = recent_requests / window
    error_rate = recent_errors / recent_requests if recent_requests > 0 else 0

    return {
        "total_requests": total_requests,
        "avg_latency_ms": round(sum(latencies) / total_requests, 2),
        "p95_latency_ms": round(latencies[p95_index], 2) if p95_index >= 0 else 0,
        "p99_latency_ms": round(latencies[p99_index], 2) if p99_index >= 0 else 0,
        "throughput": {
            "requests_per_second": round(rps, 2),
            "total_in_last_60s": recent_requests,
            "error_rate_percent": round(error_rate * 100, 2),
        }
    }

@app.get("/health", tags=["infra"])
async def health_check():
    return {"status": "healthy", "service": "order-service"}


@app.post("/orders", response_model=OrderResponse, status_code=201, tags=["orders"])
async def create_order(order: OrderCreate):
    # Validate user exists by calling user-service
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(f"{USER_SERVICE_URL}/users/{order.user_id}")
        except httpx.ConnectError:
            raise HTTPException(
                status_code=503,
                detail="User service is unavailable",
            )

    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail="User not found")
    if resp.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail="Failed to validate user with user-service",
        )

    order_id = str(uuid4())
    record = {
        "id": order_id,
        "user_id": order.user_id,
        "product": order.product,
        "quantity": order.quantity,
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    orders_db[order_id] = record

    # Fire-and-forget notification (best-effort)
    async with httpx.AsyncClient() as client:
        try:
            await client.post(
                "http://notification-service:8000/notifications",
                json={
                    "user_id": order.user_id,
                    "message": f"Order {order_id} created for {order.product}",
                    "type": "order_created",
                },
                timeout=5.0,
            )
        except Exception:
            pass  # Non-critical — don't fail the order

    return record


@app.get("/orders/{order_id}", response_model=OrderResponse, tags=["orders"])
async def get_order(order_id: str):
    if order_id not in orders_db:
        raise HTTPException(status_code=404, detail="Order not found")
    return orders_db[order_id]


@app.get("/orders", response_model=list[OrderResponse], tags=["orders"])
async def list_orders():
    return list(orders_db.values())
