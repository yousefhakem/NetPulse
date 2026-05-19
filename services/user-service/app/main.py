"""
NetPulse — User Service
Handles user registration and retrieval.
"""

import time
from collections import deque
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, EmailStr
from uuid import uuid4
from datetime import datetime, timezone

app = FastAPI(
    title="NetPulse User Service",
    version="1.0.0",
    description="Manages user accounts for the NetPulse platform.",
)

# ---------------------------------------------------------------------------
# In-memory store
# ---------------------------------------------------------------------------
users_db: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class UserCreate(BaseModel):
    name: str
    email: str


class UserResponse(BaseModel):
    id: str
    name: str
    email: str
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
    return {"status": "healthy", "service": "user-service"}


@app.post("/users", response_model=UserResponse, status_code=201, tags=["users"])
async def create_user(user: UserCreate):
    user_id = str(uuid4())
    record = {
        "id": user_id,
        "name": user.name,
        "email": user.email,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    users_db[user_id] = record
    return record


@app.get("/users/{user_id}", response_model=UserResponse, tags=["users"])
async def get_user(user_id: str):
    if user_id not in users_db:
        raise HTTPException(status_code=404, detail="User not found")
    return users_db[user_id]


@app.get("/users", response_model=list[UserResponse], tags=["users"])
async def list_users():
    return list(users_db.values())
