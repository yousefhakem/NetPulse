"""
NetPulse — User Service
Handles user registration and retrieval.
"""

from fastapi import FastAPI, HTTPException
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
# Endpoints
# ---------------------------------------------------------------------------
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
