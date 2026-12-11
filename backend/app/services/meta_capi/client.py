"""Async HTTP client for Meta Conversions API (CAPI)."""

from typing import Any, Optional
import httpx

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("app.services.meta_capi.client")


class MetaCapiClient:
    """Communicates with Meta Graph API /{DATASET_ID}/events endpoint."""

    def __init__(self, timeout_seconds: float = 15.0) -> None:
        self.settings = get_settings()
        self.timeout = timeout_seconds

    def get_access_token(self) -> Optional[str]:
        return self.settings.META_CAPI_ACCESS_TOKEN or self.settings.META_ACCESS_TOKEN

    async def send_event(
        self,
        payload_data: list[dict[str, Any]],
        dataset_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Send event(s) to Meta CAPI. Never logs access tokens."""
        ds_id = dataset_id or self.settings.META_CAPI_DATASET_ID
        token = self.get_access_token()
        if not ds_id or not token:
            return {
                "ok": False,
                "retryable": False,
                "error": "META_CAPI_DATASET_ID or access token is not configured.",
            }

        url = f"https://graph.facebook.com/{self.settings.META_GRAPH_VERSION}/{ds_id}/events"
        body: dict[str, Any] = {"data": payload_data, "access_token": token}
        if self.settings.META_CAPI_TEST_EVENT_CODE:
            body["test_event_code"] = self.settings.META_CAPI_TEST_EVENT_CODE

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=body)
            data = resp.json() if resp.content else {}
            if 200 <= resp.status_code < 300:
                return {"ok": True, "retryable": False, "status_code": resp.status_code, "response": data}
            retryable = resp.status_code >= 500 or resp.status_code == 429
            err_msg = (data.get("error") or {}).get("message") if isinstance(data, dict) else resp.text
            return {
                "ok": False,
                "retryable": retryable,
                "status_code": resp.status_code,
                "error": err_msg or f"HTTP {resp.status_code}",
                "response": data,
            }
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            logger.warning("Meta CAPI network/timeout error: %s", type(exc).__name__)
            return {"ok": False, "retryable": True, "error": str(exc)}
        except Exception as exc:
            logger.warning("Meta CAPI unexpected error: %s", type(exc).__name__)
            return {"ok": False, "retryable": False, "error": str(exc)}
