"""Voice and text SOC command chatbot API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import AuthContext, get_auth
from app.schemas.chatbot import ChatbotStatusResponse, ChatRequest, ChatResponse
from app.services.ai import chatbot as chatbot_service

router = APIRouter(prefix="/ai", tags=["Asistente IA y Chatbot"])


@router.get("/chatbot/status", response_model=ChatbotStatusResponse)
def get_chatbot_status(
    _ctx: AuthContext = Depends(get_auth),
) -> ChatbotStatusResponse:
    """Return active chatbot provider and token-cap configuration."""
    return chatbot_service.get_chatbot_status()


@router.post("/chat", response_model=ChatResponse)
def post_chatbot_message(
    payload: ChatRequest,
    ctx: AuthContext = Depends(get_auth),
    db: Session = Depends(get_db),
) -> ChatResponse:
    """Process a text or voice command/query and audit it in the immutable hash chain."""
    response = chatbot_service.handle_chat(db, payload, actor=ctx.actor)
    db.commit()
    return response
