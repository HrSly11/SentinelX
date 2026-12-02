"""Aggregated API v1 router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import audit_router, auth, cases, chatbot, correlations, events, platform, sources, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(sources.router)
api_router.include_router(events.router)
api_router.include_router(correlations.router)
api_router.include_router(cases.router)
api_router.include_router(chatbot.router)
api_router.include_router(audit_router.router)
api_router.include_router(platform.router)
