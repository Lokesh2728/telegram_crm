"""Meta Ads Graph API Manager (Phase 6 — Multi-Account & Full Hierarchy)."""

import asyncio
import json
import time
from typing import Any, Literal, Optional
import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import TelegramAppException
from app.core.logging import get_logger

logger = get_logger(__name__)

INSIGHT_FIELDS = (
    "campaign_id,campaign_name,spend,impressions,reach,frequency,"
    "clicks,unique_clicks,inline_link_clicks,unique_inline_link_clicks,"
    "outbound_clicks,ctr,inline_link_click_ctr,cpc,cpm,cpp,"
    "actions,cost_per_action_type,conversions"
)

ACCOUNT_FIELDS = (
    "id,account_id,name,account_status,currency,timezone_name,"
    "timezone_offset_hours_utc,amount_spent,balance"
)


def _normalize_account_id(account_id: str) -> tuple[str, str]:
    """Return (clean_act_id, raw_numeric_id) for any Meta Ad Account identifier."""
    trimmed = str(account_id).strip()
    if trimmed.startswith("act_"):
        return trimmed, trimmed[4:]
    return f"act_{trimmed}", trimmed


def _extract_action_total(items: Any) -> int:
    """Extract numeric sum from Meta action list payloads like [{'action_type': 'outbound_click', 'value': '7'}]."""
    if not items or not isinstance(items, list):
        return 0
    total = 0
    for item in items:
        try:
            total += int(float(item.get("value", 0) or 0))
        except (TypeError, ValueError):
            continue
    return total


def _parse_minor_currency(value: Any) -> float:
    """Convert Meta Graph API minor-unit integer/string values (e.g. paise/cents) into float."""
    if value is None or value == "":
        return 0.0
    try:
        return round(float(value) / 100.0, 2)
    except (TypeError, ValueError):
        return 0.0


