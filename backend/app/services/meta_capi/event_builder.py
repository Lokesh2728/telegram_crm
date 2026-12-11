"""Builds Meta CAPI TelegramJoined event payloads."""

import hashlib
from typing import Any, Optional

from app.models.telegram_join_request import TelegramJoinRequest
from app.models.telegram_member_event import TelegramMemberEvent
from app.models.website_visitor import WebsiteVisitor


def sha256_normalize(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


class MetaCapiEventBuilder:
    """Formats confirmed TelegramJoined events into Meta CAPI payloads."""

    @staticmethod
    def build_telegram_joined_payload(
        *,
        member_event: TelegramMemberEvent,
        visitor: WebsiteVisitor,
        campaign_id: Optional[str] = None,
    ) -> dict[str, Any]:
        user_data: dict[str, Any] = {}
        if visitor.fbc:
            user_data["fbc"] = visitor.fbc
        if visitor.fbp:
            user_data["fbp"] = visitor.fbp
        if visitor.client_ip_address:
            user_data["client_ip_address"] = visitor.client_ip_address
        if visitor.client_user_agent:
            user_data["client_user_agent"] = visitor.client_user_agent
        if visitor.email_hash:
            user_data["em"] = [visitor.email_hash]
        if visitor.phone_hash:
            user_data["ph"] = [visitor.phone_hash]

        custom_data: dict[str, Any] = {
            "channel_id": str(member_event.channel_id),
        }
        resolved_campaign = campaign_id or visitor.campaign_id
        if resolved_campaign:
            custom_data["campaign_id"] = str(resolved_campaign)

        return {
            "event_name": "TelegramJoined",
            "event_time": int(member_event.event_timestamp.timestamp()),
            "event_id": f"tg-join-{member_event.id}",
            "action_source": "website",
            "user_data": user_data,
            "custom_data": custom_data,
        }

    @staticmethod
    def build_telegram_join_request_payload(
        *,
        join_request: TelegramJoinRequest,
        visitor: WebsiteVisitor,
        campaign_id: Optional[str] = None,
    ) -> dict[str, Any]:
        user_data: dict[str, Any] = {}
        if visitor.fbc:
            user_data["fbc"] = visitor.fbc
        if visitor.fbp:
            user_data["fbp"] = visitor.fbp
        if visitor.client_ip_address:
            user_data["client_ip_address"] = visitor.client_ip_address
        if visitor.client_user_agent:
            user_data["client_user_agent"] = visitor.client_user_agent
        if visitor.email_hash:
            user_data["em"] = [visitor.email_hash]
        if visitor.phone_hash:
            user_data["ph"] = [visitor.phone_hash]
        if visitor.visitor_token:
            user_data["external_id"] = [sha256_normalize(visitor.visitor_token)]

        custom_data: dict[str, Any] = {"channel_id": str(join_request.channel_id)}
        resolved_campaign = campaign_id or visitor.campaign_id
        if resolved_campaign:
            custom_data["campaign_id"] = str(resolved_campaign)

        return {
            "event_name": "TelegramJoinRequest",
            "event_time": int(join_request.requested_at.timestamp()),
            "event_id": f"tg-req-{join_request.id}",
            "action_source": "website",
            "event_source_url": "https://gold-auto-bt.vercel.app",
            "user_data": user_data,
            "custom_data": custom_data,
        }
