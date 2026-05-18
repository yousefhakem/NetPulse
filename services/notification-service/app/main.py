"""
NetPulse — Notification Service
Accepts and stores notification events from other services.
"""

from fastapi import FastAPI, HTTPException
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
# Endpoints
# ---------------------------------------------------------------------------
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
