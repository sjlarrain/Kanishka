"""Settings API: token and poll_interval_minutes."""
from fastapi import APIRouter

from app.db import (
    get_token,
    set_token,
    get_poll_interval_minutes,
    set_poll_interval_minutes,
    reset_database,
)

router = APIRouter()


@router.get("")
async def get_settings():
    return {
        "token_set": bool(get_token()),
        "poll_interval_minutes": get_poll_interval_minutes(),
    }


@router.put("/token")
async def update_token(body: dict):
    token = (body.get("token") or "").strip()
    if not token:
        return {"ok": False, "error": "Token is required"}
    set_token(token)
    return {"ok": True}


@router.put("/poll_interval")
async def update_poll_interval(body: dict):
    try:
        minutes = int(body.get("poll_interval_minutes", 0))
    except (TypeError, ValueError):
        return {"ok": False, "error": "poll_interval_minutes must be an integer"}
    if minutes < 1 or minutes > 1440:
        return {"ok": False, "error": "poll_interval_minutes must be between 1 and 1440"}
    set_poll_interval_minutes(minutes)
    return {"ok": True}


@router.post("/reset-database")
async def reset_db():
    """Clear all observations and all settings. Restart from zero."""
    reset_database()
    return {"ok": True, "message": "Database cleared. You can start from zero."}
