"""Meta CAPI Monitoring & Control API Endpoints."""

import time
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db_session
from app.models.meta_capi_event import MetaCapiEvent
from app.schemas.common import ApiResponse
from app.services.meta_capi.client import MetaCapiClient
from app.services.meta_capi.event_dispatcher import MetaCapiDispatcher

router = APIRouter(prefix="/meta-capi", tags=["Meta Conversions API (CAPI)"])


@router.get("/status", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def get_capi_status(session: AsyncSession = Depends(get_db_session)) -> ApiResponse[dict]:
    settings = get_settings()
    rows = (
        await session.execute(
            select(MetaCapiEvent.status, func.count(MetaCapiEvent.id)).group_by(MetaCapiEvent.status)
        )
    ).all()
    counts = {st: int(cnt) for st, cnt in rows}
    total = sum(counts.values())
    return ApiResponse[dict](
        success=True,
        message="Meta CAPI status retrieved.",
        data={
            "enabled": settings.META_CAPI_ENABLED,
            "dataset_id": settings.META_CAPI_DATASET_ID,
            "test_mode": bool(settings.META_CAPI_TEST_EVENT_CODE),
            "total_events": total,
            "pending": counts.get("pending", 0),
            "processing": counts.get("processing", 0),
            "sent": counts.get("sent", 0),
            "failed": counts.get("failed", 0),
            "unmatched": counts.get("unmatched", 0),
        },
    )


@router.get("/events", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def list_capi_events(
    event_status: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict]:
    base = select(MetaCapiEvent)
    if event_status:
        base = base.where(MetaCapiEvent.status == event_status)
    total = (await session.execute(select(func.count()).select_from(base.subquery()))).scalar() or 0
    rows = (
        await session.execute(base.order_by(MetaCapiEvent.created_at.desc()).limit(limit).offset(offset))
    ).scalars().all()
    return ApiResponse[dict](
        success=True,
        message="Meta CAPI events retrieved.",
        data={
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": [
                {
                    "id": e.id,
                    "telegram_event_id": e.telegram_event_id,
                    "event_name": e.event_name,
                    "event_id": e.event_id,
                    "dataset_id": e.dataset_id,
                    "status": e.status,
                    "attempts": e.attempts,
                    "error_message": e.error_message,
                    "sent_at": e.sent_at.isoformat() if e.sent_at else None,
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in rows
            ],
        },
    )


@router.get("/events/{event_id}", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def get_capi_event_detail(
    event_id: int = Path(...),
    session: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict]:
    ev = (await session.execute(select(MetaCapiEvent).where(MetaCapiEvent.id == event_id))).scalar_one_or_none()
    if not ev:
        raise HTTPException(status_code=404, detail="CAPI event not found")
    return ApiResponse[dict](
        success=True,
        message="Meta CAPI event retrieved.",
        data={
            "id": ev.id,
            "telegram_event_id": ev.telegram_event_id,
            "event_name": ev.event_name,
            "event_id": ev.event_id,
            "dataset_id": ev.dataset_id,
            "status": ev.status,
            "attempts": ev.attempts,
            "meta_response": ev.meta_response,
            "error_message": ev.error_message,
            "sent_at": ev.sent_at.isoformat() if ev.sent_at else None,
        },
    )


@router.post("/events/{event_id}/retry", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def retry_capi_event(
    event_id: int = Path(...),
    session: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict]:
    ev = (await session.execute(select(MetaCapiEvent).where(MetaCapiEvent.id == event_id))).scalar_one_or_none()
    if not ev:
        raise HTTPException(status_code=404, detail="CAPI event not found")
    if ev.status == "sent":
        return ApiResponse[dict](success=True, message="Event already sent.", data={"id": ev.id, "status": ev.status})
    await MetaCapiDispatcher.deliver_event_async(ev.id)
    return ApiResponse[dict](success=True, message="Retry executed.", data={"id": ev.id})


@router.post("/test-event", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def send_capi_test_event() -> ApiResponse[dict]:
    settings = get_settings()
    if not settings.META_CAPI_DATASET_ID:
        raise HTTPException(status_code=400, detail="META_CAPI_DATASET_ID is not configured")
    client = MetaCapiClient()
    res = await client.send_event([
        {
            "event_name": "TelegramJoined",
            "event_time": int(time.time()),
            "event_id": f"tg-join-test-{int(time.time())}",
            "action_source": "website",
            "event_source_url": "https://gold-auto-bt.vercel.app",
            "user_data": {
                "em": ["973dfe463ec85785f5f95af5ba3906eedb2d931c24e69824a89ea65dba4e813b"],
                "client_ip_address": "49.36.128.1",
                "client_user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            },
        }
    ])
    return ApiResponse[dict](success=res.get("ok", False), message="Test event dispatched.", data=res)