def _parse_optional_minor_currency(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        num = float(value)
        return round(num / 100.0, 2) if num > 0 else 0.0
    except (TypeError, ValueError):
        return None


def _parse_insight_metrics(
    ins: dict[str, Any],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> dict[str, Any]:
    """Normalize common insight metrics for campaigns, ad sets, and ads."""
    return {
        "spend": float(ins.get("spend", 0.0) or 0.0),
        "impressions": int(float(ins.get("impressions", 0) or 0)),
        "reach": int(float(ins.get("reach", 0) or 0)),
        "frequency": float(ins.get("frequency", 0.0) or 0.0),
        "clicks": int(float(ins.get("clicks", 0) or 0)),
        "inline_link_clicks": int(float(ins.get("inline_link_clicks", 0) or 0)),
        "outbound_clicks": _extract_action_total(ins.get("outbound_clicks")),
        "ctr": float(ins.get("ctr", 0.0) or 0.0),
        "cpc": float(ins.get("cpc", 0.0) or 0.0),
        "cpm": float(ins.get("cpm", 0.0) or 0.0),
        "actions": ins.get("actions") or [],
        "conversions": ins.get("conversions") or [],
        "cost_per_action_type": ins.get("cost_per_action_type") or [],
        "date_start": ins.get("date_start") or (start_date[:10] if start_date else None),
        "date_stop": ins.get("date_stop") or (end_date[:10] if end_date else None),
    }


class MetaAdsManager:
    """Handles communication with Meta Graph API for Ad Accounts, Campaigns, Ad Sets, Ads, and Insights."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._account_currency_cache: dict[str, tuple[str, float]] = {}
        self._accounts_cache: Optional[tuple[list[dict[str, Any]], float]] = None
        self._insights_cache: dict[tuple[str, str, str, str, str], tuple[list[dict[str, Any]], float]] = {}
        self._cache_locks: dict[tuple[str, ...], asyncio.Lock] = {}

    def _get_lock(self, key: tuple[str, ...]) -> asyncio.Lock:
        if key not in self._cache_locks:
            self._cache_locks[key] = asyncio.Lock()
        return self._cache_locks[key]

    def _get_base_url(self) -> str:
        version = self.settings.META_GRAPH_VERSION or "v23.0"
        return f"https://graph.facebook.com/{version}"

    def _resolve_token(self, access_token: Optional[str] = None) -> str:
        token = access_token or self.settings.META_ACCESS_TOKEN
        if not token:
            raise TelegramAppException(
                "Meta access token is missing. Please provide it in the request or set META_ACCESS_TOKEN in .env.",
                status_code=400,
                error_code="META_TOKEN_MISSING",
            )
        return token

    async def _fetch_paginated(
        self,
        client: httpx.AsyncClient,
        initial_url: str,
        params: dict[str, Any],
        headers: Optional[dict[str, str]] = None,
    ) -> tuple[list[dict[str, Any]], Optional[dict[str, Any]]]:
        """Follow Meta Graph API paging.next cursors and return all rows plus first error payload if any."""
        rows: list[dict[str, Any]] = []
        url: Optional[str] = initial_url
        next_params: Optional[dict[str, Any]] = params

        while url:
            resp = await client.get(url, params=next_params, headers=headers)
            try:
                payload = resp.json()
            except ValueError:
                return rows, {"error": {"message": resp.text}, "status_code": resp.status_code}

            if resp.status_code >= 400 or "error" in payload:
                return rows, {"error": payload.get("error", {}), "status_code": resp.status_code}

            rows.extend(payload.get("data", []) or [])
            url = (payload.get("paging") or {}).get("next")
            next_params = None  # cursor URL already contains query params

        return rows, None

    async def _fetch_account_info(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        clean_account_id: str,
        token: str,
    ) -> dict[str, Any]:
        """Fetch account metadata and update currency cache."""
        clean_id, raw_id = _normalize_account_id(clean_account_id)
        try:
            resp = await client.get(
                f"{base_url}/{clean_id}",
                params={"fields": ACCOUNT_FIELDS},
                headers={"Authorization": f"Bearer {token}"},
            )
            if resp.status_code == 200:
                data = resp.json()
                currency = str(data.get("currency") or "USD").upper()
                self._account_currency_cache[clean_id] = (currency, time.monotonic())
                return {
                    "account_id": clean_id,
                    "raw_account_id": str(data.get("account_id") or raw_id),
                    "name": data.get("name") or clean_id,
                    "account_status": data.get("account_status"),
                    "currency": currency,
                    "timezone_name": data.get("timezone_name"),
                    "timezone_offset_hours_utc": data.get("timezone_offset_hours_utc"),
                    "amount_spent": _parse_minor_currency(data.get("amount_spent")),
                    "balance": _parse_minor_currency(data.get("balance")),
                }
        except Exception as exc:
            logger.warning("Could not fetch metadata for Meta account %s: %s", clean_id, exc)

        cached = self._account_currency_cache.get(clean_id)
        return {
            "account_id": clean_id,
            "raw_account_id": raw_id,
            "name": clean_id,
            "account_status": None,
            "currency": cached[0] if cached else "USD",
            "timezone_name": None,
            "timezone_offset_hours_utc": None,
            "amount_spent": 0.0,
            "balance": 0.0,
        }

    async def _get_account_currency(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        clean_account_id: str,
        token: str,
    ) -> str:
        """Fetch and cache the ad account's configured currency (e.g. INR, USD)."""
        cached = self._account_currency_cache.get(clean_account_id)
        now = time.monotonic()
        if cached and (now - cached[1]) < 3600:
            return cached[0]

        info = await self._fetch_account_info(client, base_url, clean_account_id, token)
        return info["currency"]

    async def get_accessible_ad_accounts(
        self,
        access_token: Optional[str] = None,
        force_refresh: bool = False,
    ) -> list[dict[str, Any]]:
        """Discover all Meta Ad Accounts accessible to the configured access token via /me/adaccounts."""
        token = self._resolve_token(access_token)
        lock = self._get_lock(("accounts",))

        async with lock:
            now = time.monotonic()
            if not force_refresh and not access_token and self._accounts_cache:
                cached_rows, ts = self._accounts_cache
                if (now - ts) < 60:
                    return cached_rows

            base_url = self._get_base_url()
            auth_headers = {"Authorization": f"Bearer {token}"}
            accounts: list[dict[str, Any]] = []

            async with httpx.AsyncClient(timeout=45.0) as client:
                raw_rows, acc_err = await self._fetch_paginated(
                    client,
                    f"{base_url}/me/adaccounts",
                    {"fields": ACCOUNT_FIELDS, "limit": 100},
                    headers=auth_headers,
                )

                for row in raw_rows:
                    raw_id_str = str(row.get("account_id") or row.get("id") or "").strip()
                    clean_id, numeric_id = _normalize_account_id(str(row.get("id") or raw_id_str))
                    if not clean_id:
                        continue
                    currency = str(row.get("currency") or "USD").upper()
                    self._account_currency_cache[clean_id] = (currency, time.monotonic())
                    accounts.append({
                        "account_id": clean_id,
                        "raw_account_id": numeric_id,
                        "name": row.get("name") or clean_id,
                        "account_status": row.get("account_status"),
                        "currency": currency,
                        "timezone_name": row.get("timezone_name"),
                        "timezone_offset_hours_utc": row.get("timezone_offset_hours_utc"),
                        "amount_spent": _parse_minor_currency(row.get("amount_spent")),
                        "balance": _parse_minor_currency(row.get("balance")),
                    })

                # Ensure configured fallback account is included if /me/adaccounts failed or returned partial/empty
                configured_acc = self.settings.META_AD_ACCOUNT_ID
                if configured_acc:
                    cfg_clean, _ = _normalize_account_id(configured_acc)
                    if not any(a["account_id"] == cfg_clean for a in accounts):
                        info = await self._fetch_account_info(client, base_url, cfg_clean, token)
                        accounts.append(info)

                if acc_err and not accounts:
                    error_msg = (acc_err.get("error") or {}).get("message", "Failed to list Meta ad accounts")
                    logger.error("Meta /me/adaccounts error: %s", error_msg)
                    raise TelegramAppException(
                        f"Meta Ad Accounts API error: {error_msg}",
                        status_code=400,
                        error_code="META_API_ERROR",
                    )

            if not access_token:
                self._accounts_cache = (accounts, time.monotonic())
            return accounts

    async def _fetch_insights_map(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        auth_headers: dict[str, str],
        clean_account_id: str,
        level: Literal["campaign", "adset", "ad"],
        date_preset: str,
        start_date: Optional[str],
        end_date: Optional[str],
    ) -> dict[str, dict[str, Any]]:
        """Fetch paginated Meta insights at campaign, adset, or ad level keyed by object ID."""
        extra_fields = ""
        key_field = "campaign_id"
        if level == "adset":
            extra_fields = ",adset_id,adset_name"
            key_field = "adset_id"
        elif level == "ad":
            extra_fields = ",adset_id,adset_name,ad_id,ad_name"
            key_field = "ad_id"

        ins_params: dict[str, Any] = {
            "level": level,
            "fields": f"{INSIGHT_FIELDS}{extra_fields}",
            "limit": 100,
        }
        if start_date and end_date:
            ins_params["time_range"] = json.dumps({
                "since": start_date[:10],
                "until": end_date[:10],
            })
        else:
            ins_params["date_preset"] = date_preset

        ins_rows, ins_err = await self._fetch_paginated(
            client,
            f"{base_url}/{clean_account_id}/insights",
            ins_params,
            headers=auth_headers,
        )
        if ins_err:
            error_msg = (ins_err.get("error") or {}).get("message", f"Failed to fetch Meta {level} insights")
            raise TelegramAppException(
                f"Meta Insights API error ({clean_account_id}, {level}): {error_msg}",
                status_code=400,
                error_code="META_INSIGHTS_ERROR",
            )

        out: dict[str, dict[str, Any]] = {}
        for row in ins_rows:
            obj_id = row.get(key_field)
            if obj_id:
                out[str(obj_id)] = row
        return out

    async def get_account_hierarchy_with_insights(
        self,
        ad_account_id: str,
        access_token: Optional[str] = None,
        date_preset: str = "maximum",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        account_info: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Fetch an Ad Account's complete hierarchy (Campaigns, Ad Sets, Ads) merged with insights."""
        token = self._resolve_token(access_token)
        clean_id, _ = _normalize_account_id(ad_account_id)
        base_url = self._get_base_url()
        auth_headers = {"Authorization": f"Bearer {token}"}

        async with httpx.AsyncClient(timeout=60.0) as client:
            resolved_account = account_info or await self._fetch_account_info(
                client, base_url, clean_id, token
            )
            currency = resolved_account["currency"]

            # Fetch structure lists & insights concurrently for this account
            (
                (raw_camps, camp_err),
                (raw_adsets, adset_err),
                (raw_ads, ad_err),
                camp_ins_map,
                adset_ins_map,
                ad_ins_map,
            ) = await asyncio.gather(
                self._fetch_paginated(
                    client,
                    f"{base_url}/{clean_id}/campaigns",
                    {"fields": "id,name,status,effective_status,objective", "limit": 100},
                    headers=auth_headers,
                ),
                self._fetch_paginated(
                    client,
                    f"{base_url}/{clean_id}/adsets",
                    {
                        "fields": "id,name,campaign_id,status,effective_status,optimization_goal,daily_budget,lifetime_budget",
                        "limit": 100,
                    },
                    headers=auth_headers,
                ),
                self._fetch_paginated(
                    client,
                    f"{base_url}/{clean_id}/ads",
                    {"fields": "id,name,campaign_id,adset_id,status,effective_status,creative{id}", "limit": 100},
                    headers=auth_headers,
                ),
                self._fetch_insights_map(
                    client, base_url, auth_headers, clean_id, "campaign", date_preset, start_date, end_date
                ),
                self._fetch_insights_map(
                    client, base_url, auth_headers, clean_id, "adset", date_preset, start_date, end_date
                ),
                self._fetch_insights_map(
                    client, base_url, auth_headers, clean_id, "ad", date_preset, start_date, end_date
                ),
            )

            for err_label, err in (("campaigns", camp_err), ("adsets", adset_err), ("ads", ad_err)):
                if err:
                    error_msg = (err.get("error") or {}).get("message", f"Unknown Meta Graph API error ({err_label})")
                    raise TelegramAppException(
                        f"Meta Graph API error ({clean_id} {err_label}): {error_msg}",
                        status_code=400,
                        error_code="META_API_ERROR",
                    )

            campaigns_out: list[dict[str, Any]] = []
            for c in raw_camps:
                cid = str(c["id"])
                metrics = _parse_insight_metrics(camp_ins_map.get(cid, {}), start_date, end_date)
                campaigns_out.append({
                    "ad_account_id": clean_id,
                    "campaign_id": cid,
                    "name": c.get("name") or camp_ins_map.get(cid, {}).get("campaign_name") or "Unnamed Campaign",
                    "status": c.get("status", "UNKNOWN"),
                    "effective_status": c.get("effective_status"),
                    "objective": c.get("objective"),
                    "currency": currency,
                    **metrics,
                })

            adsets_out: list[dict[str, Any]] = []
            for s in raw_adsets:
                sid = str(s["id"])
                metrics = _parse_insight_metrics(adset_ins_map.get(sid, {}), start_date, end_date)
                adsets_out.append({
                    "ad_account_id": clean_id,
                    "campaign_id": str(s.get("campaign_id") or adset_ins_map.get(sid, {}).get("campaign_id") or ""),
                    "adset_id": sid,
                    "name": s.get("name") or adset_ins_map.get(sid, {}).get("adset_name") or "Unnamed Ad Set",
                    "status": s.get("status", "UNKNOWN"),
                    "effective_status": s.get("effective_status"),
                    "optimization_goal": s.get("optimization_goal"),
                    "daily_budget": _parse_optional_minor_currency(s.get("daily_budget")),
                    "lifetime_budget": _parse_optional_minor_currency(s.get("lifetime_budget")),
                    "currency": currency,
                    **metrics,
                })

            ads_out: list[dict[str, Any]] = []
            for a in raw_ads:
                aid = str(a["id"])
                metrics = _parse_insight_metrics(ad_ins_map.get(aid, {}), start_date, end_date)
                creative = a.get("creative") or {}
                ads_out.append({
                    "ad_account_id": clean_id,
                    "campaign_id": str(a.get("campaign_id") or ad_ins_map.get(aid, {}).get("campaign_id") or ""),
                    "adset_id": str(a.get("adset_id") or ad_ins_map.get(aid, {}).get("adset_id") or ""),
                    "ad_id": aid,
                    "name": a.get("name") or ad_ins_map.get(aid, {}).get("ad_name") or "Unnamed Ad",
                    "status": a.get("status", "UNKNOWN"),
                    "effective_status": a.get("effective_status"),
                    "creative_id": str(creative["id"]) if creative.get("id") else None,
                    "currency": currency,
                    **metrics,
                })

            return {
                "account": resolved_account,
                "campaigns": campaigns_out,
                "adsets": adsets_out,
                "ads": ads_out,
            }

    async def get_level_with_insights(
        self,
        level: Literal["campaign", "adset", "ad"] = "campaign",
        ad_account_id: Optional[str] = None,
        access_token: Optional[str] = None,
        date_preset: str = "maximum",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        force_refresh: bool = False,
    ) -> list[dict[str, Any]]:
        """Fetch live campaigns, ad sets, or ads with insights across target or all accessible accounts."""
        token = self._resolve_token(access_token)
        scope_acc = _normalize_account_id(ad_account_id)[0] if ad_account_id else "ALL"
        cache_key = (level, scope_acc, date_preset or "", start_date or "", end_date or "")

        async with self._get_lock(cache_key):
            now = time.monotonic()
            if not force_refresh and not access_token:
                cached = self._insights_cache.get(cache_key)
                if cached and (now - cached[1]) < 45:
                    return cached[0]

            if ad_account_id:
                account_ids = [_normalize_account_id(ad_account_id)[0]]
            else:
                discovered = await self.get_accessible_ad_accounts(
                    access_token=access_token,
                    force_refresh=force_refresh,
                )
                account_ids = [a["account_id"] for a in discovered if a.get("account_id")]

            if not account_ids:
                return []

            base_url = self._get_base_url()
            auth_headers = {"Authorization": f"Bearer {token}"}
            combined: list[dict[str, Any]] = []
            last_error: Optional[Exception] = None

            async with httpx.AsyncClient(timeout=45.0) as client:
                for clean_account_id in account_ids:
                    try:
                        currency = await self._get_account_currency(client, base_url, clean_account_id, token)
                        if level == "campaign":
                            endpoint = "campaigns"
                            fields = "id,name,status,effective_status,objective"
                        elif level == "adset":
                            endpoint = "adsets"
                            fields = "id,name,campaign_id,status,effective_status,optimization_goal,daily_budget,lifetime_budget"
                        else:
                            endpoint = "ads"
                            fields = "id,name,campaign_id,adset_id,status,effective_status,creative{id}"

                        (obj_rows, obj_err), ins_map = await asyncio.gather(
                            self._fetch_paginated(
                                client,
                                f"{base_url}/{clean_account_id}/{endpoint}",
                                {"fields": fields, "limit": 100},
                                headers=auth_headers,
                            ),
                            self._fetch_insights_map(
                                client, base_url, auth_headers, clean_account_id, level, date_preset, start_date, end_date
                            ),
                        )
                        if obj_err:
                            error_msg = (obj_err.get("error") or {}).get("message", "Unknown Meta Graph API error")
                            raise TelegramAppException(
                                f"Meta Graph API error: {error_msg}",
                                status_code=400,
                                error_code="META_API_ERROR",
                            )

                        for obj in obj_rows:
                            oid = str(obj["id"])
                            ins = ins_map.get(oid, {})
                            metrics = _parse_insight_metrics(ins, start_date, end_date)
                            base_item: dict[str, Any] = {
                                "ad_account_id": clean_account_id,
                                "name": obj.get("name") or ins.get(f"{level}_name") or f"Unnamed {level}",
                                "status": obj.get("status", "UNKNOWN"),
                                "effective_status": obj.get("effective_status"),
                                "currency": currency,
                                **metrics,
                            }
                            if level == "campaign":
                                base_item["campaign_id"] = oid
                                base_item["objective"] = obj.get("objective")
                            elif level == "adset":
                                base_item["adset_id"] = oid
                                base_item["campaign_id"] = str(obj.get("campaign_id") or ins.get("campaign_id") or "")
                                base_item["optimization_goal"] = obj.get("optimization_goal")
                                base_item["daily_budget"] = _parse_optional_minor_currency(obj.get("daily_budget"))
                                base_item["lifetime_budget"] = _parse_optional_minor_currency(obj.get("lifetime_budget"))
                            else:
                                creative = obj.get("creative") or {}
                                base_item["ad_id"] = oid
                                base_item["campaign_id"] = str(obj.get("campaign_id") or ins.get("campaign_id") or "")
                                base_item["adset_id"] = str(obj.get("adset_id") or ins.get("adset_id") or "")
                                base_item["creative_id"] = str(creative["id"]) if creative.get("id") else None

                            combined.append(base_item)
                    except Exception as exc:
                        last_error = exc
                        logger.warning(
                            "Meta %s insights fetch failed for account %s: %s",
                            level,
                            clean_account_id,
                            exc,
                        )
                        if ad_account_id:
                            raise

            if not combined and last_error is not None:
                raise last_error

            if not access_token:
                self._insights_cache[cache_key] = (combined, time.monotonic())
            return combined

    async def get_campaigns_with_insights(
        self,
        ad_account_id: Optional[str] = None,
        access_token: Optional[str] = None,
        date_preset: str = "maximum",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        force_refresh: bool = False,
    ) -> list[dict[str, Any]]:
        """Fetch campaigns and live performance insights from Meta Graph API (multi-account when ad_account_id is omitted)."""
        return await self.get_level_with_insights(
            level="campaign",
            ad_account_id=ad_account_id,
            access_token=access_token,
            date_preset=date_preset,
            start_date=start_date,
            end_date=end_date,
            force_refresh=force_refresh,
        )


_meta_ads_manager: Optional[MetaAdsManager] = None


def get_meta_ads_manager() -> MetaAdsManager:
    """Return the global MetaAdsManager singleton."""
    global _meta_ads_manager
    if _meta_ads_manager is None:
        _meta_ads_manager = MetaAdsManager()
    return _meta_ads_manager
