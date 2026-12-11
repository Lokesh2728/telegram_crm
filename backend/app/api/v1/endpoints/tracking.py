"""Website Visitor Tracking Endpoint for Meta CAPI identity matching."""

import time
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models.website_visitor import WebsiteVisitor
from app.schemas.common import ApiResponse
from app.services.meta_capi.event_builder import sha256_normalize

router = APIRouter(prefix="/tracking", tags=["Website Visitor Tracking"])


class VisitTrackRequest(BaseModel):
    visitor_token: Optional[str] = None
    fbclid: Optional[str] = None
    fbc: Optional[str] = None
    fbp: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    campaign_id: Optional[str] = None
    invite_link: Optional[str] = None
    telegram_user_id: Optional[int] = None


@router.post("/visit", response_model=ApiResponse[dict], status_code=status.HTTP_200_OK)
async def track_website_visit(
    payload: VisitTrackRequest,
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> ApiResponse[dict]:
    """Capture Meta click/browser identifiers from the original website visitor."""
    token = payload.visitor_token or uuid.uuid4().hex
    fbc = payload.fbc
    if not fbc and payload.fbclid:
        fbc = f"fb.1.{int(time.time())}.{payload.fbclid}"

    forwarded_for = request.headers.get("X-Forwarded-For")
    client_ip = (
        forwarded_for.split(",")[0].strip()
        if forwarded_for
        else (request.client.host if request.client else None)
    )
    user_agent = request.headers.get("User-Agent")

    visitor = WebsiteVisitor(
        visitor_token=token,
        fbclid=payload.fbclid,
        fbc=fbc,
        fbp=payload.fbp,
        client_ip_address=client_ip,
        client_user_agent=user_agent,
        email_hash=sha256_normalize(payload.email),
        phone_hash=sha256_normalize(payload.phone),
        campaign_id=payload.campaign_id,
        invite_link=payload.invite_link,
        telegram_user_id=payload.telegram_user_id,
    )
    session.add(visitor)
    await session.commit()
    return ApiResponse[dict](
        success=True,
        message="Website visitor recorded.",
        data={"visitor_token": token, "fbc": fbc},
    )
