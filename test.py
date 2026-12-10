"""Minimal Meta Ads reporting demo.

Usage:
  pip install requests
  set META_ACCESS_TOKEN=...       # Windows CMD
  set META_AD_ACCOUNT_ID=act_123456789
  python meta_ads_demo.py

Use a token with ads_read access. Keep tokens private; don't commit them.
"""

import os
import sys
from datetime import date
from typing import Any



import requests


GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v27.0")
BASE_URL = f"https://graph.facebook.com/{GRAPH_VERSION}"
TOKEN=os.getenv("META_ACCESS_TOKEN")
ACCOUNT_ID = "act_1649184795618582"



class MetaAPIError(RuntimeError):
    pass



def meta_get(endpoint: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """GET a Meta Graph API endpoint and raise a readable error on failure."""
    params = dict(params or {})
    params["access_token"] = TOKEN
    response = requests.get(f"{BASE_URL}/{endpoint.lstrip('/')}", params=params, timeout=30)
    try:
        payload = response.json()
    except ValueError:
        response.raise_for_status()
        raise MetaAPIError(f"Meta returned non-JSON response (HTTP {response.status_code})")

    if response.status_code >= 400 or "error" in payload:
        error = payload.get("error", {})
        message = error.get("message", response.text)
        code = error.get("code")
        raise MetaAPIError(f"Meta API error (code {code}): {message}")
    return payload



def get_account_details() -> dict[str, Any]:
    return meta_get(ACCOUNT_ID, {"fields": "name,account_id,currency,timezone_name,account_status"})



def get_spend(date_preset: str) -> dict[str, Any]:
    data = meta_get(f"{ACCOUNT_ID}/insights", {
        "fields": "spend,impressions,reach,clicks,ctr,cpc,cpm",
        "date_preset": date_preset,
    }).get("data", [])
    return data[0] if data else {"spend": "0"}



def get_campaign_insights(date_preset: str = "last_30d") -> list[dict[str, Any]]:
    """Fetch campaign-level insights, following Meta's paging cursor."""
    params = {
    "level": "campaign",
    "fields": "campaign_id,campaign_name,spend,impressions,reach,clicks,ctr,cpc,cpm,actions,cost_per_action_type",
    "date_preset": "today",
    "limit": 100,
    "access_token": TOKEN,  # <-- missing line
    }
    url = f"{BASE_URL}/{ACCOUNT_ID}/insights"
    results: list[dict[str, Any]] = []

    while url:
        response = requests.get(url, params=params, timeout=30)
        try:
            payload = response.json()
        except ValueError:
            response.raise_for_status()
            raise MetaAPIError("Meta returned a non-JSON campaign insights response")
        if response.status_code >= 400 or "error" in payload:
            error = payload.get("error", {})
            raise MetaAPIError(f"Campaign insights error (code {error.get('code')}): {error.get('message', response.text)}")
        results.extend(payload.get("data", []))
        url = payload.get("paging", {}).get("next")
        params = None  # next URL already includes its query parameters

    return results



def print_metrics(title: str, data: dict[str, Any], currency: str) -> None:
    print(f"\n--- {title} ---")
    print(f"Spend:      {currency} {data.get('spend', '0')}")
    print(f"Impressions:{data.get('impressions', '0')}")
    print(f"Reach:      {data.get('reach', '0')}")
    print(f"Clicks:     {data.get('clicks', '0')}")
    print(f"CTR:        {data.get('ctr', '0')}%")
    print(f"CPC:        {currency} {data.get('cpc', '0')}")
    print(f"CPM:        {currency} {data.get('cpm', '0')}")


def get_action_value(actions: list, action_type: str) -> float:
    for action in actions or []:
        if action.get("action_type") == action_type:
            return float(action.get("value", 0))
    return 0.0

def get_selected_results(actions, cost_actions):
    selected_types = {
        "lead": "Lead",
        "subscribe": "Subscribe",
        "purchase": "Purchase",
    }

    results = {}

    for action_type, label in selected_types.items():
        result = next(
            (float(a["value"]) for a in actions or []
             if a.get("action_type") == action_type),
            0
        )

        cost = next(
            (float(a["value"]) for a in cost_actions or []
             if a.get("action_type") == action_type),
            0
        )

        results[label] = {
            "results": result,
            "cost_per_result": cost
        }

    return results

def main() -> None:
    if not TOKEN or not ACCOUNT_ID:
        print("Missing configuration. Set META_ACCESS_TOKEN and META_AD_ACCOUNT_ID environment variables.")
        sys.exit(1)
    if not ACCOUNT_ID.startswith("act_"):
        print("META_AD_ACCOUNT_ID should include the act_ prefix (example: act_123456789).")
        sys.exit(1)

    print("Connecting to Meta Marketing API...")
    account = get_account_details()
    currency = account.get("currency", "")
    print(f"\nAd Account: {account.get('name')}")
    print(f"Account ID: act_{account.get('account_id')}")
    print(f"Currency: {currency}")
    print(f"Timezone: {account.get('timezone_name')}")
    print(f"Account status: {account.get('account_status')}")

    print_metrics("TODAY", get_spend("today"), currency)
    print_metrics("THIS MONTH", get_spend("this_month"), currency)

    # print("\n--- CAMPAIGN PERFORMANCE (LAST 30 DAYS) ---")
    # campaigns = get_campaign_insights("last_30d")
    # if not campaigns:
    #     print("No campaign insight rows returned for this date range.")
    # else:
    #     campaigns.sort(key=lambda row: float(row.get("spend", 0) or 0), reverse=True)
    #     for row in campaigns:
    #         print("\nCampaign:", row.get("campaign_name", "(unnamed)"))
    #         print("Campaign ID:", row.get("campaign_id"))
    #         print(f"Spend: {currency} {row.get('spend', '0')}")
    #         print("Impressions:", row.get("impressions", "0"))
    #         print("Reach:", row.get("reach", "0"))
    #         print("Clicks:", row.get("clicks", "0"))
    #         print("CTR:", row.get("ctr", "0"), "%")
    #         print("CPC:", currency, row.get("cpc", "0"))
    #         print("CPM:", currency, row.get("cpm", "0"))
    #         if row.get("actions"):
    #             print("Actions:", row["actions"])
    #         if row.get("cost_per_action_type"):
    #             print("Cost per action:", row["cost_per_action_type"])
    
    print("\n--- CAMPAIGN PERFORMANCE (TODAY) ---")

    campaigns = get_campaign_insights("today")

    if not campaigns:
        print("No campaign insight rows returned for today.")
    else:
        campaigns.sort(
            key=lambda row: float(row.get("spend", 0) or 0),
            reverse=True
        )

        for row in campaigns:
            actions = row.get("actions", []) or []
            cost_actions = row.get("cost_per_action_type", []) or []

        print("\n" + "=" * 60)
        print("Campaign:", row.get("campaign_name", "(unnamed)"))
        print("Campaign ID:", row.get("campaign_id"))
        print("=" * 60)

        print(f"Spend:      {currency} {row.get('spend', 0)}")
        print(f"Impressions: {row.get('impressions', 0)}")
        print(f"Reach:      {row.get('reach', 0)}")
        print(f"Clicks:     {row.get('clicks', 0)}")
        print(f"CTR:        {row.get('ctr', 0)}%")
        print(f"CPC:        {currency} {row.get('cpc', 0)}")
        print(f"CPM:        {currency} {row.get('cpm', 0)}")

        print("\n--- ALL RESULTS & COST PER RESULT ---")

        cost_map = {
            item.get("action_type"): item.get("value", 0)
            for item in cost_actions
        }

        if not actions:
            print("No action results returned.")
        else:
            for action in actions:
                action_type = action.get("action_type", "unknown")
                result_value = action.get("value", 0)
                cost_value = cost_map.get(action_type, 0)

                print(f"\nEvent: {action_type}")
                print(f"Results: {result_value}")
                print(f"Cost per Result: {currency} {cost_value}")
                
            

    print("\nDemo completed.")



if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as exc:
        print(f"Network/request error: {exc}")
        sys.exit(2)
    except MetaAPIError as exc:
        print(exc)
        sys.exit(3)



# import os
# import sys
# import json
# import requests
# from typing import Any

# # =========================================================
# # CONFIGURATION
# # =========================================================

# TOKEN="EAAX7fc2jpKUBTGe04vcMh876Raclpj6vZBYL3OxFP5oE0ZCANVadGIGUex2zZCZAIRQizE2q7YdHHliWjeZB1KpxmimiPZBquFnVDPq6t1cGRWuaYXAEUksGb81FZBS8d6CGVwQKBfrBDtpyH66asTdkwOV5kZB0pZC3mPaAMCra9RRCaStdCd2rQWqbGqO5t6VTQ0qPSkm3wiMREol9H6Ka4oAP3o7xRWqt7WB5uOViQjlwcL65PiU8bzkAwfkxLVQ7DcsU4gZCgdPZClhM6p57GxhM6gDIQZDZD"
# CAMPAIGN_ID = "120255315117860581"
# API_VERSION = os.getenv("META_API_VERSION", "v23.0").strip()

# BASE_URL = f"https://graph.facebook.com/{API_VERSION}"

# TIMEOUT = 30


# class MetaAPIError(RuntimeError):
#     pass


# # =========================================================
# # META API HELPER
# # =========================================================

# def meta_get(
#     endpoint: str,
#     params: dict[str, Any] | None = None
# ) -> dict[str, Any]:

#     params = dict(params or {})
#     params["access_token"] = TOKEN

#     url = f"{BASE_URL}/{endpoint.lstrip('/')}"

#     response = requests.get(
#         url,
#         params=params,
#         timeout=TIMEOUT
#     )

#     try:
#         payload = response.json()
#     except ValueError:
#         raise MetaAPIError(
#             f"Meta returned invalid JSON. HTTP {response.status_code}"
#         )

#     if response.status_code >= 400 or "error" in payload:
#         error = payload.get("error", {})

#         raise MetaAPIError(
#             f"Meta API error | "
#             f"Code: {error.get('code')} | "
#             f"Message: {error.get('message', response.text)}"
#         )

#     return payload


# # =========================================================
# # PAGINATION
# # =========================================================

# def get_all_pages(endpoint: str, params: dict[str, Any]) -> list[dict]:

#     results = []
#     url = f"{BASE_URL}/{endpoint.lstrip('/')}"
#     current_params = dict(params)
#     current_params["access_token"] = TOKEN

#     while url:

#         response = requests.get(
#             url,
#             params=current_params,
#             timeout=TIMEOUT
#         )

#         try:
#             payload = response.json()
#         except ValueError:
#             raise MetaAPIError(
#                 f"Meta returned invalid JSON. HTTP {response.status_code}"
#             )

#         if response.status_code >= 400 or "error" in payload:
#             error = payload.get("error", {})

#             raise MetaAPIError(
#                 f"Pagination error | "
#                 f"Code: {error.get('code')} | "
#                 f"Message: {error.get('message', response.text)}"
#             )

#         results.extend(payload.get("data", []))

#         url = payload.get("paging", {}).get("next")

#         # The next URL already contains all required parameters
#         current_params = None

#     return results


# # =========================================================
# # CAMPAIGN CONFIGURATION
# # =========================================================

# CAMPAIGN_FIELDS = ",".join([
#     "id",
#     "account_id",
#     "name",
#     "objective",
#     "buying_type",
#     "status",
#     "configured_status",
#     "effective_status",
#     "created_time",
#     "updated_time",
#     "start_time",
#     "stop_time",
#     "daily_budget",
#     "lifetime_budget",
#     "spend_cap",
#     "budget_remaining",
#     "bid_strategy",
#     "special_ad_categories",
#     "special_ad_category_country",
# ])


# def get_campaign_details(campaign_id: str) -> dict:

#     return meta_get(
#         campaign_id,
#         {
#             "fields": CAMPAIGN_FIELDS
#         }
#     )


# # =========================================================
# # CAMPAIGN INSIGHTS - ALL AVAILABLE REQUESTED METRICS
# # =========================================================

# INSIGHT_FIELDS = ",".join([
#     # Basic information
#     "account_id",
#     "account_name",
#     "campaign_id",
#     "campaign_name",
#     "objective",
#     "buying_type",
#     "date_start",
#     "date_stop",

#     # Delivery
#     "spend",
#     "impressions",
#     "reach",
#     "frequency",

#     # Click metrics
#     "clicks",
#     "unique_clicks",
#     "inline_link_clicks",
#     "unique_inline_link_clicks",
#     "outbound_clicks",
#     "unique_outbound_clicks",

#     # CTR
#     "ctr",
#     "unique_ctr",
#     "inline_link_click_ctr",
#     "outbound_clicks_ctr",

#     # Cost metrics
#     "cpc",
#     "cpm",
#     "cpp",
#     "cost_per_inline_link_click",
#     "cost_per_outbound_click",

#     # Social
#     "social_spend",

#     # Conversion metrics
#     "actions",
#     "unique_actions",
#     "action_values",
#     "cost_per_action_type",
#     "cost_per_conversion",

#     # ROAS
#     "purchase_roas",

#     # Video
#     "video_play_actions",
#     "video_plays",
#     "video_p25_watched_actions",
#     "video_p50_watched_actions",
#     "video_p75_watched_actions",
#     "video_p100_watched_actions",
#     "video_thruplay_watched_actions",
#     "video_avg_time_watched_actions",
# ])


# def get_campaign_insights(
#     campaign_id: str,
#     date_preset: str = "today"
# ) -> list[dict]:

#     return meta_get(
#         f"{campaign_id}/insights",
#         {
#             "fields": INSIGHT_FIELDS,
#             "date_preset": date_preset,
#         }
#     ).get("data", [])


# # =========================================================
# # AD SETS
# # =========================================================

# ADSET_FIELDS = ",".join([
#     "id",
#     "name",
#     "campaign_id",
#     "account_id",
#     "status",
#     "configured_status",
#     "effective_status",
#     "daily_budget",
#     "lifetime_budget",
#     "budget_remaining",
#     "bid_amount",
#     "bid_strategy",
#     "billing_event",
#     "optimization_goal",
#     "destination_type",
#     "promoted_object",
#     "start_time",
#     "end_time",
#     "created_time",
#     "updated_time",
#     "targeting",
#     "is_dynamic_creative",
#     "attribution_spec",
# ])


# def get_campaign_adsets(campaign_id: str) -> list[dict]:

#     return get_all_pages(
#         f"{campaign_id}/adsets",
#         {
#             "fields": ADSET_FIELDS,
#             "limit": 100,
#         }
#     )


# # =========================================================
# # ADS + CREATIVE DETAILS
# # =========================================================

# AD_FIELDS = ",".join([
#     "id",
#     "name",
#     "account_id",
#     "campaign_id",
#     "adset_id",
#     "status",
#     "configured_status",
#     "effective_status",
#     "created_time",
#     "updated_time",
#     "preview_shareable_link",
#     "tracking_specs",
#     "conversion_specs",
#     "creative",
# ])


# def get_campaign_ads(campaign_id: str) -> list[dict]:

#     return get_all_pages(
#         f"{campaign_id}/ads",
#         {
#             "fields": AD_FIELDS,
#             "limit": 100,
#         }
#     )


# # =========================================================
# # PRINT JSON
# # =========================================================

# def print_section(title: str, data: Any):

#     print("\n")
#     print("=" * 100)
#     print(title)
#     print("=" * 100)

#     print(
#         json.dumps(
#             data,
#             indent=4,
#             ensure_ascii=False
#         )
#     )


# # =========================================================
# # MAIN
# # =========================================================

# def main():

#     if not TOKEN:
#         print("Missing META_ACCESS_TOKEN environment variable.")
#         sys.exit(1)

#     if not CAMPAIGN_ID:
#         print("Missing META_CAMPAIGN_ID environment variable.")
#         sys.exit(1)

#     print("Connecting to Meta Marketing API...")
#     print(f"Campaign ID: {CAMPAIGN_ID}")
#     print(f"API Version: {API_VERSION}")

#     # -----------------------------------------------------
#     # 1. Campaign information
#     # -----------------------------------------------------

#     campaign = get_campaign_details(CAMPAIGN_ID)

#     print_section(
#         "CAMPAIGN CONFIGURATION",
#         campaign
#     )

#     # -----------------------------------------------------
#     # 2. Campaign performance
#     # -----------------------------------------------------

#     insights = get_campaign_insights(
#         CAMPAIGN_ID,
#         date_preset="today"
#     )

#     print_section(
#         "CAMPAIGN PERFORMANCE - TODAY",
#         insights
#     )

#     # -----------------------------------------------------
#     # 3. Ad sets
#     # -----------------------------------------------------

#     adsets = get_campaign_adsets(CAMPAIGN_ID)

#     print_section(
#         "CAMPAIGN AD SETS",
#         adsets
#     )

#     # -----------------------------------------------------
#     # 4. Ads and creatives
#     # -----------------------------------------------------

#     ads = get_campaign_ads(CAMPAIGN_ID)

#     print_section(
#         "CAMPAIGN ADS & CREATIVE DETAILS",
#         ads
#     )

#     # -----------------------------------------------------
#     # 5. Summary
#     # -----------------------------------------------------

#     print("\n")
#     print("=" * 100)
#     print("FETCH COMPLETED")
#     print("=" * 100)

#     print(f"Campaign: {campaign.get('name')}")
#     print(f"Campaign ID: {campaign.get('id')}")
#     print(f"Ad Sets Found: {len(adsets)}")
#     print(f"Ads Found: {len(ads)}")


# # =========================================================
# # EXECUTION
# # =========================================================

# if __name__ == "__main__":

#     try:
#         main()

#     except requests.RequestException as exc:
#         print(f"Network error: {exc}")
#         sys.exit(2)

#     except MetaAPIError as exc:
#         print(f"\n{exc}")
#         sys.exit(3)

#     except KeyboardInterrupt:
#         print("\nExecution cancelled.")
#         sys.exit(130)
