import asyncio
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.agent import genie_agent
from backend.auth import get_current_user
from backend.database import get_db
from backend.models import ChatMessage, Order, User
from backend.simulator import sync_order_status
from backend.context_helper import get_context_context

router = APIRouter(prefix="/api", tags=["Agent"])


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


@router.post("/chat/stream")
async def chat_stream(
    req: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    async def event_generator():
        async for event_type, data in genie_agent.run_stream(user, req.message, req.session_id, db):
            yield f"event: {event_type}\ndata: {json.dumps(data)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/chat")
async def chat_json(
    req: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await genie_agent.chat(user, req.message, req.session_id, db)


@router.get("/chat/history")
async def chat_history(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id, ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "role": r.role,
            "content": r.content,
            "tool_calls": r.tool_calls_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/orders/{order_id}/stream")
async def order_tracker_stream(
    order_id: str,
    once: bool = Query(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    async def event_generator():
        last_status = None
        while True:
            db.refresh(order)
            sync_order_status(order)
            db.commit()

            if order.status != last_status:
                payload = {
                    "id": order.id,
                    "status": order.status,
                    "eta_minutes": order.eta_minutes,
                }
                yield f"event: order_status\ndata: {json.dumps(payload)}\n\n"
                last_status = order.status

            if once or order.status in ("DELIVERED", "CANCELLED"):
                break

            await asyncio.sleep(2)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/suggestions/context")
async def get_suggestions_context(user: User = Depends(get_current_user)):
    return await get_context_context(user)
