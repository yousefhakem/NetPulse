"""
NetPulse — Notification Service
Accepts and stores notification events from other services.
"""

import time
from collections import deque
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from uuid import uuid4
from datetime import datetime, timezone

app = FastAPI(
    title="NetPulse Notification Service",
    version="1.0.0",
    description="Handles notifications for the NetPulse platform.",
)

# ---------------------------------------------------------------------------
# In-memory store
# ---------------------------------------------------------------------------
notifications_db: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class NotificationCreate(BaseModel):
    user_id: str
    message: str
    type: str = "info"


class NotificationResponse(BaseModel):
    id: str
    user_id: str
    message: str
    type: str
    read: bool
    created_at: str

# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------

# The deque only contains completed requests — the duration is appended after 
# call_next(request) returns. In-flight requests haven't finished yet so they're 
# not in the window. This means under very high load, your p99 might be slightly 
# underestimated because the slowest requests are still running when you scrape.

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
    return {"status": "healthy", "service": "notification-service"}


@app.post(
    "/notifications",
    response_model=NotificationResponse,
    status_code=201,
    tags=["notifications"],
)
async def create_notification(notification: NotificationCreate):
    notif_id = str(uuid4())
    record = {
        "id": notif_id,
        "user_id": notification.user_id,
        "message": notification.message,
        "type": notification.type,
        "read": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    notifications_db[notif_id] = record
    return record


@app.get(
    "/notifications",
    response_model=list[NotificationResponse],
    tags=["notifications"],
)
async def list_notifications():
    return list(notifications_db.values())


@app.get(
    "/notifications/{notification_id}",
    response_model=NotificationResponse,
    tags=["notifications"],
)
async def get_notification(notification_id: str):
    if notification_id not in notifications_db:
        raise HTTPException(status_code=404, detail="Notification not found")
    return notifications_db[notification_id]
