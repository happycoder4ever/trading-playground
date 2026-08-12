from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.sessions_repo import get_session, list_sessions

router = APIRouter(prefix="/api")


@router.get("/sessions")
async def sessions_list(limit: int = 50) -> dict:
    return {"sessions": list_sessions(limit=min(limit, 200))}


@router.get("/sessions/{session_id}")
async def sessions_get(session_id: str) -> dict:
    payload = get_session(session_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return payload
